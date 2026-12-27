import { useRest } from "../api/useSimulation";
import { Rich } from "../components/Term";
import { useExpert } from "../settings";
import { fr } from "../theme";

interface Link {
  code: string;
  problem: string;
  solution: string;
  creates: string;
  indicator: string;
  unit: string;
  before: number;
  after: number;
  seeds: number;
}

/** La chaîne des problèmes : chaque solution crée un nouveau problème, résolu à son tour (§2.2). */
export function ChainPanel({ current }: { current: string[] }) {
  const chain = useRest<Link[]>("chain");
  const expert = useExpert();
  if (!chain) return <p className="empty">Mesure des dix problèmes en cours (quelques secondes)…</p>;
  const digits = (v: number) => (v === 0 || Math.abs(v) >= 100 ? 0 : Math.abs(v) < 10 ? 2 : 1);
  const seeds = chain[0].seeds;
  return (
    <>
    <p className="note">{seeds > 1 ? `Moyennes sur ${seeds} tirages de météo et d'habitudes.` : "Une seule simulation, en direct."}</p>
    <ol className="chain">
      {chain.map((p) => {
        const max = Math.max(p.before, p.after, 1e-9);
        return (
          <li key={p.code} className={current.includes(p.code) ? "focus" : ""}>
            <header>{expert && <b>{p.code}</b>}{p.problem}</header>
            <p><Rich>{p.solution}</Rich></p>
            <div className="before-after">
              <small><Rich>{p.indicator}</Rich>{p.unit && ` (${p.unit})`}</small>
              <div><span>sans</span><i style={{ width: `${(62 * p.before) / max}%` }} className="off" /><b>{fr(p.before, digits(p.before))}</b></div>
              <div><span>avec</span><i style={{ width: `${(62 * p.after) / max}%` }} /><b>{fr(p.after, digits(p.after))}</b></div>
            </div>
            {p.creates && <footer>↳ {p.creates}</footer>}
          </li>
        );
      })}
    </ol>
    </>
  );
}
