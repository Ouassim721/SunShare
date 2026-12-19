import { useState } from "react";
import { hourLabel } from "../theme";
import type { AclMessage } from "../types";

/** Inspecteur de messages : la conversation FIPA-ACL du quart d'heure. */
export function MessagesPanel({ messages, count, total }: { messages?: AclMessage[]; count: number; total: number }) {
  const [filter, setFilter] = useState("tous");
  if (!messages) return <p className="empty">Chargement…</p>;
  const kinds = [...new Set(messages.map((m) => m.performative))].sort();
  const shown = filter === "tous" ? messages : messages.filter((m) => m.performative === filter);
  return (
    <div>
      <div className="chips" role="group" aria-label="Filtrer par performatif">
        {["tous", ...kinds].map((k) => (
          <button key={k} className={filter === k ? "chip-button on" : "chip-button"} onClick={() => setFilter(k)}>{k}</button>
        ))}
        <span className="muted">{count} messages ce quart d'heure, {total.toLocaleString("fr-FR")} depuis 7 h</span>
      </div>
      <table className="messages">
        <thead><tr><th>Heure</th><th>Performatif</th><th>De</th><th>À</th><th>Sujet</th><th>Contenu</th></tr></thead>
        <tbody>
          {shown.map((m, i) => (
            <tr key={i}>
              <td>{hourLabel(m.time)}</td><td><code>{m.performative}</code></td><td>{m.sender}</td><td>{m.receiver}</td>
              <td>{m.ontology}</td><td className="muted">{m.content}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
