import { useEffect, useMemo, useRef } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Color, type DirectionalLight, type Group, MathUtils, PCFShadowMap, Vector3 } from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { loadStatus } from "../map/Equipment";
import { computeLayout, lengthOf, type Point, type Route, routesOf, segmentsOf, strokeFor } from "../map/layout";
import { FLOW, fr } from "../theme";
import type { Description, State } from "../types";
import { Building3D } from "./Building3D";
import { Label } from "./Label";
import { type Paint, pick, usePaint } from "./palette";

const SCALE = 1 / 42; // unités du plan 2D -> unités 3D : mêmes rues, mêmes voies
const MOVING = 16;
const SPEED = 1.7;

export type View = "ensemble" | "rue" | "transformateur" | "sante";

interface Props {
  description: Description;
  state: State | null;
  selected: string | null;
  playing: boolean;
  view: View;
  chips: Record<string, { text: string; alert: boolean }>;
  onSelect: (id: string | null) => void;
}

/** Le quartier en trois dimensions. Rien n'est dessiné en continu : une image par changement (A3). */
export default function Scene(props: Props) {
  const paint = usePaint();
  return (
    <Canvas className="scene" flat frameloop="demand" shadows={{ type: PCFShadowMap }} dpr={[1, 1.5]} camera={{ fov: 32, near: 0.5, far: 120 }} gl={{ antialias: true, powerPreference: "high-performance" }}
      onPointerMissed={() => props.selected && props.onSelect(null)} role="img" aria-label="Quartier en 3D. La vue 2D donne les mêmes informations au clavier.">
      <World {...props} paint={paint} />
    </Canvas>
  );
}

function World({ description, state, selected, playing, view, chips, onSelect, paint }: Props & { paint: Paint }) {
  const layout = useMemo(() => computeLayout(description.buildings, description.columns), [description]);
  const invalidate = useThree((s) => s.invalidate);
  const place = (p: Point): [number, number] => [(p.x - layout.width / 2) * SCALE, (p.y - layout.height / 2) * SCALE];
  const step = state?.step ?? 0;
  const elevation = description.sun_elevation?.[step] ?? 45;
  const azimuth = description.sun_azimuth?.[step] ?? 180;
  const day = MathUtils.smoothstep(elevation, -6, 12); // 0 la nuit, 1 dès que le soleil est haut
  const cloud = description.cloud[step] ?? 0;
  const blackout = state?.grid === false;
  const sky = useMemo(() => new Color().lerpColors(paint["sky-night"], paint["sky-day"], day), [day, paint]);
  const routes = useMemo(() => (state ? routesOf(layout, state) : []), [layout, state]);
  const segments = useMemo(() => segmentsOf(layout, routes), [layout, routes]);
  const byId = new Map(state?.buildings.map((b) => [b.id, b]));
  const center = (y: number) => (y - layout.height / 2) * SCALE;
  const width = layout.width * SCALE;
  const trunk = (layout.trunkX - layout.width / 2) * SCALE;
  useEffect(() => invalidate());

  return (
    <>
      <color attach="background" args={[sky]} />
      <CameraRig view={view} layout={layout} description={description} />
      <Sun azimuth={azimuth} elevation={elevation} power={day * (1 - 0.6 * cloud)} paint={paint} />
      <ambientLight intensity={0.6 + 0.6 * day} />
      <hemisphereLight args={[paint.surface, paint.ground, 0.3 + 0.3 * day]} />

      <mesh position={[0, -0.06, 0]} receiveShadow><boxGeometry args={[width + 3, 0.1, layout.height * SCALE + 3]} /><meshStandardMaterial color={paint.ground} /></mesh>
      {layout.streets.map((y) => <mesh key={y} position={[(trunk + width / 2) / 2, 0, center(y)]} receiveShadow><boxGeometry args={[width / 2 - trunk + 0.5, 0.03, 1.12]} /><meshStandardMaterial color={paint.road} /></mesh>)}
      <mesh position={[trunk, 0, 0]} receiveShadow><boxGeometry args={[1.0, 0.03, layout.height * SCALE]} /><meshStandardMaterial color={paint.road} /></mesh>

      {/* Mêmes voies, mêmes couleurs, même épaisseur qu'en 2D */}
      {segments.map((s) => {
        const [ax, az] = place(s.a);
        const [bx, bz] = place(s.b);
        const thick = strokeFor(s.kw) * SCALE * 1.25;
        const along = Math.abs(bx - ax) > Math.abs(bz - az);
        return (
          <mesh key={s.key} position={[(ax + bx) / 2, 0.05, (az + bz) / 2]}>
            <boxGeometry args={[along ? Math.abs(bx - ax) + thick : thick, 0.04, along ? thick : Math.abs(bz - az) + thick]} />
            <meshBasicMaterial color={pick(paint, FLOW[s.kind].color)} />
          </mesh>
        );
      })}
      <Pulses routes={routes} place={place} playing={playing} paint={paint} />

      {description.buildings.map((b) => {
        const h = layout.house.get(b.id)!;
        return <Building3D key={b.id} info={b} state={byId.get(b.id)} at={place(h.center)} street={h.above ? 1 : -1} night={1 - day} blackout={blackout} selected={selected === b.id} chip={chips[b.id]} paint={paint} onSelect={onSelect} />;
      })}
      <Station layout={layout} place={place} description={description} state={state} paint={paint} chip={chips.transformateur} />
    </>
  );
}

