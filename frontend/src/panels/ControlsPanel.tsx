import { useState } from "react";
import { useRest, type Simulation } from "../api/useSimulation";
import { useExpert } from "../settings";
import { configName } from "../words";

interface Catalogue {
  scenarios: { name: string; title: string; summary: string }[];
  configurations: { code: string; title: string }[];
  neighborhoods: string[];
}

/** Réglages du Laboratoire : quartier, scénario, écran partagé, et perturbations en direct. */
export function ControlsPanel({ sim, onStart }: { sim: Simulation; onStart: () => void }) {
  const catalogue = useRest<Catalogue>("catalogue");
  const request = sim.init?.request;
  const [form, setForm] = useState({
    configuration: request?.configuration ?? "C6",
    scenario: request?.scenario ?? "journee_ete_ensoleillee",
    neighborhood: request?.neighborhood ?? "petit",
    compare: request?.compare ?? "",
    seed: request?.seed ?? 1,
  });
  const [adhesion, setAdhesion] = useState(60);
  const expert = useExpert();
  if (!catalogue || !request) return <p className="empty">Chargement…</p>;
  const set = (key: keyof typeof form, value: string | number) => setForm({ ...form, [key]: value });
  const start = () => {
    onStart();
    sim.send({ cmd: "start", ...form, compare: form.compare || null, reference: "C1" });
  };
  const adjust = (overrides: Record<string, unknown>) => sim.send({ cmd: "adjust", overrides });
  const scenario = catalogue.scenarios.find((s) => s.name === form.scenario);
  const overrides = request.overrides as { trust?: { enabled?: boolean }; cheaters?: { count?: number } };
  const hasServer = sim.init?.central_server;
  const hasHub = hasServer || ["C4", "C5", "C6", "H"].includes(request.configuration); // serveur, ou carnet d'ordres
  return (
    <div className="settings">
      <div className="form">
        <h2>Nouvelle journée</h2>
        <label>Organisation du quartier
          <select value={form.configuration} onChange={(e) => set("configuration", e.target.value)}>
            {catalogue.configurations.map((c) => <option key={c.code} value={c.code}>{configName(c, expert)}</option>)}
          </select>
        </label>
        <label>Scénario
          <select value={form.scenario} onChange={(e) => set("scenario", e.target.value)}>
            {catalogue.scenarios.map((s) => <option key={s.name} value={s.name}>{s.title}</option>)}
          </select>
        </label>
        {scenario && <p className="muted">{scenario.summary}</p>}
        <label>Quartier
          <select value={form.neighborhood} onChange={(e) => set("neighborhood", e.target.value)}>
            {catalogue.neighborhoods.map((n) => <option key={n}>{n}</option>)}
          </select>
        </label>
        <label>Comparer côte à côte
          <select value={form.compare} onChange={(e) => set("compare", e.target.value)}>
            <option value="">non</option>
            {catalogue.configurations.map((c) => <option key={c.code} value={c.code}>{configName(c, expert)}</option>)}
          </select>
        </label>
        <label>{expert ? "Graine (météo et habitudes)" : "Numéro de la météo"}
          <input type="number" min={0} max={999} value={form.seed} onChange={(e) => set("seed", Number(e.target.value))} />
        </label>
        <button className="primary" onClick={start}>Lancer cette journée</button>
      </div>
      <div className="form">
        <h2>Perturber la journée en cours</h2>
        <button onClick={() => { sim.send({ cmd: "intervene", action: "blackout", value: 6 }); sim.send({ cmd: "step" }); }}>Couper le réseau national pendant 6 h</button>
        <button disabled={!hasHub} title={hasHub ? (hasServer ? "Le serveur central" : "Le carnet d'ordres du marché") : "Cette organisation n'a pas de nœud commun"}
          onClick={() => { sim.send({ cmd: "intervene", action: "fail_busiest" }); sim.send({ cmd: "step" }); }}>Couper le nœud le plus chargé</button>
        <button onClick={() => adjust({ cheaters: { count: overrides.cheaters?.count ? 0 : 3, start_hour: 10 } })}>
          {overrides.cheaters?.count ? "Retirer les tricheurs" : "Injecter 3 tricheurs (à partir de 10 h)"}
        </button>
        <button onClick={() => adjust({ trust: { enabled: overrides.trust?.enabled === false } })}>
          {overrides.trust?.enabled === false ? "Réactiver la réputation" : "Désactiver la réputation"}
        </button>
        <label>Habitants qui suivent les conseils : {adhesion} %
          <input type="range" min={0} max={100} step={10} value={adhesion} onChange={(e) => setAdhesion(Number(e.target.value))}
            onPointerUp={() => adjust({ humans: { enabled: true, adhesion: adhesion / 100 } })}
            onKeyUp={() => adjust({ humans: { enabled: true, adhesion: adhesion / 100 } })} />
        </label>
        <p className="muted">La simulation est reproductible : un réglage changé rejoue la même journée jusqu'à l'heure affichée.</p>
      </div>
    </div>
  );
}
