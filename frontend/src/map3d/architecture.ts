// Rôle : tout ce qui ne bouge pas (murs, toits, rues, lampadaires), fusionné en un seul maillage.
// Un seul dessin par image au lieu de plusieurs centaines : la carte graphique garde sa force pour la lumière.
import { BoxGeometry, BufferAttribute, BufferGeometry, Color, ConeGeometry, CylinderGeometry, Euler, ExtrudeGeometry, Matrix4, Quaternion, Shape, Vector3 } from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { BuildingInfo } from "../types";
import type { Paint } from "./palette";
import { EAVES, LOT, MODULE, type Plan } from "./plans";

export interface Site { info: BuildingInfo; plan: Plan; x: number; z: number }

const UNIT = new BoxGeometry(1, 1, 1);

export function roundedRect(w: number, d: number, r: number): Shape {
  const [x, y] = [w / 2, d / 2];
  const s = new Shape();
  s.moveTo(-x + r, -y).lineTo(x - r, -y).absarc(x - r, -y + r, r, -Math.PI / 2, 0, false);
  s.lineTo(x, y - r).absarc(x - r, y - r, r, 0, Math.PI / 2, false);
  s.lineTo(-x + r, y).absarc(-x + r, y - r, r, Math.PI / 2, Math.PI, false);
  s.lineTo(-x, -y + r).absarc(-x + r, -y + r, r, Math.PI, 1.5 * Math.PI, false);
  return s;
}

/** Dalle à coins arrondis, posée à plat, dessus en y = 0. */
export function slab(w: number, d: number, r: number, thick: number, bevel = 0): BufferGeometry {
  const g = new ExtrudeGeometry(roundedRect(w - 2 * bevel, d - 2 * bevel, r), { depth: thick - 2 * bevel, bevelEnabled: bevel > 0, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 3, curveSegments: 8 });
  g.rotateX(-Math.PI / 2);
  g.translate(0, bevel - thick, 0);
  return g;
}

/** Assemble des pièces colorées, dans le repère du bâtiment en cours. */
class Mason {
  private readonly parts: BufferGeometry[] = [];
  private readonly frame = new Matrix4();

  at(x: number, z: number, yaw = 0) {
    this.frame.makeRotationY(yaw).setPosition(x, 0, z);
  }

  add(source: BufferGeometry, color: Color, position: [number, number, number], scale: [number, number, number] = [1, 1, 1], turn: [number, number, number] = [0, 0, 0]) {
    const g = source.index ? source.toNonIndexed() : source.clone();
    g.applyMatrix4(new Matrix4().compose(new Vector3(...position), new Quaternion().setFromEuler(new Euler(...turn)), new Vector3(...scale)).premultiply(this.frame));
    for (const name of Object.keys(g.attributes)) if (name !== "position" && name !== "normal") g.deleteAttribute(name);
    const count = g.attributes.position.count;
    const tint = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) color.toArray(tint, 3 * i);
    g.setAttribute("color", new BufferAttribute(tint, 3));
    this.parts.push(g);
  }

  box(color: Color, w: number, h: number, d: number, x: number, y: number, z: number, turn?: [number, number, number]) {
    this.add(UNIT, color, [x, y, z], [w, h, d], turn);
  }

  rod(color: Color, radius: number, height: number, x: number, y: number, z: number, turn?: [number, number, number], end = radius) {
    this.add(new CylinderGeometry(end, radius, height, 14), color, [x, y, z], [1, 1, 1], turn);
  }

  build(): BufferGeometry {
    const whole = mergeGeometries(this.parts)!;
    this.parts.forEach((g) => g.dispose());
    return whole;
  }
}

/** Triangles des deux pignons, sous le toit. */
function gables(w: number, d: number, rise: number): BufferGeometry {
  const [x, z] = [w / 2, d / 2];
  const g = new BufferGeometry();
  g.setAttribute("position", new BufferAttribute(new Float32Array([x, 0, z, x, 0, -z, x, rise, 0, -x, 0, -z, -x, 0, z, -x, rise, 0]), 3));
  g.computeVertexNormals();
  return g;
}

function carBody(): BufferGeometry {
  const s = new Shape();
  s.moveTo(-0.27, 0).lineTo(-0.27, 0.085).lineTo(-0.2, 0.11).lineTo(-0.13, 0.19).lineTo(0.08, 0.19).lineTo(0.16, 0.115).lineTo(0.27, 0.09).lineTo(0.27, 0);
  const g = new ExtrudeGeometry(s, { depth: 0.17, bevelEnabled: true, bevelSize: 0.012, bevelThickness: 0.02, bevelSegments: 2 });
  g.translate(0, 0.045, -0.085);
  return g;
}

