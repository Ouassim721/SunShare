import { useEffect, useState } from "react";
import type { Simulation } from "../api/useSimulation";
import { ChartLegend, LineChart } from "../charts/LineChart";
import { useExpert } from "../settings";
import { COLOR, fr, hourLabel } from "../theme";
import type { GameBriefing, GameResult, GameRole, GameScore, GameTurn } from "../types";

const ACTIONS = [
  { id: "charger", label: "Charger", hint: "stocker le soleil" },
  { id: "decharger", label: "Décharger", hint: "alimenter la maison" },
  { id: "vendre", label: "Vendre", hint: "vider vers les voisins" },
  { id: "attendre", label: "Attendre", hint: "garder la réserve" },
];
const ROLES: { id: GameRole; label: string }[] = [{ id: "maison", label: "Une maison" }, { id: "chef", label: "Chef du quartier" }];
const doing = (action: string) => (ACTIONS.find((a) => a.id === action)?.label ?? action).toLowerCase();

/** « Défiez l'IA » : le joueur place les appareils, puis pilote les batteries toutes les 3 heures (A17). */
export function GamePanel({ sim }: { sim: Simulation }) {
  const { game, gameResult, gameTurn, init, state, playing } = sim;
  const expert = useExpert();
  const [starts, setStarts] = useState<Record<string, number>>({});
  const [spreads, setSpreads] = useState<Record<string, number>>({});
  const [begun, setBegun] = useState(false);
  if (!game || !init) return <aside className="house-card"><p className="empty">Préparation de la partie…</p></aside>;
  const labels = init.labels;
  const chief = game.role === "chef";
  const rival = game.opponents.find((o) => o.id === game.opponent)?.label ?? "";
  // Le tour se déduit de l'heure simulée : -1 tant que le joueur planifie les appareils.
  const round = state ? Math.floor((state.step + 1) / 12) : begun ? 0 : -1;
  const at = (step: number) => hourLabel(labels[Math.min(step, labels.length - 1)]);
  const restart = (role: GameRole, opponent: string) => {
    setStarts({});
    setSpreads({});
    setBegun(false);
    sim.send({ cmd: "game", role, opponent });
  };
  const begin = () => {
    sim.send({ cmd: "game_plan", starts, spreads });
    setBegun(true);
  };
  return (
    <aside className="house-card game" aria-label="Défiez l'IA">
      <header><div><h2>Défiez l'IA</h2><p>{chief ? `${game.house.count} maisons` : game.house.label} : {expert ? `${fr(game.house.pv_kwp)} kWc` : "panneaux solaires"}, {chief ? "batteries" : "batterie"} {fr(game.house.battery_kwh, 0)} kWh{round >= 0 && `, contre ${rival}`}</p></div></header>
      {gameResult ? (
        <Result result={gameResult} onRestart={() => restart(game.role, game.opponent)} />
      ) : (
        <>
          {round < 0 && <Choice game={game} onChange={restart} />}
          <h3>Prévision du jour</h3>
          <div className="card-chart">
            <LineChart labels={labels} unit="kW" label={chief ? "Prévision du quartier" : "Prévision de la maison"} ticks={3} now={state ? state.step : undefined}
              series={[
                { name: "Consommation de base", values: game.forecast.load, color: COLOR.ink },
                { name: "Solaire", values: game.forecast.pv, color: COLOR.solarEdge, area: true },
              ]} />
          </div>
          <ChartLegend items={[{ name: "Consommation de base", color: COLOR.ink }, { name: "Solaire", color: COLOR.solarEdge }]} />
          <p className="muted">Réseau : 1,07 DH/kWh le jour, plus cher de 18 h à 22 h, moins cher après 22 h. Le marché entre voisins est automatique.{chief && ` Au-dessus de ${fr(init.capacity_kw, 0)} kW, le transformateur surcharge, et cela coûte cher.`}</p>
          {round < 0 ? (
            <>
              <h3>1. Choisissez l'heure {chief ? "des" : "de vos"} appareils</h3>
              {game.tasks.map((t) => {
                const value = starts[t.id] ?? t.habit;
                const wide = spreads[t.id] ?? 0;
                return (
                  <div key={t.id}>
                    <label className="slider">
                      <span>{t.label} <small>{chief && `${t.count} maisons, `}{fr(t.kw)} kW, {fr(t.steps / 4, 1)} h</small></span><b>{at(value)}</b>
                      <input type="range" min={t.earliest} max={Math.max(t.earliest, t.latest)} value={value}
                        onChange={(e) => setStarts({ ...starts, [t.id]: Number(e.target.value) })} />
                    </label>
                    {chief && (
                      <label className="slider thin">
                        <span><small>départs étalés sur</small></span><small>{wide ? `${fr(wide / 4, 0)} h` : "tous ensemble"}</small>
                        <input type="range" min={0} max={48} step={4} value={wide} onChange={(e) => {
                          // Sans heure choisie, « étaler » part de l'heure habituelle affichée au-dessus.
                          setStarts({ ...starts, [t.id]: value });
                          setSpreads({ ...spreads, [t.id]: Number(e.target.value) });
                        }} />
                      </label>
                    )}
                  </div>
                );
              })}
              <button className="primary big" onClick={begin}>Commencer la journée</button>
            </>
          ) : (
            <>
              <h3>2. {chief ? "Toutes les batteries" : "Votre batterie"}, de {at(round * 12)} à {at((round + 1) * 12)} <small>tour {Math.min(round + 1, game.rounds)} sur {game.rounds}</small></h3>
              <div className="actions">
                {ACTIONS.map((a) => (
                  <button key={a.id} disabled={playing || round >= game.rounds} onClick={() => sim.send({ cmd: "game_action", action: a.id })}><b>{a.label}</b><small>{a.hint}</small></button>
                ))}
              </div>
              <dl className="facts">
                <div><span>{chief ? "Batteries" : "Batterie"}</span><b>{fr(100 * (sim.state?.card?.soc.at(-1) ?? gameTurn?.soc ?? game.house.soc), 0)} %</b></div>
                {chief ? <div><span>Transformateur</span><b>{fr(Math.abs(state?.transformer_kw ?? 0), 0)} kW</b></div>
                  : <div><span>Facture</span><b>{fr(sim.state?.card?.bill ?? 0, 2)} DH</b></div>}
              </dl>
              {gameTurn && !playing && <Turn turn={gameTurn} rival={rival} chief={chief} />}
            </>
          )}
        </>
      )}
    </aside>
  );
}

