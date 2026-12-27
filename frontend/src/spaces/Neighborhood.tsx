import { Live } from "../api/glide";
import type { Simulation } from "../api/useSimulation";
import { Dashboard } from "../charts/Dashboard";
import { Counters } from "../components/Counters";
import { GamePanel } from "../components/GamePanel";
import { HouseCard } from "../components/HouseCard";
import { MapLegend, NeighborhoodMap } from "../map/NeighborhoodMap";
import { Quarter } from "../map3d/Quarter";
import { MarketPanel } from "../panels/MarketPanel";
import { MessagesPanel } from "../panels/MessagesPanel";
import { useExpert } from "../settings";
import { hourLabel } from "../theme";
import type { Act, Moment, PanelName } from "../types";
import { configName } from "../words";

const PANELS: { name: PanelName; label: string }[] = [
  { name: "market", label: "Marché" },
  { name: "messages", label: "Messages" },
];

interface Props {
  sim: Simulation;
  act: Act | null; // null dans le Laboratoire
  view?: Moment["vue"];
  selected: string | null;
  panel: PanelName | null;
  aside?: React.ReactNode; // remplace les graphiques (réglages du Laboratoire)
  onSelect: (house: string | null) => void;
  onPanel: (panel: PanelName | null) => void;
}

/** L'écran du quartier, commun à l'Histoire et au Laboratoire : le plan, trois graphiques, deux panneaux. */
export function Neighborhood({ sim, act, view, selected, panel, aside, onSelect, onPanel }: Props) {
  const expert = useExpert();
  const { init, state } = sim;
  if (!init) return null;
  if (!state) {
    // Avant le premier pas du jeu, il n'y a pas encore d'état : on montre la planification seule.
    return act?.game && sim.game ? (
      <main className="main">
        <div className="stage"><div /><Quarter description={init} state={null} selected={sim.game.house.id} playing={false} glide={sim.glide} onSelect={() => undefined} /></div>
        <GamePanel key={`${sim.game.role}/${sim.game.opponent}`} sim={sim} />
      </main>
    ) : <main className="main waiting" aria-busy="true"><p className="empty">Le quartier se réveille…</p></main>;
  }
  const split = init.other && state.other;
  const live = state.buildings.find((b) => b.id === selected);
  const event = [...sim.events].reverse()[0];
  const open = PANELS.find((p) => p.name === panel);
  return (
    <>
      <main className={split ? "main split-screen" : "main"}>
        <div className="stage">
          {split ? (
            <>
              <Pane title={configName(init.configuration, expert)}><Live glide={sim.glide} state={state}>{(live) => <><Counters state={live} highlight={[]} /><NeighborhoodMap description={init} state={live} selected={selected} playing={sim.playing} onSelect={onSelect} /></>}</Live></Pane>
              <Pane title={configName(init.other!.configuration, expert)}><Live glide={sim.glide} state={state.other!} pick={(all) => all.other}>{(live) => <><Counters state={live} highlight={[]} /><NeighborhoodMap description={init.other!} state={live} selected={null} playing={sim.playing} onSelect={() => undefined} /></>}</Live></Pane>
            </>
          ) : (
            <>
              <Live glide={sim.glide} state={state}>{(live) => <Counters state={live} highlight={act?.kpi ?? []} />}</Live>
              <Quarter description={init} state={state} selected={selected} playing={sim.playing} glide={sim.glide} view={view} onSelect={onSelect} />
            </>
          )}
        </div>
        {act?.game ? (
          <GamePanel key={init.seed} sim={sim} />
        ) : selected && state.card && !split ? (
          <HouseCard card={state.card} description={init} live={live} step={state.step} onClose={() => onSelect(null)} />
        ) : aside ? aside : !split && <Live glide={sim.glide} state={state}>{(live) => <Dashboard description={init} state={live} focus={act?.focus ?? null} />}</Live>}
      </main>

      {open && (
        <section className="drawer" aria-label={open.label}>
          <header><h2>{open.label}</h2><button className="icon" onClick={() => onPanel(null)} aria-label="Fermer le panneau">✕</button></header>
          <div className="drawer-body">
            {panel === "market" && <MarketPanel data={state.market} />}
            {panel === "messages" && <MessagesPanel messages={state.acl} count={state.messages_now} total={state.totals.messages} />}
          </div>
        </section>
      )}

      <footer className="bottom">
        <MapLegend />
        <p className="event" role="status">
          {sim.error ? <span className="alert-text">{sim.error}</span> : sim.status === "coupee" ? <span className="alert-text">Serveur déconnecté : rechargez la page</span> : event ? <><b>{hourLabel(init.labels[event.step])}</b> {event.text}</> : sim.status === "hors-ligne" ? "Démo enregistrée (hors ligne)" : null}
        </p>
        <nav aria-label="Panneaux">
          {PANELS.map((p) => (
            <button key={p.name} className={panel === p.name ? "tab on" : act?.panel === p.name ? "tab hint" : "tab"} aria-expanded={panel === p.name} onClick={() => onPanel(panel === p.name ? null : p.name)}>{p.label}</button>
          ))}
        </nav>
      </footer>
    </>
  );
}

function Pane({ title, children }: { title: string; children: React.ReactNode }) {
  return <div className="pane"><h3>{title}</h3>{children}</div>;
}
