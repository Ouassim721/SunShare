import { createContext, useContext, useMemo } from "react";

export interface Entry {
  names: string[];
  definition: string;
}

export const LexiconContext = createContext<Entry[]>([]);

const escape = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Texte dont chaque notion du lexique porte une infobulle, à sa première apparition (A8).
 *  L'infobulle s'ouvre au survol et au clavier (Tab) ; docs/glossaire.md est la seule source. */
export function Rich({ children }: { children: string }) {
  const lexicon = useContext(LexiconContext);
  const pieces = useMemo(() => {
    const names = lexicon.flatMap((e) => e.names.map((name) => ({ name, entry: e }))).sort((a, b) => b.name.length - a.name.length);
    if (!names.length) return [children];
    const pattern = new RegExp(`(?<![\\p{L}\\d])(${names.map((n) => escape(n.name)).join("|")})(?![\\p{L}\\d])`, "giu");
    const seen = new Set<Entry>();
    const out: (string | { text: string; entry: Entry })[] = [];
    let last = 0;
    for (const m of children.matchAll(pattern)) {
      const entry = names.find((n) => n.name.toLowerCase() === m[0].toLowerCase())!.entry;
      if (seen.has(entry)) continue;
      seen.add(entry);
      out.push(children.slice(last, m.index), { text: m[0], entry });
      last = m.index + m[0].length;
    }
    return [...out, children.slice(last)];
  }, [children, lexicon]);
  return (
    <>
      {pieces.map((p, i) => typeof p === "string" ? p : (
        <span key={i} className="term" tabIndex={0} aria-label={`${p.text} : ${p.entry.definition}`}>
          {p.text}<span className="term-tip" role="tooltip">{p.entry.definition}</span>
        </span>
      ))}
    </>
  );
}
