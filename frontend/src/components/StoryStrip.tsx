import { useState } from "react";
import type { Act, Moment } from "../types";

interface Props {
  acts: Act[];
  act: Act;
  bilan: boolean;
  variant: number;
  moment: number;
  onAct: (act: Act, variant?: number) => void;
  onMoment: (index: number) => void;
  onBilan: () => void;
  onLeave: () => void;
}

/** Mode Histoire : où l'on en est, le problème, la solution, et les moments à montrer (§10.4). */
export function StoryStrip({ acts, act, bilan, variant, moment, onAct, onMoment, onBilan, onLeave }: Props) {
  const [notes, setNotes] = useState(false);
  const index = acts.indexOf(act);
  const [first, second] = act.labels ?? ["Problème", "Solution"];
  return (
    <section className="story" aria-label="Mode Histoire">
      <nav aria-label="Actes">
        {acts.map((a) => (
          <button key={a.number} className={a === act && !bilan ? "act on" : a.number < act.number || bilan ? "act done" : "act"} onClick={() => onAct(a)} title={a.title} aria-current={a === act && !bilan}>
            {a.number}
          </button>
        ))}
        <button className={bilan ? "act wide on" : "act wide"} onClick={onBilan}>Bilan</button>
        <button className="link" onClick={onLeave}>Mode libre</button>
      </nav>
      <div className="story-text">
        <h2>Acte {act.number}. {act.title} <small>{act.problems.join(", ")}</small></h2>
        <p><b>{first}</b> {act.problem}</p>
        <p><b>{second}</b> {act.solution}</p>
        {notes && <p className="watch"><b>À regarder</b> {act.watch}</p>}
      </div>
      <div className="story-actions">
        {act.variants && (
          <div className="segmented" role="group" aria-label="Variante">
            {act.variants.map((v, i) => <button key={v.label} className={i === variant ? "on" : ""} onClick={() => onAct(act, i)}>{v.label}</button>)}
          </div>
        )}
        <div className="moments">
          {act.moments.map((m: Moment, i) => (
            <button key={m.label} className={i === moment ? "moment on" : "moment"} onClick={() => onMoment(i)}>{m.label}</button>
          ))}
        </div>
        <div className="row">
          <button className="link" onClick={() => setNotes(!notes)}>{notes ? "Masquer l'aide" : "Que regarder ?"}</button>
          {index < acts.length - 1 ? (
            <button className="primary" onClick={() => onAct(acts[index + 1])}>Acte suivant →</button>
          ) : (
            <button className="primary" onClick={onBilan}>Voir le bilan →</button>
          )}
        </div>
      </div>
    </section>
  );
}
