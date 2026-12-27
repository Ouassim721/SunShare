// Rôle : le quartier en trois dimensions (A3, ADR-028 et ADR-037). Chaque objet porte une information.
// Rien n'est dessiné en continu : des images pendant la lecture, un glissement ou un geste, aucune à l'arrêt.
import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, type ThreeEvent, useFrame, useThree } from "@react-three/fiber";
import { Color, type DirectionalLight, type HemisphereLight, MathUtils, Mesh, NeutralToneMapping, PCFShadowMap, PlaneGeometry, ShaderMaterial, Vector3 } from "three";
import type { Glide } from "../api/glide";
import { shortLabel } from "../map/BuildingTile";
import { computeLayout, type Point } from "../map/layout";
import type { Description, State } from "../types";
import { buildQuarter, type Site, slab, type Streets } from "./architecture";
import { CameraRig, type Shot, type View } from "./CameraRig";
import { Label } from "./Label";
import { Buildings, Flows, type Sky } from "./layers";
import { type Paint, usePaint } from "./palette";
import { planOf } from "./plans";
import { Station } from "./Station";

export type { View } from "./CameraRig";

const SCALE = 1 / 42; // unités du plan 2D -> unités 3D : mêmes rues, mêmes voies
const CROWD = 60; // au-delà, les noms rapetissent avec la distance pour ne pas se chevaucher
const SHADOW_TURN = 0.006; // radians, environ un tiers de degré : invisible à l'œil
const BORDER = 1.1; // herbe autour du quartier
const { smoothstep, degToRad, clamp } = MathUtils;

interface Props {
  description: Description;
  state: State | null;
  glide: Glide;
  selected: string | null;
  playing: boolean;
  view: View;
  chips: Record<string, { text: string; alert: boolean }>;
  onSelect: (id: string | null) => void;
  onHover: (id: string | null, x: number, y: number) => void;
}

export default function Scene(props: Props) {
  const paint = usePaint();
  return (
    <Canvas className="scene" frameloop="demand" shadows={{ type: PCFShadowMap }} dpr={[1, 1.75]} camera={{ fov: 26, near: 0.5, far: 140 }}
      gl={{ antialias: true, powerPreference: "high-performance", toneMapping: NeutralToneMapping }}
      onPointerMissed={() => props.selected && props.onSelect(null)} role="img" aria-label="Quartier en 3D. La vue 2D donne les mêmes informations au clavier.">
      <World {...props} paint={paint} />
    </Canvas>
  );
}

