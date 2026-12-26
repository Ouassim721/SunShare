import { useMemo, useState } from "react";
import { useRest } from "../api/useSimulation";
import { BandChart, type Band } from "../charts/BandChart";
import { useExpert } from "../settings";
import { COLOR, fr } from "../theme";

interface Stat { moyenne: number; intervalle: [number, number] }
interface Node { id: string; nom: string; service: boolean; centralite: number; part: number }
interface Architecture {
  cle: string; nom: string; noeud: string; noeud_id: string;
  part: Stat; reste_connecte: Stat; messages_par_pas: Stat; mesures: Record<string, Stat>;
  graphe: { noeuds: Node[]; liens: [string, string, number][] };
}
interface GraphData {
  available: boolean;
  tirages: number;
  architectures: Architecture[];
  retrait: { parts: number[]; lignes: Record<string, Record<"cible" | "hasard", { cout: Band; connexion: Band }>> };
  topologies: ({ cle: string; nom: string } & Record<string, Stat | string>)[];
}

const SIZE = 440;
const pct = (v: number) => `${fr(100 * v, 0)} %`;
// Au graphe d'une architecture, le code dont le motif de trait lui ressemble (BandChart).
const DASHES: Record<string, string> = { centralisee: "C3R", enchere: "C2", sunshare: "C6", bilaterale: "C1", consensus: "C2I" };

