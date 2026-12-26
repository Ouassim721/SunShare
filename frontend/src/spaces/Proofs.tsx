import { useState } from "react";
import { useRest } from "../api/useSimulation";
import { BandChart, type BandLine } from "../charts/BandChart";
import { Cascade } from "../charts/Cascade";
import { Rich } from "../components/Term";
import type { Cause, Criterion, Evidence, Verdict } from "../evidence";
import { useExpert } from "../settings";
import { fr } from "../theme";

const MARK: Record<Verdict, string> = { gagne: "✓", perd: "✕", égalité: "=" };
const TONE: Record<Verdict, string> = { gagne: "verdict won", perd: "verdict lost", égalité: "verdict" };
const HOURS = [8, 12, 16, 20, 24, 28]; // 28 = 4 h le lendemain
const hour = (h: number) => {
  const whole = Math.floor(h);
  const minutes = Math.round((h - whole) * 60);
  return `${whole % 24}\u00a0h${minutes ? ` ${minutes}` : ""}`;
};

/** Preuves : pourquoi l'IA distribuée ? Du verdict aux causes, défaites comprises (A1). */
export function Proofs({ live, onShow }: { live: boolean; onShow: (cause: Cause) => void }) {
  const data = useRest<Evidence>("evidence");
  const [day, setDay] = useState(0);
  if (!data) return <main className="page" aria-busy="true"><p className="empty">Lecture des mesures…</p></main>;
  if (!data.available) return <main className="page"><p className="empty">Aucune mesure : lancez « make experiments ».</p></main>;
  const chosen = data.journees[day];
  return (
    <main className="page proofs-page">
      <header className="page-head">
        <h2>Pourquoi une IA distribuée ?</h2>
        <p className="lead">{chosen.phrase}</p>
      </header>
      <VerdictTable data={data} day={day} onDay={setDay} />
      <SameDay data={data} />
      {data.cascade && <Gains data={data} />}
      <Degradation data={data} />
      <section>
        <h2 className="section">Ce que l'IA distribuée perd</h2>
        <ul className="losses">{data.pertes.map((text) => <li key={text}>{text}</li>)}</ul>
      </section>
      <section>
        <h2 className="section">Pourquoi ? Les causes, une par une</h2>
        <div className="causes">
          {data.causes.map((c) => (
            <article key={c.cle} className="card">
              <h3>{c.titre}</h3>
              <p>{c.texte}</p>
              <p className="muted">{c.preuve}</p>
              <button onClick={() => onShow(c)} disabled={!live} title={live ? "" : "Demande le serveur (make demo)"}>Voir dans le quartier</button>
            </article>
          ))}
        </div>
      </section>
      <Objectives data={data} />
    </main>
  );
}

function VerdictTable({ data, day, onDay }: { data: Evidence; day: number; onDay: (day: number) => void }) {
  const expert = useExpert();
  const [byGap, setByGap] = useState(false);
  const rows = data.criteres.filter((r) => r.journee === data.journees[day].cle);
  const shown = [...rows].sort((a, b) => (byGap ? b.force - a.force : a.rang - b.rang));
  return (
    <section aria-label="Verdict par critère">
      <div className="toolbar">
        <div className="segmented" role="group" aria-label="Journée">
          {data.journees.map((d, i) => <button key={d.cle} className={i === day ? "on" : ""} aria-pressed={i === day} onClick={() => onDay(i)}>{d.nom}</button>)}
        </div>
        <div className="segmented" role="group" aria-label="Ordre des critères">
          <button className={byGap ? "" : "on"} aria-pressed={!byGap} onClick={() => setByGap(false)}>Par importance</button>
          <button className={byGap ? "on" : ""} aria-pressed={byGap} onClick={() => setByGap(true)}>Par écart mesuré</button>
        </div>
        <span className="muted">Chaque case : la valeur du concurrent, puis ce que fait SunShare face à lui.</span>
      </div>
      <div className="table-scroll">
        <table className="proofs">
          <thead>
            <tr>
              <th scope="col">Critère</th><th scope="col" className="best">SunShare{expert && <small>C6</small>}</th>
              {data.concurrents.map((c) => <th key={c} scope="col">{data.noms[c]}{expert && <small>{c}</small>}</th>)}
              <th scope="col" className="limit" title="Un chef qui connaîtrait l'avenir : un repère, pas un concurrent">Limite théorique{expert && <small>C3</small>}</th>
            </tr>
          </thead>
          <tbody>{shown.map((r) => <Row key={r.rang} row={r} rivals={data.concurrents} />)}</tbody>
        </table>
      </div>
      <p className="muted">Moyennes sur {data.tirages} journées simulées, avec les mêmes météos pour tous. « = » : aucune différence établie.
        {expert && ` Intervalles à ${fr(100 * data.confiance, 0)} % par bootstrap apparié ; test de Wilcoxon corrigé par Holm sur toute la page ; effet : moyenne des écarts divisée par leur écart-type.`}</p>
    </section>
  );
}

