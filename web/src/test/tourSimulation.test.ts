import { describe, expect, it } from 'vitest';
import { prepareTour, sampleTour, preparePlayback, minute, nearestForward } from '@/lib/tourSimulation';
import { resolveArea } from '@/lib/area';
import { tours } from '@/lib/tours';
import { depots } from '@/lib/results';

describe('shared area', () => {
  it('URL takes precedence over saved area', () => expect(resolveArea('kreis7', 'zuerich')).toBe('kreis7'));
  it('saved area supplies the default with no URL area', () => expect(resolveArea(undefined, 'zuerich')).toBe('zuerich'));
  it('invalid defaults fall back to Kreis 4', () => expect(resolveArea(undefined, 'bad')).toBe('kreis4'));
});
describe('tour simulation', () => {
  for (const scope of ['kreis4', 'kreis7', 'zuerich'] as const) {
    for (const chain of ['cst', 'road'] as const) {
      it(`${scope} ${chain} starts at its depot and delivers all stops at end`, () => {
        const depot = depots(scope)[chain];
        const list = tours(scope).filter(t => t.chain === chain);
        expect(list.length).toBeGreaterThan(0);
        for (const t of list) {
          const p = prepareTour(t, depot);
          expect(sampleTour(p, p.start - 1).status).toBe('wartet');
          expect(sampleTour(p, p.start).position).toEqual([depot.lat, depot.lon]);
          expect(sampleTour(p, p.end).position).toEqual([depot.lat, depot.lon]);
          expect(sampleTour(p, p.end).delivered).toBe(t.stops.length);
          expect(sampleTour(p, p.end).km).toBe(t.km);
          for (const stop of t.stops) expect(sampleTour(p, minute(stop.arrival)).delivered).toBeGreaterThan(0);
        }
      });
    }
  }
  it('forward search does not jump back on a loop', () => {
    expect(nearestForward([[0, 0], [1, 1], [0, 0], [2, 2]], { lat: 0, lon: 0 }, 1)).toBe(2);
  });
  it('uses scheduled arrivals and distance interpolation inside each leg', () => {
    const p = prepareTour({ chain: 'cst', group: '', tour: 1, start: '05:00', end: '06:00', km: 10, hours: 1, eup: 1, path: [[47, 8], [47.01, 8], [47.02, 8], [47, 8]], stops: [{ name: 'A', lat: 47.02, lon: 8, arrival: '05:20', window: 'early', eup: 1 }] }, { name: 'Hub', lat: 47, lon: 8 });
    expect(sampleTour(p, 310).position[0]).toBeCloseTo(47.01, 5);
    expect(sampleTour(p, 319).delivered).toBe(0);
    expect(sampleTour(p, 320).delivered).toBe(1);
    expect(sampleTour(p, 330).km).toBe(5);
  });
  it('custom playback starts at 05:00 and waits five minutes per stop', () => {
    const p = preparePlayback([[47, 8], [47.01, 8], [47, 8]], [{ lat: 47.01, lon: 8 }], 20);
    expect(p.start).toBe(300); expect(p.end).toBeCloseTo(325);
    expect(sampleTour(p, 310).position).toEqual(sampleTour(p, 314).position);
    expect(sampleTour(p, 309).delivered).toBe(0);
    expect(sampleTour(p, 310).delivered).toBe(1);
  });
});
