import { Component, lazy, type ReactNode, Suspense, useCallback, useEffect, useState } from "react";
import { type Glide, Live } from "../api/glide";
import { HouseTip, NeighborhoodMap } from "../map/NeighborhoodMap";
import { useExpert, useStored } from "../settings";
import type { Description, State } from "../types";
import { said } from "../words";
import type { View } from "./Scene";

const Scene = lazy(() => import("./Scene")); // la 3D n'est chargée qu'à la demande

const VIEWS: { id: View; label: string }[] = [
  { id: "ensemble", label: "Ensemble" }, { id: "rue", label: "Rue" }, { id: "transformateur", label: "Transformateur" }, { id: "sante", label: "Santé" },
];
const SERVICE: Record<string, string> = { marche: "carnet", transformateur: "transfo", solidarite: "guichet" };

let webgl: boolean | undefined;
/** La 3D demande WebGL 2 ; sans lui, le plan 2D reste complet. */
function canDraw() {
  if (webgl === undefined) {
    const context = document.createElement("canvas").getContext("webgl2");
    webgl = !!context;
    context?.getExtension("WEBGL_lose_context")?.loseContext();
  }
  return webgl;
}

/** Une 3D qui échoue ne doit jamais bloquer la démonstration : on revient au plan. */
class Fallback extends Component<{ children: ReactNode; instead: ReactNode }, { broken: boolean }> {
  state = { broken: false };
  static getDerivedStateFromError() { return { broken: true }; }
  render() { return this.state.broken ? this.props.instead : this.props.children; }
}

interface Props {
  description: Description;
  state: State | null;
  selected: string | null;
  playing: boolean;
  glide: Glide;
  view?: View; // cadrage du moment choisi dans l'histoire
  onSelect: (id: string | null) => void;
}

/** Le quartier en plan ou en 3D, au choix. Le choix est gardé d'une visite à l'autre. */
export function Quarter(props: Props) {
  const expert = useExpert();
  const { state, description } = props;
  const [mode, setMode] = useStored("sunshare-vue", ["2d", "3d"] as const, "2d");
  const [view, setView] = useState<View>(props.view ?? "ensemble");
  useEffect(() => setView(props.view ?? "ensemble"), [props.view]);
  const deep = mode === "3d" && canDraw();
  const plan = state ? <Live glide={props.glide} state={state}>{(live) => <NeighborhoodMap {...props} state={live} />}</Live> : <NeighborhoodMap {...props} />;
  const [hover, setHover] = useState<{ id: string; x: number; y: number } | null>(null);
  const point = useCallback((id: string | null, x: number, y: number) => setHover(id ? { id, x, y } : null), []);
  const pointed = hover && { info: description.buildings.find((b) => b.id === hover.id), state: state?.buildings.find((b) => b.id === hover.id) };
  const chips: Record<string, { text: string; alert: boolean }> = {};
  const word = (bubble: string) => (expert ? bubble : said(bubble));
  Object.entries(state?.bubbles ?? {}).forEach(([id, b]) => { chips[id] = { text: word(b), alert: false }; });
  Object.entries(state?.hosts ?? {}).forEach(([role, id]) => { chips[id] = { text: `héberge : ${SERVICE[role]}`, alert: false }; });
  state?.buildings.forEach((b) => {
    if (b.cheater && (b.excluded || (b.reputation ?? 1) < 0.995)) chips[b.id] = { text: b.excluded ? "écartée" : "triche", alert: true };
    if (!state.grid && b.vital_ok === false && description.buildings.find((i) => i.id === b.id)?.vital) chips[b.id] = { text: "sans courant", alert: true };
  });
  return (
    <div className="quarter">
      {deep ? (
        <Fallback instead={plan}>
          <Suspense fallback={<p className="empty">Chargement de la 3D…</p>}><Scene {...props} view={view} chips={chips} onHover={point} /></Suspense>
          {hover && pointed?.info && pointed.state && <HouseTip info={pointed.info} state={pointed.state} at={{ left: hover.x + 18, top: hover.y + 14 }} />}
          <p className="scene-note">Ombres visuelles : la production ne compte pas l'ombre d'un bâtiment sur un autre.</p>
        </Fallback>
      ) : plan}
      <div className="view-tools">
        {deep && <div className="segmented" role="group" aria-label="Point de vue">{VIEWS.map((v) => <button key={v.id} className={v.id === view ? "on" : ""} aria-pressed={v.id === view} onClick={() => setView(v.id)}>{v.label}</button>)}</div>}
        <div className="segmented" role="group" aria-label="Plan ou 3D">
          <button className={deep ? "" : "on"} aria-pressed={!deep} onClick={() => setMode("2d")}>2D</button>
          <button className={deep ? "on" : ""} aria-pressed={deep} disabled={!canDraw()} title={canDraw() ? "" : "Ce navigateur n'a pas WebGL 2"} onClick={() => setMode("3d")}>3D</button>
        </div>
      </div>
    </div>
  );
}