/** Le quartier vu comme un graphe : deux architectures côte à côte, et un bouton pour couper un nœud (A7). */
export function GraphPanel() {
  const expert = useExpert();
  const data = useRest<GraphData>("graph");
  const [pair, setPair] = useState<[string, string]>(["centralisee", "sunshare"]);
  const [targeted, setTargeted] = useState(true);
  if (!data) return <p className="empty">Chargement…</p>;
  if (!data.available) return <p className="empty">Aucune mesure : lancez « make experiments ».</p>;
  const by = (key: string) => data.architectures.find((a) => a.cle === key)!;
  const way = targeted ? "cible" : "hasard";
  return (
    <>
      <div className="two-graphs">
        {pair.map((key, i) => (
          <div key={i}>
            <label className="pick">{i ? "à droite" : "à gauche"}
              <select value={key} onChange={(e) => setPair(i ? [pair[0], e.target.value] : [e.target.value, pair[1]])}>
                {data.architectures.map((a) => <option key={a.cle} value={a.cle}>{a.nom}</option>)}
              </select>
            </label>
            <Network key={key} architecture={by(key)} />
          </div>
        ))}
      </div>

      <h2 className="section">Combien de messages passent par le nœud le plus chargé ?</h2>
      <div className="table-scroll">
        <table className="proofs">
          <thead><tr><th scope="col">Architecture</th><th scope="col">Nœud le plus chargé</th><th scope="col">Part des messages</th><th scope="col">Si on le retire, agents encore reliés</th>
            {expert && <><th scope="col">Densité</th><th scope="col">Regroupement</th><th scope="col">Points d'articulation</th><th scope="col">Connectivité algébrique</th></>}</tr></thead>
          <tbody>{data.architectures.map((a) => (
            <tr key={a.cle}><th scope="row">{a.nom}</th><td>{a.noeud}</td><td>{pct(a.part.moyenne)}{expert && <small>[{pct(a.part.intervalle[0])} ; {pct(a.part.intervalle[1])}]</small>}</td><td>{pct(a.reste_connecte.moyenne)}</td>
              {expert && ["densite", "regroupement", "articulations", "connectivite_algebrique"].map((m) => <td key={m}>{fr(a.mesures[m].moyenne, m === "articulations" ? 1 : 2)}</td>)}</tr>
          ))}</tbody>
        </table>
      </div>
      <p className="muted">Agents : les 28 bâtiments et la batterie commune. Moyennes sur {data.tirages} journées d'été. « Encore reliés » ne veut pas dire « tout marche » : sans carnet d'ordres, une enchère s'arrête. Dans SunShare, les maisons en élisent un autre.</p>

      <h2 className="section">Et si plusieurs nœuds se taisent ?</h2>
      <div className="segmented" role="group" aria-label="Ordre du retrait">
        <button className={targeted ? "on" : ""} aria-pressed={targeted} onClick={() => setTargeted(true)}>Les plus importants d'abord</button>
        <button className={targeted ? "" : "on"} aria-pressed={!targeted} onClick={() => setTargeted(false)}>Au hasard</button>
      </div>
      <div className="two-charts">
        {(["cout", "connexion"] as const).map((k) => (
          <figure key={k}>
            <figcaption>{k === "cout" ? "Coût du quartier" : "Agents restants encore reliés"}</figcaption>
            <BandChart x={data.retrait.parts.map((p) => 100 * p)} ticks={data.retrait.parts.map((p) => 100 * p)} tick={(v) => `${fr(v, 0)} %`} unit={k === "cout" ? "DH/j" : "%"} label={k === "cout" ? "Coût selon la part de nœuds muets" : "Connexion selon la part de nœuds muets"}
              lines={data.architectures.map((a) => ({ code: DASHES[a.cle], name: a.nom, band: data.retrait.lignes[a.cle][way][k] }))} />
          </figure>
        ))}
      </div>
      <p className="muted">En abscisse, la part des nœuds rendus muets dès 7 h. Une maison muette garde son courant, mais n'achète ni ne vend plus rien à ses voisins.</p>

      <h2 className="section">À quelle vitesse une information fait-elle le tour ?</h2>
      <p>Dans le consensus, chaque maison ne parle qu'à ses voisines. La forme du voisinage change tout.</p>
      <div className="table-scroll">
        <table className="proofs small">
          <thead><tr><th scope="col">Voisinage</th><th scope="col">Liens</th><th scope="col">Tours pour se mettre d'accord</th><th scope="col">Coût du quartier (DH/j)</th>{expert && <><th scope="col">2ᵉ valeur propre</th><th scope="col">Biais de la moyenne</th></>}</tr></thead>
          <tbody>{data.topologies.map((t) => {
            const v = (k: string) => (t[k] as Stat);
            return <tr key={t.cle}><th scope="row">{t.nom}</th><td>{fr(v("liens").moyenne, 0)}</td><td>{fr(v("tours").moyenne, 0)}</td><td>{fr(v("cout_total_dh_j").moyenne, 0)} <small>[{fr(v("cout_total_dh_j").intervalle[0], 0)} ; {fr(v("cout_total_dh_j").intervalle[1], 0)}]</small></td>
              {expert && <><td>{fr(v("valeur_propre").moyenne, 3)}</td><td>{fr(v("biais").moyenne, 3)}</td></>}</tr>;
          })}</tbody>
        </table>
      </div>
    </>
  );
}

/** Un graphe en cercle, services au centre. Cliquer sur un nœud puis « Couper » : on voit qui reste relié. */
function Network({ architecture }: { architecture: Architecture }) {
  const expert = useExpert();
  const { noeuds, liens } = architecture.graphe;
  const [chosen, setChosen] = useState(architecture.noeud_id);
  const [cut, setCut] = useState<Set<string>>(new Set());
  const at = useMemo(() => {
    const place = new Map<string, { x: number; y: number }>();
    const ring = noeuds.filter((n) => !n.service);
    const center = noeuds.filter((n) => n.service).sort((a, b) => b.part - a.part);
    const c = SIZE / 2;
    ring.forEach((n, i) => { const t = (2 * Math.PI * i) / ring.length - Math.PI / 2; place.set(n.id, { x: c + 182 * Math.cos(t), y: c + 182 * Math.sin(t) }); });
    center.forEach((n, i) => { const t = (2 * Math.PI * i) / center.length - Math.PI / 2; const r = center.length > 1 ? 62 : 0; place.set(n.id, { x: c + r * Math.cos(t), y: c + r * Math.sin(t) }); });
    return place;
  }, [noeuds]);
  const group = useMemo(() => largest(noeuds.filter((n) => !cut.has(n.id)).map((n) => n.id), liens.filter(([a, b]) => !cut.has(a) && !cut.has(b))), [cut, liens, noeuds]);
  const houses = noeuds.filter((n) => !n.service && !cut.has(n.id));
  const joined = houses.filter((n) => group.has(n.id)).length;
  const heaviest = Math.max(...liens.map((l) => l[2]));
  const top = Math.max(...noeuds.map((n) => n.centralite), 1e-9);
  const node = noeuds.find((n) => n.id === chosen);
  const toggle = () => { const next = new Set(cut); if (next.has(chosen)) next.delete(chosen); else next.add(chosen); setCut(next); };
  return (
    <div className="network">
      <svg viewBox={`0 0 ${SIZE} ${SIZE}`} role="group" aria-label={`Graphe des messages, ${architecture.nom}`}>
        {liens.filter(([a, b]) => !cut.has(a) && !cut.has(b)).map(([a, b, w]) => {
          const [p, q] = [at.get(a)!, at.get(b)!];
          const mine = a === chosen || b === chosen;
          return <line key={`${a}|${b}`} x1={p.x} y1={p.y} x2={q.x} y2={q.y} stroke={mine ? COLOR.ink : COLOR.grid} strokeOpacity={mine ? 0.65 : 0.28} strokeWidth={0.6 + 3 * Math.sqrt(w / heaviest)} />;
        })}
        {noeuds.map((n) => {
          const p = at.get(n.id)!;
          const gone = cut.has(n.id);
          const alone = !gone && !group.has(n.id);
          const r = 5 + 15 * Math.sqrt(n.centralite / top);
          return (
            <g key={n.id} className="tile" tabIndex={0} role="button" aria-pressed={n.id === chosen} aria-label={`${n.nom}, ${pct(n.part)} des messages${gone ? ", coupé" : alone ? ", isolé" : ""}`}
              onClick={() => setChosen(n.id)} onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), setChosen(n.id))}>
              <circle cx={p.x} cy={p.y} r={r} fill={gone ? COLOR.surface : alone ? COLOR.alertSoft : n.service ? COLOR.ink : COLOR.off} stroke={gone || alone ? COLOR.alert : n.id === chosen ? COLOR.ink : COLOR.surface} strokeWidth={n.id === chosen ? 3 : 1.5} strokeDasharray={gone ? "3 3" : undefined} />
              {gone && <path d={`M${p.x - 5} ${p.y - 5}l10 10m0-10l-10 10`} stroke={COLOR.alert} strokeWidth={2} />}
              <title>{n.nom}</title>
            </g>
          );
        })}
      </svg>
      <div className="network-side">
        <p><b>{node?.nom}</b><br />{pct(node?.part ?? 0)} des messages{expert && <>, centralité {fr(node?.centralite ?? 0, 2)}</>}</p>
        <button className="primary" onClick={toggle}>{cut.has(chosen) ? "Rétablir ce nœud" : "Couper ce nœud"}</button>
        <p role="status">{houses.length ? <><b>{joined} agent{joined > 1 ? "s" : ""} sur {houses.length}</b> encore relié{joined > 1 ? "s" : ""}</> : "Plus aucun agent"}</p>
        {cut.size > 0 && <button className="link" onClick={() => setCut(new Set())}>Tout rétablir</button>}
      </div>
    </div>
  );
}

/** Plus grand groupe de nœuds encore reliés entre eux. */
function largest(ids: string[], links: [string, string, number][]): Set<string> {
  const next = new Map(ids.map((id) => [id, [] as string[]]));
  links.forEach(([a, b]) => { next.get(a)?.push(b); next.get(b)?.push(a); });
  const seen = new Set<string>();
  let best = new Set<string>();
  for (const id of ids) {
    if (seen.has(id)) continue;
    const group = new Set([id]);
    const queue = [id];
    while (queue.length) for (const other of next.get(queue.pop()!) ?? []) if (!group.has(other)) { group.add(other); queue.push(other); }
    group.forEach((g) => seen.add(g));
    if (group.size > best.size) best = group;
  }
  return best;
}
