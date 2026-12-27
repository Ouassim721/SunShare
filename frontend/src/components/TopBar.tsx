import { type Level, LEVELS, type Theme, THEMES } from "../settings";
import { type SpaceId, SPACES } from "../route";
import { COLOR } from "../theme";

interface Props {
  space: SpaceId;
  theme: Theme;
  level: Level;
  presenting: boolean;
  onTheme: (theme: Theme) => void;
  onLevel: (level: Level) => void;
  onPresent: () => void;
  invite: boolean; // première visite : une invitation discrète, jamais de lancement automatique
  onTutorial: () => void;
  onDismiss: () => void;
}

const THEME_ICON: Record<Theme, string> = {
  auto: "M8 1.8a6.2 6.2 0 1 0 0 12.4zM8 1.8a6.2 6.2 0 0 1 0 12.4",
  clair: "M8 5a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM8 1v1.6M8 13.4V15M1 8h1.6M13.4 8H15M3 3l1.2 1.2M11.8 11.8 13 13M3 13l1.2-1.2M11.8 4.2 13 3",
  sombre: "M9.5 1.9a6.2 6.2 0 1 0 4.6 8.6 5.2 5.2 0 0 1-4.6-8.6z",
};

/** Barre commune aux quatre espaces : où l'on est, à droite comment on lit (niveau, thème, présentation). */
export function TopBar({ space, theme, level, presenting, invite, onTheme, onLevel, onPresent, onTutorial, onDismiss }: Props) {
  const next = THEMES[(THEMES.indexOf(theme) + 1) % THEMES.length];
  return (
    <header className="topbar">
      <a className="brand" href="#/histoire">
        <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden><circle cx="10" cy="10" r="7" fill={COLOR.solar} stroke={COLOR.solarEdge} /></svg>
        <h1>SunShare</h1>
      </a>
      <nav className="spaces" aria-label="Espaces">
        {SPACES.map((s) => <a key={s.id} href={`#/${s.id}`} title={s.hint} aria-current={s.id === space ? "page" : undefined}>{s.label}</a>)}
      </nav>
      <div className="reading">
        <div className="segmented" role="group" aria-label="Niveau de lecture">
          {LEVELS.map((l) => <button key={l} className={l === level ? "on" : ""} aria-pressed={l === level} onClick={() => onLevel(l)}>{l === "simple" ? "Simple" : "Expert"}</button>)}
        </div>
        <button className="tool" onClick={() => onTheme(next)} title={`Thème ${theme}. Cliquer pour : ${next}`} aria-label={`Thème : ${theme}`}>
          <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" aria-hidden><path d={THEME_ICON[theme]} fill={theme === "auto" ? "currentColor" : "none"} fillOpacity={theme === "auto" ? 0.35 : 1} /></svg>
          <span>{theme}</span>
        </button>
        <span className="tutorial-entry">
          <button className="tool" onClick={onTutorial} title="Apprendre à se servir de SunShare (touche T)">Tutoriel</button>
          {invite && <span className="invite" role="note">Première visite ? Commencez ici.<button className="icon" onClick={onDismiss} aria-label="Masquer l'invitation">✕</button></span>}
        </span>
        <button className={presenting ? "tool on" : "tool"} aria-pressed={presenting} onClick={onPresent} title="Mode présentation : textes agrandis pour le vidéoprojecteur (touche P)">Présenter</button>
      </div>
    </header>
  );
}