/** Une teinte de mur par maison, stable d'une visite à l'autre. */
function wallOf(paint: Paint, k: number) {
  return [paint.wall, paint["wall-warm"], paint["wall-cool"]][(k * 7) % 3];
}

function openings(m: Mason, paint: Paint, p: Plan, door: number) {
  for (const o of p.panes) m.box(paint.trim, o.w + 0.05, o.h + 0.05, 0.02, o.x - Math.sin(o.turn) * Math.sign(o.x) * 0.012, o.y, o.z - Math.cos(o.turn) * Math.sign(o.z) * 0.012, [0, o.turn, 0]);
  const face = p.front * (p.d / 2);
  m.box(paint.trim, door + 0.06, 0.41, 0.03, 0, 0.25, face);
  m.box(paint.door, door, 0.37, 0.03, 0, 0.235, face + p.front * 0.012);
  m.box(paint.curb, door + 0.14, 0.05, 0.12, 0, 0.075, face + p.front * 0.07);
}

function house(m: Mason, paint: Paint, p: Plan, wall: Color) {
  const rise = (p.d / 2) * Math.tan(p.tilt);
  const slope = (p.d / 2 + EAVES) / Math.cos(p.tilt);
  m.box(paint.curb, p.w + 0.04, 0.1, p.d + 0.04, 0, 0.08, 0);
  m.box(wall, p.w, p.h, p.d, 0, p.h / 2 + 0.03, 0);
  m.add(gables(p.w, p.d, rise), wall, [0, p.h + 0.03, 0]);
  for (const side of [1, -1]) {
    const middle = slope / 2;
    m.box(paint.roof, p.w + 2 * EAVES, 0.05, slope, 0, p.h + 0.035 + rise - middle * Math.sin(p.tilt), side * middle * Math.cos(p.tilt), [side * p.tilt, 0, 0]);
  }
  m.box(paint.roof, p.w + 2 * EAVES + 0.02, 0.05, 0.09, 0, p.h + rise + 0.055, 0);
  m.box(wall, 0.12, 0.3, 0.12, -p.w * 0.28, p.h + rise * 0.75, -p.d * 0.2);
  m.box(paint.roof, 0.16, 0.035, 0.16, -p.w * 0.28, p.h + rise * 0.75 + 0.165, -p.d * 0.2);
  openings(m, paint, p, 0.17);
}

function terrace(m: Mason, paint: Paint, p: Plan, wall: Color) {
  const y = p.h + 0.03;
  m.box(paint.curb, p.w + 0.04, 0.1, p.d + 0.04, 0, 0.08, 0);
  m.box(wall, p.w, p.h, p.d, 0, p.h / 2 + 0.03, 0);
  m.box(paint.deck, p.w - 0.06, 0.02, p.d - 0.06, 0, y + 0.01, 0);
  for (const s of [1, -1]) {
    m.box(paint.trim, p.w + 0.05, 0.11, 0.06, 0, y + 0.035, s * (p.d / 2 - 0.005));
    m.box(paint.trim, 0.06, 0.11, p.d + 0.05, s * (p.w / 2 - 0.005), y + 0.035, 0);
  }
  for (const o of p.modules) m.box(paint.metal, 0.02, 0.17, 0.02, o.x, o.y - 0.08, o.z - (MODULE.l / 2) * 0.7);
}

function pump(m: Mason, paint: Paint, wall: Color) {
  for (const x of [-0.27, 0.27]) for (const z of [-0.27, 0.27]) m.rod(paint.metal, 0.03, 0.85, x, 0.45, z);
  for (const y of [0.35, 0.7]) {
    for (const s of [-0.27, 0.27]) {
      m.box(paint.metal, 0.54, 0.025, 0.025, 0, y, s);
      m.box(paint.metal, 0.025, 0.025, 0.54, s, y, 0);
    }
  }
  m.rod(paint.metal, 0.05, 0.85, 0, 0.45, 0);
  m.add(new CylinderGeometry(0.44, 0.44, 0.56, 28), wall, [0, 1.17, 0]);
  for (const y of [0.9, 1.43]) m.add(new CylinderGeometry(0.46, 0.46, 0.04, 28), paint.metal, [0, y, 0]);
  m.add(new ConeGeometry(0.48, 0.22, 28), paint.roof, [0, 1.56, 0]);
}

export interface Streets { rows: number[]; trunk: number; right: number; top: number; bottom: number; left: number }
export const STREET_W = 1.14;

