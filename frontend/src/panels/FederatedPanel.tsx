import { useRest } from "../api/useSimulation";
import { ChartLegend, LineChart } from "../charts/LineChart";
import { COLOR, fr } from "../theme";

interface Federated {
  available: boolean;
  scores: { methode: string; mae_24h_pct: number; octets_bruts: number }[];
  rounds: { tour: number; mae_pct: number; mode: string }[];
  facts: { maisons: number; tours: number; octets_bruts_centralise: number; octets_parametres_total: number; mae_centralise_validation_pct: number };
}

/** Apprentissage fédéré (P5) : presque la précision du centralisé, sans envoyer une seule courbe. */
export function FederatedPanel() {
  const data = useRest<Federated>("federated");
  if (!data) return <p className="empty">Chargement…</p>;
  if (!data.available) return <p className="empty">Modèles non entraînés : lancez « make train ».</p>;
  const { facts, scores } = data;
  const rounds = data.rounds.filter((r) => r.mode === "sync");
  const max = Math.max(...scores.map((s) => s.mae_24h_pct)) * 1.1;
  return (
    <div className="split">
      <div>
        <div className="hero">
          <strong>0 octet</strong>
          <span>de courbe de consommation envoyée, contre {fr(facts.octets_bruts_centralise / 1024, 0)} Ko pour un modèle centralisé. Seuls les paramètres du réseau circulent. Non comptés : les ordres du marché, qui révèlent la consommation des foyers sans équipement.</span>
        </div>
        <h4>Erreur du modèle fédéré, tour après tour</h4>
        <div className="panel-chart short">
          <LineChart labels={rounds.map((r) => `tour ${r.tour}`)} unit="%" label="Erreur par tour fédéré" ticks={3}
            min={Math.floor(Math.min(...rounds.map((r) => r.mae_pct), facts.mae_centralise_validation_pct) - 1)}
            series={[
              { name: "Fédéré", values: rounds.map((r) => r.mae_pct), color: COLOR.ink },
              { name: "Centralisé", values: rounds.map(() => facts.mae_centralise_validation_pct), color: COLOR.grid, dashed: true },
            ]} />
        </div>
        <ChartLegend items={[{ name: `Fédéré (${facts.maisons} maisons)`, color: COLOR.ink }, { name: "Centralisé", color: COLOR.grid, dashed: true }]} />
        <p className="muted">Erreur absolue moyenne à 24 h, en % de la consommation moyenne. L'axe ne part pas de zéro.</p>
      </div>
      <div>
        <h4>Précision par méthode (plus court = meilleur)</h4>
        {scores.map((s) => (
          <div key={s.methode} className="bar-row">
            <span>{s.methode}</span>
            <div><i style={{ width: `${(100 * s.mae_24h_pct) / max}%`, background: s.methode.includes("synchrone") || s.methode.includes("fédéré") ? COLOR.ink : "#b9b9b5" }} /></div>
            <b>{fr(s.mae_24h_pct)} %</b>
            <small>{s.octets_bruts > 0 ? "courbes envoyées" : "aucune courbe"}</small>
          </div>
        ))}
      </div>
    </div>
  );
}
