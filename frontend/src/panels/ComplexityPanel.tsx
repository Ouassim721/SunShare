import { useState } from "react";
import { useRest } from "../api/useSimulation";
import type { Band } from "../charts/BandChart";
import { useSize } from "../charts/useSize";
import { useExpert } from "../settings";
import { COLOR, fr } from "../theme";

interface Slope { valeur: number; intervalle: [number, number] }
interface Algorithm {
  cle: string; nom: string; noeud: string; calcul: string; messages: string; temps_ms: Band; theorie_ms: number[];
  pente: Slope; pente_theorique: number; commentaire: string; messages_par_batiment: number[]; messages_noeud: number[];
}
interface ComplexityData {
  available: boolean; tailles: number[]; repetitions: number; phrase: string; algorithmes: Algorithm[];
  locaux: { nom: string; noeud: string; calcul: string; messages: string }[];
  simulation: { temps_ms: number[]; pente: Slope };
}

const duration = (ms: number) => (ms >= 1000 ? `${fr(ms / 1000, 1)} s` : `${fr(ms, ms >= 100 ? 0 : ms >= 1 ? 1 : 2)} ms`);

/** Que coûte chaque algorithme quand le quartier grandit ? Mesure et théorie sur le même graphique (A11). */
export function ComplexityPanel() {
  const expert = useExpert();
  const data = useRest<ComplexityData>("complexity");
  const [index, setIndex] = useState(0);
  if (!data) return <p className="empty">Chargement…</p>;
  if (!data.available) return <p className="empty">Aucune mesure : lancez « make experiments ».</p>;
  const a = data.algorithmes[index];
  const last = data.tailles.length - 1;
  const factor = data.tailles[last] / data.tailles[0];
  return (
    <>
      <p className="note big">{data.phrase}</p>
      <div className="segmented wrap" role="group" aria-label="Algorithme">{data.algorithmes.map((x, i) => <button key={x.cle} className={i === index ? "on" : ""} aria-pressed={i === index} onClick={() => setIndex(i)}>{x.nom}</button>)}</div>
      <div className="split complexity">
        <figure>
          <figcaption>Temps de calcul pour {a.noeud}, à chaque quart d'heure</figcaption>
          <LogChart sizes={data.tailles} band={a.temps_ms} theory={a.theorie_ms} />
          <p className="muted">Échelles logarithmiques : chaque graduation multiplie. Une droite plus raide grandit plus vite.</p>
        </figure>
        <div>
          <p>Un quartier <b>{fr(factor, 0)} fois plus grand</b> demande un calcul <b>{fr(a.temps_ms.moyenne[last] / a.temps_ms.moyenne[0], 0)} fois plus long</b> : {duration(a.temps_ms.moyenne[0])}, puis {duration(a.temps_ms.moyenne[last])}.</p>
          <p>{a.commentaire}</p>
          <p>À {data.tailles[last]} bâtiments, le nœud le plus occupé traite <b>{fr(a.messages_noeud[last], 0)} messages</b> par quart d'heure ; il en traitait {fr(a.messages_noeud[0], 0)} à {data.tailles[0]}.</p>
          {expert && (
            <dl className="expert-notes">
              <dt>Pente mesurée</dt><dd>{fr(a.pente.valeur, 2)} [{fr(a.pente.intervalle[0], 2)} ; {fr(a.pente.intervalle[1], 2)}]</dd>
              <dt>Pente attendue</dt><dd>{fr(a.pente_theorique, 2)}</dd>
              <dt>Calcul</dt><dd>{a.calcul}</dd>
              <dt>Messages</dt><dd>{a.messages}</dd>
            </dl>
          )}
        </div>
      </div>
      <h2 className="section">Tous les algorithmes</h2>
      <div className="table-scroll">
        <table className="proofs">
          <thead><tr><th scope="col">Algorithme</th><th scope="col">Qui calcule ?</th><th scope="col">Temps à {data.tailles[0]}</th><th scope="col">Temps à {data.tailles[last]}</th><th scope="col">Messages par bâtiment</th><th scope="col">Messages du nœud le plus chargé</th>{expert && <th scope="col">Calcul, en théorie</th>}</tr></thead>
          <tbody>
            {data.algorithmes.map((x) => (
              <tr key={x.cle}><th scope="row">{x.nom}</th><td>{x.noeud}</td><td>{duration(x.temps_ms.moyenne[0])}</td><td>{duration(x.temps_ms.moyenne[last])}</td><td>{fr(x.messages_par_batiment[last], 1)}</td><td>{fr(x.messages_noeud[last], 0)}</td>{expert && <td className="wide">{x.calcul}</td>}</tr>
            ))}
            {expert && data.locaux.map((x) => <tr key={x.nom}><th scope="row">{x.nom}</th><td>{x.noeud}</td><td colSpan={2}>ne dépend pas de la taille</td><td>{x.messages}</td><td>–</td><td className="wide">{x.calcul}</td></tr>)}
          </tbody>
        </table>
      </div>
      <p className="muted">Moyenne de {data.repetitions} répétitions, sur un seul processus. À ne pas confondre avec le temps de simulation : ici, un seul ordinateur joue toutes les maisons, et un quart d'heure de SunShare lui prend {duration(data.simulation.temps_ms[0])} à {data.tailles[0]} bâtiments, {duration(data.simulation.temps_ms[last])} à {data.tailles[last]}.</p>
    </>
  );
}

