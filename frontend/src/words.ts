// Les mots de l'interface selon le niveau de lecture (A8) : Simple parle français, Expert ajoute les codes.
import type { AclMessage } from "./types";

const PLAIN: Record<string, string> = {
  C0: "Sans solaire",
  C1: "Aujourd'hui",
  C2: "Règles simples",
  C2I: "IA isolée",
  C3: "Limite théorique",
  C3R: "IA centralisée",
  C4: "Partage sans coordination",
  C5: "Partage coordonné",
  C6: "SunShare",
  H: "Habitants sans agent",
};

export const plainName = (code: string) => PLAIN[code] ?? code;

/** Nom d'une configuration : « SunShare », ou « C6 — SunShare complet » en Expert. */
export const configName = (c: { code: string; title: string }, expert: boolean) =>
  expert ? `${c.code} — ${c.title}` : plainName(c.code);

const SAID: Record<string, string> = {
  CFP: "demande de l'aide",
  PROPOSE: "propose",
  ACCEPT_PROPOSAL: "accepte l'offre",
  REJECT_PROPOSAL: "décline l'offre",
  REQUEST: "demande",
  AGREE: "est d'accord",
  REFUSE: "refuse",
  INFORM: "informe",
  QUERY_IF: "demande « es-tu là ? »",
  CANCEL: "annule",
  FAILURE: "n'a pas pu livrer",
  COMMIT: "s'engage à livrer",
};

/** Intention d'un message, en français courant. */
export const said = (performative: string) => SAID[performative] ?? performative.toLowerCase();

const ABOUT: Record<string, string> = {
  marche: "sur le marché",
  flexibilite: "pour étaler la charge",
  solidarite: "pour la solidarité",
  ilotage: "pendant la panne de courant",
  confiance: "sur une livraison",
  releve: "pour remplacer un service en panne",
  "donnees-brutes": "avec ses courbes de consommation",
  "apprentissage-federe": "pour le modèle commun",
};

export const about = (message: AclMessage) => ABOUT[message.ontology] ?? "";
