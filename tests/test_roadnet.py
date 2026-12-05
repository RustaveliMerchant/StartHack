import io
import json
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit

import numpy as np
import pytest

from cst import roadnet


A, B, C = (47.38001, 8.52), (47.38, 8.53), (47.39, 8.53)


def network(tmp_path, **kwargs):
    return roadnet.RoadNetwork(cache_path=tmp_path / "osrm.json", seed_path=None, **kwargs)


def payload(**fields):
    return io.BytesIO(json.dumps({"code": "Ok", **fields}).encode())


def test_large_directed_matrix_in_coordinate_blocks(monkeypatch, tmp_path):
    monkeypatch.setenv("CST_OSRM_URL", "https://osrm.test/")
    requests = []

    def table(request, *, timeout):
        url = urlsplit(request.full_url)
        path, coords = url.path.rsplit("/", 1)
        coords = coords.split(";")
        query = parse_qs(url.query)
        src, dst = [[int(i) for i in query[key][0].split(";")] for key in ("sources", "destinations")]
        assert url.netloc == "osrm.test"
        assert path == "/table/v1/driving"
        assert query["annotations"] == ["distance,duration"]
        assert request.get_header("User-agent") == roadnet.USER_AGENT
        assert 0 < timeout
        assert len(coords) <= 100
        requests.append(coords)
        values = [round((float(coord.split(",")[0]) - 8) * 1000) for coord in coords]
        distances = [[values[i] * 1000 + values[j] for j in dst] for i in src]
        return payload(distances=distances, durations=[[d / 10 for d in row] for row in distances])

    monkeypatch.setattr(roadnet, "urlopen", table)
    points = [(47.38, 8 + n / 1000) for n in range(101)]
    km, seconds = network(tmp_path).table(points, points)
    assert km.shape == seconds.shape == (101, 101)
    assert len(requests) == 8
    assert km[23, 100] == pytest.approx(23.1)
    assert seconds[23, 100] == pytest.approx(2310)
    assert km[100, 23] == pytest.approx(100.023)
    assert np.count_nonzero(km.diagonal()) == 0


def test_cache_persists_directed_values_and_rounded_keys(monkeypatch, tmp_path):
    monkeypatch.setattr(roadnet, "urlopen", lambda *args, **kwargs: payload(
        distances=[[0, 1700], [2400, 0]], durations=[[0, 180], [250, 0]],
    ))
    net = network(tmp_path, base_url="https://osrm.test")
    km, seconds = net.table([A, B], [A, B])
    assert km[1, 0] == 2.4
    assert seconds[0, 1] == 180

    def unexpected(*args, **kwargs):
        raise AssertionError("cache hit must avoid HTTP")

    monkeypatch.setattr(roadnet, "urlopen", unexpected)
    reopened = network(tmp_path, base_url="https://osrm.test/")
    close_to_a = (A[0] + 0.000001, A[1])
    km, seconds = reopened.table([B, A, close_to_a], [close_to_a, B])
    assert np.array_equal(km, [[2.4, 0], [0, 1.7], [0, 1.7]])
    assert np.array_equal(seconds, [[250, 0], [0, 180], [0, 180]])


def test_fallback_retries_once_and_uses_both_detour_factors(monkeypatch, tmp_path):
    calls = []

    def offline(*args, **kwargs):
        calls.append(1)
        raise URLError("offline")

    monkeypatch.setattr(roadnet, "urlopen", offline)
    net = network(tmp_path, base_url="https://osrm.test")
    km, seconds = roadnet.road_matrix(A, [B, C], 1.25, 1.4, network=net)
    assert len(calls) == 2
    assert km[0, 1] == pytest.approx(1.25 * roadnet.air_distances([A], [B])[0, 0])
    assert km[1, 2] == pytest.approx(1.4 * roadnet.air_distances([B], [C])[0, 0])
    assert np.isnan(seconds[0, 1])
    assert not net.cache_path.exists()
    assert net.geometry([A, B, C]) == [([A, B, C], False)]
    assert len(calls) == 2


def test_unroutable_arc_keeps_other_osrm_legs(monkeypatch, tmp_path):
    monkeypatch.setattr(roadnet, "urlopen", lambda *args, **kwargs: payload(
        distances=[[0, None], [2400, 0]], durations=[[0, None], [250, 0]],
    ))
    net = network(tmp_path, base_url="https://osrm.test")
    km, seconds = roadnet.road_matrix(A, [B], 1.25, 1.4, network=net)
    assert km[0, 1] == pytest.approx(1.25 * roadnet.air_distances([A], [B])[0, 0])
    assert np.isnan(seconds[0, 1])
    assert km[1, 0] == 2.4
    assert seconds[1, 0] == 250


def test_tour_geometry_persists_real_legs_and_labels_missing_legs(monkeypatch, tmp_path):
    middle = (47.39, 8.525)

    def route(request, *, timeout):
        url = urlsplit(request.full_url)
        assert url.path.endswith("/route/v1/driving/8.52000,47.38001;8.53000,47.38000")
        assert parse_qs(url.query)["geometries"] == ["geojson"]
        coords = [point[::-1] for point in (A, middle, B)]
        return payload(routes=[{"legs": [{"steps": [{"geometry": {"coordinates": coords}}]}]}])

    monkeypatch.setattr(roadnet, "urlopen", route)
    net = network(tmp_path, base_url="https://osrm.test")
    assert net.geometry([A, A, B]) == [([A, middle, B], True)]
    reopened = network(tmp_path, base_url="https://osrm.test")

    def offline(*args, **kwargs):
        raise URLError("offline")

    monkeypatch.setattr(roadnet, "urlopen", offline)
    assert reopened.geometry([A, B, C]) == [([A, middle, B], True), ([B, C], False)]
