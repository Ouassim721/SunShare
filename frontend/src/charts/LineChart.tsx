import { useState } from "react";
import { COLOR, fr, hourLabel } from "../theme";
import { useSize } from "./useSize";

export interface Series {
  name: string;
  values: number[];
  color: string;
  dashed?: boolean;
  area?: boolean;
  from?: number; // premier pas de la série (prévision)
  live?: boolean; // courbe en train de s'écrire : elle s'arrête à `now`, même entre deux pas
  digits?: number;
  band?: { low: number[]; high: number[] }; // fourchette autour de la courbe (A18)
}

interface Props {
  labels: string[];
  series: Series[];
  unit: string;
  now?: number;
  limit?: { value: number; name: string };
  min?: number;
  max?: number;
  ticks?: number;
  label: string;
}

const PAD = { left: 34, right: 10, top: 12, bottom: 18 };

/** Graduations rondes : 0, 20, 40... */
export function niceTicks(lo: number, hi: number, count: number): number[] {
  const raw = (hi - lo) / count;
  const base = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * base).find((s) => s >= raw) ?? raw;
  const ticks = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) ticks.push(Math.round(v * 1000) / 1000);
  return ticks;
}

/** Courbes sur une journée, avec curseur de lecture au survol. Un seul axe vertical. */
export function LineChart({ labels, series: given, unit, now, limit, min, max, ticks = 4, label }: Props) {
  const { ref, width, height } = useSize<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const whole = now === undefined ? 0 : Math.floor(now);
  // Point d'arrivée d'une courbe vivante, entre les deux derniers pas.
  const reached = (s: Series, at: number) => {
    const [a, b] = [s.values[Math.floor(at)], s.values[Math.floor(at) + 1]];
    return a === undefined || b === undefined ? a : a + (b - a) * (at - Math.floor(at));
  };
  const tip = (s: Series) => (s.live && now !== undefined && now > whole && s.values.length > whole + 1 ? reached(s, now) : undefined);
  const series = given.map((s) => (s.live ? { ...s, values: s.values.slice(0, whole + 1) } : s));
  const all = given.flatMap((s) => [...s.values, ...(s.band ? [...s.band.low, ...s.band.high] : [])]);
  const hi = Math.max(max ?? -Infinity, limit ? limit.value * 1.08 : -Infinity, ...all, 1);
  const lo = Math.min(min ?? 0, ...all);
  const pad = (hi - lo) * 0.04;
  const plot = { w: width - PAD.left - PAD.right, h: height - PAD.top - PAD.bottom };
  const last = Math.max(1, labels.length - 1);
  const x = (step: number) => PAD.left + (plot.w * step) / last;
  const y = (v: number) => PAD.top + plot.h * (1 - (v - lo + (lo < 0 ? pad : 0)) / (hi - lo + pad + (lo < 0 ? pad : 0)));
  const tipOf = new Map(given.flatMap((s) => { const v = tip(s); return v === undefined ? [] : [[s.name, v] as const]; }));
  const end = (s: Series) => (tipOf.has(s.name) ? now! : s.values.length - 1 + (s.from ?? 0));
  const line = (s: Series) => s.values.map((v, i) => `${i ? "L" : "M"}${x(i + (s.from ?? 0)).toFixed(1)} ${y(v).toFixed(1)}`).join("") + (tipOf.has(s.name) ? `L${x(now!).toFixed(1)} ${y(tipOf.get(s.name)!).toFixed(1)}` : "");
  const at = (s: Series, step: number) => s.values[step - (s.from ?? 0)];
  const move = (clientX: number, box: DOMRect) => {
    const step = Math.round(((clientX - box.left - PAD.left) / plot.w) * last);
    setHover(step >= 0 && step <= last ? step : null);
  };
  const everySix = labels.map((l, i) => [l, i] as const).filter(([l]) => l.endsWith(":00") && Number(l.slice(0, 2)) % 4 === 0);
  const rows = hover === null ? [] : series.map((s) => ({ s, v: at(s, hover) })).filter((r) => r.v !== undefined);

  return (
    <div className="chart" ref={ref}>
      {width > 60 && height > 40 && (
        <svg width={width} height={height} role="img" aria-label={label}
          onMouseMove={(e) => move(e.clientX, e.currentTarget.getBoundingClientRect())} onMouseLeave={() => setHover(null)}>
          {niceTicks(lo, hi, ticks).map((t) => (
            <g key={t}>
              <line x1={PAD.left} x2={width - PAD.right} y1={y(t)} y2={y(t)} stroke={t === 0 ? COLOR.axis : COLOR.line} />
              <text x={PAD.left - 6} y={y(t) + 3.5} textAnchor="end" className="tick">{fr(t, Number.isInteger(t) ? 0 : 1)}</text>
            </g>
          ))}
          {everySix.map(([l, i]) => (
            <text key={l} x={x(i)} y={height - 5} textAnchor="middle" className="tick">{hourLabel(l)}</text>
          ))}
          {limit && (
            <g>
              <line x1={PAD.left} x2={width - PAD.right} y1={y(limit.value)} y2={y(limit.value)} stroke={COLOR.alert} strokeWidth={1.5} strokeDasharray="6 4" />
              <text x={width - PAD.right} y={y(limit.value) - 4} textAnchor="end" className="tick">{limit.name} : {fr(limit.value, 0)} {unit}</text>
            </g>
          )}
          {series.map((s) => (
            <g key={s.name}>
              {s.band && (
                <path d={`${line({ ...s, values: s.band.high })}L${s.band.low.map((v, i) => `${x(i + (s.from ?? 0)).toFixed(1)} ${y(v).toFixed(1)}`).reverse().join("L")}Z`} fill={s.color} fillOpacity={0.22} />
              )}
              {s.area && s.values.length > 1 && (
                <path d={`${line(s)}L${x(end(s))} ${y(0)}L${x(s.from ?? 0)} ${y(0)}Z`} fill={s.color} fillOpacity={0.1} />
              )}
              <path d={line(s)} fill="none" stroke={s.color} strokeWidth={s.dashed ? 1.5 : 2} strokeDasharray={s.dashed ? "5 4" : undefined} strokeLinejoin="round" strokeLinecap="round" />
            </g>
          ))}
          {limit && series.slice(0, 1).map((s) => <OverLimit key={s.name} s={s} limit={limit.value} x={x} y={y} />)}
          {now !== undefined && series[0] && reached(given[0], now) !== undefined && hover === null && (
            <circle cx={x(now)} cy={y(reached(given[0], now))} r={4.5} fill={series[0].color} stroke={COLOR.surface} strokeWidth={2} />
          )}
          {hover !== null && rows.length > 0 && (
            <g pointerEvents="none">
              <line x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={PAD.top + plot.h} stroke={COLOR.axis} />
              {rows.map(({ s, v }) => <circle key={s.name} cx={x(hover)} cy={y(v)} r={4} fill={s.color} stroke={COLOR.surface} strokeWidth={2} />)}
            </g>
          )}
        </svg>
      )}
      {hover !== null && rows.length > 0 && (
        <div className="tip" style={x(hover) > width / 2 ? { right: width - x(hover) + 10 } : { left: x(hover) + 10 }}>
          <strong>{hourLabel(labels[hover])}</strong>
          {rows.map(({ s, v }) => (
            <span key={s.name}><i className={s.dashed ? "dash" : ""} style={{ background: s.color }} />{s.name} <b>{fr(v, s.digits ?? 1)} {unit}</b>{s.band && ` (de ${fr(s.band.low[hover], s.digits ?? 1)} à ${fr(s.band.high[hover], s.digits ?? 1)})`}</span>
          ))}
        </div>
      )}
    </div>
  );
}

