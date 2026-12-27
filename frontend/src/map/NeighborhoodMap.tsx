import { useCallback, useMemo, useRef, useState } from "react";
import { COLOR, FLOW, fr } from "../theme";
import { useExpert } from "../settings";
import type { BuildingInfo, BuildingState, Description, State } from "../types";
import { said } from "../words";
import { BuildingTile } from "./BuildingTile";
import { CentralServer, CommunityBattery, NationalGrid, Transformer } from "./Equipment";
import { computeLayout, lengthOf, pathOf, routesOf, segmentsOf, strokeFor, widthFor } from "./layout";

const MAX_MOVING = 16; // seuls les flux les plus forts portent un point mobile : l'écran reste calme
const SERVICE: Record<string, string> = { marche: "carnet", transformateur: "transfo", solidarite: "guichet" };
const DOT_SPEED = 70; // unités du plan par seconde

interface Props {
  description: Description;
  state: State | null;
  selected: string | null;
  playing: boolean;
  onSelect: (id: string | null) => void;
}

/** Le quartier vu de dessus. Survoler une maison isole ses échanges ; cliquer ouvre sa fiche. */
export function NeighborhoodMap({ description, state, selected, playing, onSelect }: Props) {
  const expert = useExpert();
  const word = (bubble?: string) => (bubble && !expert ? said(bubble) : bubble);
  const [hovered, setHovered] = useState<string | null>(null);
  const [tipAt, setTipAt] = useState({ left: 0, top: 0 });
  const frame = useRef<HTMLDivElement>(null);
  const hover = useCallback((id: string | null, tile?: Element) => {
    setHovered(id);
    if (!tile || !frame.current) return;
    // L'infobulle se place à côté de la maison survolée, du côté où il reste de la place.
    const box = frame.current.getBoundingClientRect();
    const at = tile.getBoundingClientRect();
    const right = at.right - box.left + 8;
    setTipAt({ left: right + 165 < box.width ? right : at.left - box.left - 168, top: Math.min(at.top - box.top, box.height - 120) });
  }, []);
  const layout = useMemo(() => computeLayout(description.buildings, description.columns), [description]);
  const focus = hovered;
  const routes = useMemo(() => (state ? routesOf(layout, state) : []), [layout, state]);
  const shown = focus ? routes.filter((r) => r.ends.includes(focus)) : routes;
  const segments = segmentsOf(layout, shown);
  // Choix refait à chaque pas mesuré, pas à chaque image : un point ne saute pas d'un flux à l'autre.
  const strongest = useMemo(() => new Set([...routes].sort((a, b) => b.kw - a.kw).slice(0, MAX_MOVING).map((r) => r.key)), [layout, state?.step]);
  const moving = focus ? shown.slice(0, MAX_MOVING) : shown.filter((r) => strongest.has(r.key));
  const partners = new Set(shown.flatMap((r) => r.ends));
  const byId = new Map(state?.buildings.map((b) => [b.id, b]));
  const hoveredInfo = description.buildings.find((b) => b.id === hovered);
  const hoveredState = hovered ? byId.get(hovered) : undefined;
  const right = layout.width - 10;

  return (
    <div className="map" ref={frame}>
      <svg viewBox={`0 0 ${layout.width} ${layout.height}`} preserveAspectRatio="xMidYMid meet" role="group" aria-label="Plan du quartier">
        {/* Les rues et le câble principal : le support discret des flux */}
        {layout.streets.map((y) => (
          <rect key={y} x={layout.trunkX - 18} y={y - 20} width={right - layout.trunkX + 18} height={40} rx={20} fill={COLOR.street} />
        ))}
        <rect x={layout.trunkX - 18} y={Math.min(layout.streets[0], layout.transformer.y) - 20} width={36} rx={18}
          height={Math.max(layout.streets[layout.streets.length - 1], description.community_battery ? layout.battery.y : 0) - Math.min(layout.streets[0], layout.transformer.y) + 40} fill={COLOR.street} />
        {[layout.transformer.y, ...(description.community_battery ? [layout.battery.y] : [])].map((y) => (
          <rect key={y} x={layout.transformer.x + 50} y={y - 12} width={layout.trunkX - layout.transformer.x - 50} height={24} fill={COLOR.street} />
        ))}
        {segments.map((s) => (
          <line key={s.key} x1={s.a.x} y1={s.a.y} x2={s.b.x} y2={s.b.y} stroke={FLOW[s.kind].color} strokeOpacity={0.5} strokeWidth={widthFor(s.kw)} strokeLinecap="round" />
        ))}
        <g className={playing || focus ? "dots" : "dots still"}>
          {moving.map((r) => (
            <circle key={r.key} r={3.4 + strokeFor(r.kw) / 4} fill={FLOW[r.kind].color} stroke={COLOR.surface} strokeWidth={1.2}>
              <animateMotion dur={`${Math.max(2, lengthOf(r.points) / DOT_SPEED)}s`} repeatCount="indefinite" path={pathOf(r.points)} />
            </circle>
          ))}
        </g>
        <NationalGrid layout={layout} state={state} />
        <Transformer layout={layout} capacity={description.capacity_kw} state={state} bubble={word(state?.bubbles.transformateur)} />
        <CommunityBattery layout={layout} description={description} state={state} />
        <CentralServer layout={layout} state={state} />
        {description.buildings.map((b) => (
          <BuildingTile
            key={b.id} info={b} state={byId.get(b.id)} center={layout.house.get(b.id)!.center}
            dimmed={focus !== null && focus !== b.id && !partners.has(b.id)}
            selected={selected === b.id} blackout={state?.grid === false} bubble={word(state?.bubbles[b.id])} hosting={Object.entries(state?.hosts ?? {}).filter(([, id]) => id === b.id).map(([role]) => SERVICE[role]).join(", ")}
            onHover={hover} onSelect={onSelect}
          />
        ))}
      </svg>
      {hoveredInfo && hoveredState && <HouseTip info={hoveredInfo} state={hoveredState} at={tipAt} />}
    </div>
  );
}

