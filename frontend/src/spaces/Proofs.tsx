import { useState } from "react";
import { useRest } from "../api/useSimulation";
import { Rich } from "../components/Term";
import { useExpert } from "../settings";
import { fr } from "../theme";
import { plainName } from "../words";

interface Cell {
  mean: number;
  verdict: "gagne" | "perd" | "égalité";
  gap: number;
  interval: [number, number];
  p: number | null;
  effect: number | null;
}
interface ProofsData {
  available: boolean;
  seeds: number;
  confidence: number;
  scenarios: { name: string; title: string; summary: string }[];
  rivals: string[];
  rows: { scenario: string; label: string; unit: string; digits: number; ours: number; cells: Record<string, Cell> }[];
  objectives: { code: string; goal: string; verdict: string; proof: string }[];
}

const MARK = { gagne: "✓", perd: "✕", égalité: "=" };
const SAYS = { gagne: "SunShare gagne", perd: "SunShare perd", égalité: "égalité" };

/** Preuves : SunShare face à ses concurrents. L'écran affiche les verdicts calculés par la campagne, défaites comprises. */
export function Proofs() {
  const expert = useExpert();
  const data = useRest<ProofsData>("proofs");
  const [scenario, setScenario] = useState(0);
  if (!data) return <main className="page" aria-busy="true"><p className="empty">Lecture des mesures…</p></main>;
  if (!data.available) return <main className="page"><p className="empty">Aucune mesure : lancez « make experiments ».</p></main>;
  const chosen = data.scenarios[scenario];
  const rows = data.rows.filter((r) => r.scenario === chosen.name);
  return (
    <main className="page">
      <header className="page-head">
        <h2>SunShare fait-il mieux que les autres ?</h2>
        <p className="lead">{chosen.summary}</p>
        <div className="segmented" role="group" aria-label="Journée">
          {data.scenarios.map((s, i) => <button key={s.name} className={i === scenario ? "on" : ""} aria-pressed={i === scenario} onClick={() => setScenario(i)}>{s.title}</button>)}
        </div>
      </header>
      <div className="table-scroll">
        <table className="proofs">
          <thead><tr><th scope="col">Par jour, pour le quartier</th><th scope="col" className="best">SunShare{expert && <small>C6</small>}</th>{data.rivals.map((r) => <th key={r} scope="col">{plainName(r)}{expert && <small>{r}</small>}</th>)}</tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.label}>
                <th scope="row"><Rich>{r.label}</Rich> <small>{r.unit}</small></th>
                <td className="best">{fr(r.ours, r.digits)}</td>
                {data.rivals.map((name) => {
                  const c = r.cells[name];
                  return (
                    <td key={name}>
                      {fr(c.mean, r.digits)}
                      <span className={`verdict ${c.verdict === "perd" ? "lost" : c.verdict === "gagne" ? "won" : ""}`}><i aria-hidden>{MARK[c.verdict]}</i> {SAYS[c.verdict]}</span>
                      {expert && <small>écart {fr(c.gap, r.digits)} [{fr(c.interval[0], r.digits)} ; {fr(c.interval[1], r.digits)}]{c.p !== null && `, p ${c.p < 0.001 ? "< 0,001" : `= ${fr(c.p, 3)}`}`}{c.effect !== null && `, effet ${Math.abs(c.effect) > 100 ? "> 100" : fr(c.effect, 1)}`}</small>}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">Moyennes sur {data.seeds} journées simulées, avec les mêmes météos pour tous. « Égalité » : l'écart est trop petit pour être établi.
        {expert && ` Intervalles à ${fr(100 * data.confidence, 0)} % par bootstrap apparié ; test de Wilcoxon corrigé par Holm ; effet : moyenne des écarts divisée par leur écart-type.`}</p>

      <h2 className="section">Les neuf objectifs du projet</h2>
      <ul className="objectives">
        {data.objectives.map((o) => (
          <li key={o.code}>
            <span className={o.verdict === "atteint" ? "verdict won" : "verdict"}><i aria-hidden>{o.verdict === "atteint" ? "✓" : "~"}</i> {o.verdict}</span>
            <div><b>{expert && `${o.code}. `}{o.goal}</b>{expert && <p className="muted">{o.proof}</p>}</div>
          </li>
        ))}
      </ul>
    </main>
  );
}
