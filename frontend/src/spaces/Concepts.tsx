import { useContext } from "react";
import { LexiconContext, Rich } from "../components/Term";
import { ChainPanel } from "../panels/ChainPanel";
import { ComplexityPanel } from "../panels/ComplexityPanel";
import { FederatedPanel } from "../panels/FederatedPanel";
import { GraphPanel } from "../panels/GraphPanel";
import { PolicyPanel } from "../panels/PolicyPanel";
import { useExpert } from "../settings";

interface Topic {
  id: string;
  label: string;
  question: string;
  answer: string;
  formula?: string;
  cost?: string;
  code: string;
  course: string;
  body: (problems: string[]) => React.ReactNode;
}

const TOPICS: Topic[] = [
  {
    id: "chaine", label: "Chaîne des problèmes", question: "Pourquoi tant de mécanismes ?",
    answer: "Chaque solution crée un nouveau problème, que la brique suivante résout.",
    code: "src/sunshare/experiments/campaigns.py", course: "Démarche du projet : mesurer après chaque solution, et pas seulement ce qu'elle améliore.",
    body: (problems) => <ChainPanel current={problems} />,
  },
  {
    id: "graphe", label: "Le quartier en graphe", question: "Qui est indispensable ?",
    answer: "Chaque rond est un agent, chaque trait une conversation. Plus un rond est gros, plus les autres dépendent de lui.",
    formula: "Centralité d'intermédiarité : part des plus courts chemins qui passent par un nœud. Écart au consensus après t tours : environ λ₂ᵗ.",
    cost: "Centralité de tous les nœuds : O(N · L) pour N nœuds et L liens (algorithme de Brandes).",
    code: "src/sunshare/graph/", course: "Cours Architectures : étoile, pair à pair, gossip. Théorie des graphes : centralité, connectivité, valeurs propres.",
    body: () => <GraphPanel />,
  },
  {
    id: "complexite", label: "Passage à l'échelle", question: "Et avec mille bâtiments ?",
    answer: "On agrandit le quartier, et on chronomètre la machine la plus occupée.",
    formula: "temps ≈ c · Nᵖ, donc log(temps) = p · log(N) + constante : la pente p dit à quelle vitesse le coût grandit.",
    code: "src/sunshare/experiments/complexity.py", course: "Cours systèmes distribués : complexité en calcul et en messages.",
    body: () => <ComplexityPanel />,
  },
  {
    id: "federe", label: "Apprentissage fédéré", question: "Comment apprendre sans espionner ?",
    answer: "Chaque maison apprend chez elle. Elle n'envoie que les réglages de son modèle, jamais ses courbes.",
    formula: "w ← Σ (nₖ / n) · wₖ : la moyenne des modèles, pondérée par la quantité de données de chaque maison.",
    cost: "À chaque tour, chaque maison envoie et reçoit un modèle : 2 × K messages pour K maisons.",
    code: "src/sunshare/learning/federated/", course: "Cours Architectures : Parameter Server, apprentissage fédéré (FedAvg).",
    body: () => <FederatedPanel />,
  },
  {
    id: "batterie", label: "Batterie qui apprend", question: "Quand charger, quand vendre ?",
    answer: "La batterie a appris, par des essais sur des journées simulées, quelle action rapporte le plus à chaque heure.",
    formula: "Q(s, a) ← Q(s, a) + α · [ r + γ · max Q(s', a') − Q(s, a) ]",
    cost: "2 160 états × 4 actions. Une décision en temps constant : une lecture de tableau.",
    code: "src/sunshare/learning/rl/", course: "Cours MDP et programmation dynamique ; TP Q-Learning.",
    body: () => <PolicyPanel />,
  },
  {
    id: "lexique", label: "Lexique", question: "Que veut dire ce mot ?",
    answer: "Les mots soulignés en pointillés, partout dans l'interface, renvoient à ces définitions.",
    code: "docs/glossaire.md", course: "Les mots du cours et ceux de l'énergie.",
    body: () => <Lexicon />,
  },
];

/** Concepts : une idée par page. Simple montre le schéma et une phrase ; Expert ajoute formule, coût, code et cours. */
export function Concepts({ topic, problems }: { topic: string | null; problems: string[] }) {
  const expert = useExpert();
  const current = TOPICS.find((t) => t.id === topic) ?? TOPICS[0];
  return (
    <main className="page concepts">
      <nav className="topics" aria-label="Sujets">
        {TOPICS.map((t) => <a key={t.id} href={`#/concepts/${t.id}`} aria-current={t === current ? "page" : undefined}>{t.label}</a>)}
      </nav>
      <article>
        <header className="page-head"><h2>{current.question}</h2><p className="lead"><Rich>{current.answer}</Rich></p></header>
        {expert && (
          <dl className="expert-notes">
            {current.formula && <><dt>Formule</dt><dd>{current.formula}</dd></>}
            {current.cost && <><dt>Coût</dt><dd>{current.cost}</dd></>}
            <dt>Code</dt><dd><code>{current.code}</code></dd>
            <dt>Cours</dt><dd>{current.course}</dd>
          </dl>
        )}
        <div key={current.id}>{current.body(problems)}</div>
      </article>
    </main>
  );
}

function Lexicon() {
  const entries = useContext(LexiconContext);
  return <dl className="lexicon">{entries.map((e) => <div key={e.names[0]}><dt>{e.names.join(", ")}</dt><dd>{e.definition}</dd></div>)}</dl>;
}
