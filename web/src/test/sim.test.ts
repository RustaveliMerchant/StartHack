import { describe, expect, it } from "vitest";
import raw from "@/data/cases.json";
import { CASES, co2, cstCost, distance, minutes, pathState, simulate, truckCost, type CaseId } from "@/lib/sim";

describe.each(["kreis4", "kreis7"] as const)("%s simulation", (id: CaseId) => {
  const race = CASES[id];
  it("uses exactly the union of van stops and the truck stops", () => {
    expect(race.stores).toHaveLength(raw[id].n_stops);
    expect(race.stores.map(p => p.join(",")).sort()).toEqual(raw[id].truck.stop_order.map(p => p.join(",")).sort());
  });
  it("waits in Härkingen until the supplied departure time", () => {
    expect(simulate(minutes("04:59"), race).truck.pos).toEqual(raw[id].ch);
    expect(simulate(minutes("04:59"), race).truck.count).toBe(0);
    expect(simulate(minutes("05:00"), race).truck.status).toBe("unterwegs");
  });
  it("slows down during exactly the final 30 minutes of the A1 journey", () => {
    const jam = race.times.arrive - 30;
    expect(simulate(jam - 0.01, race).truck.status).toBe("unterwegs");
    expect(simulate(jam, race).truck.status).toBe("im Stau");
    expect(simulate(race.times.arrive, race).truck.pos).toEqual(race.city.points[0]);
    const before = simulate(jam - 0.1, race).truck.trail;
    const after = simulate(jam + 0.1, race).truck.trail;
    expect(before.length).toBeGreaterThan(1);
    expect(after.length).toBeGreaterThanOrEqual(before.length);
  });
  it("delivers truck stores when their nearest road point is passed", () => {
    race.truckDeliveries.forEach((time, i) => {
      expect(simulate(time - 0.0001, race).truck.delivered[i]).toBe(false);
      expect(simulate(time + 0.0001, race).truck.delivered[i]).toBe(true);
      const point = race.city.points[race.truckStops[i] ?? -1];
      expect(simulate(time, race).truck.pos[0]).toBeCloseTo(point?.[0] ?? NaN, 8);
      expect(simulate(time, race).truck.pos[1]).toBeCloseTo(point?.[1] ?? NaN, 8);
    });
  });
  it("delivers van stores when their nearest road point is passed", () => {
    race.cstDeliveries.forEach((time, i) => {
      expect(simulate(time - 0.0001, race).cst.delivered[i]).toBe(false);
      expect(simulate(time + 0.0001, race).cst.delivered[i]).toBe(true);
    });
  });
  it("uses proportional van durations with the longest route ending at cst.last", () => {
    const longest = Math.max(...race.vans.map(v => v.path.length));
    expect(Math.max(...race.vans.map(v => v.end))).toBe(race.times.cstDone);
    race.vans.forEach(v => {
      expect((v.end - race.times.vansDepart) / (race.times.cstDone - race.times.vansDepart)).toBeCloseTo(v.path.length / longest);
      expect(pathState(v.path, 1).pos).toEqual(v.path.points.at(-1));
    });
  });
  it("reaches the hub at 04:28 and transships until 05:15", () => {
    expect(simulate(minutes("04:27"), race).cst.capsule).not.toEqual(race.hub);
    expect(simulate(minutes("04:28"), race).cst.capsule).toBeNull();
    expect(simulate(minutes("04:28"), race).cst.hubActive).toBe(true);
    expect(simulate(minutes("05:14"), race).cst.status).toBe("Umschlag");
    expect(simulate(minutes("05:15"), race).cst.vans).toHaveLength(raw[id].cst.vans);
  });
  it("scales cost by early palettes per stop rather than by number of stops alone", () => {
    const modified = { ...race, data: { ...race.data, early_eup: 2 * race.data.early_eup } };
    expect(truckCost(1, modified)).toBeCloseTo(2 * raw[id].early_eup / raw[id].n_stops * raw[id].road_chf_eup);
    expect(cstCost(1, 40, modified)).toBeCloseTo(2 * raw[id].early_eup / raw[id].n_stops * (raw[id].cst_chf_eup + 40));
  });
  it("resets to the initial state as a pure function", () => {
    const start = simulate(race.start, race);
    simulate(race.end, race);
    expect(simulate(race.start, race)).toEqual(start);
    expect(start.truck.progress).toBe(0);
    expect(start.cst.progress).toBe(0);
    expect(start.truck.trail).toEqual([]);
  });
  it("trails end at the current vehicle position on the supplied road", () => {
    const t = (race.times.vansDepart + race.times.cstDone) / 2;
    const s = simulate(t, race);
    expect(s.truck.trail.at(-1)).toEqual(s.truck.pos);
    s.cst.vans?.forEach((pos, i) => expect(s.cst.trails[i]?.at(-1)).toEqual(pos));
    const p = pathState(race.city, 0.5);
    const a = p.trail.at(-2), b = race.city.points[p.trail.length - 1];
    if (!a || !b) throw new Error("Missing segment");
    expect(distance(a, p.pos) + distance(p.pos, b)).toBeCloseTo(distance(a, b), 8);
  });
});