/** Rôle et adversaire, avant de commencer. */
function Choice({ game, onChange }: { game: GameBriefing; onChange: (role: GameRole, opponent: string) => void }) {
  const best = scores(game.role, game.opponent)[0];
  return (
    <>
      <div className="game-choice"><span>Vous pilotez</span>
        <div className="segmented" role="group" aria-label="Rôle">
          {ROLES.map((r) => <button key={r.id} className={r.id === game.role ? "on" : ""} aria-pressed={r.id === game.role} onClick={() => onChange(r.id, game.opponent)}>{r.label}</button>)}
        </div>
      </div>
      <div className="game-choice"><span>Contre</span>
        <div className="segmented" role="group" aria-label="Adversaire">
          {game.opponents.map((o) => <button key={o.id} className={o.id === game.opponent ? "on" : ""} aria-pressed={o.id === game.opponent} onClick={() => onChange(game.role, o.id)}>{o.label}</button>)}
        </div>
      </div>
      {game.role === "chef" && <p className="muted">Un seul ordre pour toutes les maisons : c'est le métier d'un chef central.</p>}
      {best !== undefined && <p className="muted">Votre record dans ce duel : {fr(best, 2)} DH.</p>}
    </>
  );
}

/** Après chaque tour : ce que l'adversaire aurait fait avec la batterie du joueur, et où en sont les deux journées. */
function Turn({ turn, rival, chief }: { turn: GameTurn; rival: string; chief: boolean }) {
  const agreed = turn.advice === turn.choice;
  const share = turn.advice_pct >= 99 ? "" : ` (${fr(turn.advice_pct, 0)} % ${chief ? "des décisions" : "du temps"})`;
  return (
    <blockquote>
      <b>Tour {turn.round}.</b> À votre place, {rival} {agreed ? "aurait fait comme vous" : "aurait surtout choisi"} : <b>{doing(turn.advice)}</b>{share}. Sa raison : {turn.reason}.
      <br />Coût depuis 7 h : vous {fr(turn.you, 2)} DH, {rival} {fr(turn.agent, 2)} DH.
    </blockquote>
  );
}

