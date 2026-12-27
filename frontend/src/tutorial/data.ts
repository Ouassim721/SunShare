// Contenu de configs/tutorial.yaml (A4).
import type { SpaceId } from "../route";

export interface Launch { configuration: string; scenario: string; overrides?: Record<string, unknown>; compare?: string; seul?: boolean }
export interface Step { espace: SpaceId; cible: string; titre: string; texte: string }
export interface Experiment { cle: string; question: string; observer: string; explication: string; lance: Launch }
export interface Mission {
  cle: string; titre: string; consigne: string; indice: string; bravo: string;
  lance?: Launch; acte?: number;
  valide: Record<string, { min?: number; max?: number }>;
}
export interface TutorialData {
  visite: Step[];
  commandes: { commande: string; effet: string; attendu: string }[];
  pannes: { vu: string; faire: string }[];
  experiences: Experiment[];
  missions: Mission[];
}

/** Ce que l'on fait en ce moment dans le Laboratoire, à la demande du tutoriel. */
export type Activity = { kind: "experience"; item: Experiment } | { kind: "mission"; item: Mission };

/** Une mission est réussie quand chaque fait mesuré est entre ses bornes (même règle dans tests/test_tutorial.py). */
export const succeeded = (mission: Mission, facts: Record<string, number>) =>
  Object.entries(mission.valide).every(([key, b]) => key in facts && facts[key] >= (b.min ?? -Infinity) && facts[key] <= (b.max ?? Infinity));
