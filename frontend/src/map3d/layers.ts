// Rôle : tout ce qui change avec l'énergie (fenêtres, panneaux, batteries, flux), dessiné par paquets.
// Un paquet (InstancedMesh) montre cent objets semblables en un seul dessin ; on ne met à jour que places et couleurs.
import { AdditiveBlending, type Blending, BoxGeometry, BufferGeometry, CapsuleGeometry, Color, DataTexture, DynamicDrawUsage, Euler, Group, InstancedMesh, LinearFilter, LinearMipmapLinearFilter, type Material, MathUtils, Matrix4, MeshBasicMaterial, MeshStandardMaterial, NormalBlending, PlaneGeometry, Quaternion, RGBAFormat, SphereGeometry, SRGBColorSpace, Vector3 } from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { type Layout, lengthOf, type Point, type Route, routesOf, segmentsOf, widthFor } from "../map/layout";
import { FLOW } from "../theme";
import type { State } from "../types";
import { lampsOf, type Site, slab, type Streets } from "./architecture";
import { type Paint, pick } from "./palette";
import { LOT, MODULE } from "./plans";

const { smoothstep, clamp } = MathUtils;
const PULSES = 28;
const SPEED = 1.5; // unités 3D par seconde

/** Texture carrée en niveaux de gris : `shade(u, v)` renvoie la clarté et l'opacité, entre 0 et 1. */
function texture(size: number, shade: (u: number, v: number) => [number, number]): DataTexture {
  const data = new Uint8Array(size * size * 4);
  for (let i = 0; i < size * size; i++) {
    const [light, alpha] = shade(((i % size) + 0.5) / size, (Math.floor(i / size) + 0.5) / size);
    data.set([255 * light, 255 * light, 255 * light, 255 * alpha], 4 * i);
  }
  const t = new DataTexture(data, size, size, RGBAFormat);
  t.colorSpace = SRGBColorSpace;
  t.magFilter = LinearFilter;
  t.minFilter = LinearMipmapLinearFilter;
  t.generateMipmaps = true;
  t.anisotropy = 4;
  t.needsUpdate = true;
  return t;
}

const round = (u: number, v: number) => Math.max(0, 1 - Math.hypot(u - 0.5, v - 0.5) * 2);
const halo = () => texture(64, (u, v) => [smoothstep(round(u, v), 0, 1) ** 1.6, 1]);
const stain = () => texture(64, (u, v) => [1, smoothstep(Math.min(u, 1 - u, v, 1 - v) * 2, 0, 0.62)]);
/** Cellules d'un module : 4 x 6, avec un cadre clair. */
const cells = () => texture(128, (u, v) => {
  const edge = Math.min(u, 1 - u, v, 1 - v) < 0.035;
  const line = Math.min((u * 4) % 1, 1 - ((u * 4) % 1)) < 0.045 || Math.min((v * 6) % 1, 1 - ((v * 6) % 1)) < 0.06;
  return [edge ? 1 : line ? 0.62 : 0.93, 1];
});

const place = { p: new Vector3(), q: new Quaternion(), e: new Euler(), s: new Vector3(), m: new Matrix4() };
const WHITE = new Color(1, 1, 1);
const HIDDEN = new Matrix4().makeScale(0, 0, 0);

class Layer {
  readonly mesh: InstancedMesh;
  constructor(geometry: BufferGeometry, material: Material, count: number, order = 0) {
    this.mesh = new InstancedMesh(geometry, material, Math.max(1, count));
    this.mesh.count = count;
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = order;
    this.mesh.instanceMatrix.setUsage(DynamicDrawUsage);
    for (let i = 0; i < count; i++) this.mesh.setMatrixAt(i, HIDDEN);
  }
  put(i: number, x: number, y: number, z: number, sx: number, sy: number, sz: number, turn = 0, tilt = 0, frame?: Matrix4) {
    place.e.set(tilt, turn, 0, "YXZ");
    place.m.compose(place.p.set(x, y, z), place.q.setFromEuler(place.e), place.s.set(sx, sy, sz));
    this.mesh.setMatrixAt(i, frame ? place.m.premultiply(frame) : place.m);
    this.mesh.instanceMatrix.needsUpdate = true;
  }
  hide(i: number) {
    this.mesh.setMatrixAt(i, HIDDEN);
    this.mesh.instanceMatrix.needsUpdate = true;
  }
  tint(i: number, color: Color) {
    this.mesh.setColorAt(i, color);
    this.mesh.instanceColor!.needsUpdate = true;
  }
}

const flat = (map: DataTexture | null, blending: Blending = NormalBlending, opacity = 1) =>
  new MeshBasicMaterial({ map, transparent: true, depthWrite: false, blending, opacity, toneMapped: false });
