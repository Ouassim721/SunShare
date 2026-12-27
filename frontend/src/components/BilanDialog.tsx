import { useRest } from "../api/useSimulation";
import type { Evidence } from "../evidence";
import { useExpert } from "../settings";
import { fr } from "../theme";

const SHOWN = ["C1", "C3R"]; // aujourd'hui, et le concurrent le plus fort

/** Fin de l'histoire : un résumé de la page Preuves, sur les moyennes de la campagne. */
export function BilanDialog({ onClose }: { onClose: () => void }) {
  const data = useRest<Evidence>("evidence");
  const expert = useExpert();
  return (
    <div className="overlay" onClick={onClose}>
      <div className="dialog" role="dialog" aria-modal="true" aria-label="Bilan" onClick={(e) => e.stopPropagation()}>
        <header><h2>Bilan : un jour d'été, trois organisations</h2><button className="icon" onClick={onClose} aria-label="Fermer">✕</button></header>
        {!data ? <p className="empty">Lecture des mesures…</p> : !data.available ? <p className="empty">Aucune mesure : lancez « make experiments ».</p> : (
          <>
            <p className="note">{data.journees[0].phrase}</p>
            <table className="bilan">
              <thead><tr><th />{SHOWN.map((c) => <th key={c} scope="col">{data.noms[c]}{expert && <small>{c}</small>}</th>)}<th scope="col" className="best">SunShare{expert && <small>C6</small>}</th></tr></thead>
              <tbody>
                {data.criteres.filter((r) => r.journee === data.journees[0].cle).map((r) => (
                  <tr key={r.rang}>
                    <th scope="row">{r.nom} <small>{r.unite}</small></th>
                    {SHOWN.map((c) => <td key={c}>{fr(r.cases[c].moyenne, r.digits)}</td>)}
                    <td className="best">{fr(r.valeur, r.digits)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
        <p className="muted">Moyennes sur {data?.tirages ?? "trente"} météos. L'hiver, les autres concurrents et ce que SunShare perd : espace <a href="#/preuves">Preuves</a>.</p>
      </div>
    </div>
  );
}
