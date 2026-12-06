import { describe, expect, it } from 'vitest';
import { chf0, num } from '@/lib/results';

describe('English numeric formatting', () => {
  it('groups thousands with commas and keeps a decimal point', () => {
    expect(num(1234.5, 1)).toBe('1,234.5');
  });
  it('places CHF before the rounded amount', () => {
    expect(chf0(85.74)).toBe('CHF 86');
  });
});
