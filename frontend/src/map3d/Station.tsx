import { useMemo } from "react";
import { CatmullRomCurve3, TubeGeometry, Vector3 } from "three";
import { type Glide, useLive } from "../api/glide";
import { loadStatus } from "../map/Equipment";
import { type Layout, type Point, strokeFor } from "../map/layout";
import { fr } from "../theme";
import type { Description, State } from "../types";
import { Label } from "./Label";
import { type Paint, pick } from "./palette";

interface Props {
  layout: Layout;
  scale: number;
  place: (p: Point) => [number, number];
  description: Description;
  glide: Glide;
  state: State | null;
  paint: Paint;
  chip?: { text: string; alert: boolean };
}

/** Colonne technique : réseau national, transformateur, batterie commune et serveur central. */
export function Station(props: Props) {
  return props.state ? <Live {...props} state={props.state} /> : <Board {...props} />;
}

function Live(props: Props & { state: State }) {
  return <Board {...props} state={useLive(props.glide, props.state)} />;
}

const ARMS = [[1.95, 0.62], [2.4, 0.46]] as const;

function Board({ layout, scale, place, description, state, paint, chip }: Props) {
  const on = state?.grid ?? true;
  const kw = Math.abs(state?.transformer_kw ?? 0);
  const ratio = kw / description.capacity_kw;
  const status = pick(paint, loadStatus(ratio).color);
  const [gx, gz] = place(layout.grid);
  const [tx, tz] = place(layout.transformer);
  const [bx, bz] = place(layout.battery);
  const soc = state?.community?.soc ?? 0.5;
  const wire = on ? paint.grid : paint.alert;
  const steel = on ? paint.metal : paint.alert;
  // Trois câbles qui pendent du pylône au transformateur.
  const cables = useMemo(() => [-0.62, 0, 0.62].map((x) => {
    const [a, b] = [new Vector3(gx + x, x ? 1.9 : 2.75, gz), new Vector3(tx + x * 0.55, 1.32, tz - 0.1)];
    const middle = a.clone().lerp(b, 0.55).add(new Vector3(0, -0.38, 0));
    return new TubeGeometry(new CatmullRomCurve3([a, middle, b]), 24, 0.013, 5);
  }), [gx, gz, tx, tz]);
  const fill = Math.max(0.01, Math.min(1.3, ratio));
  const alive = state?.server;
  return (
    <>
      <group position={[gx, 0, gz]}>
        {[[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([x, z]) => (
          <mesh key={`${x}${z}`} position={[x * 0.17, 1.36, z * 0.17]} rotation={[-z * 0.1, 0, x * 0.1]} castShadow><cylinderGeometry args={[0.018, 0.03, 2.72, 6]} /><meshStandardMaterial color={steel} roughness={0.5} metalness={0.4} /></mesh>
        ))}
        {[0.45, 0.95, 1.4].map((y, i) => [0, Math.PI / 2].map((turn) => (
          <group key={`${y}${turn}`} rotation={[0, turn, 0]}>
            {[1, -1].map((s) => <mesh key={s} position={[0, y, 0.24 - i * 0.045]} rotation={[0, 0, s * 0.72]}><boxGeometry args={[0.7 - i * 0.12, 0.018, 0.018]} /><meshStandardMaterial color={steel} roughness={0.5} metalness={0.4} /></mesh>)}
          </group>
        )))}
        {ARMS.map(([y, half]) => (
          <group key={y}>
            <mesh position={[0, y, 0]} castShadow><boxGeometry args={[2 * half, 0.05, 0.07]} /><meshStandardMaterial color={steel} roughness={0.5} metalness={0.4} /></mesh>
            {[-1, 1].map((s) => <mesh key={s} position={[s * half, y - 0.09, 0]}><cylinderGeometry args={[0.03, 0.03, 0.14, 8]} /><meshStandardMaterial color={paint.trim} /></mesh>)}
          </group>
        ))}
        {!on && [0.7, -0.7].map((turn) => <mesh key={turn} position={[0, 1.5, 0.35]} rotation={[0, 0, turn]}><boxGeometry args={[1.5, 0.13, 0.06]} /><meshBasicMaterial color={paint.alert} toneMapped={false} /></mesh>)}
        <Label text={on ? "Réseau national" : "Réseau coupé"} at={[0, 3.15, 0]} ink={on ? paint.ink : paint.surface} back={on ? paint.surface : paint.alert} />
      </group>
      {cables.map((g, i) => <mesh key={i} geometry={g}><meshStandardMaterial color={wire} roughness={0.6} /></mesh>)}
      <mesh position={[(gx + tx) / 2, 0.06, (gz + tz) / 2]} scale={[Math.max(0.03, strokeFor(kw) * scale * 1.4), 0.03, Math.abs(tz - gz)]}><boxGeometry /><meshBasicMaterial color={wire} toneMapped={false} /></mesh>

      {/* Transformateur : cuve à ailettes, trois bornes, et la jauge. Pleine à la capacité (trait noir), rouge au-delà */}
      <group position={[tx, 0, tz]}>
        <mesh position={[0, 0.52, 0]} castShadow receiveShadow><boxGeometry args={[1.05, 0.86, 0.62]} /><meshStandardMaterial color={paint["wall-cool"]} roughness={0.7} /></mesh>
        {[-0.4, -0.24, -0.08, 0.08, 0.24, 0.4].map((x) => <mesh key={x} position={[x, 0.5, 0]} castShadow><boxGeometry args={[0.045, 0.66, 0.82]} /><meshStandardMaterial color={paint.metal} roughness={0.5} metalness={0.3} /></mesh>)}
        <mesh position={[0, 0.97, 0]} castShadow><boxGeometry args={[1.13, 0.06, 0.7]} /><meshStandardMaterial color={paint.metal} roughness={0.5} metalness={0.3} /></mesh>
        {[-0.34, 0, 0.34].map((x) => [0, 1, 2].map((k) => <mesh key={`${x}${k}`} position={[x, 1.04 + 0.08 * k, -0.1]} castShadow><cylinderGeometry args={[0.05, 0.075, 0.07, 14]} /><meshStandardMaterial color={paint.trim} roughness={0.35} /></mesh>))}
        <group position={[0.86, 0.06, 0.3]}>
          <mesh position={[0, 0.72, 0]} renderOrder={2}><boxGeometry args={[0.27, 1.44, 0.27]} /><meshStandardMaterial color={paint.trim} transparent opacity={0.6} depthWrite={false} /></mesh>
          <mesh position={[0, 0.55 * fill, 0]} scale={[1, 1.1 * fill, 1]}><boxGeometry args={[0.2, 1, 0.2]} /><meshBasicMaterial color={on ? status : paint.off} toneMapped={false} /></mesh>
          <mesh position={[0, 1.1, 0]}><boxGeometry args={[0.36, 0.035, 0.36]} /><meshBasicMaterial color={paint.ink} toneMapped={false} /></mesh>
        </group>
        <Label text={ratio > 1 ? `Surcharge : ${fr(kw, 0)} kW` : `${fr(kw, 0)} / ${fr(description.capacity_kw, 0)} kW`} at={[0, 1.75, 0.3]} ink={ratio > 1 ? paint.surface : paint.ink} back={ratio > 1 ? paint.alert : paint.surface} />
        {chip && <Label text={chip.text} at={[0, 2.35, 0.3]} ink={paint.surface} back={paint.ink} />}
      </group>

      {description.community_battery && (
        <group position={[bx, 0.05, bz]}>
          {[0.05, 1.5].map((y) => <mesh key={y} position={[0, y, 0]} castShadow receiveShadow><cylinderGeometry args={[0.6, 0.6, 0.1, 40]} /><meshStandardMaterial color={paint.metal} roughness={0.4} metalness={0.4} /></mesh>)}
          {[0, 1, 2, 3].map((k) => <mesh key={k} position={[0.57 * Math.cos((k + 0.5) * Math.PI / 2), 0.78, 0.57 * Math.sin((k + 0.5) * Math.PI / 2)]} castShadow><cylinderGeometry args={[0.022, 0.022, 1.42, 8]} /><meshStandardMaterial color={paint.metal} roughness={0.4} metalness={0.4} /></mesh>)}
          <mesh position={[0, 0.78, 0]} renderOrder={2}><cylinderGeometry args={[0.52, 0.52, 1.36, 40]} /><meshStandardMaterial color={paint["battery-soft"]} transparent opacity={0.38} depthWrite={false} roughness={0.15} /></mesh>
          <mesh position={[0, 0.1 + 0.68 * soc, 0]} scale={[1, Math.max(0.01, 1.36 * soc), 1]} castShadow><cylinderGeometry args={[0.47, 0.47, 1, 40]} /><meshStandardMaterial color={paint.battery} emissive={paint.battery} emissiveIntensity={0.35} roughness={0.4} /></mesh>
          <Label text={`Batterie commune ${fr(100 * soc, 0)} %`} at={[0, 2.0, 0]} ink={paint.ink} back={paint.surface} />
        </group>
      )}
      {alive !== null && alive !== undefined && (
        <group position={[bx, 0.03, (tz + bz) / 2]}>
          <mesh position={[0, 0.5, 0]} castShadow><boxGeometry args={[0.55, 1, 0.45]} /><meshStandardMaterial color={alive ? paint["panel-off"] : paint.alert} roughness={0.5} /></mesh>
          {[0.25, 0.45, 0.65, 0.85].map((y) => <mesh key={y} position={[0, y, 0.23]}><boxGeometry args={[0.42, 0.05, 0.02]} /><meshBasicMaterial color={alive ? paint.surface : paint.alert} toneMapped={false} /></mesh>)}
          <Label text={alive ? "Serveur central" : "Serveur en panne"} at={[0, 1.35, 0]} ink={alive ? paint.ink : paint.surface} back={alive ? paint.surface : paint.alert} />
        </group>
      )}
    </>
  );
}
