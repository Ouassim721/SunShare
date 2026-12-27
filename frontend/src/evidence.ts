// Contenu de experiments/results/evidence/evidence.json : l'interface l'affiche, elle n'en déduit rien (A1).
import type { Band } from "./charts/BandChart";
import type { Part } from "./charts/Cascade";

export type Verdict = "gagne" | "perd" | "égalité";

export interface Case {
  moyenne: number;
  verdict: Verdict;
  ecart: number;
  intervalle: [number, number];
  p_holm: number;
  effet: number | null;
  tirages: number;
}

export interface Criterion {
  cle: string;
  nom: string;
  unite: string;
  digits: number;
  pourquoi: string;
  journee: string;
  rang: number;
  force: number;
  valeur: number;
  limite: number | null;
  cases: Record<string, Case>;
}

export interface Cause {
  cle: string;
  titre: string;
  texte: string;
  preuve: string;
  scenario: string;
  comparer: string;
  reglages: Record<string, unknown>;
}

export interface Evidence {
  available: boolean;
  tirages: number;
  confiance: number;
  noms: Record<string, string>;
  concurrents: string[];
  journees: { cle: string; nom: string; phrase: string; concurrents: { contre: string; phrase: string }[] }[];
  criteres: Criterion[];
  pertes: string[];
  causes: Cause[];
  cascade: {
    tirages: number;
    lignes: { scenario: string; indicateur: string; nom: string; unite: string; digits: number; sans: number; avec: number; aujourdhui: number; phrase: string; parts: Part[]; retrait: Record<string, number> }[];
  } | null;
  courbes: { cle: string; nom: string; heure: number | null; courbes: Record<string, { kw: Band; dh: Band }> }[];
  degradation: { cle: string; titre: string; axe: string; unite_x: string; unite: string; x: number[]; phrase: string; lignes: Record<string, Band> }[];
  objectifs: { code: string; goal: string; verdict: string; proof: string }[];
}
