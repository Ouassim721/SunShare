import { useRest } from "../api/useSimulation";
import { ChartLegend, LineChart } from "../charts/LineChart";
import { useExpert } from "../settings";
import { COLOR, fr } from "../theme";

interface Gap { moyenne: number; bas: number; haut: number; verdict: string }
interface Line { jour: string; configuration: string; cout_total_dh_j: number; pointe_soir_kw: number; pointe_jour_kw: number; surcharge_h: number; erreur_prevision_pct: number; confort_respecte_pct: number; ecart?: Gap }
interface Clock { saison: string; couts: Record<string, [number, number]>; ecarts: Record<string, Gap> }
interface RamadanData {
  available: boolean; tirages: number; horloge: Clock[]; lignes: Line[]; courbes: Record<string, { charge_kw: number[]; soleil_kw: number[] }>;
  phrases: Record<"adaptation" | "centralisee" | "surprise" | "reserve" | "horloge", string>;
}

const LABELS = Array.from({ length: 96 }, (_, i) => `${String((7 + Math.floor(i / 4)) % 24).padStart(2, "0")}:${String((i % 4) * 15).padStart(2, "0")}`);
const NAMES: Record<string, string> = { C1: "Sans partage", C2I: "IA isolée", C3R: "IA centralisée", C6: "SunShare" };
const [ORDINARY, FASTING] = ["Mars ordinaire", "Ramadan"];

/** Ramadan (A20) : d'autres habitudes, une autre heure légale, et aucun réapprentissage. */
export function RamadanPanel() {
  const expert = useExpert();
  const data = useRest<RamadanData>("ramadan");
  if (!data) return <p className="empty">Chargement…</p>;
  if (!data.available) return <p className="empty">Aucune mesure : lancez « make experiments ».</p>;
  const { phrases, courbes } = data;
  const days = [...new Set(data.lignes.map((l) => l.jour))];
  const curve = (day: string, key: "charge_kw" | "soleil_kw", color: string, name: string, dashed = false) => ({ name, values: courbes[day][key], color, dashed });
  return (
    <>
      <p className="note big">{phrases.adaptation}</p>
      <h4>Consommation des maisons, hors appareils que l'on peut décaler</h4>
      <div className="panel-chart short">
        <LineChart labels={LABELS} unit="kW" label="Consommation des maisons : Ramadan et mars ordinaire" min={0} ticks={3}
          series={[curve(FASTING, "charge_kw", COLOR.ink, "Ramadan"), curve(ORDINARY, "charge_kw", COLOR.grid, "Mars ordinaire", true)]} />
      </div>
      <h4>Soleil du quartier</h4>
      <div className="panel-chart short">
        <LineChart labels={LABELS} unit="kW" label="Production solaire : Ramadan et mars ordinaire" min={0} ticks={3}
          series={[curve(FASTING, "soleil_kw", COLOR.solarEdge, "Ramadan"), curve(ORDINARY, "soleil_kw", COLOR.grid, "Mars ordinaire", true)]} />
      </div>
      <ChartLegend items={[{ name: "Ramadan : consommation", color: COLOR.ink }, { name: "Ramadan : soleil", color: COLOR.solarEdge }, { name: "Mars ordinaire", color: COLOR.grid, dashed: true }]} />
      <p className="muted">En 2026, le Maroc est repassé à l'heure GMT pendant ce mois : à la montre, le soleil arrive une heure plus tôt. {phrases.reserve}</p>
      <p>{phrases.surprise}</p>
      <p>{phrases.centralisee}</p>
      <div className="table-scroll">
        <table className="proofs">
          <thead><tr><th scope="col">Coût du quartier, en DH par jour</th>{days.map((d) => <th key={d} scope="col">{d}</th>)}</tr></thead>
          <tbody>{Object.entries(NAMES).map(([code, name]) => (
            <tr key={code}><th scope="row">{name}</th>{days.map((d) => {
              const line = data.lignes.find((l) => l.jour === d && l.configuration === code)!;
              const g = line.ecart;
              return <td key={d}>{fr(line.cout_total_dh_j, 0)}{expert && g ? ` (${g.moyenne > 0 ? "+" : ""}${fr(g.moyenne, 1)} [${fr(g.bas, 1)} ; ${fr(g.haut, 1)}])` : ""}</td>;
            })}</tr>
          ))}</tbody>
        </table>
      </div>
      {expert && (
        <div className="table-scroll">
          <table className="proofs">
            <thead><tr><th scope="col">SunShare</th><th scope="col">Erreur de prévision d'un foyer</th><th scope="col">Pointe du soir</th><th scope="col">Pointe sur 24 h</th><th scope="col">Confort</th></tr></thead>
            <tbody>{data.lignes.filter((l) => l.configuration === "C6").map((l) => (
              <tr key={l.jour}><th scope="row">{l.jour}</th><td>{fr(l.erreur_prevision_pct, 0)} %</td><td>{fr(l.pointe_soir_kw, 1)} kW</td><td>{fr(l.pointe_jour_kw, 1)} kW</td><td>{fr(l.confort_respecte_pct, 0)} %</td></tr>
            ))}</tbody>
          </table>
        </div>
      )}
      <p className="muted">{data.tirages} journées simulées par cas, avec la même météo et les mêmes maisons.{expert && " Entre crochets : pour mars à l'heure GMT, l'écart avec mars ordinaire (l'horloge seule) ; pour le Ramadan, l'écart avec mars à l'heure GMT (les habitudes seules)."}</p>
      <h2 className="section">Et si on change seulement l'heure ?</h2>
      <p>{phrases.horloge}</p>
      {expert && (
        <div className="table-scroll">
          <table className="proofs">
            <thead><tr><th scope="col">Coût du quartier, en DH par jour</th><th scope="col">À GMT+1</th><th scope="col">À GMT</th><th scope="col">Écart [95 %]</th></tr></thead>
            <tbody>{data.horloge.flatMap((h) => Object.entries(h.couts).map(([code, [before, after]]) => (
              <tr key={h.saison + code}><th scope="row">{h.saison} : {NAMES[code]}</th><td>{fr(before, 1)}</td><td>{fr(after, 1)}</td><td>{h.ecarts[code].moyenne > 0 ? "+" : ""}{fr(h.ecarts[code].moyenne, 1)} [{fr(h.ecarts[code].bas, 1)} ; {fr(h.ecarts[code].haut, 1)}]</td></tr>
            )))}</tbody>
          </table>
        </div>
      )}
    </>
  );
}
