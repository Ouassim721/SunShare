// WebGL ne lit pas les variables CSS : on les relit à chaque changement de thème. styles.css reste la seule source.
import { useEffect, useState } from "react";
import { Color } from "three";

const NAMES = ["ink", "surface", "border", "solar", "p2p", "battery", "battery-soft", "grid", "solidarity", "alert", "good", "warning", "off", "sun-soft", "buy-soft",
  "sky-day", "sky-day-high", "sky-dusk", "sky-dusk-high", "sky-night", "sky-night-high", "sunlight", "sunlight-low", "moonlight",
  "ground", "soil", "road", "curb", "trim", "wall", "wall-warm", "wall-cool", "roof", "deck", "door", "metal", "glass", "panel-off", "lamp"] as const;
export type Paint = Record<(typeof NAMES)[number], Color>;

function read(): Paint {
  const style = getComputedStyle(document.documentElement);
  return Object.fromEntries(NAMES.map((n) => [n, new Color(style.getPropertyValue(`--${n}`).trim())])) as Paint;
}

export function usePaint(): Paint {
  const [paint, setPaint] = useState(read);
  useEffect(() => {
    const watch = new MutationObserver(() => setPaint(read()));
    watch.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => watch.disconnect();
  }, []);
  return paint;
}

/** Couleur d'une variable CSS (« var(--p2p) ») dans la palette 3D. */
export const pick = (paint: Paint, css: string) => paint[css.slice(6, -1) as keyof Paint] ?? paint.grid;
