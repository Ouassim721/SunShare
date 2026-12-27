import { useRest } from "../api/useSimulation";
import { useExpert } from "../settings";
import { COLOR, fr } from "../theme";

interface Listened {
  nom: string; score: number; intervalle: [number, number]; score_aides: number | null; score_autres: number; foyers_aides: number;
  activite_auc: number; activite_auc_horloge: number; cout_dh_j: number; messages: number; octets_bruts_ko: number;
}
interface Learned { bruit: number | null; epsilon: number | null; erreur_pct: number; reconnus_pct: number }
interface PrivacyData {
  available: boolean; tirages: number; foyers: number; delta: number; messages: Listened[]; parametres: Learned[];
  phrases: { fuite: string; defense: string; reste: string; parametres: string };
}

/** Vie privée (A13) : ce qu'un curieux devine en lisant tout ce qui sort des maisons, et le prix de chaque défense. */
export function PrivacyPanel() {
  const expert = useExpert();
  const data = useRest<PrivacyData>("privacy");
  if (!data) return <p className="empty">Chargement…</p>;
  if (!data.available) return <p className="empty">Aucune mesure : lancez « make experiments ».</p>;
  return (
    <>
      <p className="note big">{data.phrases.fuite}</p>
      <h4>Ce que le curieux devine (plus court = mieux protégé)</h4>
      <p className="muted">0 % : il ne fait pas mieux qu'en regardant l'heure et la météo. 100 % : il connaît la courbe exacte.</p>
      {data.messages.map((m) => (
        <div key={m.nom} className="bar-row privacy">
          <span>{m.nom}</span>
          <div title={`Intervalle à 95 % : de ${fr(m.intervalle[0], 0)} à ${fr(m.intervalle[1], 0)} %`}><i style={{ width: `${Math.max(0, m.score)}%`, background: m.nom.startsWith("SunShare") ? COLOR.ink : COLOR.off }} /></div>
          <b>{fr(m.score, 0)} %</b>
          <small>{fr(m.cout_dh_j, 0)} DH par jour</small>
        </div>
      ))}
      <p>{data.phrases.defense}</p>
      <p><b>Ce qui fuit encore.</b> {data.phrases.reste}</p>
      {expert && (
        <div className="table-scroll">
          <table className="proofs">
            <thead><tr><th scope="col">Variante</th><th scope="col">Score [95 %]</th><th scope="col">Foyers aidés</th><th scope="col">Autres</th><th scope="col">Activité devinée (AUC)</th><th scope="col">Courbes envoyées</th><th scope="col">Messages par jour</th></tr></thead>
            <tbody>{data.messages.map((m) => (
              <tr key={m.nom}><th scope="row">{m.nom}</th><td>{fr(m.score, 0)} [{fr(m.intervalle[0], 0)} ; {fr(m.intervalle[1], 0)}]</td><td>{m.score_aides === null ? "—" : fr(m.score_aides, 0)}</td><td>{fr(m.score_autres, 0)}</td>
                <td>{fr(m.activite_auc, 0)} % ({fr(m.activite_auc_horloge, 0)} % avec l'heure seule)</td><td>{fr(m.octets_bruts_ko, 0)} Ko</td><td>{fr(m.messages, 0)}</td></tr>
            ))}</tbody>
          </table>
        </div>
      )}
      <h2 className="section">Et les modèles envoyés ?</h2>
      <p>{data.phrases.parametres}</p>
      <div className="table-scroll">
        <table className="proofs">
          <thead><tr><th scope="col">Bruit ajouté aux envois</th><th scope="col">Envois attribués au bon foyer</th><th scope="col">Erreur de prévision</th>{expert && <th scope="col">ε (δ = {fr(data.delta, 3)})</th>}</tr></thead>
          <tbody>{data.parametres.filter((p) => p.bruit !== 0 && p.bruit !== 0.003).map((p) => (
            <tr key={String(p.bruit)}><th scope="row">{p.bruit === null ? "aucun" : fr(p.bruit, 2)}</th><td>{fr(p.reconnus_pct, 0)} %</td><td>{fr(p.erreur_pct, 1)} %</td>{expert && <td>{p.epsilon === null ? "aucune garantie" : fr(p.epsilon, 0)}</td>}</tr>
          ))}</tbody>
        </table>
      </div>
      <p className="muted">Au hasard, on attribuerait {fr(100 / data.foyers, 0)} % des envois au bon foyer. Moyennes sur {data.tirages} journées d'été.</p>
    </>
  );
}
