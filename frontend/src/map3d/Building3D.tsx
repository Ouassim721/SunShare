import { memo } from "react";
import type { ThreeEvent } from "@react-three/fiber";
import { shortLabel } from "../map/BuildingTile";
import type { BuildingInfo, BuildingState } from "../types";
import { Label } from "./Label";
import type { Paint } from "./palette";

const SIZE: Record<BuildingInfo["kind"], [number, number, number]> = { maison: [1.25, 1.0, 1.05], commerce: [1.5, 0.8, 1.15], ecole: [1.75, 1.15, 1.2], sante: [1.6, 1.25, 1.2], pompe: [0.9, 1.5, 0.9] };
const BALANCE_KW = 0.2;

interface Props {
  info: BuildingInfo;
  state?: BuildingState;
  at: [number, number];
  street: number; // -1 : la rue est au nord, 1 : au sud
  night: number; // 0 en plein jour, 1 en pleine nuit
  blackout: boolean;
  selected: boolean;
  chip?: { text: string; alert: boolean };
  paint: Paint;
  onSelect: (id: string) => void;
}

/** Une maison : chaque élément porte une information (A3). Le sol dit le bilan, les fenêtres la consommation, la colonne la batterie. */
export const Building3D = memo(function Building3D({ info, state, at, street, night, blackout, selected, chip, paint, onSelect }: Props) {
  const [w, h, d] = SIZE[info.kind];
  const net = state?.net ?? 0;
  const plot = !state ? paint.surface : net > BALANCE_KW ? paint["sun-soft"] : net < -BALANCE_KW ? paint["buy-soft"] : paint.surface;
  const dead = blackout && (state?.vital_ok === false || (state?.load ?? 0) < 0.03);
  const glow = dead ? 0 : Math.min(1, 0.25 + (state?.load ?? 0) / 2) * night;
  const producing = (state?.pv ?? 0) > 0.05;
  const cheating = !!state?.cheater && (!!state.excluded || (state.reputation ?? 1) < 0.995);
  const threatened = blackout && info.vital && state?.vital_ok === false;
  const rim = threatened || cheating ? paint.alert : selected ? paint.ink : info.priority ? paint.solidarity : paint.border;
  const front = (street * d) / 2;
  const click = (e: ThreeEvent<MouseEvent>) => { e.stopPropagation(); onSelect(info.id); };
  const point = (style: string) => (e: ThreeEvent<PointerEvent>) => { e.stopPropagation(); document.body.style.cursor = style; };
  return (
    <group position={[at[0], 0, at[1]]} onClick={click} onPointerOver={point("pointer")} onPointerOut={point("")}>
      {/* La parcelle : bilan de la maison, contour violet pour un foyer modeste, rouge pour une alerte */}
      <mesh position={[0, 0.02, 0]} receiveShadow><boxGeometry args={[2.16, 0.04, 1.6]} /><meshStandardMaterial color={rim} /></mesh>
      <mesh position={[0, 0.035, 0]} receiveShadow><boxGeometry args={[2.04, 0.05, 1.48]} /><meshStandardMaterial color={plot} /></mesh>

      {info.kind === "pompe" ? (
        <>
          <mesh position={[0, 0.45, 0]} castShadow><cylinderGeometry args={[0.12, 0.16, 0.9, 12]} /><meshStandardMaterial color={paint.wall} /></mesh>
          <mesh position={[0, 1.2, 0]} castShadow><cylinderGeometry args={[0.45, 0.4, 0.7, 20]} /><meshStandardMaterial color={paint.wall} emissive={paint.lamp} emissiveIntensity={glow * 0.5} /></mesh>
        </>
      ) : (
        <>
          <mesh position={[0, h / 2 + 0.05, 0]} castShadow receiveShadow><boxGeometry args={[w, h, d]} /><meshStandardMaterial color={paint.wall} /></mesh>
          <mesh position={[0, h + 0.08, 0]} castShadow><boxGeometry args={[w + 0.1, 0.07, d + 0.1]} /><meshStandardMaterial color={paint.roof} /></mesh>
          {/* Fenêtres : d'autant plus vives que la maison consomme */}
          {[[-0.3, 1], [0.3, 1], [-0.3, -1], [0.3, -1]].map(([x, side]) => (
            <mesh key={`${x} ${side}`} position={[x * w, h * 0.58, side * (d / 2 + 0.012)]}><boxGeometry args={[w * 0.22, h * 0.3, 0.02]} /><meshStandardMaterial color={paint.glass} emissive={paint.lamp} emissiveIntensity={1.6 * glow} /></mesh>
          ))}
          <mesh position={[0, h * 0.27, front + street * 0.012]}><boxGeometry args={[0.2, h * 0.5, 0.02]} /><meshStandardMaterial color={paint.roof} /></mesh>
        </>
      )}

      {/* Panneaux : orientation réelle ; éclat selon la production ; barrés quand du soleil est perdu */}
      {info.pv_kwp > 0 && (
        <group position={[0, h + 0.3, 0]} rotation={[0, Math.PI - ((info.azimuth ?? 180) * Math.PI) / 180, 0]}>
          <mesh rotation={[((info.tilt ?? 25) * Math.PI) / 180, 0, 0]} castShadow>
            <boxGeometry args={[0.82, 0.03, 0.56]} />
            <meshStandardMaterial color={producing ? paint.solar : paint.off} emissive={paint.solar} emissiveIntensity={producing ? 0.25 + 0.6 * Math.min(1, (state?.pv ?? 0) / info.pv_kwp) : 0} metalness={0.1} roughness={0.4} />
          </mesh>
          {(state?.lost ?? 0) > 0.05 && <mesh rotation={[((info.tilt ?? 25) * Math.PI) / 180, 0.6, 0]} position={[0, 0.04, 0.02]}><boxGeometry args={[1.15, 0.04, 0.07]} /><meshBasicMaterial color={paint.ink} /></mesh>}
        </group>
      )}

      {/* Colonne contre le mur : niveau de la batterie */}
      {info.battery_kwh > 0 && state?.soc !== undefined && (
        <group position={[w / 2 + 0.12, 0.05, -front * 0.4]}>
          <mesh position={[0, 0.4, 0]}><boxGeometry args={[0.17, 0.8, 0.17]} /><meshStandardMaterial color={paint["battery-soft"]} transparent opacity={0.55} /></mesh>
          <mesh position={[0, 0.4 * Math.max(0.02, state.soc), 0]}><boxGeometry args={[0.18, 0.8 * Math.max(0.02, state.soc), 0.18]} /><meshStandardMaterial color={paint.battery} emissive={paint.battery} emissiveIntensity={0.25} /></mesh>
        </group>
      )}

      {info.car && (
        <group position={[-w / 2 - 0.2, 0.05, front * 0.55]}>
          <mesh position={[0, 0.12, 0]} castShadow><boxGeometry args={[0.24, 0.14, 0.5]} /><meshStandardMaterial color={paint.muted} /></mesh>
          <mesh position={[0, 0.23, 0]} castShadow><boxGeometry args={[0.2, 0.1, 0.27]} /><meshStandardMaterial color={paint.glass} /></mesh>
          {state?.car_on && <mesh position={[0.17, 0.33, 0]}><sphereGeometry args={[0.07, 12, 12]} /><meshBasicMaterial color={paint.battery} /></mesh>}
        </group>
      )}

      {info.vital && (
        <group position={[-w / 2 + 0.2, h + 0.34, front * 0.5]}>
          <mesh><boxGeometry args={[0.32, 0.1, 0.1]} /><meshBasicMaterial color={threatened ? paint.alert : paint.ink} /></mesh>
          <mesh><boxGeometry args={[0.1, 0.32, 0.1]} /><meshBasicMaterial color={threatened ? paint.alert : paint.ink} /></mesh>
        </group>
      )}
      <Label text={shortLabel(info)} at={[0, 0.22, d / 2 + 0.2]} ink={paint.ink} back={paint.surface} size={0.3} />
      {chip && <Label text={chip.text} at={[0, h + 1.0, 0]} ink={paint.surface} back={chip.alert ? paint.alert : paint.ink} size={0.36} />}
    </group>
  );
});