describe("case-specific results from the supplied file", () => {
  it("uses Kreis 4 completion 06:56 / 06:35 and a 21 minute lead", () => {
    expect(simulate(minutes("06:56"), CASES.kreis4).truck.status).toBe("fertig 06:56");
    expect(simulate(minutes("06:35"), CASES.kreis4).cst.status).toBe("fertig 06:35");
    expect(CASES.kreis4.times.truckDone - CASES.kreis4.times.cstDone).toBe(21);
    expect(simulate(minutes("06:56"), CASES.kreis4).truck.count).toBe(21);
    expect(simulate(minutes("06:35"), CASES.kreis4).cst.count).toBe(21);
  });
  it("uses Kreis 7 completion 06:59 / 06:08 and a 51 minute lead", () => {
    expect(simulate(minutes("06:59"), CASES.kreis7).truck.status).toBe("fertig 06:59");
    expect(simulate(minutes("06:08"), CASES.kreis7).cst.status).toBe("fertig 06:08");
    expect(CASES.kreis7.times.truckDone - CASES.kreis7.times.cstDone).toBe(51);
    expect(simulate(minutes("06:59"), CASES.kreis7).truck.count).toBe(11);
    expect(simulate(minutes("06:08"), CASES.kreis7).cst.count).toBe(11);
  });
  it("uses Kreis 4 costs 137.33 / 51.59 and rounded break-even 86", () => {
    expect(truckCost(21, CASES.kreis4)).toBeCloseTo(21 * 137.33);
    expect(cstCost(21, 40, CASES.kreis4)).toBeCloseTo(21 * 91.59);
    expect(Math.round(CASES.kreis4.data.x_max)).toBe(86);
    expect(cstCost(1, 85, CASES.kreis4)).toBeLessThan(truckCost(1, CASES.kreis4));
    expect(cstCost(1, 86, CASES.kreis4)).toBeGreaterThan(truckCost(1, CASES.kreis4));
  });
  it("uses Kreis 7 costs 232.22 / 95.84 and rounded break-even 136", () => {
    expect(truckCost(11, CASES.kreis7)).toBeCloseTo(11 * 232.22);
    expect(cstCost(11, 40, CASES.kreis7)).toBeCloseTo(11 * 135.84);
    expect(Math.round(CASES.kreis7.data.x_max)).toBe(136);
    expect(cstCost(1, 136, CASES.kreis7)).toBeLessThan(truckCost(1, CASES.kreis7));
    expect(cstCost(1, 137, CASES.kreis7)).toBeGreaterThan(truckCost(1, CASES.kreis7));
  });
  it("scales Kreis 4 CO₂ by 21 / 52.8 of the daily 1568.3 / 0.2 kg", () => {
    expect(co2(21, "truck", CASES.kreis4)).toBeCloseTo(1568.3 * 21 / 52.8);
    expect(co2(21, "cst", CASES.kreis4)).toBeCloseTo(0.2 * 21 / 52.8);
    expect(co2(10.5, "truck", CASES.kreis4)).toBeCloseTo(1568.3 * 21 / 52.8 / 2);
  });
  it("scales Kreis 7 CO₂ by 11 / 15.6 of the daily 875.2 / 0.4 kg", () => {
    expect(co2(11, "truck", CASES.kreis7)).toBeCloseTo(875.2 * 11 / 15.6);
    expect(co2(11, "cst", CASES.kreis7)).toBeCloseTo(0.4 * 11 / 15.6);
  });
});