/** Lampadaires : un sur deux de chaque côté de la rue. Allumés la nuit, éteints si le réseau national est coupé. */
export function lampsOf(s: Streets): [number, number, 1 | -1][] {
  return s.rows.flatMap((z) => {
    const count = Math.max(2, Math.round((s.right - s.trunk) / 2.4));
    return Array.from({ length: count }, (_, k): [number, number, 1 | -1] => {
      const side = k % 2 ? 1 : -1;
      return [s.trunk + 0.62 + (k * (s.right - s.trunk - 0.7)) / (count - 1), z + side * (STREET_W / 2 + 0.02), side];
    });
  });
}

export function buildQuarter(sites: Site[], streets: Streets, stations: [number, number][], paint: Paint): BufferGeometry {
  const m = new Mason();
  m.at(0, 0);
  const road = (w: number, d: number, x: number, z: number) => {
    m.add(slab(w + 0.14, d + 0.14, 0.2, 0.04), paint.curb, [x, 0.022, z]);
    m.add(slab(w, d, 0.16, 0.04), paint.road, [x, 0.034, z]);
  };
  const { trunk, right, top, bottom, left } = streets;
  for (const z of streets.rows) road(right - trunk + STREET_W / 2, STREET_W, (right + trunk - STREET_W / 2) / 2, z);
  road(STREET_W, bottom - top + STREET_W, trunk, (top + bottom) / 2);
  for (const [x, z] of stations) {
    m.add(slab(1.9, 1.5, 0.14, 0.05), paint.curb, [x, 0.04, z]);
    if (x > left) road(trunk - x - 0.9, 0.5, (trunk + x + 0.7) / 2, z);
  }
  for (const [x, z, side] of lampsOf(streets)) {
    m.rod(paint.metal, 0.022, 0.95, x, 0.5, z, undefined, 0.014);
    m.box(paint.metal, 0.03, 0.02, 0.22, x, 0.97, z - side * 0.09);
    m.box(paint.metal, 0.07, 0.03, 0.13, x, 0.965, z - side * 0.2);
  }

  sites.forEach(({ info, plan, x, z }, k) => {
    m.at(x, z);
    m.box(paint.curb, 0.22, 0.02, LOT.d / 2 - plan.d / 2 + 0.05, 0, 0.066, plan.front * (LOT.d / 4 + plan.d / 4));
    if (info.car) {
      const cx = -LOT.w / 2 + 0.19;
      m.box(paint.curb, 0.32, 0.02, 0.86, cx, 0.066, plan.front * 0.36);
      m.add(carBody(), k % 2 ? paint.metal : paint.trim, [cx, 0.06, plan.front * 0.38], [1, 1, 1], [0, Math.PI / 2, 0]);
      for (const wx of [-0.095, 0.095]) for (const wz of [-0.16, 0.17]) m.rod(paint["panel-off"], 0.05, 0.03, cx + wx, 0.115, plan.front * 0.38 + wz, [0, 0, Math.PI / 2]);
      m.box(paint.glass, 0.182, 0.06, 0.2, cx, 0.245, plan.front * 0.38 + 0.02);
      m.box(paint.metal, 0.06, 0.34, 0.06, cx, 0.22, -plan.front * 0.06);
    }
    if (info.battery_kwh > 0) {
      const [bx, bz] = [LOT.w / 2 - 0.17, -plan.front * 0.42];
      m.box(paint.metal, 0.24, 0.05, 0.24, bx, 0.085, bz);
      m.box(paint.metal, 0.24, 0.04, 0.24, bx, 0.81, bz);
    }
    m.at(x, z, plan.yaw);
    const wall = wallOf(paint, k);
    if (info.kind === "pompe") return pump(m, paint, paint.wall);
    if (plan.gable) return house(m, paint, plan, wall);
    terrace(m, paint, plan, info.kind === "sante" ? paint["wall-cool"] : info.kind === "ecole" ? paint["wall-warm"] : wall);
    openings(m, paint, plan, info.kind === "commerce" ? 0.2 : 0.3);
    const face = plan.front * (plan.d / 2);
    if (info.kind === "commerce") {
      for (let i = 0; i < 8; i++) m.box(i % 2 ? paint.trim : paint.roof, plan.w / 8, 0.025, 0.24, (i - 3.5) * (plan.w / 8), 0.545, face + plan.front * 0.11, [plan.front * 0.45, 0, 0]);
    } else {
      m.box(paint.trim, 0.62, 0.04, 0.24, 0, 0.5, face + plan.front * 0.11);
      for (const s of [-0.27, 0.27]) m.rod(paint.trim, 0.02, 0.43, s, 0.28, face + plan.front * 0.19);
    }
  });
  return m.build();
}
