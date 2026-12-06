import { useEffect, useRef, useState } from 'react';
import { Pause, Play, RotateCcw } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { clockText } from '@/lib/tourSimulation';

export function useDriveClock(start: number, end: number) {
  const time = useRef(start);
  const label = useRef<HTMLSpanElement>(null);
  const [running, setRunning] = useState(false);
  const [speed, setSpeed] = useState(1);
  useEffect(() => {
    let raf = 0, last = performance.now();
    const tick = (now: number) => {
      if (running) time.current = Math.min(end, time.current + (now - last) / 1000 * speed);
      last = now;
      if (label.current) label.current.textContent = `${clockText(time.current)} Simulation time`;
      if (running && time.current >= end) setRunning(false);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [running, speed, end]);
  const reset = () => { time.current = start; setRunning(false); };
  const toggle = () => { if (time.current >= end) time.current = start; setRunning(v => !v); };
  const play = () => { if (time.current >= end) time.current = start; setRunning(true); };
  return { time, label, running, speed, setSpeed, reset, toggle, play };
}
export type DriveClock = ReturnType<typeof useDriveClock>;
export function DriveControls({ clock }: { clock: DriveClock }) {
  return <div className="mt-3 flex flex-wrap items-center gap-2">
    <Button variant="outline" onClick={clock.toggle}>{clock.running ? <Pause size={14} /> : <Play size={14} />}{clock.running ? 'Pause' : 'Start'}</Button>
    <Button variant="outline" size="icon" onClick={clock.reset} title="Reset" aria-label="Reset simulation"><RotateCcw size={15} /></Button>
    <div className="ml-2 flex rounded-md border p-0.5" role="group" aria-label="Simulation speed">
      {[1, 10, 60].map(speed => <Button key={speed} size="sm" variant="ghost" aria-pressed={clock.speed === speed} className={clock.speed === speed ? 'bg-primary text-primary-foreground hover:bg-primary hover:text-primary-foreground' : 'text-muted-foreground'} onClick={() => clock.setSpeed(speed)}>{speed}×</Button>)}
    </div>
  </div>;
}