/** Infobulle d'un bâtiment survolé, la même en 2D et en 3D. */
export function HouseTip({ info, state, at }: { info: BuildingInfo; state: BuildingState; at: { left: number; top: number } }) {
  return (
    <div className="map-tip" role="status" style={at}>
      <strong>{info.label}</strong>
      <span><i className="solar-key" style={{ background: COLOR.solar }} />produit {fr(state.pv)} kW</span>
      <span><i style={{ background: COLOR.ink }} />consomme {fr(state.load)} kW</span>
      {state.soc !== undefined && info.battery_kwh > 0 && <span><i style={{ background: COLOR.battery }} />batterie {fr(state.soc * 100, 0)} %</span>}
      {state.lost > 0.05 && <span className="alert-text">perd {fr(state.lost)} kW</span>}
      <em>Cliquez pour la fiche</em>
    </div>
  );
}

/** Légende permanente : chaque couleur n'a qu'un seul sens. */
export function MapLegend() {
  const items: [string, string][] = [
    [COLOR.solar, "Solaire"],
    [COLOR.p2p, "Entre voisins"],
    [COLOR.battery, "Batterie"],
    [COLOR.grid, "Réseau"],
    [COLOR.solidarity, "Solidaire"],
    [COLOR.alert, "Alerte"],
  ];
  return (
    <div className="legend" aria-label="Légende">
      {items.map(([color, label]) => (
        <span key={label}><i className={color === COLOR.solar ? "solar-key" : ""} style={{ background: color }} />{label}</span>
      ))}
      <span className="sep" />
      <span><b style={{ background: COLOR.sunSoft }} />produit plus qu'elle ne consomme</span>
      <span><b style={{ background: COLOR.buySoft }} />achète</span>
      <span><b style={{ background: COLOR.surface, borderColor: COLOR.solidarity }} />foyer modeste</span>
      <span><svg width="11" height="11" aria-hidden><path d="M5.5 1v9M1 5.5h9" stroke={COLOR.ink} strokeWidth="2.6" strokeLinecap="round" /></svg>besoin vital</span>
    </div>
  );
}
