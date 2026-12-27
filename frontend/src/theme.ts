import type { FlowKind, Income } from "./types";

// Code couleur unique de l'énergie (§10.1) : une couleur = un sens, partout dans l'interface.
// Les valeurs sont dans styles.css, une série par thème ; ici, seulement leurs noms.
export const COLOR = {
  solar: "var(--solar)",
  solarEdge: "var(--solar-edge)",
  p2p: "var(--p2p)",
  battery: "var(--battery)",
  batteryCell: "var(--battery-cell)",
  batteryHalf: "var(--battery-half)",
  batterySoft: "var(--battery-soft)",
  grid: "var(--grid)",
  solidarity: "var(--solidarity)",
  alert: "var(--alert)",
  alertCell: "var(--alert-text)",
  alertSoft: "var(--alert-soft)",
  ink: "var(--ink)",
  muted: "var(--muted)",
  line: "var(--line)",
  border: "var(--border)",
  axis: "var(--axis)",
  off: "var(--off)",
  surface: "var(--surface)",
  street: "var(--street)",
  sunSoft: "var(--sun-soft)",
  buySoft: "var(--buy-soft)",
  offTile: "var(--off-tile)",
  arc: "var(--arc)",
  onColor: "var(--on-color)",
  onInk: "var(--on-ink)",
  // Jauge du transformateur seulement, exception voulue par le §10 : « verte -> orange -> rouge ».
  good: "var(--good)",
  warning: "var(--warning)", // orange franc : un jaune se confondrait avec le solaire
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

/** Heure entre deux pas : « 13 h 05 » pendant le glissement, « 13 h » à l'arrêt. `grain` : minutes entre deux affichages. */
export function clockLabel(labels: string[], at: number, stepMinutes: number, grain: number): string {
  const label = labels[Math.floor(at)] ?? labels[0];
  if (Number.isInteger(at)) return hourLabel(label);
  const [h, m] = label.split(":").map(Number);
  const minutes = Math.floor((m + (at % 1) * stepMinutes) / grain) * grain;
  return `${(h + Math.floor(minutes / 60)) % 24} h ${String(minutes % 60).padStart(2, "0")}`;
}

/** "13:00" -> "13 h", "13:15" -> "13 h 15". */
export function hourLabel(label: string): string {
  const [h, m] = label.split(":");
  return m === "00" ? `${Number(h)} h` : `${Number(h)} h ${m}`;
}
