import { describe, expect, it } from "vitest";
import { haversineKm, optimiseOrder, tourKm } from "@/lib/routing";

describe("planner routing", () => {
  it("haversine ~111 km per degree latitude", () => {
    expect(haversineKm({ lat: 47, lon: 8 }, { lat: 48, lon: 8 })).toBeCloseTo(111.2, 0);
  });
  it("optimised order is never longer than the click order and keeps all stops", () => {
    const hub = { lat: 47.379, lon: 8.5255 };
    const clicks = [{ lat: 47.39, lon: 8.53 }, { lat: 47.37, lon: 8.51 }, { lat: 47.391, lon: 8.531 }, { lat: 47.371, lon: 8.511 }];
    const opt = optimiseOrder(hub, clicks);
    expect(opt).toHaveLength(4);
    expect(new Set(opt)).toEqual(new Set(clicks));
    expect(tourKm(hub, opt)).toBeLessThan(tourKm(hub, clicks));
  });
});