const ground = () => new PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
const standing = () => new BoxGeometry(1, 1, 1).translate(0, 0.5, 0); // grandit depuis le sol
const cross = () => mergeGeometries([new BoxGeometry(0.27, 0.09, 0.09), new BoxGeometry(0.09, 0.27, 0.09)])!;

export interface Sky { day: number; night: number }

/** Les bâtiments : chaque objet animé dit une valeur mesurée. */
export class Buildings {
  readonly group = new Group();
  /** Volumes invisibles qui reçoivent la souris ; l'indice donne le bâtiment. */
  readonly targets: InstancedMesh;
  private readonly frames: Matrix4[];
  private readonly firstPane: number[] = [];
  private readonly firstModule: number[] = [];
  private readonly rims: Layer;
  private readonly lots: Layer;
  private readonly panes: Layer;
  private readonly modules: Layer;
  private readonly lost: Layer;
  private readonly shells: Layer;
  private readonly charges: Layer;
  private readonly plugs: Layer;
  private readonly plugGlow: Layer;
  private readonly crosses: Layer;
  private readonly spill: Layer;
  private readonly lamps: Layer;
  private readonly pools: Layer;
  private readonly all: Layer[];
  private readonly color = new Color();

  constructor(private readonly sites: Site[], streets: Streets, private readonly paint: Paint) {
    const n = sites.length;
    this.frames = sites.map((s) => new Matrix4().makeRotationY(s.plan.yaw).setPosition(s.x, 0, s.z));
    let [panes, modules] = [0, 0];
    sites.forEach(({ plan }) => {
      this.firstPane.push(panes);
      this.firstModule.push(modules);
      panes += plan.panes.length;
      modules += plan.modules.length;
    });
    const glow = halo();
    this.rims = new Layer(slab(LOT.w, LOT.d, 0.16, 0.05), new MeshStandardMaterial({ roughness: 0.9 }), n);
    this.lots = new Layer(slab(LOT.w - 0.13, LOT.d - 0.13, 0.11, 0.05), new MeshStandardMaterial({ roughness: 0.95 }), n);
    this.panes = new Layer(new BoxGeometry(1, 1, 0.02), new MeshBasicMaterial({ toneMapped: false }), panes);
    this.modules = new Layer(new BoxGeometry(MODULE.w, 0.022, MODULE.l), new MeshStandardMaterial({ map: cells(), roughness: 0.55 }), modules);
    this.lost = new Layer(new BoxGeometry(1, 0.03, 0.055), new MeshBasicMaterial({ toneMapped: false }), n);
    this.shells = new Layer(standing(), new MeshStandardMaterial({ transparent: true, opacity: 0.5, depthWrite: false, roughness: 0.2 }), n, 2);
    this.charges = new Layer(standing(), new MeshBasicMaterial({ toneMapped: false }), n);
    this.plugs = new Layer(new SphereGeometry(0.055, 16, 12), new MeshBasicMaterial({ toneMapped: false }), n);
    this.plugGlow = new Layer(ground(), flat(glow, AdditiveBlending), n, 1);
    this.crosses = new Layer(cross(), new MeshBasicMaterial({ toneMapped: false }), n);
    this.spill = new Layer(ground(), flat(glow, AdditiveBlending), n, 1);
    const lights = lampsOf(streets);
    this.lamps = new Layer(new BoxGeometry(0.06, 0.02, 0.12), new MeshBasicMaterial({ toneMapped: false }), lights.length);
    this.pools = new Layer(ground(), flat(glow, AdditiveBlending), lights.length, 1);
    const shade = new Layer(ground(), flat(stain(), NormalBlending, 0.28), n);
    this.targets = new InstancedMesh(new BoxGeometry(LOT.w, 1, LOT.d).translate(0, 0.5, 0), new MeshBasicMaterial({ visible: false }), n);
    this.all = [this.rims, this.lots, this.panes, this.modules, this.lost, this.shells, this.charges, this.plugs, this.plugGlow, this.crosses, this.spill, this.lamps, this.pools, shade];

    const black = new Color(0, 0, 0);
    sites.forEach(({ info, plan, x, z }, i) => {
      const frame = this.frames[i];
      this.rims.put(i, x, 0.05, z, 1, 1, 1);
      this.lots.put(i, x, 0.062, z, 1, 1, 1);
      shade.put(i, 0, 0.066, 0, plan.w * 1.42, 1, plan.d * 1.5, 0, 0, frame);
      shade.tint(i, black);
      plan.panes.forEach((p, k) => this.panes.put(this.firstPane[i] + k, p.x, p.y, p.z, p.w, p.h, 1, p.turn, 0, frame));
      plan.modules.forEach((p, k) => this.modules.put(this.firstModule[i] + k, p.x, p.y, p.z, 1, 1, 1, 0, plan.tilt, frame));
      this.spill.put(i, 0, 0.07, 0, plan.w * 2.1, 1, plan.d * 2.3, 0, 0, frame);
      if (info.battery_kwh > 0) {
        this.shells.put(i, x + LOT.w / 2 - 0.17, 0.11, z - plan.front * 0.42, 0.21, 0.68, 0.21);
        this.shells.tint(i, paint["battery-soft"]);
        this.charges.tint(i, paint.battery);
      }
      this.plugs.tint(i, paint.battery);
      this.lost.tint(i, paint.ink);
      this.targets.setMatrixAt(i, place.m.makeScale(1, Math.max(0.6, plan.top), 1).setPosition(x, 0, z));
    });
    lights.forEach(([x, z, side], i) => {
      this.lamps.put(i, x, 0.945, z - side * 0.2, 1, 1, 1);
      this.pools.put(i, x, 0.072, z - side * 0.25, 2.5, 1, 1.9);
    });
    for (const layer of [this.modules]) layer.mesh.castShadow = true;
    for (const layer of [this.rims, this.lots, this.modules]) layer.mesh.receiveShadow = true;
    this.group.add(...this.all.map((l) => l.mesh));
  }

