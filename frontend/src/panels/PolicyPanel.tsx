import { useState } from "react";
import { useRest } from "../api/useSimulation";
import { useExpert } from "../settings";
import { COLOR } from "../theme";

interface Policy {
  available: boolean;
  actions: string[];
  hours: number[];
  cells: number[][];
  contexts: { sun: number; price: number }[];
}

// Les actions sont aussi écrites dans les cases : la couleur n'est jamais seule à porter le sens.
const STYLE = [
  { name: "Charger", letter: "C", fill: COLOR.batteryCell, ink: COLOR.onColor },
  { name: "Décharger", letter: "D", fill: COLOR.batteryHalf, ink: COLOR.ink },
  { name: "Vendre", letter: "V", fill: COLOR.p2p, ink: COLOR.onColor },
  { name: "Attendre", letter: "", fill: COLOR.street, ink: COLOR.ink },
];
const SUN = ["soleil faible", "soleil moyen", "soleil fort"];
const PRICE = ["prix bas", "prix moyen", "prix haut"];

/** Carte de politique (P7) : l'action recommandée par l'algorithme selon l'heure et le niveau de batterie. */
export function PolicyPanel() {
  const [name, setName] = useState<"B3-PD" | "B3">("B3-PD");
  const expert = useExpert();
  const policy = useRest<Policy>(name === "B3" ? "policy?name=B3" : "policy");
  if (!policy) return <p className="empty">Chargement…</p>;
  if (!policy.available) return <p className="empty">Politiques non entraînées : lancez « make train ».</p>;
  const levels = policy.cells[0].length;
  return (
    <div>
      <div className="chips">
        <button className={name === "B3-PD" ? "chip-button on" : "chip-button"} onClick={() => setName("B3-PD")}>{expert ? "Programmation dynamique" : "Calculée"}</button>
        <button className={name === "B3" ? "chip-button on" : "chip-button"} onClick={() => setName("B3")}>{expert ? "Q-Learning" : "Apprise par essais"}</button>
        {STYLE.map((s) => <span key={s.name} className="key"><i style={{ background: s.fill }} />{s.name}</span>)}
      </div>
      <div className="policy" style={{ gridTemplateColumns: `84px repeat(${policy.hours.length}, 1fr)` }}>
        {Array.from({ length: levels }, (_, i) => levels - 1 - i).map((level) => (
          <PolicyRow key={level} label={`${Math.round((100 * level) / levels)}–${Math.round((100 * (level + 1)) / levels)} %`}>
            {policy.hours.map((h, i) => {
              const s = STYLE[policy.cells[i][level]];
              const context = policy.contexts[i];
              return (
                <div key={h} className="cell" style={{ background: s.fill, color: s.ink }}
                  title={`${h} h, batterie ${Math.round((100 * level) / levels)} % et plus, ${SUN[context.sun]}, ${PRICE[context.price]} : ${s.name.toLowerCase()}`}>{s.letter}</div>
              );
            })}
          </PolicyRow>
        ))}
        <span className="muted">Heure</span>
        {policy.hours.map((h) => <span key={h} className="policy-hour">{h}</span>)}
      </div>
      <p className="muted">À chaque heure, situation de soleil et de prix la plus typique. Lecture : on charge en fin d'après-midi, juste avant la pointe du soir, puis on vend ou on consomme sa réserve. En plein soleil, « décharger » revient à attendre : la maison n'a aucun manque à couvrir.</p>
    </div>
  );
}

function PolicyRow({ label, children }: { label: string; children: React.ReactNode }) {
  return (<><span className="muted">{label}</span>{children}</>);
}
