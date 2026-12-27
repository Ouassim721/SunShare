// Rôle : le plan de chaque bâtiment (dimensions, fenêtres, panneaux). Chaque différence visible porte une information :
// la taille dit le revenu, le toit penche et regarde comme les vrais panneaux, un module dessiné vaut 1 kWc.
import { MathUtils } from "three";
import type { BuildingInfo } from "../types";

export interface Pane { x: number; y: number; z: number; w: number; h: number; turn: number }
export interface Module { x: number; y: number; z: number }

export interface Plan {
  w: number;
  h: number; // hauteur des murs
  d: number;
  yaw: number; // la maison est tournée comme ses panneaux
  tilt: number; // pente des panneaux, donc du toit
  gable: boolean; // toit à deux pentes, sinon terrasse
  top: number; // point le plus haut
  front: 1 | -1; // côté de la rue : 1 au sud, -1 au nord
  panes: Pane[];
  modules: Module[];
}

export const LOT = { w: 2.16, d: 1.58 };
export const EAVES = 0.08;
export const MODULE = { w: 0.2, l: 0.265 };
const GAP = 0.015;
const HOUSE = { aise: [1.2, 1.08, 0.9], moyen: [1.1, 0.68, 0.88], modeste: [0.96, 0.6, 0.8] } as const;
const PUBLIC = { commerce: [1.5, 0.7, 1.0], ecole: [1.84, 0.84, 1.05], sante: [1.6, 0.98, 1.05], pompe: [0.9, 1.5, 0.9] } as const;

/** Rangées centrées de modules : 5 modules font une rangée de 4 et une de 1. */
const rowsOf = (count: number, wide: number) => Array.from({ length: Math.ceil(count / wide) }, (_, r) => Math.min(wide, count - r * wide));

export function planOf(info: BuildingInfo, front: 1 | -1): Plan {
  const [w, h, d] = info.kind === "maison" ? HOUSE[info.income ?? "moyen"] : PUBLIC[info.kind];
  const gable = info.kind === "maison";
  const tilt = MathUtils.degToRad(info.tilt ?? 30);
  const rise = (d / 2) * Math.tan(tilt);
  const count = info.pv_kwp > 0 ? Math.max(1, Math.round(info.pv_kwp)) : 0;
  const rows = rowsOf(count, gable ? 4 : 5);
  const modules = rows.flatMap((n, r) =>
    Array.from({ length: n }, (_, k): Module => {
      const x = (k - (n - 1) / 2) * (MODULE.w + GAP);
      if (!gable) return { x: x * 1.25, y: h + 0.19, z: rows.length === 1 ? 0.12 : r * 0.42 - 0.2 };
      const slope = 0.045 + (r + 0.5) * (MODULE.l + GAP); // distance au faîte, le long de la pente
      const lift = 0.055; // posés sur le toit, pas dedans
      return { x, y: h + rise - slope * Math.sin(tilt) + lift * Math.cos(tilt), z: slope * Math.cos(tilt) + lift * Math.sin(tilt) };
    }));
  return { w, h, d, yaw: info.pv_kwp > 0 ? MathUtils.degToRad(180 - (info.azimuth ?? 180)) : 0, tilt, gable, top: info.kind === "pompe" ? 1.75 : h + (gable ? rise : 0.16), front, panes: panesOf(info, w, h, d, front), modules };
}

function panesOf(info: BuildingInfo, w: number, h: number, d: number, front: number): Pane[] {
  if (info.kind === "pompe") return [];
  const out: Pane[] = [];
  const wall = (side: number, xs: number[], y: number, pw: number, ph: number) => xs.forEach((x) => out.push({ x, y, z: side * (d / 2 + 0.006), w: pw, h: ph, turn: 0 }));
  const ends = (y: number, ph: number) => [-1, 1].forEach((s) => out.push({ x: s * (w / 2 + 0.006), y, z: 0, w: 0.2, h: ph, turn: Math.PI / 2 }));
  if (info.kind === "maison") {
    const floors = info.income === "aise" ? [0.36, 0.84] : [h * 0.56];
    floors.forEach((y, floor) => {
      wall(front, floor ? [-0.36, 0, 0.36] : [-w * 0.31, w * 0.31], y, 0.2, 0.24);
      wall(-front, [-w * 0.27, w * 0.27], y, 0.2, 0.24);
      ends(y, 0.24);
    });
  } else if (info.kind === "commerce") {
    wall(front, [-0.42, 0.42], 0.3, 0.52, 0.36);
    wall(-front, [-0.42, 0, 0.42], 0.42, 0.24, 0.2);
    ends(0.4, 0.22);
  } else {
    const floors = info.kind === "ecole" ? [0.46] : [0.32, 0.74];
    const xs = info.kind === "ecole" ? [-0.72, -0.47, 0.47, 0.72] : [-0.6, -0.34, 0.34, 0.6];
    floors.forEach((y) => {
      wall(front, xs, y, 0.17, 0.26);
      wall(-front, [...xs, 0], y, 0.17, 0.26);
      ends(y, 0.26);
    });
  }
  return out;
}
