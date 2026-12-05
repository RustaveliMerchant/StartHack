"""Separate parameter views for the two chains.

The road chain is today's direct delivery from the consolidation hub. It must not move
when a CST design value changes (hub readiness, handling, last-mile vehicle ...), so it
only sees shared values (customer windows, law, cost rates) and its own road values.
The CST chain likewise never sees road values.

Model code reads generic keys such as ``stop_time_min`` or ``v_city``. ``road_view``
fills them from the road's own parameters, ``hub_view`` keeps the CST values. Reading a
key of the other chain raises ``CouplingError``, so a new coupling fails loudly in tests.
"""

from __future__ import annotations

from typing import Any

from .params import CST_KEYS, ROAD_KEYS

# generic key read by the model -> road parameter that supplies it in the road view
ROAD_ALIASES = {
    "stop_time_min": "road_stop_time_min",
    "v_city": "road_v_city",
    "city_detour": "road_city_detour",
    "k_tsp": "road_k_tsp",
    "cap_eup_van": "road_cap_eup_van",
    "cap_eup_truck18": "road_cap_eup",
}


class CouplingError(KeyError):
    """A chain read a parameter that belongs to the other chain."""


class ChainView(dict):
    def __init__(self, chain: str, values: dict[str, Any], hidden: set[str]):
        super().__init__(values)
        self.chain = chain
        self.hidden = frozenset(hidden)

    def __missing__(self, key: str) -> Any:
        if key in self.hidden:
            raise CouplingError(f"{self.chain} darf {key!r} nicht lesen (gehört zur anderen Kette)")
        raise KeyError(key)

    def get(self, key: str, default: Any = None) -> Any:
        if key in self.hidden:
            self[key]  # raises CouplingError
        return super().get(key, default)

    def __or__(self, other: dict) -> ChainView:  # keep the guard on p | {...}
        return ChainView(self.chain, dict(self) | dict(other), set(self.hidden) - set(other))

    def __reduce__(self):  # pickle/copy as the same guarded view
        return ChainView, (self.chain, dict(self), set(self.hidden))


def road_view(p: dict[str, Any]) -> ChainView:
    """Parameters as today's direct truck delivery sees them."""
    if isinstance(p, ChainView):
        raise TypeError(f"road_view erwartet alle Parameter, nicht die Sicht {p.chain!r}")
    values = {k: v for k, v in p.items() if k not in CST_KEYS}
    values.update({generic: p[own] for generic, own in ROAD_ALIASES.items() if own in p})
    return ChainView("Strasse", values, set(CST_KEYS) - values.keys())


def hub_view(p: dict[str, Any]) -> ChainView:
    """Parameters as the CST chain (KH -> funicular -> DH -> last mile) sees them."""
    if isinstance(p, ChainView):
        raise TypeError(f"hub_view erwartet alle Parameter, nicht die Sicht {p.chain!r}")
    values = {k: v for k, v in p.items() if k not in ROAD_KEYS}
    return ChainView("CST-Kette", values, set(ROAD_KEYS))
