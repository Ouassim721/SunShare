import { useState } from "react";
import { useExpert } from "../settings";
import { hourLabel } from "../theme";
import type { AclMessage } from "../types";
import { about, said } from "../words";

/** La conversation du quart d'heure : une phrase en Simple, le message FIPA-ACL complet en Expert. */
export function MessagesPanel({ messages, count, total }: { messages?: AclMessage[]; count: number; total: number }) {
  const expert = useExpert();
  const [filter, setFilter] = useState("tous");
  if (!messages) return <p className="empty">Chargement…</p>;
  const kinds = [...new Set(messages.map((m) => m.performative))].sort();
  const shown = filter === "tous" ? messages : messages.filter((m) => m.performative === filter);
  return (
    <div>
      <div className="chips" role="group" aria-label="Filtrer par intention">
        {["tous", ...kinds].map((k) => (
          <button key={k} className={filter === k ? "chip-button on" : "chip-button"} aria-pressed={filter === k} onClick={() => setFilter(k)}>{k === "tous" || expert ? k : said(k)}</button>
        ))}
        <span className="muted">{count} messages ce quart d'heure, {total.toLocaleString("fr-FR")} depuis 7 h</span>
      </div>
      <table className="messages">
        <thead><tr>{(expert ? ["Heure", "Performatif", "De", "À", "Sujet", "Contenu"] : ["Heure", "Qui", "Dit quoi", "À qui"]).map((h) => <th key={h} scope="col">{h}</th>)}</tr></thead>
        <tbody>
          {shown.map((m, i) => (
            <tr key={i}>
              <td>{hourLabel(m.time)}</td>
              {expert ? (
                <><td><code>{m.performative}</code></td><td>{m.sender}</td><td>{m.receiver}</td><td>{m.ontology}</td><td className="muted">{m.content}</td></>
              ) : (
                <><td>{m.sender}</td><td>{said(m.performative)} <span className="muted">{about(m)}</span></td><td>{m.receiver}</td></>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
