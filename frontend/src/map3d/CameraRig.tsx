// Rôle : la caméra. Quatre vues prêtes, cadrées sur tout ce qu'elles doivent montrer, puis libre à la souris.
import { useEffect, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import { type PerspectiveCamera, Vector3 } from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";

export type View = "ensemble" | "rue" | "transformateur" | "sante";
/** Ce qu'une vue doit montrer (boîte), et d'où on la regarde. */
export interface Shot { min: [number, number, number]; max: [number, number, number]; from: [number, number, number] }

const TRAVEL_S = 1;
const MARGIN = { side: 0.95, top: 0.86, bottom: 0.93 }; // part de l'écran utilisée ; en haut, la place des boutons

/** Recule juste assez pour que les huit coins de la boîte tiennent dans l'image. */
function frame(camera: PerspectiveCamera, shot: Shot): { target: Vector3; position: Vector3 } {
  const probe = camera.clone();
  probe.far = 5000; // la recherche passe par des distances que la vraie caméra ne prend jamais
  const [min, max] = [new Vector3(...shot.min), new Vector3(...shot.max)];
  const target = min.clone().add(max).multiplyScalar(0.5);
  const from = new Vector3(...shot.from).normalize();
  const corners = Array.from({ length: 8 }, (_, i) => new Vector3(i & 1 ? max.x : min.x, i & 2 ? max.y : min.y, i & 4 ? max.z : min.z));
  const span = (distance: number) => {
    probe.position.copy(target).addScaledVector(from, distance);
    probe.lookAt(target);
    probe.updateMatrixWorld();
    probe.updateProjectionMatrix();
    const seen = corners.map((c) => c.clone().project(probe));
    return { low: Math.min(...seen.map((p) => p.y)), high: Math.max(...seen.map((p) => p.y)), left: Math.min(...seen.map((p) => p.x)), right: Math.max(...seen.map((p) => p.x)), behind: seen.some((p) => p.z > 1) };
  };
  // Deux passes : trouver la distance, recentrer sur ce qui est vraiment vu, recommencer.
  let distance = 10;
  for (let pass = 0; pass < 5; pass++) {
    let [near, far] = [1, 400];
    for (let i = 0; i < 26; i++) {
      distance = (near + far) / 2;
      const s = span(distance);
      const fits = !s.behind && s.right - s.left <= 2 * MARGIN.side && s.high - s.low <= MARGIN.top + MARGIN.bottom;
      if (fits) far = distance;
      else near = distance;
    }
    const s = span(distance);
    const half = distance * Math.tan((camera.fov * Math.PI) / 360);
    const right = new Vector3(1, 0, 0).applyQuaternion(probe.quaternion);
    const up = new Vector3(0, 1, 0).applyQuaternion(probe.quaternion);
    target.addScaledVector(right, ((s.left + s.right) / 2) * half * camera.aspect);
    target.addScaledVector(up, ((s.low + s.high - MARGIN.top + MARGIN.bottom) / 2) * half);
  }
  return { target, position: target.clone().addScaledVector(from, distance) };
}

const ease = (t: number) => (t < 0.5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2);

export function CameraRig({ view, shots }: { view: View; shots: Record<View, Shot> }) {
  const { camera, gl, invalidate, size } = useThree();
  const controls = useRef<OrbitControls | null>(null);
  const travel = useRef<{ start: number; from: [Vector3, Vector3]; to: [Vector3, Vector3] } | null>(null);
  const shown = useRef<View | null>(null);
  useEffect(() => {
    const orbit = new OrbitControls(camera, gl.domElement);
    orbit.maxPolarAngle = 1.47; // jamais sous le sol
    orbit.minDistance = 4;
    orbit.enableDamping = true;
    orbit.dampingFactor = 0.12;
    const draw = () => invalidate();
    const take = () => { travel.current = null; }; // la main de l'utilisateur passe avant le trajet
    orbit.addEventListener("change", draw);
    orbit.addEventListener("start", take);
    controls.current = orbit;
    return () => {
      orbit.removeEventListener("change", draw);
      orbit.removeEventListener("start", take);
      orbit.dispose();
    };
  }, [camera, gl, invalidate]);
  useEffect(() => {
    const orbit = controls.current!;
    const lens = camera as PerspectiveCamera;
    const goal = frame(lens, shots[view]);
    const reach = goal.position.distanceTo(goal.target);
    orbit.maxDistance = Math.max(48, reach * 1.6);
    lens.far = Math.max(140, reach * 4);
    lens.updateProjectionMatrix();
    const cut = shown.current === null || shown.current === view || matchMedia("(prefers-reduced-motion: reduce)").matches;
    shown.current = view;
    if (cut) {
      travel.current = null;
      camera.position.copy(goal.position);
      orbit.target.copy(goal.target);
      orbit.update();
    } else travel.current = { start: performance.now(), from: [camera.position.clone(), orbit.target.clone()], to: [goal.position, goal.target] };
    invalidate();
  }, [camera, invalidate, shots, size.height, size.width, view]);
  useFrame(() => {
    const orbit = controls.current;
    const trip = travel.current;
    if (!orbit) return;
    if (trip) {
      const t = Math.min(1, (performance.now() - trip.start) / 1000 / TRAVEL_S);
      camera.position.lerpVectors(trip.from[0], trip.to[0], ease(t));
      orbit.target.lerpVectors(trip.from[1], trip.to[1], ease(t));
      if (t >= 1) travel.current = null;
      invalidate();
    }
    orbit.update(); // amortit la fin du geste, puis se tait
  });
  return null;
}