function World({ description, state, glide, selected, playing, view, chips, onSelect, onHover, paint }: Props & { paint: Paint }) {
  const invalidate = useThree((s) => s.invalidate);
  const [hovered, setHovered] = useState<string | null>(null);
  const layout = useMemo(() => computeLayout(description.buildings, description.columns), [description]);
  const place = useMemo(() => (p: Point): [number, number] => [(p.x - layout.width / 2) * SCALE, (p.y - layout.height / 2) * SCALE], [layout]);
  const [wide, deep] = [layout.width * SCALE, layout.height * SCALE];

  const { sites, streets, stations } = useMemo(() => {
    const sites = description.buildings.map((info): Site => {
      const h = layout.house.get(info.id)!;
      const [x, z] = place(h.center);
      return { info, plan: planOf(info, h.above ? 1 : -1), x, z };
    });
    const [trunk] = place({ x: layout.trunkX, y: 0 });
    const zs = layout.streets.map((y) => place({ x: 0, y })[1]);
    const served = [layout.transformer, ...(description.community_battery ? [layout.battery] : [])].map(place);
    const streets: Streets = { rows: zs, trunk, right: wide / 2 - 0.1, left: -wide / 2, top: Math.min(zs[0], served[0][1]), bottom: Math.max(zs[zs.length - 1], served[served.length - 1][1]) };
    return { sites, streets, stations: served };
  }, [description, layout, place, wide]);

  const walls = useMemo(() => buildQuarter(sites, streets, stations, paint), [paint, sites, stations, streets]);
  const buildings = useMemo(() => new Buildings(sites, streets, paint), [paint, sites, streets]);
  const flows = useMemo(() => new Flows(layout, SCALE, paint), [layout, paint]);
  useEffect(() => () => walls.dispose(), [walls]);
  useEffect(() => () => buildings.dispose(), [buildings]);
  useEffect(() => () => flows.dispose(), [flows]);

  const shots = useMemo((): Record<View, Shot> => {
    const care = sites.find((s) => s.info.kind === "sante") ?? sites[0];
    const [tx, tz] = place(layout.transformer);
    const row = streets.rows[0];
    return {
      ensemble: { min: [-wide / 2 - 0.45, 0, -deep / 2 - 0.2], max: [wide / 2 + 0.45, 1, deep / 2 + 0.2], from: [-0.05, 1.02, 1] },
      rue: { min: [wide / 2 - 9, 0, row - 1.7], max: [wide / 2 - 1, 1.3, row + 1.7], from: [1, 0.42, 0.16] },
      transformateur: { min: [tx - 1.2, 0, tz - 3.8], max: [tx + 5, 3.4, tz + 4], from: [0.3, 0.6, 1] },
      sante: { min: [care.x - 2, 0, care.z - 1.2], max: [care.x + 2, 1.7, care.z + 1.6], from: [0.35, 0.85, 1] },
    };
  }, [deep, layout, place, sites, streets, wide]);

  const sun = useRef<DirectionalLight>(null);
  const dome = useRef<HemisphereLight>(null);
  const disc = useRef<Mesh>(null);
  const backdrop = useMemo(() => new Backdrop(), []);
  useEffect(() => () => backdrop.dispose(), [backdrop]);
  const sky = useRef<Sky>({ day: 1, night: 0 });
  const before = useRef(0);
  const calm = useMemo(() => matchMedia("(prefers-reduced-motion: reduce)").matches, []);

  // Une image par mouvement de l'écran, et une par changement de réglage (thème, sélection, alerte).
  useEffect(() => glide.watch(() => invalidate()), [glide, invalidate]);
  useEffect(() => invalidate());

  // Les murs ne bougent pas : l'ombre n'est recalculée que si le soleil a tourné, ou si le quartier a changé.
  const cast = useRef({ from: new Vector3(), walls });
  useFrame(({ camera }) => {
    const live = state ? (glide.moving ? glide.live() : state) : null;
    sky.current = lightUp(description, live?.at ?? live?.step ?? 0, paint, sun.current!, dome.current!, disc.current!, backdrop, wide);
    buildings.update(live, sky.current, selected, hovered, camera.position);
    const { shadow, position } = sun.current!;
    shadow.autoUpdate = false;
    if (cast.current.walls !== walls || cast.current.from.angleTo(position) > SHADOW_TURN) {
      shadow.needsUpdate = true;
      cast.current = { from: position.clone(), walls };
    }
    flows.update(live);
    const now = performance.now();
    const running = !calm && (playing || glide.moving);
    flows.advance(running ? Math.min(0.05, (now - before.current) / 1000) : 0);
    before.current = now;
    if (running) invalidate();
  });

  const over = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    const id = sites[e.instanceId ?? -1]?.info.id ?? null;
    document.body.style.cursor = id ? "pointer" : "";
    if (id !== hovered) setHovered(id);
    onHover(id, e.nativeEvent.offsetX, e.nativeEvent.offsetY);
  };
  const out = () => {
    document.body.style.cursor = "";
    setHovered(null);
    onHover(null, 0, 0);
  };
  useEffect(() => () => { document.body.style.cursor = ""; }, []);
  const reach = Math.max(wide, deep) / 2 + 1.5;
  const base = useMemo(() => slab(wide + 2 * BORDER, deep + 2 * BORDER, 0.9, 0.62, 0.06), [deep, wide]);
  useEffect(() => () => base.dispose(), [base]);

  return (
    <>
      <primitive object={backdrop.mesh} />
      <CameraRig view={view} shots={shots} />
      <hemisphereLight ref={dome} />
      <directionalLight ref={sun} castShadow shadow-mapSize={[2048, 2048]} shadow-bias={-0.0004} shadow-normalBias={0.025} shadow-radius={3.5}
        shadow-camera-left={-reach} shadow-camera-right={reach} shadow-camera-top={reach} shadow-camera-bottom={-reach} shadow-camera-near={1} shadow-camera-far={8 * reach} />
      <mesh ref={disc}><sphereGeometry args={[1, 24, 24]} /><meshBasicMaterial color={paint.solar} toneMapped={false} /></mesh>

      {/* La maquette : un socle de terre et d'herbe, sur lequel tout est posé */}
      <mesh geometry={base} receiveShadow><meshStandardMaterial attach="material-0" color={paint.ground} roughness={1} /><meshStandardMaterial attach="material-1" color={paint.soil} roughness={1} /></mesh>
      <mesh geometry={walls} castShadow receiveShadow><meshStandardMaterial vertexColors roughness={0.85} /></mesh>
      <primitive object={buildings.group} />
      <primitive object={flows.group} />
      <primitive object={buildings.targets} onPointerMove={over} onPointerOut={out} onClick={(e: ThreeEvent<MouseEvent>) => { e.stopPropagation(); if (e.delta < 5) onSelect(sites[e.instanceId!].info.id); }} />

      {sites.map((s) => <Label key={s.info.id} text={shortLabel(s.info)} at={spot(s, "name")} ink={paint.ink} back={paint.surface} px={17} world={sites.length > CROWD ? 0.3 : undefined} name behind={s.info.kind === "maison"} />)}
      {sites.map((s) => chips[s.info.id] && <Label key={s.info.id} text={chips[s.info.id].text} at={spot(s, "chip")} ink={paint.surface} back={chips[s.info.id].alert ? paint.alert : paint.ink} px={19} />)}
      <Station layout={layout} scale={SCALE} place={place} description={description} glide={glide} state={state} paint={paint} chip={chips.transformateur} />
    </>
  );
}

