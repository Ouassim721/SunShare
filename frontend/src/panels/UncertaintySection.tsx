import { useRest } from "../api/useSimulation";
import { ChartLegend, LineChart } from "../charts/LineChart";
import { useExpert } from "../settings";
import { COLOR, fr } from "../theme";

interface Gap { moyenne: number; bas: number; haut: number; verdict: string }
interface Cover { nom: string; promis_pct: number; reel_pct: number; intervalle: [number, number]; pire_foyer_pct: number; demi_largeur_pct: number | null }
interface Reserve { saison: string; nom: string; cout_total_dh_j: number; pointe_soir_kw: number; cout_total_dh_j_ecart?: Gap; pointe_soir_kw_ecart?: Gap }
interface UncertaintyData {
  available: boolean; tirages: number;
  couverture: { foyers: number; lignes: Cover[]; exemple: { foyer: string; prevu_kw: number[]; bas_kw: number[]; haut_kw: number[]; reel_kw: number[]; dedans: number } };
  reserve: Reserve[]; phrases: { promesse: string; pire: string; usage: string };
}

const HOURS = Array.from({ length: 24 }, (_, i) => `${String((7 + i) % 24).padStart(2, "0")}:00`);
const gap = (g?: Gap) => (g ? `${g.moyenne > 0 ? "+" : ""}${fr(g.moyenne, 2)} [${fr(g.bas, 2)} ; ${fr(g.haut, 2)}]` : "référence");

/** Une fourchette au lieu d'un seul chiffre (A18) : sa promesse, ce qu'elle tient vraiment, et à quoi elle sert. */
export function UncertaintySection() {
  const expert = useExpert();
  const data = useRest<UncertaintyData>("uncertainty");
  if (!data?.available) return null;
  const { exemple: day, lignes, foyers } = data.couverture;
  return (
    <>
      <h2 className="section" id="fourchette">Peut-on se fier à la prévision ?</h2>
      <p>{data.phrases.promesse} {data.phrases.pire}</p>
      <h4>Une journée d'un foyer, prévue à 7 h</h4>
      <div className="panel-chart short">
        <LineChart labels={HOURS} unit="kW" label="Prévision, fourchette et consommation réelle d'un foyer" ticks={3} min={0}
          series={[
            { name: "Prévu", values: day.prevu_kw, color: COLOR.grid, dashed: true, digits: 2, band: { low: day.bas_kw, high: day.haut_kw } },
            { name: "Réel", values: day.reel_kw, color: COLOR.ink, digits: 2 },
          ]} />
      </div>
      <ChartLegend items={[{ name: "Consommation réelle", color: COLOR.ink }, { name: "Prévision et sa fourchette", color: COLOR.grid, dashed: true }]} />
      <p className="muted">Ce jour-là, {day.dedans} heures sur 24 tombent dans la bande grise.</p>
      <p><b>À quoi elle sert.</b> {data.phrases.usage}</p>
      {expert && (
        <>
          <div className="table-scroll">
            <table className="proofs">
              <thead><tr><th scope="col">Fourchette</th><th scope="col">Promesse</th><th scope="col">En vrai [95 %]</th><th scope="col">Pire foyer</th><th scope="col">Demi-largeur, en % de la consommation moyenne</th></tr></thead>
              <tbody>{lignes.map((l) => (
                <tr key={`${l.nom}${l.promis_pct}`}><th scope="row">{l.nom}</th><td>{fr(l.promis_pct, 0)} %</td><td>{fr(l.reel_pct, 1)} % [{fr(l.intervalle[0], 0)} ; {fr(l.intervalle[1], 0)}]</td><td>{fr(l.pire_foyer_pct, 0)} %</td><td>{l.demi_largeur_pct === null ? "—" : `${fr(l.demi_largeur_pct, 0)} %`}</td></tr>
              ))}</tbody>
            </table>
          </div>
          <div className="table-scroll">
            <table className="proofs">
              <thead><tr><th scope="col">Batterie des maisons</th><th scope="col">Pointe du soir</th><th scope="col">Écart, en kW [95 %]</th><th scope="col">Coût par jour</th><th scope="col">Écart, en DH [95 %]</th></tr></thead>
              <tbody>{data.reserve.map((r) => (
                <tr key={r.saison + r.nom}><th scope="row">{r.saison} : {r.nom.toLowerCase()}</th><td>{fr(r.pointe_soir_kw, 1)} kW</td><td>{gap(r.pointe_soir_kw_ecart)}</td><td>{fr(r.cout_total_dh_j, 1)} DH</td><td>{gap(r.cout_total_dh_j_ecart)}</td></tr>
              ))}</tbody>
            </table>
          </div>
          <p className="muted">Fourchettes : {foyers} foyers, journées jamais vues. Batteries : {data.tirages} journées simulées par saison.</p>
        </>
      )}
    </>
  );
}
