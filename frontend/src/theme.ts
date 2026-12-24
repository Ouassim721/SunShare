import type { FlowKind, Income } from "./types";

// Code couleur unique de l'énergie (§10.1) : une couleur = un sens, partout dans l'interface.
// Teintes vérifiées : distinctes deux à deux, y compris pour les daltoniens (écart CVD >= 13).
export const COLOR = {
  solar: "#eda100",
  p2p: "#008300",
  battery: "#2a78d6",
  grid: "#7a7a78",
  solidarity: "#4a3aa7",
  alert: "#dc3c3d",
  ink: "#191919",
  muted: "#666666",
  line: "#e7e7e7",
  surface: "#ffffff",
  // Jauge du transformateur seulement, exception voulue par le §10 : « verte -> orange -> rouge ».
  good: "#0aac23",
  warning: "#e8690b", // orange franc : un jaune se confondrait avec le solaire
} as const;

export const FLOW: Record<FlowKind, { color: string; label: string; lane: number }> = {
  reseau: { color: COLOR.grid, label: "Réseau national", lane: -12 },
  p2p: { color: COLOR.p2p, label: "Entre voisins", lane: -4 },
  batterie: { color: COLOR.battery, label: "Batterie commune", lane: 4 },
  solidaire: { color: COLOR.solidarity, label: "Solidaire", lane: 12 },
};

export const INCOME: Record<Income, string> = { modeste: "Modestes", moyen: "Moyens", aise: "Aisés" };

export const PERIOD: Record<string, string> = {
  creuse: "heures creuses",
  pleine: "heures pleines",
  pointe: "heures de pointe",
};

const formatters = new Map<number, Intl.NumberFormat>();

/** Nombre à la française : virgule décimale, espace des milliers. */
export function fr(value: number, digits = 1): string {
  let formatter = formatters.get(digits);
  if (!formatter) {
    formatter = new Intl.NumberFormat("fr-FR", { minimumFractionDigits: digits, maximumFractionDigits: digits });
    formatters.set(digits, formatter);
  }
  return formatter.format(Math.abs(value) < 0.5 * 10 ** -digits ? 0 : value);
}

/** "13:00" -> "13 h", "13:15" -> "13 h 15". */
export function hourLabel(label: string): string {
  const [h, m] = label.split(":");
  return m === "00" ? `${Number(h)} h` : `${Number(h)} h ${m}`;
}
