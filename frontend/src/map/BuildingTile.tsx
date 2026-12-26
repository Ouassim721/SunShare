import { memo } from "react";
import { COLOR } from "../theme";
import type { BuildingInfo, BuildingState } from "../types";
import { KindIcon, PanelIcon, PlugIcon } from "./icons";
import { type Point, TILE } from "./layout";

const BALANCE_KW = 0.2; // en dessous, la maison est « à l'équilibre »

export const balanceFill = (net: number) => (net > BALANCE_KW ? COLOR.sunSoft : net < -BALANCE_KW ? COLOR.buySoft : COLOR.surface);

const SHORT: Partial<Record<BuildingInfo["kind"], string>> = { ecole: "École", sante: "Santé", pompe: "Pompe" };

export const shortLabel = (b: BuildingInfo) => SHORT[b.kind] ?? b.label.replace("Maison ", "M").replace("Commerce ", "Com. ");

interface Props {
  info: BuildingInfo;
  state?: BuildingState;
  center: Point;
  dimmed: boolean;
  selected: boolean;
  blackout: boolean;
  bubble?: string;
  hosting?: string; // services communs que cette maison héberge après une panne
  onHover: (id: string | null, tile?: Element) => void;
  onSelect: (id: string) => void;
}

/** Un bâtiment vu de dessus : fond selon son bilan, équipements, et alertes seulement si nécessaire. */
export const BuildingTile = memo(function BuildingTile(p: Props) {
  const { info, state } = p;
  const x = p.center.x - TILE.w / 2;
  const y = p.center.y - TILE.h / 2;
  const threatened = p.blackout && info.vital && state?.vital_ok === false;
  const dark = p.blackout && (state?.unserved ?? 0) > 0.02;
  const cheating = state?.cheater && (state.excluded || (state.reputation ?? 1) < 0.995);
  const border = threatened || cheating ? COLOR.alert : info.priority ? COLOR.solidarity : p.selected ? COLOR.ink : COLOR.border;
  const strong = threatened || cheating || p.selected;
  const name = `${info.label}${info.vital ? ", charge vitale" : ""}${info.priority ? ", foyer modeste" : ""}`;
  return (
    <g
      className="tile"
      opacity={p.dimmed ? 0.3 : 1}
      tabIndex={0}
      role="button"
      aria-label={name}
      onMouseEnter={(e) => p.onHover(info.id, e.currentTarget)}
      onMouseLeave={() => p.onHover(null)}
      onFocus={(e) => p.onHover(info.id, e.currentTarget)}
      onBlur={() => p.onHover(null)}
      onClick={() => p.onSelect(info.id)}
      onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), p.onSelect(info.id))}
    >
      <rect
        x={x} y={y} width={TILE.w} height={TILE.h} rx={11}
        fill={state ? (dark ? COLOR.offTile : balanceFill(state.net)) : COLOR.surface}
        stroke={border} strokeWidth={strong ? 2.5 : info.priority ? 1.8 : 1}
        style={{ transition: "fill 300ms" }}
      />
      <svg x={x + 7} y={y + 7} width={25} height={25} opacity={dark ? 0.45 : 1}>
        <KindIcon kind={info.kind} size={25} />
      </svg>
      <text x={x + 9} y={y + 47} className="tile-name">{shortLabel(info)}</text>
      {info.pv_kwp > 0 && <PanelIcon x={x + TILE.w - 26} y={y + 8} producing={(state?.pv ?? 0) > 0.05} />}
      {state && state.lost > 0.05 && (
        <path d={`M${x + TILE.w - 30} ${y + 23} l26 -19`} stroke={COLOR.ink} strokeWidth={1.8} strokeLinecap="round">
          <title>Soleil perdu</title>
        </path>
      )}
      {info.car && <PlugIcon x={x + TILE.w - 22} y={y + 25} active={!!state?.car_on} />}
      {info.vital && (
        <g transform={`translate(${x + 36} ${y + 13})`}>
          <path d="M6 1v10M1 6h10" stroke={threatened ? COLOR.alert : COLOR.ink} strokeWidth={3} strokeLinecap="round" />
        </g>
      )}
      {state?.soc !== undefined && info.battery_kwh > 0 && (
        <g>
          <rect x={x + 9} y={y + TILE.h - 9} width={TILE.w - 18} height={4} rx={2} fill={COLOR.batterySoft} />
          <rect x={x + 9} y={y + TILE.h - 9} width={(TILE.w - 18) * state.soc} height={4} rx={2} fill={COLOR.battery} style={{ transition: "width 250ms" }} />
        </g>
      )}
      {cheating && <Chip x={p.center.x} y={y} text={state?.excluded ? "écartée" : "triche"} color={COLOR.alertCell} />}
      {threatened && !cheating && <Chip x={p.center.x} y={y} text="sans courant" color={COLOR.alertCell} />}
      {p.hosting && !cheating && !threatened && <Chip x={p.center.x} y={y} text={`héberge : ${p.hosting}`} color={COLOR.ink} />}
      {p.bubble && !p.hosting && !cheating && !threatened && <Chip x={p.center.x} y={y} text={p.bubble} color={COLOR.ink} />}
    </g>
  );
});

/** Petite étiquette posée sur un bâtiment (message en cours, alerte). */
export function Chip({ x, y, text, color }: { x: number; y: number; text: string; color: string }) {
  const width = text.length * 6.3 + 14;
  return (
    <g transform={`translate(${x - width / 2} ${y - 13})`} pointerEvents="none">
      <rect width={width} height={17} rx={8.5} fill={color} stroke={COLOR.surface} strokeWidth={1.5} />
      <text x={width / 2} y={12} textAnchor="middle" className="chip">{text}</text>
    </g>
  );
}
