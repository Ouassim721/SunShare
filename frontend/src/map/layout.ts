// Géométrie du plan : deux rangées de bâtiments par rue, une colonne technique à gauche.
// Les flux suivent les rues, comme l'électricité : un « plan de métro » reste lisible avec 60 échanges.
import { FLOW } from "../theme";
import type { BuildingInfo, FlowKind, State } from "../types";

export const TILE = { w: 78, h: 62 };
const CELL_W = 100;
const STREET = 58; // hauteur d'une rue
const BLOCK_GAP = 22; // espace entre deux pâtés de maisons
const LEFT = 214; // largeur de la colonne technique
const TOP = 18;
const FAINT_KW = 0.05; // en dessous, le serveur n'envoie pas le flux
const TRUNK_X = LEFT - 18; // câble vertical qui relie les rues au transformateur

export interface Point {
  x: number;
  y: number;
}

export interface Layout {
  width: number;
  height: number;
  streets: number[]; // ordonnée de chaque rue
  columns: number;
  house: Map<string, { center: Point; street: number; above: boolean }>;
  transformer: Point;
  grid: Point;
  battery: Point;
  trunkX: number;
}

export function computeLayout(buildings: BuildingInfo[], columns: number): Layout {
  const rows = Math.max(...buildings.map((b) => b.row)) + 1;
  const blocks = Math.ceil(rows / 2);
  const blockHeight = 2 * TILE.h + STREET + BLOCK_GAP;
  const streets = Array.from({ length: blocks }, (_, k) => TOP + k * blockHeight + TILE.h + STREET / 2);
  const house: Layout["house"] = new Map();
  for (const b of buildings) {
    const block = Math.floor(b.row / 2);
    const above = b.row % 2 === 0;
    house.set(b.id, {
      street: block,
      above,
      center: {
        x: LEFT + CELL_W * (b.column + 0.5),
        y: streets[block] + (above ? -1 : 1) * (STREET / 2 + TILE.h / 2),
      },
    });
  }
  const lastFull = rows % 2 === 0;
  const height = streets[blocks - 1] + STREET / 2 + (lastFull ? TILE.h : 0) + 14;
  const middle = height / 2;
  return {
    width: LEFT + columns * CELL_W + 10,
    height,
    streets,
    columns,
    house,
    grid: { x: 78, y: Math.max(52, middle - 150) },
    transformer: { x: 78, y: middle },
    battery: { x: 78, y: Math.min(height - 48, middle + 150) },
    trunkX: TRUNK_X,
  };
}

/** Épaisseur d'un trait selon la puissance (racine carrée : les petits flux restent visibles). */
export const strokeFor = (kw: number) => Math.min(8, 1.1 + 1.15 * Math.sqrt(kw));

/** Même épaisseur, mais un flux qui naît ou s'éteint part de zéro au lieu de surgir. */
export const widthFor = (kw: number) => strokeFor(kw) * Math.min(1, kw / FAINT_KW);

export interface Route {
  key: string;
  kind: FlowKind;
  kw: number;
  points: Point[];
  ends: [string, string];
}

/** Trajet d'un échange : maison -> rue -> (câble vertical) -> rue -> maison. */
export function route(layout: Layout, from: string, to: string, kind: FlowKind, kw: number): Route | null {
  const lane = FLOW[kind].lane;
  const access = (id: string): { points: Point[]; street: number | null; y: number } | null => {
    const h = layout.house.get(id);
    if (h) {
      const edge = h.center.y + (h.above ? 1 : -1) * (TILE.h / 2);
      const y = layout.streets[h.street] + lane;
      const x = h.center.x + lane;
      return { points: [{ x, y: edge }, { x, y }], street: h.street, y };
    }
    const node = id === "reseau" ? layout.transformer : layout.battery;
    const y = node.y + lane * (id === "reseau" ? 0.4 : 0.6);
    return { points: [{ x: node.x + 62, y }], street: null, y };
  };
  const a = access(from);
  const b = access(to);
  if (!a || !b) return null;
  const trunk = layout.trunkX + lane;
  const viaTrunk = a.street === null || b.street === null || a.street !== b.street;
  const middle = viaTrunk ? [{ x: trunk, y: a.y }, { x: trunk, y: b.y }] : [];
  return { key: `${from}>${to}>${kind}`, kind, kw, points: [...a.points, ...middle, ...b.points.reverse()], ends: [from, to] };
}

