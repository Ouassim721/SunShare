import { Live } from "../api/glide";
import type { Simulation } from "../api/useSimulation";
import { DayArc } from "./DayArc";

const SPEEDS = [
  { value: 1 / 15, label: "1 min/s" },
  { value: 1, label: "15 min/s" },
  { value: 2, label: "30 min/s" },
  { value: 4, label: "1 h/s" },
];

interface Props {
  sim: Simulation;
  speed: number;
  locked: boolean; // pendant le jeu, c'est la partie qui fait avancer la journée
  onSpeed: (value: number) => void;
}

/** L'heure, la météo, le tarif et la lecture de la journée. */
export function PlayerBar({ sim, speed, locked, onSpeed }: Props) {
  if (!sim.init || !sim.state) return null;
  const off = sim.finished || locked;
  return (
    <div className="clockbar">
      <Live glide={sim.glide} state={sim.state}>
        {(state) => <DayArc description={sim.init!} state={state} fine={speed < 1} onGoto={(hour) => sim.send({ cmd: "goto", hour })} />}
      </Live>
      <div className="player" role="group" aria-label="Lecture">
        <button className="play" onClick={() => sim.send({ cmd: sim.playing ? "pause" : "play" })} disabled={off} aria-label={sim.playing ? "Pause" : "Lecture"}>{sim.playing ? "❚❚" : "▶"}</button>
        <button onClick={() => sim.send({ cmd: "step" })} disabled={off} title="Avancer de 15 minutes (touche S)">+15 min</button>
        <select value={speed} aria-label="Vitesse" onChange={(e) => onSpeed(Number(e.target.value))}>
          {SPEEDS.map((s) => <option key={s.label} value={s.value}>{s.label}</option>)}
        </select>
      </div>
    </div>
  );
}
