import { useRest } from "../api/useSimulation";
import { fr } from "../theme";

interface Bilan {
  scenario: string;
  seed: number;
  rows: { label: string; unit: string; digits: number; C1: number; C4: number; C6: number }[];
}

/** Tableau final de la démo : aujourd'hui, partage naïf, SunShare complet. */
export function BilanDialog({ onClose }: { onClose: () => void }) {
  const data = useRest<Bilan>("bilan");
  return (
    <div className="overlay" onClick={onClose}>
      <div className="dialog" role="dialog" aria-modal="true" aria-label="Bilan" onClick={(e) => e.stopPropagation()}>
        <header><h2>Bilan : la même journée, trois quartiers</h2><button className="icon" onClick={onClose} aria-label="Fermer">✕</button></header>
        {!data ? <p className="empty">Calcul en cours…</p> : (
          <table className="bilan">
            <thead><tr><th /><th>Aujourd'hui<small>C1, loi 82-21</small></th><th>Partage naïf<small>C4, sans coordination</small></th><th className="best">SunShare<small>C6, complet</small></th></tr></thead>
            <tbody>
              {data.rows.map((r) => (
                <tr key={r.label}>
                  <th scope="row">{r.label}</th>
                  {(["C1", "C4", "C6"] as const).map((c) => <td key={c} className={c === "C6" ? "best" : ""}>{fr(r[c], r.digits)} <small>{r.unit}</small></td>)}
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <p className="muted">Une journée simulée (graine 1). Les moyennes sur plusieurs météos et plusieurs scénarios sont dans le rapport final.</p>
      </div>
    </div>
  );
}
