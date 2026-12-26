// Adresses des quatre espaces (A5) : #/histoire, #/laboratoire, #/preuves, #/concepts/<sujet>.
// Le « # » marche aussi dans la page hors ligne, ouverte d'un double-clic.
import { useEffect, useState } from "react";

export const SPACES = [
  { id: "histoire", label: "Histoire", hint: "présenter en huit actes" },
  { id: "laboratoire", label: "Laboratoire", hint: "essayer ses propres réglages" },
  { id: "preuves", label: "Preuves", hint: "comparer, chiffres à l'appui" },
  { id: "concepts", label: "Concepts", hint: "comprendre les idées" },
] as const;
export type SpaceId = (typeof SPACES)[number]["id"];

export interface Route {
  space: SpaceId;
  topic: string | null;
}

function read(): Route {
  const [space, topic] = location.hash.replace(/^#\/?/, "").split("/");
  const known = SPACES.find((s) => s.id === space);
  return { space: known?.id ?? "histoire", topic: topic || null };
}

export const go = (space: SpaceId, topic?: string) => {
  location.hash = `/${space}${topic ? `/${topic}` : ""}`;
};

export function useRoute(): Route {
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const update = () => setRoute(read());
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  return route;
}