/** Lumière du soleil de Safi à l'heure simulée ; les ombres sont visuelles et ne changent pas la production. */
function Sun({ azimuth, elevation, power, paint }: { azimuth: number; elevation: number; power: number; paint: Paint }) {
  const light = useRef<DirectionalLight>(null);
  const [az, el] = [MathUtils.degToRad(azimuth), MathUtils.degToRad(Math.max(elevation, 2))];
  const toward = new Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), -Math.cos(az) * Math.cos(el));
  const at = toward.clone().multiplyScalar(24);
  return (
    <>
      <directionalLight ref={light} position={at} intensity={1.8 * power} castShadow={power > 0.02} shadow-mapSize={[2048, 2048]} shadow-bias={-0.0006} shadow-normalBias={0.03}
        shadow-camera-left={-14} shadow-camera-right={14} shadow-camera-top={11} shadow-camera-bottom={-11} shadow-camera-near={2} shadow-camera-far={60} />
      {elevation > -1 && <mesh position={toward.multiplyScalar(32)}><sphereGeometry args={[1.1, 24, 24]} /><meshBasicMaterial color={paint.solar} toneMapped={false} /></mesh>}
    </>
  );
}

/** Points qui glissent dans le sens de l'énergie, seulement pendant la lecture. */
function Pulses({ routes, place, playing, paint }: { routes: Route[]; place: (p: Point) => [number, number]; playing: boolean; paint: Paint }) {
  const group = useRef<Group>(null);
  const calm = useMemo(() => matchMedia("(prefers-reduced-motion: reduce)").matches, []);
  const moving = useMemo(() => [...routes].sort((a, b) => b.kw - a.kw).slice(0, MOVING), [routes]);
  useFrame(({ clock, invalidate }) => {
    if (!group.current || calm) return;
    group.current.children.forEach((dot, i) => {
      const r = moving[i];
      if (!r) return;
      const total = lengthOf(r.points);
      let left = ((clock.elapsedTime * SPEED) / SCALE + i * 37) % total;
      for (let k = 1; k < r.points.length; k++) {
        const [a, b] = [r.points[k - 1], r.points[k]];
        const size = Math.abs(b.x - a.x) + Math.abs(b.y - a.y);
        if (left <= size) {
          const t = size ? left / size : 0;
          const [x, z] = place({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t });
          dot.position.set(x, 0.12, z);
          break;
        }
        left -= size;
      }
    });
    if (playing) invalidate(); // en pause, aucune image de plus
  });
  if (calm) return null;
  return <group ref={group}>{moving.map((r) => <mesh key={r.key}><sphereGeometry args={[0.085, 10, 10]} /><meshBasicMaterial color={pick(paint, FLOW[r.kind].color)} /></mesh>)}</group>;
}