function Row({ row, rivals }: { row: Criterion; rivals: string[] }) {
  const expert = useExpert();
  return (
    <tr>
      <th scope="row" title={row.pourquoi}><Rich>{row.nom}</Rich> <small>{row.unite}</small>{expert && <em>{row.pourquoi}</em>}</th>
      <td className="best">{fr(row.valeur, row.digits)}</td>
      {rivals.map((code) => {
        const c = row.cases[code];
        return (
          <td key={code}>
            {fr(c.moyenne, row.digits)} <span className={TONE[c.verdict]}><i aria-hidden>{MARK[c.verdict]}</i> {c.verdict}</span>
            {expert && <small>{fr(c.ecart, row.digits)} [{fr(c.intervalle[0], row.digits)} ; {fr(c.intervalle[1], row.digits)}]<br />p {c.p_holm < 0.001 ? "< 0,001" : `= ${fr(c.p_holm, 3)}`}{c.effet !== null && `, effet ${Math.abs(c.effet) > 100 ? "> 100" : fr(c.effet, 1)}`}</small>}
          </td>
        );
      })}
      <td className="limit">{row.limite === null ? "–" : fr(row.limite, row.digits)}</td>
    </tr>
  );
}

function SameDay({ data }: { data: Evidence }) {
  const expert = useExpert();
  const [index, setIndex] = useState(0);
  const day = data.courbes[index];
  const x = Array.from({ length: 96 }, (_, i) => 7 + i / 4);
  const names = (key: "kw" | "dh"): BandLine[] => Object.entries(day.courbes).map(([code, c]) => ({ code, name: data.noms[code] + (expert ? ` (${code})` : ""), band: c[key] }));
  const event = day.heure === null ? undefined : { at: day.heure, name: day.cle === "blackout" ? "le courant tombe" : "la panne" };
  return (
    <section>
      <h2 className="section">La même journée, cinq quartiers</h2>
      <div className="segmented" role="group" aria-label="Situation">
        {data.courbes.map((c, i) => <button key={c.cle} className={i === index ? "on" : ""} aria-pressed={i === index} onClick={() => setIndex(i)}>{c.nom}</button>)}
      </div>
      <div className="two-charts">
        <figure><figcaption>Puissance au transformateur</figcaption><BandChart x={x} tick={hour} ticks={HOURS} lines={names("kw")} unit="kW" label="Puissance au transformateur, par quartier" event={event} /></figure>
        <figure><figcaption>Coût depuis 7 h</figcaption><BandChart x={x} tick={hour} ticks={HOURS} lines={names("dh")} unit="DH" label="Coût cumulé, par quartier" event={event} /></figure>
      </div>
      <p className="muted">Moyenne et intervalle de confiance à {fr(100 * data.confiance, 0)} %. Le coût compte le réseau et l'usure des batteries, mais pas l'énergie qui y reste le matin. La limite théorique est un repère : elle connaît l'avenir.</p>
    </section>
  );
}

const SEASONS: Record<string, string> = { journee_ete_ensoleillee: "Été", journee_hiver_nuageuse: "Hiver" };