const spots = new WeakMap<Site, { name: [number, number, number]; chip: [number, number, number] }>();
/** Places des étiquettes d'un bâtiment, gardées d'une image à l'autre. */
function spot(s: Site, kind: "name" | "chip") {
  if (!spots.has(s)) spots.set(s, { name: [s.x, 0.36, s.z + 0.88], chip: [s.x, s.plan.top + (s.info.vital ? 0.8 : 0.45), s.z] });
  return spots.get(s)![kind];
}

/** Valeur entre deux pas : le soleil avance sans à-coup. */
function between(values: number[] | undefined, at: number, fallback: number) {
  const a = values?.[Math.floor(at)] ?? fallback;
  return a + ((values?.[Math.floor(at) + 1] ?? a) - a) * (at - Math.floor(at));
}

const [HIGH, LOW, TOWARD] = [new Color(), new Color(), new Vector3()];

/** Règle la lumière sur le soleil de Safi à l'heure affichée. Les ombres sont visuelles et ne changent pas la production. */
function lightUp(d: Description, at: number, paint: Paint, light: DirectionalLight, dome: HemisphereLight, disc: Mesh, backdrop: Backdrop, wide: number): Sky {
  const elevation = between(d.sun_elevation, at, 45);
  const azimuth = degToRad(between(d.sun_azimuth, at, 180));
  const cloud = between(d.cloud, at, 0);
  const day = smoothstep(elevation, -7, 9);
  const dusk = clamp(1 - Math.abs(elevation - 3) / 17, 0, 1) * (1 - 0.6 * cloud);
  const up = elevation > -2;
  const height = degToRad(Math.max(elevation, 5)); // un soleil rasant donnerait des ombres sans fin
  if (up) TOWARD.set(Math.sin(azimuth) * Math.cos(height), Math.sin(height), -Math.cos(azimuth) * Math.cos(height));
  else TOWARD.set(-0.45, 0.8, 0.4); // lune de convention : assez de relief pour lire la nuit
  light.position.copy(TOWARD).multiplyScalar(wide * 1.6);
  light.color.copy(up ? paint["sunlight-low"] : paint.moonlight);
  if (up) light.color.lerp(paint.sunlight, smoothstep(elevation, 3, 28));
  light.intensity = up ? 2.5 * smoothstep(elevation, -2, 14) * (1 - 0.7 * cloud) : 1.1 * smoothstep(-elevation, 2, 9);
  const mixSky = (into: Color, night: Color, low: Color, noon: Color) => into.copy(night).lerp(noon, day).lerp(low, 0.85 * dusk);
  mixSky(HIGH, paint["sky-night-high"], paint["sky-dusk-high"], paint["sky-day-high"]);
  mixSky(LOW, paint["sky-night"], paint["sky-dusk"], paint["sky-day"]);
  dome.color.copy(LOW).lerp(paint.moonlight, 0.45 * (1 - day)).lerp(paint.sunlight, 0.5 * day);
  dome.groundColor.copy(paint.ground).lerp(LOW, 0.4);
  dome.intensity = 1.35 + 0.4 * day + 0.35 * cloud * day;
  backdrop.set(HIGH, LOW);
  disc.visible = elevation > -1;
  disc.position.copy(TOWARD).multiplyScalar(wide * 2.4);
  disc.scale.setScalar(wide * 0.07);
  return { day, night: 1 - smoothstep(elevation, -5, 7) };
}

/** Fond en dégradé, plein écran : le ciel de l'heure affichée. */
class Backdrop {
  readonly mesh: Mesh;
  private readonly material = new ShaderMaterial({
    uniforms: { high: { value: new Color() }, low: { value: new Color() } },
    vertexShader: "varying vec2 at; void main() { at = position.xy; gl_Position = vec4(position.xy, 1.0, 1.0); }",
    fragmentShader: `uniform vec3 high; uniform vec3 low; varying vec2 at;
      float grain(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453) - 0.5; }
      void main() {
        vec3 c = mix(low, high, smoothstep(-0.7, 1.05, at.y));
        c *= 1.0 - 0.1 * dot(at, at) * 0.5;
        gl_FragColor = vec4(c, 1.0);
        #include <colorspace_fragment>
        gl_FragColor.rgb += grain(gl_FragCoord.xy) / 255.0;
      }`,
    depthTest: false, depthWrite: false, toneMapped: false,
  });

  constructor() {
    this.mesh = new Mesh(new PlaneGeometry(2, 2), this.material);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = -10;
  }

  set(high: Color, low: Color) {
    this.material.uniforms.high.value.copy(high);
    this.material.uniforms.low.value.copy(low);
  }

  dispose() {
    this.mesh.geometry.dispose();
    this.material.dispose();
  }
}
