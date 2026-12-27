// Réglages de lecture mémorisés dans le navigateur : ils ne touchent jamais à la simulation.
import { createContext, useCallback, useContext, useEffect, useState } from "react";

/** Un choix gardé d'une visite à l'autre ; sans stockage (navigation privée), il vit le temps de la page. */
export function useStored<T extends string>(key: string, allowed: readonly T[], fallback: T): [T, (value: T) => void] {
  const [value, setValue] = useState<T>(() => {
    try {
      const saved = localStorage.getItem(key) as T | null;
      return saved && allowed.includes(saved) ? saved : fallback;
    } catch {
      return fallback;
    }
  });
  const store = useCallback((next: T) => {
    setValue(next);
    try {
      localStorage.setItem(key, next);
    } catch {
      /* stockage interdit : le choix vaut pour cette page */
    }
  }, [key]);
  return [value, store];
}

export const THEMES = ["auto", "clair", "sombre"] as const;
export type Theme = (typeof THEMES)[number];

/** Thème clair, sombre, ou celui du système (A6). index.html l'applique déjà avant le premier affichage. */
export function useTheme(): [Theme, (theme: Theme) => void] {
  const [theme, setTheme] = useStored("sunshare-theme", THEMES, "auto");
  useEffect(() => {
    const system = matchMedia("(prefers-color-scheme: dark)");
    const apply = () => {
      const dark = theme === "sombre" || (theme === "auto" && system.matches);
      document.documentElement.dataset.theme = dark ? "dark" : "light";
    };
    apply();
    system.addEventListener("change", apply);
    return () => system.removeEventListener("change", apply);
  }, [theme]);
  return [theme, setTheme];
}

export const LEVELS = ["simple", "expert"] as const;
export type Level = (typeof LEVELS)[number];

/** Niveau de lecture (A8) : Simple cache les codes et les sigles, Expert les montre. */
export const LevelContext = createContext<Level>("simple");
export const useExpert = () => useContext(LevelContext) === "expert";
