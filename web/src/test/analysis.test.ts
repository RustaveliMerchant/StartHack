import { describe, expect, it } from 'vitest';
import { R, scope } from '@/lib/results';
import { activeAt, annualBudget, costModel, leverCombo } from '@/lib/analysis';

describe('interactive analysis rules', () => {
  it('switches all three cost values to the supplied routed model', () => {
    expect(costModel(scope('kreis4'), false)).toEqual({ road: 137.33, cst: 51.59, xMax: 85.74 });
    expect(costModel(scope('kreis4'), true)).toEqual({ road: 99.52, cst: 49.68, xMax: 49.85 });
  });
  it('looks up lever combinations as sets, not index order', () => {
    expect(leverCombo(scope('kreis4'), [3, 0])?.x_max).toBe(184.3);
    expect(leverCombo(scope('kreis4'), [])?.x_max).toBe(85.74);
    expect(leverCombo(scope('kreis4'), [0, 1, 2, 3])?.x_max).toBe(249.46);
  });
  it('preserves every supplied combination including unavailable values', () => {
    for (const key of ['kreis4', 'kreis7', 'zuerich'] as const) {
      const s = scope(key);
      expect(s.levers.combos).toHaveLength(16);
      for (const c of s.levers.combos) expect(leverCombo(s, [...c.on].reverse())).toEqual(c);
    }
  });
  it('computes annual budget from price, volume and operating days', () => {
    expect(annualBudget(50, 100, 250)).toBe(1_250_000);
    expect(annualBudget(-10, 100, 250)).toBe(-250_000);
  });
  it('highlights a schedule block only between its start and end', () => {
    expect(activeAt(300, 420, 299)).toBe(false);
    expect(activeAt(300, 420, 300)).toBe(true);
    expect(activeAt(300, 420, 419)).toBe(true);
    expect(activeAt(300, 420, 420)).toBe(false);
  });
  it('keeps late infeasible start times distinct from zero cost', () => {
    expect(scope('kreis4').start_time.find(p => p.t === '06:45')?.x_max).toBeNull();
  });
  it('preserves unavailable Kreis 7 lever combinations', () => {
    expect(leverCombo(scope('kreis7'), [3])?.x_max).toBeNull();
    expect(leverCombo(scope('kreis7'), [0, 1, 2, 3])?.x_max).toBeNull();
  });
  it('selects supplied retail limits without modifying the hub lists', () => {
    expect(R.retail.limits.map(l => [l.max_area_m2, l.hubs.length, l.x_max])).toEqual([[0, 1, 22.06], [6000, 2, 20.41], [4000, 4, 19.25]]);
  });
});
