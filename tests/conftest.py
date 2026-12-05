import pytest

from cst import roadnet


@pytest.fixture(autouse=True)
def offline_routing(monkeypatch, tmp_path):
    """Keep the bundled routing data available while blocking live HTTP in the suite."""
    def offline(*args, **kwargs):
        raise AssertionError("OSRM HTTP must be mocked in tests")

    network = roadnet.RoadNetwork(roadnet.DEFAULT_URL, cache_path=tmp_path / "offline.json")
    network._retry_after = float("inf")
    monkeypatch.setattr(roadnet, "_network", lambda base_url: network)
    monkeypatch.setattr(roadnet, "urlopen", offline)
