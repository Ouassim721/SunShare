import { useCallback, useEffect, useRef, useState } from "react";
import { Live } from "./api/glide";
import { useRest, useSimulation } from "./api/useSimulation";
import { BilanDialog } from "./components/BilanDialog";
import { PlayerBar } from "./components/PlayerBar";
import { StoryStrip } from "./components/StoryStrip";
import { type Entry, LexiconContext } from "./components/Term";
import { TopBar } from "./components/TopBar";
import { Dashboard } from "./charts/Dashboard";
import { ControlsPanel } from "./panels/ControlsPanel";
import type { Cause } from "./evidence";
import { go, useRoute } from "./route";
import { LevelContext, LEVELS, useStored, useTheme } from "./settings";
import { Concepts } from "./spaces/Concepts";
import { Neighborhood } from "./spaces/Neighborhood";
import { Proofs } from "./spaces/Proofs";
import { COLOR } from "./theme";
import type { Act, PanelName, Story } from "./types";
import { ActivityBar } from "./tutorial/ActivityBar";
import { type Activity, type Launch, succeeded, type TutorialData } from "./tutorial/data";
import { Tour } from "./tutorial/Tour";
import { TutorialDialog } from "./tutorial/TutorialDialog";
import { configName } from "./words";

const NO_ENTRY: Entry[] = [];

