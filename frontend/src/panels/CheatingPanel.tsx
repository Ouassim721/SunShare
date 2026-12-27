import { useRest } from "../api/useSimulation";
import { ChartLegend, LineChart } from "../charts/LineChart";
import { useExpert } from "../settings";
import { COLOR, fr } from "../theme";

interface Gap { moyenne: number; bas: number; haut: number; verdict: string }
interface Cost { nom: string; protege: boolean; pertes_dh_j: number; cout_dh_j: number; surcout: Gap; gain_tricheur: Gap }
interface Seen { nom: string; defense: string; libelle: string; aire: number; tricheurs: number; trouves: number; rappel_pct: number; precision_pct: number | null; honnetes: number; accuses_a_tort: number }
interface CheatingData {
  available: boolean; tirages: number; tricheurs_par_jour: number; cout_sans_tricheur_dh_j: number; couts: Cost[];
  detection: { lignes: Seen[]; courbes: Record<string, number[]> };
  phrases: Record<"cout" | "gain" | "vus" | "simple" | "limite" | "poids", string>;
}

const PERCENT = Array.from({ length: 51 }, (_, i) => `${2 * i} % d'honnêtes accusés`);
const band = (g: Gap) => `${g.moyenne > 0 ? "+" : ""}${fr(g.moyenne, 1)} [${fr(g.bas, 1)} ; ${fr(g.haut, 1)}]`;

/** Des tricheurs plus malins (A19) : ce qu'ils coûtent encore, et qui les voit. */
export function CheatingPanel() {
  const expert = useExpert();
  const data = useRest<CheatingData>("cheating");
  if (!data) return <p className="empty">Chargement…</p>;
  if (!data.available) return <p className="empty">Aucune mesure : lancez « make experiments ».</p>;
  const { phrases, couts, detection } = data;
  const kinds = couts.filter((c) => c.protege);
  const top = Math.max(...couts.map((c) => c.surcout.moyenne));
  const seen = (nom: string, defense: string) => detection.lignes.find((l) => l.nom === nom && l.defense === defense)!;
  return (
    <>
      <p className="note big">{phrases.cout}</p>
      <h4>Ce que la triche ajoute à la facture du quartier, en DH par jour (plus court = mieux protégé)</h4>
      {kinds.map((k) => {
        const open = couts.find((c) => c.nom === k.nom && !c.protege)!;
        return [open, k].map((c) => (
          <div key={c.nom + String(c.protege)} className="bar-row privacy">
            <span>{c.protege ? "" : c.nom}</span>
            <div title={`Intervalle à 95 % : de ${fr(c.surcout.bas, 1)} à ${fr(c.surcout.haut, 1)} DH`}><i style={{ width: `${Math.max(0, (100 * c.surcout.moyenne) / top)}%`, background: c.protege ? COLOR.ink : COLOR.off }} /></div>
            <b>{fr(c.surcout.moyenne, 1)}</b>
            <small>{c.protege ? "avec SunShare" : "sans défense"}</small>
          </div>
        ));
      })}
      <p>{phrases.gain}</p>
      <h2 className="section">Qui les voit ?</h2>
      <p>{phrases.vus}</p>
      <div className="table-scroll">
        <table className="proofs">
          <thead><tr><th scope="col">Triche</th><th scope="col">Trouvés par la réputation</th><th scope="col">Trouvés par le détecteur</th>{expert && <><th scope="col">Précision : réputation</th><th scope="col">Précision : détecteur</th><th scope="col">Aire ROC : réputation</th><th scope="col">Aire ROC : détecteur</th><th scope="col">Gain du tricheur, en DH [95 %]</th></>}</tr></thead>
          <tbody>{kinds.map((k) => {
            const [rep, ai] = [seen(k.nom, "reputation"), seen(k.nom, "foret")];
            const pct = (v: number | null) => (v === null ? "—" : `${v} %`);
            return (
              <tr key={k.nom}><th scope="row">{k.nom}</th><td>{rep.rappel_pct} %</td><td>{ai.rappel_pct} %</td>
                {expert && <><td>{pct(rep.precision_pct)}</td><td>{pct(ai.precision_pct)}</td><td>{fr(rep.aire, 2)}</td><td>{fr(ai.aire, 2)}</td><td>{band(k.gain_tricheur)}</td></>}</tr>
            );
          })}</tbody>
        </table>
      </div>
      {expert && (
        <>
          <h4>Courbe ROC, toutes triches réunies : tricheurs trouvés selon la part d'honnêtes que l'on accepte d'accuser</h4>
          <div className="panel-chart short">
            <LineChart labels={PERCENT} unit="%" label="Courbe ROC des trois défenses" min={0} max={100} ticks={4} series={[
              { name: "Détecteur", values: detection.courbes.foret.map((v) => 100 * v), color: COLOR.ink, digits: 0 },
              { name: "Réputation", values: detection.courbes.reputation.map((v) => 100 * v), color: COLOR.muted, dashed: true, digits: 0 },
            ]} />
          </div>
          <ChartLegend items={[{ name: "Détecteur d'anomalies", color: COLOR.ink }, { name: "Réputation", color: COLOR.muted, dashed: true }]} />
          <p className="muted">De gauche à droite : de 0 à 100 % d'honnêtes accusés. {phrases.simple}</p>
        </>
      )}
      <p><b>La limite.</b> {phrases.limite} Il lui faut aussi des journées sans tricheur pour apprendre ce qui est normal, et il conclut le soir : la réputation, elle, agit tout de suite.</p>
      <h2 className="section">Et sans tricher ?</h2>
      <p>{phrases.poids}</p>
      <p className="muted">{data.tirages} journées d'été par triche, {data.tricheurs_par_jour} tricheurs par jour, jamais les mêmes maisons. Sans tricheur, la journée coûte {fr(data.cout_sans_tricheur_dh_j, 0)} DH.</p>
    </>
  );
}
