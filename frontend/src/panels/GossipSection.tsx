import { useRest } from "../api/useSimulation";
import { useExpert } from "../settings";
import { fr } from "../theme";

interface Gap { moyenne: number; bas: number; haut: number }
interface Line { cle: string; nom: string; erreur_pct: number; messages_par_tour: number; part_noeud_charge: number; ecart_federe?: Gap; panne?: { erreur_pct: number; ecart: Gap } }
interface GossipData { available: boolean; foyers: number; graines: number; tour_panne: number; phrase: string; lignes: Line[] }

const band = (g: Gap) => `${g.moyenne > 0 ? "+" : ""}${fr(g.moyenne, 2)} [${fr(g.bas, 2)} ; ${fr(g.haut, 2)}]`;

/** Apprendre sans serveur (A15) : chaque maison fait la moyenne avec ses voisines. */
export function GossipSection() {
  const expert = useExpert();
  const data = useRest<GossipData>("gossip");
  if (!data?.available) return null;
  return (
    <>
      <h2 className="section">Et sans serveur du tout ?</h2>
      <p>{data.phrase}</p>
      <div className="table-scroll">
        <table className="proofs">
          <thead><tr><th scope="col">Façon d'apprendre</th><th scope="col">Erreur à 24 h</th><th scope="col">Envois par tour</th><th scope="col">Part du nœud le plus chargé</th><th scope="col">Si ce nœud tombe</th>{expert && <th scope="col">Écart au fédéré, en points [95 %]</th>}</tr></thead>
          <tbody>{data.lignes.map((l) => (
            <tr key={l.cle}><th scope="row">{l.nom}</th><td>{fr(l.erreur_pct, 1)} %</td><td>{l.messages_par_tour ? fr(l.messages_par_tour, 0) : "—"}</td><td>{l.messages_par_tour ? `${fr(100 * l.part_noeud_charge, 0)} %` : "—"}</td>
              <td>{l.panne ? expert ? band(l.panne.ecart) : `${fr(l.panne.erreur_pct, 1)} %` : "—"}</td>{expert && <td>{l.ecart_federe ? band(l.ecart_federe) : "référence"}</td>}</tr>
          ))}</tbody>
        </table>
      </div>
      <p className="muted">{data.foyers} foyers, {data.graines} répétitions. Les écarts sont petits : l'intérêt du commérage n'est pas la précision, c'est de ne dépendre de personne. Panne au tour {data.tour_panne}.</p>
    </>
  );
}