  update(state: State | null, sky: Sky, selected: string | null, hovered: string | null, eye: Vector3) {
    const { paint, color } = this;
    const blackout = state?.grid === false;
    const byId = new Map(state?.buildings.map((b) => [b.id, b]));
    this.sites.forEach(({ info, plan, x, z }, i) => {
      const b = byId.get(info.id);
      const net = b?.net ?? 0;
      const cheating = !!b?.cheater && (!!b.excluded || (b.reputation ?? 1) < 0.995);
      const threatened = blackout && info.vital && b?.vital_ok === false;
      const rim = threatened || cheating ? paint.alert : selected === info.id || hovered === info.id ? paint.ink : info.priority ? paint.solidarity : paint.border;
      this.rims.tint(i, rim);
      this.lots.tint(i, color.copy(paint.surface).lerp(net > 0 ? paint["sun-soft"] : paint["buy-soft"], smoothstep(Math.abs(net), 0.1, 0.35)));

      const dead = blackout && (b?.vital_ok === false || (b?.load ?? 0) < 0.03);
      const lit = dead || !b ? 0 : Math.min(1, 0.3 + b.load / 2) * sky.night;
      color.copy(paint.glass).multiplyScalar(0.3 + 0.7 * sky.day).lerp(paint.lamp, lit);
      plan.panes.forEach((_, k) => this.panes.tint(this.firstPane[i] + k, color));
      this.spill.tint(i, color.copy(paint.lamp).multiplyScalar(0.34 * lit));

      const pv = b?.pv ?? 0;
      const sunny = smoothstep(pv, 0.02, 0.12) * (0.5 + 0.5 * clamp((pv / Math.max(info.pv_kwp, 0.1)) * 1.4, 0, 1));
      color.copy(paint["panel-off"]).lerp(paint.solar, sunny).multiplyScalar(1 - 0.18 * sky.day);
      plan.modules.forEach((_, k) => this.modules.tint(this.firstModule[i] + k, color));
      const wasted = smoothstep(b?.lost ?? 0, 0.03, 0.1);
      if (wasted && plan.modules.length) {
        const [first, last] = [plan.modules[0], plan.modules[plan.modules.length - 1]];
        const [cy, cz] = [(first.y + last.y) / 2, (first.z + last.z) / 2];
        this.lost.put(i, 0, cy + 0.045, cz + 0.02, 0.95 * wasted, 1, 1, 0.5, plan.tilt, this.frames[i]);
      } else this.lost.hide(i);

      if (info.battery_kwh > 0) this.charges.put(i, x + LOT.w / 2 - 0.17, 0.115, z - plan.front * 0.42, 0.16, 0.67 * Math.max(0.02, b?.soc ?? 0), 0.16);
      if (info.car && b?.car_on) {
        this.plugs.put(i, x - LOT.w / 2 + 0.19, 0.44, z - plan.front * 0.06, 1, 1, 1);
        this.plugGlow.put(i, x - LOT.w / 2 + 0.19, 0.08, z + plan.front * 0.2, 1, 1, 1.3);
        this.plugGlow.tint(i, color.copy(paint.battery).multiplyScalar(0.35 + 0.35 * sky.night));
      } else {
        this.plugs.hide(i);
        this.plugGlow.hide(i);
      }
      if (info.vital) {
        this.crosses.put(i, x, plan.top + 0.3, z, 1, 1, 1, Math.atan2(eye.x - x, eye.z - z)); // toujours de face
        this.crosses.tint(i, threatened ? paint.alert : paint.ink);
      }
    });
    const on = blackout ? 0 : sky.night;
    for (let i = 0; i < this.lamps.mesh.count; i++) {
      this.lamps.tint(i, color.copy(paint.metal).lerp(paint.lamp, on));
      this.pools.tint(i, color.copy(paint.lamp).multiplyScalar(0.42 * on));
    }
  }