const PAD = { left: 62, right: 96, top: 14, bottom: 34 };

/** Mesure (trait plein, points et intervalle) et théorie (pointillés), en échelles logarithmiques. */
function LogChart({ sizes, band, theory }: { sizes: number[]; band: Band; theory: number[] }) {
  const { ref, width, height } = useSize<HTMLDivElement>();
  const all = [...band.moyenne, ...band.bas, ...theory].filter((v) => v > 0);
  const lo = Math.floor(Math.log10(Math.min(...all)));
  const hi = Math.ceil(Math.log10(Math.max(...band.haut, ...theory)));
  const x = (n: number) => PAD.left + ((width - PAD.left - PAD.right) * Math.log(n / sizes[0])) / Math.log(sizes[sizes.length - 1] / sizes[0]);
  const y = (v: number) => PAD.top + (height - PAD.top - PAD.bottom) * (1 - (Math.log10(Math.max(v, 10 ** lo)) - lo) / Math.max(1, hi - lo));
  const path = (values: number[]) => values.map((v, i) => `${i ? "L" : "M"}${x(sizes[i])} ${y(v)}`).join("");
  const end = sizes.length - 1;
  const mid = 1; // la théorie est étiquetée là où elle s'écarte de la mesure
  return (
    <div className="chart" ref={ref}>
      {width > 200 && (
        <svg width={width} height={height} role="img" aria-label="Temps de calcul selon le nombre de bâtiments, mesuré et théorique">
          {Array.from({ length: hi - lo + 1 }, (_, i) => 10 ** (lo + i)).map((t) => (
            <g key={t}><line x1={PAD.left} x2={width - PAD.right} y1={y(t)} y2={y(t)} stroke={COLOR.line} /><text x={PAD.left - 6} y={y(t) + 4} textAnchor="end" className="tick">{duration(t)}</text></g>
          ))}
          {sizes.map((n) => <text key={n} x={x(n)} y={height - 18} textAnchor="middle" className="tick">{n}</text>)}
          <text x={(PAD.left + width - PAD.right) / 2} y={height - 3} textAnchor="middle" className="tick">bâtiments</text>
          <path d={path(theory)} fill="none" stroke={COLOR.grid} strokeWidth={2} strokeDasharray="6 4" />
          <path d={path(band.moyenne)} fill="none" stroke={COLOR.ink} strokeWidth={2.5} />
          {sizes.map((n, i) => <g key={n}><line x1={x(n)} x2={x(n)} y1={y(band.bas[i])} y2={y(band.haut[i])} stroke={COLOR.ink} /><circle cx={x(n)} cy={y(band.moyenne[i])} r={4} fill={COLOR.ink} stroke={COLOR.surface} strokeWidth={2}><title>{`${n} bâtiments : ${duration(band.moyenne[i])}`}</title></circle></g>)}
          <text x={x(sizes[end]) + 10} y={y(band.moyenne[end]) + 4} className="end-label strong">mesure</text>
          <text x={x(sizes[mid]) + 8} y={y(theory[mid]) + (theory[mid] < band.moyenne[mid] ? 18 : -10)} className="end-label">théorie</text>
        </svg>
      )}
    </div>
  );
}