/** Partie de la courbe au-dessus de la limite, en rouge : la surcharge saute aux yeux. */
function OverLimit({ s, limit, x, y }: { s: Series; limit: number; x: (i: number) => number; y: (v: number) => number }) {
  const pieces: string[] = [];
  let open = "";
  s.values.forEach((v, i) => {
    if (v > limit) open += `${open ? "L" : `M${x(i)} ${y(limit)}L`}${x(i)} ${y(v)}`;
    else if (open) {
      pieces.push(`${open}L${x(i - 1)} ${y(limit)}Z`);
      open = "";
    }
  });
  if (open) pieces.push(`${open}L${x(s.values.length - 1)} ${y(limit)}Z`);
  return <>{pieces.map((d) => <path key={d} d={d} fill={COLOR.alert} fillOpacity={0.45} stroke={COLOR.alert} strokeWidth={2} strokeLinejoin="round" />)}</>;
}

/** Légende : trait plein ou pointillé devant le nom, jamais le texte lui-même en couleur. */
export function ChartLegend({ items }: { items: { name: string; color: string; dashed?: boolean }[] }) {
  return (
    <div className="chart-legend">
      {items.map((i) => (
        <span key={i.name}>
          <svg width="18" height="8" aria-hidden><line x1="1" x2="17" y1="4" y2="4" stroke={i.color} strokeWidth="2" strokeDasharray={i.dashed ? "5 3" : undefined} strokeLinecap="round" /></svg>
          {i.name}
        </span>
      ))}
    </div>
  );
}
