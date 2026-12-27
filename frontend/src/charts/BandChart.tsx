import { useState } from "react";
import { COLOR, fr } from "../theme";
import { niceTicks } from "./LineChart";
import { useSize } from "./useSize";

export interface Band {
  moyenne: number[];
  bas: number[];
  haut: number[];
}

export interface BandLine {
  code: string;
  name: string;
  band: Band;
}

interface Props {
  x: number[]; // abscisses, croissantes
  tick: (x: number) => string;
  ticks: number[];
  lines: BandLine[];
  unit: string;
  label: string;
  event?: { at: number; name: string };
}

// SunShare en encre forte ; les autres en gris, reconnaissables à leur motif et à leur nom au bout du trait.
const DASH: Record<string, string | undefined> = { C1: "2 4", C2: "9 4", C2I: "12 3 2 3", C3R: undefined, C3: "1 3", C6: undefined };
const PAD = { left: 42, right: 142, top: 14, bottom: 22 };
const GAP = 16; // hauteur d'une étiquette

/** Moyennes et intervalles de confiance de plusieurs quartiers, sur un seul axe. Survol : toutes les valeurs. */
export function BandChart({ x, tick, ticks, lines, unit, label, event }: Props) {
  const { ref, width, height } = useSize<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const hi = Math.max(...lines.flatMap((l) => l.band.haut), 1);
  const lo = Math.min(0, ...lines.flatMap((l) => l.band.bas));
  const plot = { w: width - PAD.left - PAD.right, h: height - PAD.top - PAD.bottom };
  const first = x[0];
  const span = x[x.length - 1] - first || 1;
  const toX = (v: number) => PAD.left + (plot.w * (v - first)) / span;
  const toY = (v: number) => PAD.top + plot.h * (1 - (v - lo) / ((hi - lo) * 1.04));
  const path = (values: number[]) => values.map((v, i) => `${i ? "L" : "M"}${toX(x[i]).toFixed(1)} ${toY(v).toFixed(1)}`).join("");
  const area = (b: Band) => `${path(b.haut)}${b.bas.map((v, i) => [v, i] as const).reverse().map(([v, i]) => `L${toX(x[i]).toFixed(1)} ${toY(v).toFixed(1)}`).join("")}Z`;
  const sorted = [...lines].sort((a, b) => Number(a.code === "C6") - Number(b.code === "C6")); // SunShare par-dessus
  const color = (code: string) => (code === "C6" ? COLOR.ink : COLOR.grid);

  // Étiquettes au bout des courbes, écartées les unes des autres sans jamais changer d'ordre.
  const ends = lines.map((l) => ({ line: l, y: toY(l.band.moyenne[x.length - 1]) })).sort((a, b) => a.y - b.y);
  ends.forEach((e, i) => { if (i) e.y = Math.max(e.y, ends[i - 1].y + GAP); });
  const overflow = ends.length ? ends[ends.length - 1].y - (height - PAD.bottom) : 0;
  if (overflow > 0) for (let i = ends.length - 1, limit = height - PAD.bottom; i >= 0; i--, limit -= GAP) ends[i].y = Math.min(ends[i].y, limit);

  const move = (clientX: number, box: DOMRect) => {
    const at = first + ((clientX - box.left - PAD.left) / plot.w) * span;
    setHover(at < first - span * 0.03 || at > first + span * 1.03 ? null : x.reduce((best, v, i) => (Math.abs(v - at) < Math.abs(x[best] - at) ? i : best), 0));
  };
  return (
    <div className="chart" ref={ref}>
      {width > 240 && height > 60 && (
        <svg width={width} height={height} role="img" aria-label={label} onMouseMove={(e) => move(e.clientX, e.currentTarget.getBoundingClientRect())} onMouseLeave={() => setHover(null)}>
          {niceTicks(lo, hi, 4).map((t) => (
            <g key={t}>
              <line x1={PAD.left} x2={width - PAD.right} y1={toY(t)} y2={toY(t)} stroke={t === 0 ? COLOR.axis : COLOR.line} />
              <text x={PAD.left - 6} y={toY(t) + 3.5} textAnchor="end" className="tick">{fr(t, 0)}</text>
            </g>
          ))}
          <text x={PAD.left - 6} y={9} textAnchor="end" className="tick">{unit}</text>
          {ticks.map((t) => <text key={t} x={toX(t)} y={height - 5} textAnchor="middle" className="tick">{tick(t)}</text>)}
          {event && (
            <g>
              <line x1={toX(event.at)} x2={toX(event.at)} y1={PAD.top} y2={PAD.top + plot.h} stroke={COLOR.alert} strokeWidth={1.5} strokeDasharray="4 4" />
              <text x={toX(event.at) + 5} y={PAD.top + 9} className="tick">{event.name}</text>
            </g>
          )}
          {sorted.map((l) => <path key={l.code} d={area(l.band)} fill={color(l.code)} fillOpacity={l.code === "C3" ? 0 : 0.12} />)}
          {sorted.map((l) => <path key={l.code} d={path(l.band.moyenne)} fill="none" stroke={color(l.code)} strokeWidth={l.code === "C6" ? 2.8 : 1.8} strokeDasharray={DASH[l.code]} strokeLinejoin="round" strokeLinecap="round" />)}
          {ends.map(({ line, y }) => (
            <g key={line.code}>
              <path d={`M${width - PAD.right + 2} ${toY(line.band.moyenne[x.length - 1])}L${width - PAD.right + 10} ${y}`} stroke={COLOR.axis} fill="none" />
              <text x={width - PAD.right + 14} y={y + 4} className={line.code === "C6" ? "end-label strong" : "end-label"}>{line.name}</text>
            </g>
          ))}
          {hover !== null && (
            <g pointerEvents="none">
              <line x1={toX(x[hover])} x2={toX(x[hover])} y1={PAD.top} y2={PAD.top + plot.h} stroke={COLOR.axis} />
              {lines.map((l) => <circle key={l.code} cx={toX(x[hover])} cy={toY(l.band.moyenne[hover])} r={4} fill={color(l.code)} stroke={COLOR.surface} strokeWidth={2} />)}
            </g>
          )}
        </svg>
      )}
      {hover !== null && (
        <div className="tip" style={toX(x[hover]) > width / 2 ? { right: width - toX(x[hover]) + 10 } : { left: toX(x[hover]) + 10 }}>
          <strong>{tick(x[hover])}</strong>
          {[...lines].sort((a, b) => b.band.moyenne[hover] - a.band.moyenne[hover]).map((l) => (
            <span key={l.code}>{l.name} <b>{fr(l.band.moyenne[hover], 1)} {unit}</b> <small>[{fr(l.band.bas[hover], 1)} ; {fr(l.band.haut[hover], 1)}]</small></span>
          ))}
        </div>
      )}
    </div>
  );
}
