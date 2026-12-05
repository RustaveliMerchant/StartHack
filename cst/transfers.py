"""Scenario demand and analytical costs for customer pickups."""

from dataclasses import dataclass

from .chains import hub_view, road_view
from .cst_data import CSTData
from .demand import Shipment, _u
from .model import Location, handling_rate, offhours_share, vehicle_spec, window_bounds
from .roadnet import road_matrix

HUB_TRANSFER_ITEM = "Warenweitergabe: Fahrt, Zeit & Rücklaufumschlag"
ROAD_TRANSFER_ITEM = "Warenweitergabe: separater Strassenkurier"
COURIER_VEHICLE = "van_diesel"


@dataclass(frozen=True)
class Transfer:
    pickup: Shipment
    delivery: Shipment
    returns_to_depot: bool
    direct_km: float
    courier_km: float

    @property
    def key(self) -> str:
        return self.pickup.customer


def build_transfers(ships: list[Shipment], dh: Location, p: dict, *, fetch_roads: bool = True) -> list[Transfer]:
    """Make at most one order per customer, independent of shipment order."""
    share = p.get("transfer_share", 0) / 100
    if not ships or not share or not p["transfer_eup"]:
        return []

    # Keep one representative even if two wholesalers supply the same address.
    by_customer = {}
    for ship in sorted(ships, key=lambda s: (s.customer, s.shipper)):
        by_customer.setdefault(ship.customer, ship)
    customers = list(by_customer.values())
    origins = [(i, s) for i, s in enumerate(customers, 1) if _u(s.customer, "transfer") < share]
    if not origins:
        return []

    km, _ = road_matrix((dh.lat, dh.lon), [(s.lat, s.lon) for s in customers],
                        p["city_detour"], p["city_detour"], fetch=fetch_roads)
    forward_share = p["transfer_forward_share"] / 100
    eup = p["transfer_eup"]
    transfers = []
    for origin, customer in origins:
        target = 0
        if _u(customer.customer, "transfer-forward") < forward_share:
            target = min(
                (i for i, s in enumerate(customers, 1) if i != origin and s.segment == customer.segment),
                key=lambda i: (km[origin, i], customers[i - 1].customer),
                default=0,
            )
        kg = eup * p[f"kg_per_eup_{customer.segment}"]
        pickup = Shipment(customer.customer, customer.name, customer.lat, customer.lon, customer.segment,
                          customer.shipper, eup, kg, p["transfer_pickup_window"])
        recipient = customers[target - 1] if target else None
        delivery = Shipment(recipient.customer if recipient else "DH", recipient.name if recipient else dh.name,
                            recipient.lat if recipient else dh.lat, recipient.lon if recipient else dh.lon,
                            customer.segment, customer.shipper, eup, kg, p["transfer_delivery_window"])
        direct_km = float(km[origin, target])
        courier_km = float(km[0, origin] + km[target, 0]) + direct_km
        transfers.append(Transfer(pickup, delivery, target == 0, direct_km, courier_km))
    return transfers


@dataclass(frozen=True)
class TransferCosts:
    hub_km: float
    hub_hours: float
    hub_driving: float
    hub_handling: float
    courier_km: float
    courier_hours: float
    courier_driving: float

    @property
    def hub_cost(self) -> float:
        return self.hub_driving + self.hub_handling

    @property
    def courier_cost(self) -> float:
        return self.courier_driving + self.hub_handling


def estimate_transfer_costs(transfers: list[Transfer], p: dict, cst: CSTData) -> TransferCosts:
    """Charge one marginal direct leg in the hub plan and one depot loop per courier order."""
    # The courier is today's road service: it uses road values, the hub uses CST values.
    road_p, p = road_view(p), hub_view(p)
    hub = vehicle_spec(p["lm_vehicle"], p)
    courier = vehicle_spec(COURIER_VEHICLE, road_p)
    rate = handling_rate(p, cst)
    hub_km = courier_km = hub_hours = courier_hours = hub_driving = courier_driving = handled_eup = 0.0
    for transfer in transfers:
        pickup = transfer.pickup
        unload_h = pickup.kg / 1000 * p["unload_min_per_t"] / 60
        hub_stop = p["stop_time_min"] / 60 + unload_h
        courier_stop = road_p["stop_time_min"] / 60 + unload_h
        depot_stop = pickup.eup * p["handling_min_per_eup"] / 60
        hub_time = hub_stop + (depot_stop if transfer.returns_to_depot else hub_stop) + transfer.direct_km / hub.v_city
        courier_time = (courier_stop + (depot_stop if transfer.returns_to_depot else courier_stop)
                        + transfer.courier_km / courier.v_city)
        pickup_time = window_bounds(pickup.window, p)[0]
        if transfer.returns_to_depot:
            handled_eup += pickup.eup
        hub_premium = 1 + offhours_share(pickup_time, pickup_time + hub_time, p) * p["offhours"] / 100
        courier_premium = 1 + offhours_share(pickup_time, pickup_time + courier_time, p) * p["offhours"] / 100
        hub_driving += transfer.direct_km * hub.var + hub_time * hub.fix * hub_premium
        courier_driving += transfer.courier_km * courier.var + courier_time * courier.fix * courier_premium
        hub_km += transfer.direct_km
        courier_km += transfer.courier_km
        hub_hours += hub_time
        courier_hours += courier_time

    if p["cost_basis"] == "market":
        if hub.key != "cargo_bike":
            hub_driving *= 1 + cst.congestion_surcharge + (cst.fuel_surcharge if hub.diesel else 0)
        courier_driving *= 1 + cst.congestion_surcharge + cst.fuel_surcharge
    elif p["fuel_correction"]:
        if hub.diesel:
            hub_driving *= 1 + cst.fuel_surcharge
        courier_driving *= 1 + cst.fuel_surcharge
    return TransferCosts(hub_km, hub_hours, hub_driving, handled_eup * rate,
                         courier_km, courier_hours, courier_driving)
