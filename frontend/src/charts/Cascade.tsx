import { COLOR, fr } from "../theme";
import { useSize } from "./useSize";

export interface Part {
  brique: string;
  nom: string;
  part: number;
  intervalle: [number, number];
  verdict: "utile" | "nuisible" | "sans effet établi";
}

interface Props {
  today: number;
  without: number;
  complete: number;
  parts: Part[];
  digits: number;
  unit: string;
}

const ROW = 34;
const LEFT = 268;
const RIGHT = 172;

/** Cascade : de « Aujourd'hui » à « SunShare », ce que chaque brique enlève ou ajoute. Le mot dit l'effet, pas la couleur seule. */
export function Cascade({ today, without, complete, parts, digits, unit }: Props) {
  const { ref, width } = useSize<HTMLDivElement>();
  const steps = [...parts].sort((a, b) => a.part - b.part);
  let level = without;
  const rows = [
    { name: "Aujourd'hui", from: 0, to: today, total: true, note: "" },
    { name: "Des batteries, avec des règles simples", from: today, to: without, total: false, note: "" },
    ...steps.map((p) => {
      const from = level;
      level += p.part;
      return { name: p.nom, from, to: level, total: false, note: p.verdict === "utile" ? "" : p.verdict };
    }),
    { name: "SunShare", from: 0, to: complete, total: true, note: "" },
  ];
  const max = Math.max(...rows.flatMap((r) => [r.from, r.to])) || 1;
  const x = (v: number) => LEFT + ((width - LEFT - RIGHT) * v) / max;
  const height = rows.length * ROW + 6;
  return (
    <div className="cascade" ref={ref} style={{ height }}>
      {width > 520 && (
        <svg width={width} height={height} role="img" aria-label={`De ${fr(today, digits)} à ${fr(complete, digits)} ${unit}, brique par brique`}>
          <line x1={x(0)} x2={x(0)} y1={0} y2={height} stroke={COLOR.axis} />
          {rows.map((r, i) => {
            const y = i * ROW + 6;
            const [a, b] = [Math.min(r.from, r.to), Math.max(r.from, r.to)];
            const worse = !r.total && r.to > r.from;
            const weak = r.note === "sans effet établi";
            const change = r.to - r.from;
            return (
              <g key={r.name}>
                <text x={LEFT - 12} y={y + 15} textAnchor="end" className={r.total ? "end-label strong" : "end-label"}>{r.name}</text>
                <rect x={x(a)} y={y} width={Math.max(2, x(b) - x(a))} height={ROW - 13} rx={3}
                  fill={r.total ? COLOR.ink : weak ? "none" : worse ? COLOR.alert : COLOR.off} stroke={weak ? COLOR.off : "none"} strokeDasharray={weak ? "3 3" : undefined} />
                {i < rows.length - 1 && <line x1={x(r.to)} x2={x(r.to)} y1={y + ROW - 13} y2={y + ROW} stroke={COLOR.axis} />}
                <text x={x(b) + 8} y={y + 15} className="end-label">
                  <tspan className="strong">{r.total ? fr(r.to, digits) : `${change > 0 ? "+" : "−"}${fr(Math.abs(change), digits)}`}</tspan>
                  {r.total ? ` ${unit}` : r.note && ` ${r.note}`}
                </text>
              </g>
            );
          })}
        </svg>
      )}
    </div>
  );
}
