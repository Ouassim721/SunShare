import { useState } from "react";
import { useRest, type Simulation } from "../api/useSimulation";

interface Catalogue {
  scenarios: { name: string; title: string; summary: string }[];
  configurations: { code: string; title: string }[];
  neighborhoods: string[];
}

/** Contrôles libres : configuration, scénario, et perturbations en direct.
 *  `onStart` : une journée est lancée ; l'écran quitte l'acte et ferme ce panneau, qui cacherait le quartier. */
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
  return (
    <div className="split">
      <div className="form">
        <h4>Nouvelle journée</h4>
        <label>Configuration
          <select value={form.configuration} onChange={(e) => set("configuration", e.target.value)}>
            {catalogue.configurations.map((c) => <option key={c.code} value={c.code}>{c.code} — {c.title}</option>)}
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
        <label>Écran partagé
          <select value={form.compare} onChange={(e) => set("compare", e.target.value)}>
            <option value="">non</option>
            {catalogue.configurations.map((c) => <option key={c.code} value={c.code}>comparer avec {c.code} — {c.title}</option>)}
          </select>
        </label>
        <label>Graine (météo et habitudes)
          <input type="number" min={0} max={999} value={form.seed} onChange={(e) => set("seed", Number(e.target.value))} />
        </label>
        <button className="primary" onClick={start}>Lancer cette journée</button>
      </div>
      <div className="form">
        <h4>Perturber la journée en cours</h4>
        <button onClick={() => { sim.send({ cmd: "intervene", action: "blackout", value: 6 }); sim.send({ cmd: "step" }); }}>Couper le réseau national pendant 6 h</button>
        <button disabled={!hasServer} title={hasServer ? "" : "Seules les configurations C3 et C3R ont un serveur central"}
          onClick={() => { sim.send({ cmd: "intervene", action: "fail_aggregator" }); sim.send({ cmd: "step" }); }}>Couper le serveur central</button>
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
