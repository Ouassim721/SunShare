import { useCallback, useRef, useState } from "react";

/** Largeur et hauteur réelles d'un conteneur : les graphiques se dessinent au pixel près. */
export function useSize<T extends HTMLElement>() {
  const observer = useRef<ResizeObserver | null>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });
  // Référence « fonction » : elle marche aussi quand le conteneur apparaît après le premier affichage.
  const ref = useCallback((element: T | null) => {
    observer.current?.disconnect();
    if (!element) return;
    observer.current = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      setSize({ width, height });
    });
    observer.current.observe(element);
  }, []);
  return { ref, ...size };
}
