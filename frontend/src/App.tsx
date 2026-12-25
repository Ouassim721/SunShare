import { useCallback, useEffect, useRef, useState } from "react";
import { useRest, useSimulation } from "./api/useSimulation";
import { Dashboard } from "./charts/Dashboard";
import { BilanDialog } from "./components/BilanDialog";
import { Counters } from "./components/Counters";
import { DayArc } from "./components/DayArc";
import { GamePanel } from "./components/GamePanel";
import { HouseCard } from "./components/HouseCard";
import { StoryStrip } from "./components/StoryStrip";
import { MapLegend, NeighborhoodMap } from "./map/NeighborhoodMap";
import { ChainPanel } from "./panels/ChainPanel";
import { ControlsPanel } from "./panels/ControlsPanel";
import { FederatedPanel } from "./panels/FederatedPanel";
import { MarketPanel } from "./panels/MarketPanel";
import { MessagesPanel } from "./panels/MessagesPanel";
import { PolicyPanel } from "./panels/PolicyPanel";
import type { Act, PanelName, Story } from "./types";

const SPEEDS = [
  { value: 1 / 15, label: "1 min/s" },
  { value: 1, label: "15 min/s" },
  { value: 2, label: "30 min/s" },
  { value: 4, label: "1 h/s" },
];
const PANELS: { name: PanelName; label: string }[] = [
  { name: "market", label: "Marché" },
  { name: "messages", label: "Messages" },
  { name: "federated", label: "Apprentissage fédéré" },
  { name: "policy", label: "Politique de batterie" },
  { name: "chain", label: "Chaîne des problèmes" },
  { name: "controls", label: "Contrôles" },
];

