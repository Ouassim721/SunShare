import { useContext, useState } from "react";
import { useRest } from "../api/useSimulation";
import { LexiconContext } from "../components/Term";
import type { Experiment, Mission, TutorialData } from "./data";

const TABS = [
  { id: "decouvrir", label: "Découvrir l'écran" },
  { id: "lancer", label: "Lancer et exécuter" },
  { id: "tester", label: "Tester" },
  { id: "jouer", label: "Jouer" },
  { id: "lexique", label: "Lexique" },
] as const;
type Tab = (typeof TABS)[number]["id"];

const SHELLS = [
  { id: "cmd", label: "cmd (Windows)", prefix: "make " },
  { id: "powershell", label: "PowerShell", prefix: ".\\make " },
  { id: "linux", label: "Linux, macOS", prefix: "make " },
];

interface Props {
  live: boolean;
  won: string[]; // missions déjà réussies
  onClose: () => void;
  onTour: () => void;
  onExperiment: (item: Experiment) => void;
  onMission: (item: Mission) => void;
}

/** Tutoriel : découvrir, lancer, tester, jouer, et le lexique (A4). */
export function TutorialDialog({ live, won, onClose, onTour, onExperiment, onMission }: Props) {
  const data = useRest<TutorialData>("tutorial");
  const [tab, setTab] = useState<Tab>("decouvrir");
  const needs = !live && <p className="note offline">Vous êtes dans la page hors ligne. Cette partie a besoin du serveur : lancez <code>make demo</code>.</p>;
  return (
    <div className="overlay" onClick={onClose}>
      <div className="dialog tutorial" role="dialog" aria-modal="true" aria-label="Tutoriel" onClick={(e) => e.stopPropagation()}>
        <header><h2>Tutoriel</h2><button className="icon" onClick={onClose} aria-label="Fermer le tutoriel" autoFocus>✕</button></header>
        <div className="segmented wrap" role="tablist" aria-label="Parties du tutoriel">
          {TABS.map((t) => <button key={t.id} role="tab" aria-selected={tab === t.id} className={tab === t.id ? "on" : ""} onClick={() => setTab(t.id)}>{t.label}</button>)}
        </div>
        {!data ? <p className="empty">Chargement…</p> : (
          <div className="tutorial-body" role="tabpanel">
            {tab === "decouvrir" && (
              <>
                <p>SunShare simule une journée dans un quartier de Safi. Chaque maison est un agent : elle décide seule quand consommer, stocker, vendre ou acheter son électricité.</p>
                <p>La visite montre l'écran en {data.visite.length} étapes, deux phrases chacune. Flèches du clavier pour avancer, Échap pour quitter.</p>
                <button className="primary" onClick={onTour}>Commencer la visite</button>
              </>
            )}
            {tab === "lancer" && <Commands data={data} />}
            {tab === "tester" && (
              <>
                {needs}
                <p>Une question, un clic : la journée se joue dans le Laboratoire. On vous dit quoi regarder, puis on explique.</p>
                <ul className="tasks">{data.experiences.map((x) => (
                  <li key={x.cle}><div><b>{x.question}</b><p className="muted">{x.observer}</p></div><button disabled={!live} onClick={() => onExperiment(x)}>Lancer</button></li>
                ))}</ul>
              </>
            )}
            {tab === "jouer" && (
              <>
                {needs}
                <p>Cinq missions. C'est la simulation qui dit si vous avez réussi. {won.length > 0 && <b>{won.length} sur {data.missions.length} réussies.</b>}</p>
                <ol className="tasks">{data.missions.map((m) => (
                  <li key={m.cle}><div><b>{won.includes(m.cle) && "✓ "}{m.titre}</b><p className="muted">{m.consigne}</p></div><button disabled={!live} onClick={() => onMission(m)}>{won.includes(m.cle) ? "Rejouer" : "Jouer"}</button></li>
                ))}</ol>
              </>
            )}
            {tab === "lexique" && <Lexicon />}
          </div>
        )}
      </div>
    </div>
  );
}

function Commands({ data }: { data: TutorialData }) {
  const [shell, setShell] = useState(SHELLS[0]);
  const [copied, setCopied] = useState<string | null>(null);
  const copy = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(text);
    } catch {
      setCopied(null); // copie interdite par le navigateur : la commande reste sélectionnable
    }
  };
  return (
    <>
      <p>Ouvrez un terminal dans le dossier du projet, puis tapez :</p>
      <div className="segmented" role="group" aria-label="Terminal">{SHELLS.map((s) => <button key={s.id} className={s.id === shell.id ? "on" : ""} aria-pressed={s.id === shell.id} onClick={() => setShell(s)}>{s.label}</button>)}</div>
      <ul className="tasks">{data.commandes.map((c) => {
        const text = shell.prefix + c.commande;
        return <li key={c.commande}><div><code className="command">{text}</code><p>{c.effet}</p><p className="muted">Vous devez voir : {c.attendu}</p></div><button onClick={() => copy(text)} aria-label={`Copier ${text}`}>{copied === text ? "Copié" : "Copier"}</button></li>;
      })}</ul>
      <h3>Pannes fréquentes</h3>
      <table><tbody>{data.pannes.map((p) => <tr key={p.vu}><td>{p.vu}</td><td>{p.faire}</td></tr>)}</tbody></table>
    </>
  );
}

const plain = (text: string) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

/** Lexique avec recherche, sans tenir compte des accents. */
export function Lexicon() {
  const entries = useContext(LexiconContext);
  const [query, setQuery] = useState("");
  const found = entries.filter((e) => plain(`${e.names.join(" ")} ${e.definition}`).includes(plain(query)));
  return (
    <>
      <input type="search" className="search" placeholder="Chercher un mot…" aria-label="Chercher dans le lexique" value={query} onChange={(e) => setQuery(e.target.value)} />
      {found.length === 0 && <p className="empty">Aucun mot ne correspond.</p>}
      <dl className="lexicon">{found.map((e) => <div key={e.names[0]}><dt>{e.names.join(", ")}</dt><dd>{e.definition}</dd></div>)}</dl>
    </>
  );
}
