import { clockLabel, COLOR, fr, PERIOD } from "../theme";
import type { Description, State } from "../types";

const W = 230;
const H = 46;

const between = (values: number[], at: number) => {
  const a = values[Math.floor(at)] ?? 0;
  return a + ((values[Math.floor(at) + 1] ?? a) - a) * (at - Math.floor(at));
};

/** Bandeau de la journée : soleil sur son arc, horloge, météo et tarif. Cliquer sur l'arc change l'heure.
 *  Scénario de plusieurs jours : l'arc montre la journée en cours, et le clic reste dans cette journée. */
export function DayArc({ description, state, fine, onGoto }: { description: Description; state: State | null; fine: boolean; onGoto: (hour: number) => void }) {
  const step = state?.step ?? 0;
  const { sunrise, sunset, steps, steps_per_day: perDay } = description;
  const days = Math.round(steps / perDay);
  const at = state?.at ?? step;
  const slot = at % perDay; // position dans la journée : 0 = 7 h
  const isDay = slot >= sunrise && slot <= sunset;
  const toX = (s: number) => 8 + ((W - 16) * s) / (perDay - 1);
  const height = (s: number) => {
    const p = (s - sunrise) / Math.max(1, sunset - sunrise);
    return H - 10 - Math.sin(Math.PI * Math.min(1, Math.max(0, p))) * (H - 20);
  };
  const arc = Array.from({ length: 41 }, (_, i) => sunrise + ((sunset - sunrise) * i) / 40);
  const path = arc.map((s, i) => `${i ? "L" : "M"}${toX(s).toFixed(1)} ${height(s).toFixed(1)}`).join("");
  const cloud = description.cloud[step] ?? 0;
  return (
    <div className="day">
      {days > 1 && <div className="day-number">Jour {Math.floor(step / perDay) + 1} / {days}</div>}
      <div className="clock" aria-live="off">{clockLabel(description.labels, at, (24 * 60) / perDay, fine ? 1 : 5)}</div>
      <svg width={W} height={H} role="img" aria-label="Position du soleil ; cliquez pour changer d'heure" className="arc"
        onClick={(e) => {
          const box = e.currentTarget.getBoundingClientRect();
          const s = Math.round(((e.clientX - box.left - 8) / (W - 16)) * (perDay - 1));
          const [h, m] = description.labels[Math.min(perDay - 1, Math.max(0, s))].split(":").map(Number);
          onGoto(h + m / 60);
        }}>
        <line x1={8} x2={W - 8} y1={H - 10} y2={H - 10} stroke={COLOR.border} />
        <path d={path} fill="none" stroke={COLOR.arc} strokeWidth={1.5} />
        {isDay ? (
          <circle cx={toX(slot)} cy={height(slot)} r={7} fill={COLOR.solar} stroke={COLOR.solarEdge} strokeWidth={1.5} />
        ) : (
          <circle cx={toX(slot)} cy={H - 10} r={5} fill={COLOR.surface} stroke={COLOR.muted} strokeWidth={1.8} />
        )}
      </svg>
      <div className="weather">
        <WeatherIcon cloud={cloud} night={!isDay} />
        <span>{fr(between(description.temp, at), 0)} °C</span>
      </div>
      <div className="tariff">
        <span>{PERIOD[state?.period ?? description.periods[0]]}</span>
        <b>{fr(description.retail[step] ?? 0, 2)} DH/kWh</b>
      </div>
    </div>
  );
}

function WeatherIcon({ cloud, night }: { cloud: number; night: boolean }) {
  const cloudy = cloud > 0.25;
  return (
    <svg width={30} height={24} viewBox="0 0 30 24" aria-label={cloudy ? "nuageux" : night ? "nuit claire" : "ensoleillé"} role="img">
      {night ? (
        <path d="M17 4a7.5 7.5 0 1 0 5 12.5A8.5 8.5 0 0 1 17 4z" fill="none" stroke={COLOR.muted} strokeWidth={1.6} />
      ) : (
        <circle cx={cloudy ? 18 : 15} cy={cloudy ? 9 : 12} r={5.5} fill={COLOR.solar} stroke={COLOR.solarEdge} />
      )}
      {cloudy && <path d="M8 20h13a4 4 0 0 0 .5-8 6 6 0 0 0-11.5-1.4A4.8 4.8 0 0 0 8 20z" fill={COLOR.surface} stroke={COLOR.muted} strokeWidth={1.6} />}
    </svg>
  );
}
