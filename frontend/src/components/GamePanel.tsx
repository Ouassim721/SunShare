import { useState } from "react";
import type { Simulation } from "../api/useSimulation";
import { ChartLegend, LineChart } from "../charts/LineChart";
import { useExpert } from "../settings";
import { COLOR, fr, hourLabel } from "../theme";

const ACTIONS = [
  { id: "charger", label: "Charger", hint: "stocker le soleil" },
  { id: "decharger", label: "Décharger", hint: "alimenter la maison" },
  { id: "vendre", label: "Vendre", hint: "vider vers les voisins" },
  { id: "attendre", label: "Attendre", hint: "garder la réserve" },
];

/** « Défiez l'IA » : le joueur planifie ses appareils, puis pilote sa batterie toutes les 3 heures. */
export function GamePanel({ sim, onRestart }: { sim: Simulation; onRestart: () => void }) {
  const { game, gameResult, init, state, playing } = sim;
  const expert = useExpert();
  const [starts, setStarts] = useState<Record<string, number>>({});
  const [begun, setBegun] = useState(false);
  if (!game || !init) return <aside className="house-card"><p className="empty">Préparation de votre maison…</p></aside>;
  const labels = init.labels;
  // Le tour se déduit de l'heure simulée : -1 tant que le joueur planifie ses appareils.
  const round = state ? Math.floor((state.step + 1) / 12) : begun ? 0 : -1;
  const at = (step: number) => hourLabel(labels[Math.min(step, labels.length - 1)]);
  const begin = () => {
    sim.send({ cmd: "game_plan", starts });
    setBegun(true);
  };
  const act = (action: string) => sim.send({ cmd: "game_action", action });
  return (
    <aside className="house-card game" aria-label="Défiez l'IA">
      <header><div><h2>Défiez l'IA</h2><p>{game.house.label} : {expert ? `${fr(game.house.pv_kwp)} kWc` : "panneaux solaires"}, batterie {fr(game.house.battery_kwh, 0)} kWh</p></div></header>
      {gameResult ? (
        <Result sim={sim} onRestart={onRestart} />
      ) : (
        <>
          <h3>Prévision du jour</h3>
          <div className="card-chart">
            <LineChart labels={labels} unit="kW" label="Prévision de la maison" ticks={3} now={state ? state.step : undefined}
              series={[
                { name: "Consommation de base", values: game.forecast.load, color: COLOR.ink },
                { name: "Solaire", values: game.forecast.pv, color: COLOR.solarEdge, area: true },
              ]} />
          </div>
          <ChartLegend items={[{ name: "Consommation de base", color: COLOR.ink }, { name: "Solaire", color: COLOR.solarEdge }]} />
          <p className="muted">Réseau : 1,07 DH/kWh le jour, plus cher de 18 h à 22 h, moins cher après 22 h. Le marché entre voisins est automatique.</p>
          {round < 0 ? (
            <>
              <h3>1. Choisissez l'heure de vos appareils</h3>
              {game.tasks.map((t) => {
                const value = starts[t.id] ?? t.habit;
                return (
                  <label key={t.id} className="slider">
                    <span>{t.label} <small>{fr(t.kw)} kW, {fr(t.steps / 4, 1)} h</small></span><b>{at(value)}</b>
                    <input type="range" min={t.earliest} max={Math.max(t.earliest, t.latest)} value={value}
                      onChange={(e) => setStarts({ ...starts, [t.id]: Number(e.target.value) })} />
                  </label>
                );
              })}
              <button className="primary big" onClick={begin}>Commencer la journée</button>
            </>
          ) : (
            <>
              <h3>2. Votre batterie, de {at(round * 12)} à {at((round + 1) * 12)} <small>tour {Math.min(round + 1, game.rounds)} sur {game.rounds}</small></h3>
              <div className="actions">
                {ACTIONS.map((a) => (
                  <button key={a.id} disabled={playing || round >= game.rounds} onClick={() => act(a.id)}><b>{a.label}</b><small>{a.hint}</small></button>
                ))}
              </div>
              <dl className="facts">
                <div><span>Batterie</span><b>{fr(100 * (sim.state?.card?.soc.at(-1) ?? game.house.soc), 0)} %</b></div>
                <div><span>Facture</span><b>{fr(sim.state?.card?.bill ?? 0, 2)} DH</b></div>
              </dl>
              {sim.state?.card?.explanation && <blockquote>{sim.state.card.explanation}</blockquote>}
            </>
          )}
        </>
      )}
    </aside>
  );
}

function Result({ sim, onRestart }: { sim: Simulation; onRestart: () => void }) {
  const result = sim.gameResult!;
  const { you, agent } = result;
  const rows: [string, (s: typeof you) => string][] = [
    ["Facture", (s) => `${fr(s.bill, 2)} DH`],
    ["Usure de la batterie", (s) => `${fr(s.wear, 2)} DH`],
    ["Batterie, écart avec le départ", (s) => `${s.stock > 0 ? "−" : "+"}${fr(Math.abs(s.stock), 2)} DH`],
    ["Vendu aux voisins", (s) => `${fr(s.sold_kwh)} kWh`],
    ["Acheté au réseau", (s) => `${fr(s.grid_kwh)} kWh`],
    ["CO₂ émis", (s) => `${fr(s.co2_kg)} kg`],
    ["Confort", (s) => (s.comfort_failures ? `${s.comfort_failures} raté` : "respecté")],
  ];
  const gap = Math.abs(you.cost - agent.cost);
  return (
    <>
      <div className="hero">
        <strong>{result.winner === "vous" ? "Bravo, vous gagnez" : "L'agent gagne"}</strong>
        <span>{gap < 0.01 ? "à égalité" : `${fr(gap, 2)} DH d'écart sur la journée`}</span>
      </div>
      <table className="bilan small">
        <thead><tr><th /><th>Vous</th><th>Agent</th></tr></thead>
        <tbody>
          {rows.map(([label, value]) => <tr key={label}><th scope="row">{label}</th><td>{value(you)}</td><td>{value(agent)}</td></tr>)}
          <tr className="total"><th scope="row">Coût de la journée</th><td>{fr(you.cost, 2)} DH</td><td>{fr(agent.cost, 2)} DH</td></tr>
        </tbody>
      </table>
      <p className="muted">L'agent a décidé 96 fois, vous 8 fois. Ses choix : {result.agent_plan.map((p) => `${p.label} à ${hourLabel(p.start)}`).join(", ")}.</p>
      <button className="primary big" onClick={onRestart}>Rejouer</button>
    </>
  );
}
