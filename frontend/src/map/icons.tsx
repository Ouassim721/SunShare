import { COLOR } from "../theme";
import type { BuildingInfo } from "../types";

// Icônes minimalistes dessinées sur une grille de 24 x 24, trait de 1,6 px.
const PATHS: Record<BuildingInfo["kind"], string> = {
  maison: "M4 11.5 12 5l8 6.5M6 10.5V19h12v-8.5M10.5 19v-4.5h3V19",
  commerce: "M4 9.5 5.5 5h13L20 9.5M4 9.5h16M4 9.5a2.7 2.7 0 0 0 5.3 0 2.7 2.7 0 0 0 5.4 0 2.7 2.7 0 0 0 5.3 0M6 12.5V19h12v-6.5",
  ecole: "M3 9.5 12 5l9 4.5-9 4.5zM7 11.7V16c2 2 8 2 10 0v-4.3M21 9.5V15",
  sante: "M5 5h14v14H5zM12 8.5v7M8.5 12h7",
  pompe: "M12 4.5c3.4 4 5 6.6 5 9a5 5 0 0 1-10 0c0-2.4 1.6-5 5-9z",
};

export function KindIcon({ kind, size = 24, color = COLOR.ink }: { kind: BuildingInfo["kind"]; size?: number; color?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d={PATHS[kind]} />
    </svg>
  );
}

/** Panneau solaire : jaune quand il produit, contour gris sinon. */
export function PanelIcon({ x, y, producing }: { x: number; y: number; producing: boolean }) {
  const color = producing ? COLOR.solar : COLOR.off;
  return (
    <g transform={`translate(${x} ${y})`} stroke={producing ? COLOR.solarEdge : color} strokeWidth={1}>
      <rect width={18} height={11} rx={2} fill={producing ? color : COLOR.surface} />
      <path d="M6 0v11M12 0v11M0 5.5h18" fill="none" />
    </g>
  );
}

export function PlugIcon({ x, y, active }: { x: number; y: number; active: boolean }) {
  return (
    <g transform={`translate(${x} ${y})`} stroke={active ? COLOR.ink : COLOR.off} strokeWidth={1.5} fill="none" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3 0v3M8 0v3M1 3h9v2.5a4.5 4.5 0 0 1-9 0zM5.5 10v3" fill={active ? COLOR.ink : "none"} />
    </g>
  );
}
