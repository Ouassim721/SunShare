import { useRest } from "../api/useSimulation";
import { LineChart } from "../charts/LineChart";
import { useExpert } from "../settings";
import { COLOR, fr } from "../theme";

interface Gain { moyenne: number; bas: number; haut: number }
interface Place { nom: string; foyers: number; difference_pct: number; lignes: { cle: string; nom: string; erreur_pct: number; gain?: Gain; foyers_aides_pct?: number }[] }
interface HouseholdsData {
  available: boolean;
  exploration: {
    qualite: Record<string, number>; kwh_jour: Record<"bas" | "mediane" | "haut", number>; kwh_par_mois: number[];
    silhouettes: Record<string, number>; variance_expliquee_pct: number[]; nuage: [number, number, number][];
    groupes: { nom: string; foyers: number; semaine: number[]; week_end: number[] }[];
  };
  apprentissage: [Place, Place];
  phrases: { groupes: string; difference: string; apprentissage: string };
}

const HALF_HOURS = Array.from({ length: 48 }, (_, i) => `${Math.floor(i / 2)} h${i % 2 ? " 30" : ""}`);
const MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];

/** De vrais foyers, tous différents (A16) : ce que montrent leurs données, puis l'effet sur l'apprentissage partagé. */
export function HouseholdsPanel() {
  const expert = useExpert();
  const data = useRest<HouseholdsData>("households");
  if (!data) return <p className="empty">Chargement…</p>;
  if (!data.available) return <p className="empty">Aucune mesure : lancez « make experiments ».</p>;
  const { exploration: study, phrases } = data;
  const [ours, real] = data.apprentissage;
  const night = (g: { nom: string }) => g.nom === "Surtout la nuit"; // cinq fois sa moyenne : il écraserait les autres courbes
  const top = Math.max(...study.groupes.filter((g) => !night(g)).flatMap((g) => [...g.semaine, ...g.week_end]));
  const out = study.qualite.foyers - study.qualite["gardés"];
  return (
    <>
      <p className="note big">{phrases.groupes}</p>
      <h4>La journée moyenne de chaque groupe (1 = consommation moyenne du foyer)</h4>
      <div className="multiples">
        {study.groupes.map((g) => (
          <figure key={g.nom}>
            <figcaption><b>{g.nom}</b> <span className="muted">{fr(g.foyers, 0)} foyers</span></figcaption>
            <LineChart labels={HALF_HOURS} unit="fois la moyenne" label={`Journée moyenne : ${g.nom}`} min={0} max={night(g) ? undefined : top} ticks={2}
              series={[{ name: "Semaine", values: g.semaine, color: COLOR.ink, digits: 2 }, { name: "Week-end", values: g.week_end, color: COLOR.grid, dashed: true, digits: 2 }]} />
          </figure>
        ))}
      </div>
      <p className="muted">Trait plein : semaine. Pointillés : week-end. Même échelle partout, sauf pour « Surtout la nuit ». Données de {fr(study.qualite["gardés"], 0)} foyers de Londres en 2013 ; {fr(out, 0)} ont été écartés (mesures manquantes ou invraisemblables). Ce ne sont pas des foyers marocains.</p>
      {expert && (
        <div className="split">
          <figure>
            <figcaption>Un point par foyer : proches, deux foyers vivent aux mêmes heures</figcaption>
            <Cloud points={study.nuage} lonely={study.groupes.findIndex(night)} />
            <p className="muted">Projection en deux dimensions (ACP), qui garde {fr(study.variance_expliquee_pct[0] + study.variance_expliquee_pct[1], 0)} % de la variance. En noir : ceux qui consomment surtout la nuit.</p>
          </figure>
          <div>
            <h4>Saisons : consommation par jour</h4>
            <div className="panel-chart short"><LineChart labels={MONTHS} unit="kWh" label="Consommation par mois" min={0} ticks={3} series={[{ name: "Moyenne", values: study.kwh_par_mois, color: COLOR.ink }]} /></div>
            <dl className="expert-notes">
              <dt>Taille</dt><dd>médiane {fr(study.kwh_jour.mediane)} kWh par jour ; 8 foyers sur 10 entre {fr(study.kwh_jour.bas)} et {fr(study.kwh_jour.haut)}</dd>
              <dt>Silhouette</dt><dd>{Object.entries(study.silhouettes).map(([k, v]) => `${k} groupes : ${fr(v, 2)}`).join(" ; ")}</dd>
            </dl>
          </div>
        </div>
      )}
      <h2 className="section">Apprendre ensemble quand on est différents</h2>
      <p>{phrases.difference} {phrases.apprentissage}</p>
      <div className="table-scroll">
        <table className="proofs">
          <thead><tr><th scope="col">Façon d'apprendre</th>{[ours, real].map((p) => <th key={p.nom} scope="col">{p.nom} : erreur à 24 h</th>)}{[ours, real].map((p) => <th key={p.nom} scope="col">Gain face à « seul »{expert ? ", en points [95 %]" : ", en points"} ({p === ours ? "simulés" : "vrais"})</th>)}<th scope="col">Vrais foyers aidés</th></tr></thead>
          <tbody>{real.lignes.map((line, i) => (
            <tr key={line.cle}><th scope="row">{line.nom}</th><td>{fr(ours.lignes[i].erreur_pct, 1)} %</td><td>{fr(line.erreur_pct, 1)} %</td><td>{gain(ours.lignes[i].gain, expert)}</td><td>{gain(line.gain, expert)}</td><td>{line.foyers_aides_pct === undefined ? "—" : `${line.foyers_aides_pct} %`}</td></tr>
          ))}</tbody>
        </table>
      </div>
    </>
  );
}

const gain = (g: Gain | undefined, expert: boolean) => (g ? `${fr(g.moyenne, 1)}${expert ? ` [${fr(g.bas, 1)} ; ${fr(g.haut, 1)}]` : ""}` : "—");

function Cloud({ points, lonely }: { points: [number, number, number][]; lonely: number }) {
  const [xs, ys] = [points.map((p) => p[0]), points.map((p) => p[1])];
  const [x0, y0] = [Math.min(...xs), Math.min(...ys)];
  const [w, h] = [Math.max(...xs) - x0, Math.max(...ys) - y0];
  return (
    <svg className="cloud" viewBox="0 0 400 240" role="img" aria-label="Nuage des foyers : un seul paquet, et quelques foyers à part">
      {points.map(([x, y, g], i) => <circle key={i} cx={8 + (384 * (x - x0)) / w} cy={232 - (224 * (y - y0)) / h} r={g === lonely ? 4 : 2.4} fill={g === lonely ? COLOR.ink : COLOR.grid} opacity={g === lonely ? 1 : 0.5} />)}
    </svg>
  );
}
