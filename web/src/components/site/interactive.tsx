import { useEffect, useRef } from 'react';
import { Button } from '@/components/ui/button';
import { num } from '@/lib/results';

export function Segments({ label, options, value, onChange }: { label: string; options: string[]; value: number; onChange: (i: number) => void }) {
  return <div className="flex max-w-full flex-wrap gap-0.5 rounded-md border p-0.5 w-fit" role="group" aria-label={label}>
    {options.map((option, i) => <Button key={option} variant="ghost" aria-pressed={i === value} onClick={() => onChange(i)} className={`h-auto min-h-9 whitespace-normal text-left ${i === value ? 'bg-primary text-primary-foreground hover:bg-primary hover:text-primary-foreground' : 'text-muted-foreground'}`}>{option}</Button>)}
  </div>;
}

export function CountNumber({ value, digits = 0, prefix = '', suffix = '', firstView = false }: { value: number; digits?: number; prefix?: string; suffix?: string; firstView?: boolean }) {
  const el = useRef<HTMLSpanElement>(null);
  const previous = useRef(firstView ? 0 : value);
  useEffect(() => {
    const target = el.current;
    if (!target) return;
    let frame = 0;
    const from = previous.current;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const start = () => {
      const began = performance.now();
      const tick = (now: number) => {
        const f = reduced ? 1 : Math.min(1, (now - began) / 650);
        target.textContent = `${prefix}${num(from + (value - from) * (1 - (1 - f) ** 3), digits)}${suffix}`;
        if (f < 1) frame = requestAnimationFrame(tick);
        else previous.current = value;
      };
      frame = requestAnimationFrame(tick);
    };
    if (firstView) {
      const observer = new IntersectionObserver(entries => { if (entries.some(e => e.isIntersecting)) { start(); observer.disconnect(); } });
      observer.observe(target);
      return () => { observer.disconnect(); cancelAnimationFrame(frame); };
    }
    start();
    return () => cancelAnimationFrame(frame);
  }, [value, digits, prefix, suffix, firstView]);
  return <span ref={el} aria-label={`${prefix}${num(value, digits)}${suffix}`}>{prefix}{num(firstView ? 0 : value, digits)}{suffix}</span>;
}

export function RangePill({ low, high, overview = false }: { low: number; high: number; overview?: boolean }) {
  return <span className="inline-block rounded border px-3 py-1 text-xs text-muted-foreground tabular-nums">Margin CHF {num(Math.min(low, high))}–{num(Math.max(low, high))}{overview ? ' depending on truck planning' : ''}</span>;
}