/** Réseau national, transformateur, batterie commune et serveur central. */
function Station({ layout, place, description, state, paint, chip }: { layout: ReturnType<typeof computeLayout>; place: (p: Point) => [number, number]; description: Description; state: State | null; paint: Paint; chip?: { text: string; alert: boolean } }) {
  const on = state?.grid ?? true;
  const kw = Math.abs(state?.transformer_kw ?? 0);
  const ratio = kw / description.capacity_kw;
  const status = pick(paint, loadStatus(ratio).color);
  const [gx, gz] = place(layout.grid);
  const [tx, tz] = place(layout.transformer);
  const [bx, bz] = place(layout.battery);
  const soc = state?.community?.soc ?? 0.5;
  const wire = on ? paint.grid : paint.alert;
  return (
    <>
      <group position={[gx, 0, gz]}>
        {[-0.3, 0.3].map((x) => <mesh key={x} position={[x * 0.6, 0.95, 0]} rotation={[0, 0, x * 0.35]} castShadow><cylinderGeometry args={[0.04, 0.06, 1.9, 8]} /><meshStandardMaterial color={wire} /></mesh>)}
        {[1.25, 1.65].map((y) => <mesh key={y} position={[0, y, 0]} castShadow><boxGeometry args={[1.1, 0.06, 0.06]} /><meshStandardMaterial color={wire} /></mesh>)}
        {!on && <mesh position={[0, 1.1, 0.1]} rotation={[0, 0, 0.8]}><boxGeometry args={[2, 0.12, 0.08]} /><meshBasicMaterial color={paint.alert} /></mesh>}
        <Label text={on ? "Réseau national" : "Réseau coupé"} at={[0, 2.25, 0]} ink={on ? paint.ink : paint.surface} back={on ? paint.surface : paint.alert} />
      </group>
      <mesh position={[(gx + tx) / 2, 0.06, (gz + tz) / 2]}><boxGeometry args={[Math.max(0.04, strokeFor(kw) * SCALE * 1.4), 0.05, Math.abs(tz - gz)]} /><meshBasicMaterial color={wire} /></mesh>

      {/* Jauge : pleine à la capacité (trait noir), rouge au-delà */}
      <group position={[tx, 0, tz]}>
        <mesh position={[0, 0.45, 0]} castShadow><boxGeometry args={[1.3, 0.9, 0.9]} /><meshStandardMaterial color={paint.wall} /></mesh>
        <mesh position={[0, 1.55, 0]}><boxGeometry args={[0.36, 1.3, 0.36]} /><meshStandardMaterial color={paint.border} transparent opacity={0.4} /></mesh>
        <mesh position={[0, 0.9 + 0.5 * Math.min(1.3, ratio), 0]}><boxGeometry args={[0.38, Math.max(0.01, Math.min(1.3, ratio)), 0.38]} /><meshBasicMaterial color={on ? status : paint.off} /></mesh>
        <mesh position={[0, 1.9, 0]}><boxGeometry args={[0.56, 0.04, 0.56]} /><meshBasicMaterial color={paint.ink} /></mesh>
        <Label text={ratio > 1 ? `Surcharge : ${fr(kw, 0)} kW` : `${fr(kw, 0)} / ${fr(description.capacity_kw, 0)} kW`} at={[0, 2.55, 0]} ink={ratio > 1 ? paint.surface : paint.ink} back={ratio > 1 ? paint.alert : paint.surface} />
        {chip && <Label text={chip.text} at={[0, 3.05, 0]} ink={paint.surface} back={paint.ink} />}
      </group>

      {description.community_battery && (
        <group position={[bx, 0, bz]}>
          <mesh position={[0, 0.75, 0]}><cylinderGeometry args={[0.52, 0.52, 1.5, 24]} /><meshStandardMaterial color={paint["battery-soft"]} transparent opacity={0.45} /></mesh>
          <mesh position={[0, 0.75 * soc, 0]} castShadow><cylinderGeometry args={[0.5, 0.5, Math.max(0.02, 1.5 * soc), 24]} /><meshStandardMaterial color={paint.battery} emissive={paint.battery} emissiveIntensity={0.15} /></mesh>
          <Label text={`Batterie commune ${fr(100 * soc, 0)} %`} at={[0, 1.95, 0]} ink={paint.ink} back={paint.surface} />
        </group>
      )}
      {state?.server !== null && state?.server !== undefined && (
        <group position={[bx, 0, (tz + bz) / 2]}>
          <mesh position={[0, 0.5, 0]} castShadow><boxGeometry args={[0.5, 1, 0.4]} /><meshStandardMaterial color={state.server ? paint.ink : paint.alert} /></mesh>
          <Label text={state.server ? "Serveur central" : "Serveur en panne"} at={[0, 1.3, 0]} ink={state.server ? paint.ink : paint.surface} back={state.server ? paint.surface : paint.alert} />
        </group>
      )}
    </>
  );
}

/** Caméra : quatre vues prêtes, puis libre (glisser pour tourner, molette pour s'approcher). */
function CameraRig({ view, layout, description }: { view: View; layout: ReturnType<typeof computeLayout>; description: Description }) {
  const { camera, gl, invalidate, size } = useThree();
  const controls = useRef<OrbitControls | null>(null);
  useEffect(() => {
    const orbit = new OrbitControls(camera, gl.domElement);
    orbit.maxPolarAngle = 1.45; // jamais sous le sol
    orbit.minDistance = 5;
    orbit.maxDistance = 48;
    orbit.enableDamping = false;
    const draw = () => invalidate();
    orbit.addEventListener("change", draw);
    controls.current = orbit;
    return () => { orbit.removeEventListener("change", draw); orbit.dispose(); };
  }, [camera, gl, invalidate]);
  useEffect(() => {
    const x = (v: number) => (v - layout.width / 2) * SCALE;
    const z = (v: number) => (v - layout.height / 2) * SCALE;
    const care = description.buildings.find((b) => b.kind === "sante");
    const spot = care && layout.house.get(care.id)!.center;
    const wide = (layout.width * SCALE) / Math.min(1.9, Math.max(0.9, size.width / size.height)); // recule si la zone est étroite
    const views: Record<View, [Vector3, Vector3]> = {
      ensemble: [new Vector3(-0.3, 0, 0.6), new Vector3(-0.3, wide * 1.3, wide * 1.42)],
      rue: [new Vector3(0, 0.2, z(layout.streets[0])), new Vector3((layout.width * SCALE) / 2 + 3.2, 3.1, z(layout.streets[0]) + 0.5)],
      transformateur: [new Vector3(x(layout.transformer.x) + 1.1, 1.0, 0), new Vector3(x(layout.transformer.x) + 3, 4.4, 9.5)],
      sante: [new Vector3(spot ? x(spot.x) : 0, 0.6, spot ? z(spot.y) : 0), new Vector3((spot ? x(spot.x) : 0) + 3.2, 4.2, (spot ? z(spot.y) : 0) + 7.6)],
    };
    const [target, position] = views[view];
    camera.position.copy(position);
    controls.current?.target.copy(target);
    controls.current?.update();
    invalidate();
  }, [camera, description, invalidate, layout, size.height, size.width, view]);
  return null;
}