/** L'application : quatre espaces, une seule simulation. Changer d'espace, de niveau ou de thème ne la relance pas. */
export function App() {
  const sim = useSimulation();
  const story = useRest<Story>("story");
  const lexicon = useRest<Entry[]>("lexicon") ?? NO_ENTRY;
  const route = useRoute();
  const [theme, setTheme] = useTheme();
  const [level, setLevel] = useStored("sunshare-niveau", LEVELS, "simple");
  const [presenting, setPresenting] = useState(false);
  const { init, state, send } = sim;
  const [act, setAct] = useState<Act | null>(null); // dernier acte joué
  const [free, setFree] = useState(false); // la journée en cours vient du Laboratoire
  const [variant, setVariant] = useState(0);
  const [moment, setMoment] = useState(-1);
  const [panel, setPanel] = useState<PanelName | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [speed, setSpeed] = useState(4);
  const [bilan, setBilan] = useState(false);
  const [side, setSide] = useState<"settings" | "charts">("settings");
  const tutorial = useRest<TutorialData>("tutorial");
  const [learning, setLearning] = useState(false); // fenêtre du tutoriel
  const [touring, setTouring] = useState(false); // visite guidée
  const [activity, setActivity] = useState<Activity | null>(null); // expérience ou mission en cours
  const [won, setWon] = useState<string[]>([]);
  const [seen, setSeen] = useStored("sunshare-tutoriel", ["non", "oui"] as const, "non");
  const telling = route.space === "histoire";
  const started = useRef(false);
  const wasTelling = useRef(telling);
  const before = useRef(init); // journée affichée avant la mission : elle ne peut pas la valider
  const onMap = telling || route.space === "laboratoire";
  const ready = sim.status === "direct" || sim.status === "hors-ligne";

  const startAct = useCallback(
    (next: Act, choice = 0) => {
      if (!story) return;
      setAct(next);
      setFree(false);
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

  // Au chargement, l'acte 1 ; en revenant du Laboratoire, l'acte que l'on avait quitté.
  useEffect(() => {
    const back = telling && !wasTelling.current; // un vrai retour, pas une journée lancée depuis l'Histoire
    wasTelling.current = telling;
    if (!story || !ready) return;
    if (!started.current) {
      started.current = true;
      startAct(story.acts[0]);
    } else if (back && free) startAct(act ?? story.acts[0]);
  }, [act, free, ready, startAct, story, telling]);

  // Hors du quartier, rien ne tourne en arrière-plan.
  useEffect(() => {
    if (!onMap && sim.playing) send({ cmd: "pause" });
  }, [onMap, send, sim.playing]);

  useEffect(() => {
    send({ cmd: "panels", names: panel ? [panel] : [] });
  }, [panel, send]);

  useEffect(() => {
    document.documentElement.toggleAttribute("data-presentation", presenting);
  }, [presenting]);

  const toggle = useCallback(() => send({ cmd: sim.playing ? "pause" : "play" }), [send, sim.playing]);
  const step = useCallback(() => send({ cmd: "step" }), [send]);
  const select = (house: string | null) => {
    const next = house === selected ? null : house;
    setSelected(next);
    send({ cmd: "select", house: next });
  };
  /** Lance une journée dans le Laboratoire : preuve, expérience ou mission. */
  const launch = (day: Launch) => {
    setFree(true);
    setSelected(null);
    setPanel(null);
    setSide("settings");
    send({ cmd: "start", configuration: day.configuration, scenario: day.scenario, seed: 1, reference: "C1", compare: day.compare ?? null, overrides: day.overrides ?? {}, alone: day.seul ?? false });
    go("laboratoire");
  };
  /** « Voir dans le quartier » : la preuve, rejouée côte à côte. */
  const show = (cause: Cause) => {
    setActivity(null);
    launch({ configuration: "C6", scenario: cause.scenario, overrides: cause.reglages, compare: cause.comparer });
  };
  const undertake = (next: Activity) => {
    before.current = init;
    setLearning(false);
    setActivity(next);
    if (next.item.lance) launch(next.item.lance);
    else if (next.kind === "mission" && next.item.acte && story) {
      go("histoire");
      startAct(story.acts[next.item.acte - 1]);
    }
  };
  const openTutorial = () => {
    setSeen("oui");
    setLearning(true);
  };
  const changeSpeed = (value: number) => {
    setSpeed(value);
    send({ cmd: "speed", value });
  };

  // Raccourcis pour la soutenance : espace = lecture, flèches = moments, N = acte suivant, S = un pas, P = présentation.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement;
      if (e.ctrlKey || e.metaKey || e.altKey || target.closest("input, select")) return;
      const key = e.key.toLowerCase();
      if (key === "p") setPresenting((on) => !on);
      else if (key === "t") openTutorial();
      else if (e.key === "Escape") {
        setPanel(null);
        setBilan(false);
        setLearning(false);
        setPresenting(false);
      } else if (!onMap) return;
      else if (e.key === " ") {
        if (target.closest("button, a, [role=button]")) return;
        e.preventDefault();
        toggle();
      } else if (key === "s") step();
      else if (!telling || !act) return;
      else if (e.key === "ArrowRight") goMoment(Math.min(moment + 1, act.moments.length - 1));
      else if (e.key === "ArrowLeft") goMoment(Math.max(moment - 1, 0));
      else if (key === "n" && story && act.number < story.acts.length) startAct(story.acts[act.number]);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  // Une mission est validée par l'état mesuré de la simulation, et le reste ensuite.
  const facts = { ...state?.facts, partie_gagnee: sim.gameResult ? Number(sim.gameResult.winner === "vous") : 0 };
  const mission = activity?.kind === "mission" ? activity.item : null;
  const success = !!mission && (won.includes(mission.cle) || (init !== before.current && succeeded(mission, facts)));
  useEffect(() => {
    if (mission && success && !won.includes(mission.cle)) setWon([...won, mission.cle]);
  }, [mission, success, won]);

  if (!init) return <Splash status={sim.status} error={sim.error} />;
  const player = <PlayerBar sim={sim} speed={speed} locked={!!act?.game && !free} onSpeed={changeSpeed} />;
  const expert = level === "expert";
  const shown = telling ? act : null;
  const settings = (
    <aside className="house-card" aria-label="Réglages">
      <ControlsPanel key={init.request?.configuration + init.request?.scenario} sim={sim} onStart={() => { setFree(true); setSelected(null); }} />
    </aside>
  );

  return (
    <LevelContext value={level}>
      <LexiconContext value={lexicon}>
        <div className={onMap ? "app" : "app reading-page"}>
          <TopBar space={route.space} theme={theme} level={level} presenting={presenting} onTheme={setTheme} onLevel={setLevel} onPresent={() => setPresenting(!presenting)}
            invite={seen === "non" && !touring} onTutorial={openTutorial} onDismiss={() => setSeen("oui")} />
          {telling && act && story && (
            <StoryStrip acts={story.acts} act={act} bilan={bilan} variant={variant} moment={moment} player={player}
              onAct={(next, choice) => { if (activity?.item.lance || !next.game) setActivity(null); startAct(next, choice); }} onMoment={goMoment} onBilan={() => setBilan(true)} />
          )}
          {route.space === "laboratoire" && (
            <section className="story lab" aria-label="Laboratoire">
              <div className="story-line">
                <div className="segmented" role="group" aria-label="Colonne de droite">
                  <button className={side === "settings" ? "on" : ""} aria-pressed={side === "settings"} onClick={() => { setSide("settings"); if (selected) select(null); }}>Réglages</button>
                  <button className={side === "charts" ? "on" : ""} aria-pressed={side === "charts"} disabled={!!init.other} title={init.other ? "Pas de courbes en écran partagé : les deux quartiers prennent la place" : ""} onClick={() => { setSide("charts"); if (selected) select(null); }}>Courbes</button>
                </div>
                <h2>{init.scenario.title} <small>{configName(init.configuration, expert)}{init.other && ` et ${configName(init.other.configuration, expert)}`}</small></h2>
                {player}
              </div>
              {activity?.item.lance && <ActivityBar key={activity.item.cle} activity={activity} success={success} onTutorial={openTutorial} onClose={() => setActivity(null)} />}
            </section>
          )}
          {onMap && (
            <Neighborhood sim={sim} act={shown} view={shown?.moments[moment]?.vue} selected={selected} panel={panel} onSelect={select} onPanel={setPanel}
              aside={telling ? undefined : side === "settings" || !state || init.other ? settings : <Live glide={sim.glide} state={state}>{(live) => <Dashboard description={init} state={live} focus={null} />}</Live>} />
          )}
          {route.space === "preuves" && <Proofs live={sim.status === "direct"} onShow={show} />}
          {route.space === "concepts" && <Concepts topic={route.topic} problems={act?.problems ?? []} />}
          {telling && mission && !mission.lance && success && <div className="toast"><ActivityBar activity={activity!} success onTutorial={openTutorial} onClose={() => setActivity(null)} /></div>}
          {learning && (
            <TutorialDialog live={sim.status === "direct"} won={won} onClose={() => setLearning(false)}
              onTour={() => { setLearning(false); if (sim.playing) send({ cmd: "pause" }); setTouring(true); }}
              onExperiment={(item) => undertake({ kind: "experience", item })} onMission={(item) => { setWon(won.filter((w) => w !== item.cle)); undertake({ kind: "mission", item }); }} />
          )}
          {touring && tutorial && <Tour steps={tutorial.visite} onQuit={() => { setTouring(false); go("histoire"); }} />}
          {bilan && telling && <BilanDialog onClose={() => setBilan(false)} />}
        </div>
      </LexiconContext>
    </LevelContext>
  );
}

function Splash({ status, error }: { status: string; error: string | null }) {
  return (
    <div className="splash" role="status">
      <svg width="56" height="56" viewBox="0 0 32 32" aria-hidden><circle cx="16" cy="16" r="9" fill={COLOR.solar} stroke={COLOR.solarEdge} /></svg>
      <h1>SunShare</h1>
      <p>{error ?? (status === "coupee" ? "Le serveur ne répond pas. Lancez « make demo », puis rechargez la page." : "Le quartier se réveille…")}</p>
    </div>
  );
}
