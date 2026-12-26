import { useExpert } from "../settings";
import { COLOR, fr } from "../theme";
import type { State } from "../types";

interface Counter {
  label: string;
  unit: string;
  value: (s: State) => string;
  alert?: (s: State) => boolean;
}

const vital = (s: State) => (s.totals.vital_need_kwh > 0 ? 100 * (1 - s.totals.vital_missing_kwh / s.totals.vital_need_kwh) : 100);

const COUNTERS: Record<string, Counter> = {
  lost: { label: "Soleil perdu", unit: "kWh", value: (s) => fr(s.totals.lost_kwh, 0), alert: (s) => s.totals.lost_kwh >= 1 },
  self: { label: "Soleil utilisé ici", unit: "%", value: (s) => (s.totals.self_pct === null ? "–" : fr(s.totals.self_pct, 0)) },
  shared: { label: "Échangé entre voisins", unit: "kWh", value: (s) => fr(s.totals.shared_kwh, 0) },
  solidarity: { label: "Énergie solidaire", unit: "kWh", value: (s) => fr(s.totals.solidarity_kwh, 1) },
  overload: { label: "Surcharge", unit: "h", value: (s) => fr(s.totals.overload_h, 2), alert: (s) => s.totals.overload_h > 0 },
  moved: { label: "Recharges décalées", unit: "kWh", value: (s) => fr(s.totals.moved_kwh, 1) },
  gini: { label: "Gini de l'effort", unit: "", value: (s) => fr(s.effort.gini, 2) },
  modest: { label: "Effort des foyers modestes", unit: "% du revenu", value: (s) => fr(s.effort.modeste, 1) },
  raw: { label: "Courbes privées envoyées", unit: "octet", value: (s) => fr(s.totals.raw_kb * 1024, 0), alert: (s) => s.totals.raw_kb > 0 },
  cheat: { label: "Pertes dues à la triche", unit: "DH", value: (s) => fr(s.totals.cheat_loss_dh, 2), alert: (s) => s.totals.cheat_loss_dh > 1 },
  vital: { label: "Besoins vitaux servis", unit: "%", value: (s) => fr(vital(s), 0), alert: (s) => vital(s) < 99.5 },
};

function AlertMark() {
  return (
    <svg className="alert-mark" width="18" height="18" viewBox="0 0 18 18" role="img" aria-label="Alerte">
      <circle cx="9" cy="9" r="9" fill={COLOR.alert} />
      <path d="M9 4.2v5.6M9 13.2v.1" stroke={COLOR.onColor} strokeWidth="2.2" strokeLinecap="round" />
    </svg>
  );
}

/** Quatre compteurs au plus : ceux de l'acte d'abord, les indicateurs de base ensuite. */
export function Counters({ state, highlight }: { state: State; highlight: string[] }) {
  const expert = useExpert();
  const focus = highlight.map((k) => (k === "gini" && !expert ? "modest" : k)); // un indice en Expert, une part du revenu en Simple
  const shown = [...new Set([...focus, "lost", "shared", "overload", "self"])].slice(0, 4);
  return (
    <div className="counters">
      {shown.map((key) => {
        const c = COUNTERS[key];
        const alert = c.alert?.(state) ?? false;
        return (
          <div key={key} className={`counter${focus.includes(key) ? " focus" : ""}`}>
            <span>{c.label}</span>
            <strong>{c.value(state)}<small> {c.unit}</small></strong>
            {alert && <AlertMark />}
          </div>
        );
      })}
    </div>
  );
}