export function App() {
  const sim = useSimulation();
  const story = useRest<Story>("story");
  const { init, state, send } = sim;
  const [act, setAct] = useState<Act | null>(null); // null : mode libre
  const [variant, setVariant] = useState(0);
  const [moment, setMoment] = useState(-1);
  const [panel, setPanel] = useState<PanelName | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [speed, setSpeed] = useState(4);
  const [bilan, setBilan] = useState(false);
  const started = useRef(false);

  const startAct = useCallback(
    (next: Act, choice = 0) => {
      if (!story) return;
      setAct(next);
      setVariant(choice);
      setMoment(-1);
      setSelected(null);
      setBilan(false);
      setPanel(null);
      if (next.game) {
        send({ cmd: "speed", value: 8 });
        send({ cmd: "game" });
        return;
      }
      const chosen = next.variants?.[choice] ?? next;
      send({ cmd: "speed", value: speed });
      send({
        cmd: "start", configuration: chosen.configuration, scenario: next.scenario ?? story.scenario, seed: story.seed,
        reference: next.reference, overrides: chosen.overrides ?? {},
      });
    },
    [send, speed, story],
  );

  const goMoment = useCallback(
    (index: number) => {
      const m = act?.moments[index];
      if (!m) return;
      setMoment(index);
      // Vers l'avant, on joue la journée jusqu'au moment choisi : le public voit les compteurs bouger.
      if (m.event) send({ cmd: "goto", event: m.event });
      else send({ cmd: "play", until: m.hour });
    },
    [act, send],
  );

  // Au chargement : le mode Histoire commence par l'acte 1.
  useEffect(() => {
    if (started.current || !story || (sim.status !== "direct" && sim.status !== "hors-ligne")) return;
    started.current = true;
    startAct(story.acts[0]);
  }, [sim.status, startAct, story]);

  useEffect(() => {
    send({ cmd: "panels", names: panel ? [panel] : [] });
  }, [panel, send]);

  const toggle = useCallback(() => send({ cmd: sim.playing ? "pause" : "play" }), [send, sim.playing]);
  const step = useCallback(() => send({ cmd: "step" }), [send]);
  const select = (house: string | null) => {
    const next = house === selected ? null : house;
    setSelected(next);
    send({ cmd: "select", house: next });
  };

  // Raccourcis pour la soutenance : espace = lecture, flèches = moments, N = acte suivant, S = un pas.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest("input, select, button, textarea, [role=button]") && e.key === " ") return;
      if ((e.target as HTMLElement).closest("input, select")) return;
      if (e.key === " ") {
        e.preventDefault();
        toggle();
      } else if (e.key === "ArrowRight" && act) goMoment(Math.min(moment + 1, act.moments.length - 1));
      else if (e.key === "ArrowLeft" && act) goMoment(Math.max(moment - 1, 0));
      else if (e.key.toLowerCase() === "n" && act && story && act.number < story.acts.length) startAct(story.acts[act.number]);
      else if (e.key.toLowerCase() === "s") step();
      else if (e.key === "Escape") {
        setPanel(null);
        setBilan(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [act, goMoment, moment, startAct, step, story, toggle]);

  if (!init || !state) {
    if (act?.game && sim.game && init) return <GameShell sim={sim} onRestart={() => startAct(act)} onLeave={() => story && startAct(story.acts[0])} />;
    return <Splash status={sim.status} error={sim.error} />;
  }
  const live = state.buildings.find((b) => b.id === selected);
  const split = init.other && state.other;
  const event = [...sim.events].reverse()[0];

  return (
    <div className="app">
      <header className="top">
        <h1>SunShare <small>{init.city} · {init.configuration.code} — {init.configuration.title}</small></h1>
        <DayArc description={init} state={state} onGoto={(hour) => send({ cmd: "goto", hour })} />
        <div className="player" role="group" aria-label="Lecture">
          <button className="play" onClick={toggle} disabled={sim.finished || !!act?.game} aria-label={sim.playing ? "Pause" : "Lecture"}>{sim.playing ? "❚❚" : "▶"}</button>
          <button onClick={step} disabled={sim.finished || !!act?.game} title="Avancer de 15 minutes">+15 min</button>
          <select value={speed} aria-label="Vitesse" onChange={(e) => { setSpeed(Number(e.target.value)); send({ cmd: "speed", value: Number(e.target.value) }); }}>
            {SPEEDS.map((s) => <option key={s.label} value={s.value}>{s.label}</option>)}
          </select>
        </div>
      </header>

      {act && story ? (
        <StoryStrip acts={story.acts} act={act} bilan={bilan} variant={variant} moment={moment} onAct={startAct}
          onMoment={goMoment} onBilan={() => setBilan(true)} onLeave={() => { setAct(null); setPanel("controls"); }} />
      ) : (
        <section className="story free">
          <div className="story-text"><h2>Mode libre <small>{init.scenario.title}</small></h2></div>
          <button className="link" onClick={() => story && startAct(story.acts[0])}>Revenir au mode Histoire</button>
        </section>
      )}

      <main className={split ? "main split-screen" : "main"}>
        <div className="stage">
          {split ? (
            <>
              <SplitPane title={`${init.configuration.code} — ${init.configuration.title}`}><Counters state={state} highlight={[]} /><NeighborhoodMap description={init} state={state} selected={selected} playing={sim.playing} onSelect={select} /></SplitPane>
              <SplitPane title={`${init.other!.configuration.code} — ${init.other!.configuration.title}`}><Counters state={state.other!} highlight={[]} /><NeighborhoodMap description={init.other!} state={state.other!} selected={null} playing={sim.playing} onSelect={() => undefined} /></SplitPane>
            </>
          ) : (
            <>
              <Counters state={state} highlight={act?.kpi ?? []} />
              <NeighborhoodMap description={init} state={state} selected={selected} playing={sim.playing} onSelect={select} />
            </>
          )}
          <MapLegend />
        </div>
        {!split && (act?.game ? (
          <GamePanel key={init.seed} sim={sim} onRestart={() => startAct(act)} />
        ) : selected && state.card ? (
          <HouseCard card={state.card} description={init} live={live} step={state.step} onClose={() => select(null)} />
        ) : (
          <Dashboard description={init} state={state} focus={act?.focus ?? null} />
        ))}
      </main>

      {panel && (
        <section className="drawer" aria-label={PANELS.find((p) => p.name === panel)?.label}>
          <header><h2>{PANELS.find((p) => p.name === panel)?.label}</h2><button className="icon" onClick={() => setPanel(null)} aria-label="Fermer le panneau">✕</button></header>
          <div className="drawer-body">
            {panel === "market" && <MarketPanel data={state.market} />}
            {panel === "messages" && <MessagesPanel messages={state.acl} count={state.messages_now} total={state.totals.messages} />}
            {panel === "federated" && <FederatedPanel />}
            {panel === "policy" && <PolicyPanel />}
            {panel === "chain" && <ChainPanel current={act?.problems ?? []} />}
            {panel === "controls" && <ControlsPanel key={init.request.configuration + init.request.scenario} sim={sim} onStart={() => { setAct(null); setPanel(null); }} />}
          </div>
        </section>
      )}

      <footer className="bottom">
        <nav aria-label="Panneaux">
          {PANELS.map((p) => (
            <button key={p.name} className={panel === p.name ? "tab on" : act?.panel === p.name ? "tab hint" : "tab"} aria-expanded={panel === p.name} onClick={() => setPanel(panel === p.name ? null : p.name)}>{p.label}</button>
          ))}
        </nav>
        <p className="event" role="status">
          {sim.error ? <span className="alert-text">{sim.error}</span> : sim.status === "coupee" ? <span className="alert-text">Serveur déconnecté : rechargez la page</span> : event ? <><b>{init.labels[event.step]}</b> {event.text}</> : sim.status === "hors-ligne" ? "Démo enregistrée (hors ligne)" : null}
        </p>
      </footer>
      {bilan && <BilanDialog onClose={() => setBilan(false)} />}
    </div>
  );
}

/** Avant le premier pas du jeu, il n'y a pas encore d'état : on montre la planification seule. */
function GameShell({ sim, onRestart, onLeave }: { sim: ReturnType<typeof useSimulation>; onRestart: () => void; onLeave: () => void }) {
  return (
    <div className="app game-shell">
      <header className="top"><h1>SunShare <small>Acte 8. À vous, Monsieur</small></h1><button className="link" onClick={onLeave}>Revenir à l'acte 1</button></header>
      <main className="main"><div className="stage"><NeighborhoodMap description={sim.init!} state={null} selected={sim.game!.house.id} playing={false} onSelect={() => undefined} /><MapLegend /></div><GamePanel sim={sim} onRestart={onRestart} /></main>
    </div>
  );
}

function SplitPane({ title, children }: { title: string; children: React.ReactNode }) {
  return <div className="pane"><h3>{title}</h3>{children}</div>;
}

function Splash({ status, error }: { status: string; error: string | null }) {
  return (
    <div className="splash">
      <svg width="56" height="56" viewBox="0 0 32 32" aria-hidden><circle cx="16" cy="16" r="9" fill="#eda100" /></svg>
      <h1>SunShare</h1>
      <p>{error ?? (status === "coupee" ? "Le serveur ne répond pas. Lancez « make demo », puis rechargez la page." : "Le quartier se réveille…")}</p>
    </div>
  );
}