function Result({ result, onRestart }: { result: GameResult; onRestart: () => void }) {
  const { you, agent } = result;
  const chief = result.role === "chef";
  const [before] = useState(() => scores(result.role, result.opponent));
  useEffect(() => keep(result.role, result.opponent, you.cost), [result, you.cost]);
  const rows: [string, (s: GameScore) => string][] = [
    ["Facture", (s) => `${fr(s.bill, 2)} DH`],
    [chief ? "Usure des batteries" : "Usure de la batterie", (s) => `${fr(s.wear, 2)} DH`],
    ["Batterie, écart avec le départ", (s) => `${s.stock > 0 ? "−" : "+"}${fr(Math.abs(s.stock), 2)} DH`],
    ...(chief ? ([
      ["Surcharge du transformateur", (s) => `${fr(s.penalty ?? 0, 2)} DH`],
      ["Plus forte puissance", (s) => `${fr(s.peak_kw ?? 0, 0)} kW`],
    ] as [string, (s: GameScore) => string][]) : []),
    [chief ? "Échangé entre voisins" : "Vendu aux voisins", (s) => `${fr(s.sold_kwh)} kWh`],
    ["Acheté au réseau", (s) => `${fr(s.grid_kwh)} kWh`],
    ["CO₂ émis", (s) => `${fr(s.co2_kg)} kg`],
    ["Confort", (s) => (s.comfort_failures ? `${s.comfort_failures} raté` : "respecté")],
  ];
  const gap = Math.abs(you.cost - agent.cost);
  const record = before[0];
  return (
    <>
      <div className="hero">
        <strong>{result.winner === "vous" ? "Bravo, vous gagnez" : `${result.opponent_label} gagne`}</strong>
        <span>{gap < 0.01 ? "à égalité" : `${fr(gap, 2)} DH d'écart sur la journée`}</span>
      </div>
      <table className="bilan small">
        <thead><tr><th /><th>Vous</th><th>{result.opponent_label}</th></tr></thead>
        <tbody>
          {rows.map(([label, value]) => <tr key={label}><th scope="row">{label}</th><td>{value(you)}</td><td>{value(agent)}</td></tr>)}
          <tr className="total"><th scope="row">Coût de la journée</th><td>{fr(you.cost, 2)} DH</td><td>{fr(agent.cost, 2)} DH</td></tr>
        </tbody>
      </table>
      <p className="muted">{record === undefined ? "Première partie dans ce duel." : you.cost < record - 0.005 ? `Nouveau record : l'ancien était de ${fr(record, 2)} DH.` : `Votre record dans ce duel : ${fr(record, 2)} DH.`} L'agent a décidé 96 fois, vous 8 fois. Ses choix : {result.agent_plan.map((p) => `${p.label} ${chief ? "vers" : "à"} ${hourLabel(p.start)}`).join(", ")}.</p>
      <button className="primary big" onClick={onRestart}>Rejouer</button>
    </>
  );
}

// --- Meilleurs scores : trois par duel, gardés dans ce navigateur seulement -------------------------------------------

const SCORES = "sunshare-scores";

function allScores(): Record<string, number[]> {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(SCORES) ?? "{}");
    return saved && typeof saved === "object" ? (saved as Record<string, number[]>) : {};
  } catch {
    return {}; // stockage interdit, ou contenu abîmé
  }
}

function scores(role: GameRole, opponent: string): number[] {
  const list = allScores()[`${role}/${opponent}`];
  return Array.isArray(list) ? list.filter((x) => typeof x === "number") : [];
}

function keep(role: GameRole, opponent: string, cost: number): void {
  const best = [...new Set([...scores(role, opponent), cost])].sort((a, b) => a - b).slice(0, 3);
  try {
    localStorage.setItem(SCORES, JSON.stringify({ ...allScores(), [`${role}/${opponent}`]: best }));
  } catch {
    /* stockage interdit : le record vaut pour cette partie */
  }
}
