import { useState } from "react";
import type { Activity } from "./data";

interface Props {
  activity: Activity;
  success: boolean;
  onTutorial: () => void;
  onClose: () => void;
}

/** Bandeau du Laboratoire pendant une expérience ou une mission : la consigne, puis l'explication. */
export function ActivityBar({ activity, success, onTutorial, onClose }: Props) {
  const [open, setOpen] = useState(false);
  const mission = activity.kind === "mission";
  const { item } = activity;
  return (
    <section className={success ? "activity won" : "activity"} aria-label={mission ? "Mission" : "Expérience"}>
      <div role="status">
        {activity.kind === "mission" ? (
          success ? <p><b>✓ Mission réussie.</b> {activity.item.bravo}</p> : <p><b>Mission : {activity.item.titre}.</b> {activity.item.consigne}</p>
        ) : (
          <p><b>{activity.item.question}</b> {activity.item.observer}</p>
        )}
        {open && !success && <p className="muted">{activity.kind === "mission" ? activity.item.indice : activity.item.explication}</p>}
      </div>
      {!success && <button className="link" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Masquer" : mission ? "Un indice" : "Pourquoi ?"}</button>}
      <button onClick={onTutorial}>{success ? "Autre mission" : "Tutoriel"}</button>
      <button className="icon" onClick={onClose} aria-label={`Quitter : ${"titre" in item ? item.titre : item.question}`}>✕</button>
    </section>
  );
}