/** Tous les trajets du pas : échanges entre bâtiments et énergie venue du réseau (ou qui y repart). */
export function routesOf(layout: Layout, state: State): Route[] {
  const routes = state.flows.map((f) => route(layout, f.from, f.to, f.kind, f.kw));
  const gliding = state.at !== undefined && state.at !== state.step;
  for (const b of state.buildings) {
    const kw = b.import - b.export;
    if (kw > (gliding ? 0 : FAINT_KW)) routes.push(route(layout, "reseau", b.id, "reseau", kw));
    if (kw < (gliding ? 0 : -FAINT_KW)) routes.push(route(layout, b.id, "reseau", "reseau", -kw));
  }
  return routes.filter((r): r is Route => r !== null);
}

export interface Segment {
  key: string;
  kind: FlowKind;
  a: Point;
  b: Point;
  kw: number;
}

/** Additionne les trajets qui partagent le même câble : un seul trait, d'autant plus épais. */
export function segmentsOf(layout: Layout, routes: Route[]): Segment[] {
  const total = new Map<string, Segment>();
  const add = (kind: FlowKind, a: Point, b: Point, kw: number) => {
    const [p, q] = a.x < b.x || (a.x === b.x && a.y < b.y) ? [a, b] : [b, a];
    const key = `${kind}:${p.x},${p.y}:${q.x},${q.y}`;
    const old = total.get(key);
    if (old) old.kw += kw;
    else total.set(key, { key, kind, a: p, b: q, kw });
  };
  const stops = [...new Set([...layout.house.values()].map((h) => h.center.x))].sort((x, y) => x - y);
  const nodesY = [...layout.streets, layout.transformer.y, layout.battery.y];
  for (const r of routes) {
    const lane = FLOW[r.kind].lane;
    for (let i = 1; i < r.points.length; i++) {
      const a = r.points[i - 1];
      const b = r.points[i];
      if (a.y === b.y && a.x !== b.x) {
        // Tronçon de rue : découpé à chaque maison, pour que l'épaisseur suive le trafic réel.
        const [lo, hi] = a.x < b.x ? [a.x, b.x] : [b.x, a.x];
        const cuts = [lo, ...stops.map((x) => x + lane).filter((x) => x > lo && x < hi), hi];
        for (let j = 1; j < cuts.length; j++) add(r.kind, { x: cuts[j - 1], y: a.y }, { x: cuts[j], y: a.y }, r.kw);
      } else if (a.y !== b.y) {
        const [lo, hi] = a.y < b.y ? [a.y, b.y] : [b.y, a.y];
        const onTrunk = Math.abs(a.x - layout.trunkX - lane) < 0.1;
        const cuts = onTrunk ? [lo, ...nodesY.map((y) => y + lane).filter((y) => y > lo && y < hi).sort((m, n) => m - n), hi] : [lo, hi];
        for (let j = 1; j < cuts.length; j++) add(r.kind, { x: a.x, y: cuts[j - 1] }, { x: a.x, y: cuts[j] }, r.kw);
      }
    }
  }
  return [...total.values()];
}

export const pathOf = (points: Point[]) => points.map((p, i) => `${i ? "L" : "M"}${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join("");

export const lengthOf = (points: Point[]) =>
  points.slice(1).reduce((sum, p, i) => sum + Math.abs(p.x - points[i].x) + Math.abs(p.y - points[i].y), 0);