function Gains({ data }: { data: Evidence }) {
  const expert = useExpert();
  const lines = data.cascade!.lignes;
  const seasons = [...new Set(lines.map((l) => l.scenario))];
  const [scenario, setScenario] = useState(seasons[0]);
  const [key, setKey] = useState(lines[0].indicateur);
  const line = lines.find((l) => l.scenario === scenario && l.indicateur === key)!;
  const choices = lines.filter((l) => l.scenario === scenario);
  return (
    <section>
      <h2 className="section">D'où vient le gain ?</h2>
      <div className="toolbar">
        <div className="segmented" role="group" aria-label="Critère">{choices.map((l) => <button key={l.indicateur} className={l.indicateur === key ? "on" : ""} aria-pressed={l.indicateur === key} onClick={() => setKey(l.indicateur)}>{l.nom}</button>)}</div>
        <div className="segmented" role="group" aria-label="Saison">{seasons.map((s) => <button key={s} className={s === scenario ? "on" : ""} aria-pressed={s === scenario} onClick={() => setScenario(s)}>{SEASONS[s]}</button>)}</div>
      </div>
      <p className="lead">{line.phrase}</p>
      <Cascade today={line.aujourdhui} without={line.sans} complete={line.avec} parts={line.parts} digits={line.digits} unit={line.unite} />
      <p className="muted">La part d'une brique est ce qu'elle ajoute en moyenne, quel que soit l'ordre dans lequel on installe les cinq. Les parts se somment exactement à l'écart total.</p>
      {expert && (
        <div className="table-scroll">
          <table className="proofs small">
            <thead><tr><th scope="col">Brique</th><th scope="col">Valeur de Shapley</th><th scope="col">Intervalle</th><th scope="col">Effet</th><th scope="col">Si on retire elle seule</th></tr></thead>
            <tbody>{[...line.parts].sort((a, b) => a.part - b.part).map((p) => (
              <tr key={p.brique}><th scope="row">{p.nom}</th><td>{fr(p.part, line.digits + 1)}</td><td>[{fr(p.intervalle[0], line.digits + 1)} ; {fr(p.intervalle[1], line.digits + 1)}]</td><td>{p.verdict}</td><td>{fr(line.retrait[p.brique], line.digits + 1)}</td></tr>
            ))}</tbody>
          </table>
          <p className="muted">φᵢ = Σ |S|! (n − |S| − 1)! / n! · [v(S ∪ {"{i}"}) − v(S)], sur les 32 équipes de briques, {data.cascade!.tirages} tirages chacune. Code : <code>src/sunshare/experiments/ablation.py</code></p>
        </div>
      )}
    </section>
  );
}

function Degradation({ data }: { data: Evidence }) {
  const expert = useExpert();
  return (
    <section>
      <h2 className="section">Et si ça tourne mal ?</h2>
      <div className="three-charts">
        {data.degradation.map((d) => (
          <figure key={d.cle}>
            <figcaption>{d.titre}</figcaption>
            <BandChart x={d.x} ticks={d.x} tick={(v) => (d.unite_x === "h" ? hour(v) : `${fr(v, 0)} %`)} unit={d.unite} label={d.titre}
              lines={Object.entries(d.lignes).map(([code, band]) => ({ code, name: data.noms[code] + (expert ? ` (${code})` : ""), band }))} />
            <p>{d.phrase}</p>
          </figure>
        ))}
      </div>
    </section>
  );
}

function Objectives({ data }: { data: Evidence }) {
  const expert = useExpert();
  return (
    <section>
      <h2 className="section">Les neuf objectifs du projet</h2>
      <ul className="objectives">
        {data.objectifs.map((o) => (
          <li key={o.code}>
            <span className={o.verdict === "atteint" ? "verdict won" : "verdict"}><i aria-hidden>{o.verdict === "atteint" ? "✓" : "~"}</i> {o.verdict}</span>
            <div><b>{expert && `${o.code}. `}{o.goal}</b>{expert && <p className="muted">{o.proof}</p>}</div>
          </li>
        ))}
      </ul>
    </section>
  );
}
