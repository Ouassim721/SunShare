import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { go } from "../route";
import type { Step } from "./data";

const MARGIN = 6;
const CARD = { w: 340, h: 200 };

/** Visite guidée : la zone expliquée reste éclairée, le reste s'assombrit. L'écran dessous est le vrai. */
export function Tour({ steps, onQuit }: { steps: Step[]; onQuit: () => void }) {
  const [index, setIndex] = useState(0);
  const [zone, setZone] = useState<DOMRect | null>(null);
  const step = steps[index];
  const last = index === steps.length - 1;
  const next = useRef<HTMLButtonElement>(null);
  const move = (by: number) => {
    if (by > 0 && last) onQuit();
    else setIndex(Math.min(steps.length - 1, Math.max(0, index + by)));
  };

  useLayoutEffect(() => {
    go(step.espace);
    setZone(null);
    // L'espace visé peut mettre un instant à s'afficher : on attend l'élément, puis on suit sa place.
    const follow = () => {
      const target = document.querySelector(step.cible);
      if (target) setZone(target.getBoundingClientRect());
    };
    const timer = window.setInterval(follow, 150);
    follow();
    return () => window.clearInterval(timer);
  }, [step]);

  useEffect(() => next.current?.focus(), [index]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onQuit();
      else if (e.key === "ArrowRight") move(1);
      else if (e.key === "ArrowLeft") move(-1);
      else return;
      e.preventDefault();
      e.stopImmediatePropagation(); // les raccourcis de l'histoire ne doivent pas répondre en même temps
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  });

  const box = zone ?? new DOMRect(window.innerWidth / 2, window.innerHeight / 2, 0, 0);
  const below = box.bottom + CARD.h + 16 < window.innerHeight;
  const above = box.top - CARD.h - 16 > 0;
  const beside = box.right + CARD.w + 16 < window.innerWidth;
  const top = below ? box.bottom + 14 : above ? box.top - CARD.h - 4 : Math.max(12, Math.min(box.top + 20, window.innerHeight - CARD.h - 12));
  const left = below || above ? box.left : beside ? box.right + 14 : box.left - CARD.w - 14 > 0 ? box.left - CARD.w - 14 : box.left + 24;
  return (
    <div className="tour">
      <div className="tour-light" style={{ left: box.left - MARGIN, top: box.top - MARGIN, width: box.width + 2 * MARGIN, height: box.height + 2 * MARGIN }} />
      <section className="tour-card" role="dialog" aria-label={`Visite guidée, étape ${index + 1} sur ${steps.length}`} aria-live="polite"
        style={{ top, left: Math.max(12, Math.min(left, window.innerWidth - CARD.w - 12)), width: CARD.w }}>
        <small>{index + 1} sur {steps.length}</small>
        <h3>{step.titre}</h3>
        <p>{step.texte}</p>
        <div className="row">
          <button className="link" onClick={onQuit}>Quitter</button>
          <button onClick={() => move(-1)} disabled={index === 0}>Précédent</button>
          <button className="primary" ref={next} onClick={() => move(1)}>{last ? "Terminer" : "Suivant"}</button>
        </div>
      </section>
    </div>
  );
}
