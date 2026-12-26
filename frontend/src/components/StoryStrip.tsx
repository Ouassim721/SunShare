import { useState } from "react";
import { useExpert } from "../settings";
import type { Act, Moment } from "../types";
import { Rich } from "./Term";

interface Props {
  acts: Act[];
  act: Act;
  bilan: boolean;
  variant: number;
  moment: number;
  player: React.ReactNode;
  onAct: (act: Act, variant?: number) => void;
  onMoment: (index: number) => void;
  onBilan: () => void;
}

const TOPICS: Record<string, { topic: string; label: string }> = {
  federated: { topic: "federe", label: "Comprendre l'apprentissage fédéré" },
  policy: { topic: "batterie", label: "Comprendre la batterie qui apprend" },
};

/** Mode Histoire : une ligne pour les actes et l'heure, une phrase pour le problème, une pour la solution. */
export function StoryStrip({ acts, act, bilan, variant, moment, player, onAct, onMoment, onBilan }: Props) {
  const expert = useExpert();
  const [notes, setNotes] = useState(false);
  const index = acts.indexOf(act);
  const [first, second] = act.labels ?? ["Problème", "Solution"];
  const more = act.panel && TOPICS[act.panel];
  return (
    <section className="story" aria-label="Mode Histoire">
      <div className="story-line">
        <nav aria-label="Actes">
          {acts.map((a) => (
            <button key={a.number} className={a === act && !bilan ? "act on" : a.number < act.number || bilan ? "act done" : "act"} onClick={() => onAct(a)} title={`Acte ${a.number}. ${a.title}`} aria-label={`Acte ${a.number}. ${a.title}`} aria-current={a === act && !bilan ? "step" : undefined}>
              {a.number}
            </button>
          ))}
          <button className={bilan ? "act wide on" : "act wide"} onClick={onBilan}>Bilan</button>
        </nav>
        <h2>{act.title} {expert && <small>{act.problems.join(", ")}</small>}</h2>
        {player}
      </div>
      <div className="story-line">
        <div className="story-text">
          <p><b>{first}</b> <Rich>{act.problem}</Rich></p>
          <p><b>{second}</b> <Rich>{act.solution}</Rich></p>
          {notes && <p className="watch"><b>À regarder</b> <Rich>{act.watch}</Rich></p>}
        </div>
        <div className="story-actions">
          {act.variants && (
            <div className="segmented" role="group" aria-label="Variante">
              {act.variants.map((v, i) => <button key={v.label} className={i === variant ? "on" : ""} aria-pressed={i === variant} onClick={() => onAct(act, i)}>{v.label}</button>)}
            </div>
          )}
          <div className="moments">
            {act.moments.map((m: Moment, i) => (
              <button key={m.label} className={i === moment ? "moment on" : "moment"} onClick={() => onMoment(i)}>{m.label}</button>
            ))}
          </div>
          <div className="row">
            {more && <a className="link" href={`#/concepts/${more.topic}`}>{more.label}</a>}
            <button className="link" onClick={() => setNotes(!notes)} aria-expanded={notes}>{notes ? "Masquer l'aide" : "Que regarder ?"}</button>
            {index < acts.length - 1 ? (
              <button className="primary" onClick={() => onAct(acts[index + 1])}>Acte suivant →</button>
            ) : (
              <button className="primary" onClick={onBilan}>Voir le bilan →</button>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