  dispose() {
    for (const { mesh } of [...this.all, { mesh: this.targets }]) {
      const material = mesh.material as MeshBasicMaterial;
      material.map?.dispose();
      material.dispose();
      mesh.geometry.dispose();
      mesh.dispose();
    }
  }
}

const phaseOf = (key: string) => [...key].reduce((sum, c) => (sum * 31 + c.charCodeAt(0)) % 997, 7) / 997;

/** Les flux : mêmes voies, mêmes couleurs, même épaisseur qu'en 2D, et des grains qui vont dans le sens de l'énergie. */
export class Flows {
  readonly group = new Group();
  private readonly strips: Layer;
  private readonly halos: Layer;
  private readonly grains: Layer;
  private routes: Route[] = [];
  private chosen = new Set<string>();
  private step = -1;
  private travelled = 0;
  private readonly color = new Color();

  constructor(private readonly layout: Layout, private readonly scale: number, private readonly paint: Paint) {
    const room = 160 + layout.house.size * 10;
    this.strips = new Layer(new BoxGeometry(1, 1, 1), new MeshBasicMaterial({ toneMapped: false }), room);
    const soft = texture(32, (_, v) => [1, smoothstep(1 - Math.abs(v - 0.5) * 2, 0, 1)]);
    this.halos = new Layer(ground(), flat(soft, NormalBlending, 0.3), room, 1);
    this.grains = new Layer(new CapsuleGeometry(0.05, 0.13, 4, 10).rotateZ(Math.PI / 2), new MeshBasicMaterial({ toneMapped: false }), PULSES);
    this.group.add(this.strips.mesh, this.halos.mesh, this.grains.mesh);
  }

  private at(p: Point): [number, number] {
    return [(p.x - this.layout.width / 2) * this.scale, (p.y - this.layout.height / 2) * this.scale];
  }

  update(state: State | null) {
    this.routes = state ? routesOf(this.layout, state) : [];
    const segments = segmentsOf(this.layout, this.routes).slice(0, this.strips.mesh.instanceMatrix.count);
    segments.forEach((s, i) => {
      const [[ax, az], [bx, bz]] = [this.at(s.a), this.at(s.b)];
      const thick = widthFor(s.kw) * this.scale * 1.25;
      const [long, turn] = Math.abs(bx - ax) > Math.abs(bz - az) ? [Math.abs(bx - ax), 0] : [Math.abs(bz - az), Math.PI / 2];
      const [x, z] = [(ax + bx) / 2, (az + bz) / 2];
      const color = pick(this.paint, FLOW[s.kind].color);
      this.strips.put(i, x, 0.075, z, long + thick, 0.03, thick, turn);
      this.strips.tint(i, color);
      this.halos.put(i, x, 0.068, z, long + thick, 1, thick * 3.4, turn);
      this.halos.tint(i, color);
    });
    this.strips.mesh.count = this.halos.mesh.count = segments.length;
    if (state && state.step !== this.step) {
      // Choix refait à chaque pas mesuré, pas à chaque image : un grain ne saute pas d'un flux à l'autre.
      this.step = state.step;
      this.chosen = new Set([...this.routes].sort((a, b) => b.kw - a.kw).slice(0, PULSES).map((r) => r.key));
    }
  }

  /** Avance les grains de `seconds` ; 0 les laisse en place. */
  advance(seconds: number) {
    this.travelled += seconds * SPEED;
    let i = 0;
    for (const r of this.routes) {
      if (!this.chosen.has(r.key) || i >= PULSES) continue;
      const total = lengthOf(r.points);
      let left = (this.travelled / this.scale + phaseOf(r.key) * total) % total;
      for (let k = 1; k < r.points.length; k++) {
        const [a, b] = [r.points[k - 1], r.points[k]];
        const size = Math.abs(b.x - a.x) + Math.abs(b.y - a.y);
        if (left <= size && size) {
          const t = left / size;
          const [x, z] = this.at({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t });
          const grow = Math.min(1, r.kw / 0.3) * (0.9 + 0.12 * Math.sqrt(r.kw));
          this.grains.put(i, x, 0.13, z, grow, grow, grow, a.x === b.x ? Math.PI / 2 : 0);
          this.grains.tint(i++, this.color.copy(pick(this.paint, FLOW[r.kind].color)).lerp(WHITE, 0.45));
          break;
        }
        left -= size;
      }
    }
    this.grains.mesh.count = i;
  }

  dispose() {
    for (const { mesh } of [this.strips, this.halos, this.grains]) {
      const material = mesh.material as MeshBasicMaterial;
      material.map?.dispose();
      material.dispose();
      mesh.geometry.dispose();
      mesh.dispose();
    }
  }
}
