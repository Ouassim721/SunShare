import { Rich } from "../components/Term";
import { useExpert } from "../settings";
import { COLOR, fr, INCOME } from "../theme";
import type { Description, Effort, Income, State } from "../types";
import { configName, plainName } from "../words";
import { ChartLegend, LineChart } from "./LineChart";

type Focus = "duck" | "transformer" | "bills" | null;

/** Panneau droit : trois graphiques seulement (§10.3). */
export function Dashboard({ description, state, focus }: { description: Description; state: State; focus: Focus }) {
  const expert = useExpert();
  const reference = configName(description.reference, expert);
  const current = configName(description.configuration, expert);
  const card = (name: Focus) => `card${focus === name ? " focus" : ""}`;
  const over = state.totals.overload_h;
  const load = state.series_kw.map(Math.abs);
  const forecast = state.grid ? state.forecast_kw.map(Math.abs) : []; // pas de prévision pendant un blackout
  return (
    <div className="dashboard">
      <section className={card("duck")}>
        <header><h3><Rich>La courbe du canard</Rich></h3><p>Puissance achetée au réseau (négative : exportée)</p></header>
        <LineChart
          labels={description.labels} unit="kW" now={state.at ?? state.step} label="Charge nette du quartier dans la journée"
          series={[
            { name: current, values: state.series_kw, color: COLOR.ink, live: true },
            { name: reference, values: description.reference_kw, color: COLOR.grid, dashed: true },
          ]}
        />
        <ChartLegend items={[{ name: current, color: COLOR.ink }, { name: reference, color: COLOR.grid, dashed: true }]} />
      </section>
      <section className={card("transformer")}>
        <header>
          <h3>Charge du transformateur</h3>
          <p>{over > 0 ? <span className="alert-text">{fr(over, 2)} h de surcharge aujourd'hui</span> : "Jamais au-dessus de sa capacité"}</p>
        </header>
        <LineChart
          labels={description.labels} unit="kW" now={state.at ?? state.step} label="Charge du transformateur et capacité"
          limit={{ value: description.capacity_kw, name: "Capacité" }} ticks={3}
          series={[
            { name: "Charge", values: load, color: COLOR.ink, area: true, live: true },
            ...(forecast.length > 1 ? [{ name: "Prévue", values: forecast, from: state.step + 1, color: COLOR.grid, dashed: true }] : []),
          ]}
        />
        {forecast.length > 1 && <ChartLegend items={[{ name: "Charge", color: COLOR.ink }, { name: "Prévue par l'agent", color: COLOR.grid, dashed: true }]} />}
      </section>
      <section className={card("bills")}>
        <header><h3>L'effort selon le revenu</h3><p>Part du revenu du jour dépensée en électricité</p></header>
        <EffortBars effort={state.effort} reference={description.reference_effort} referenceName={expert ? description.reference.code : plainName(description.reference.code)} />
      </section>
    </div>
  );
}

function EffortBars({ effort, reference, referenceName }: { effort: Effort; reference: Effort; referenceName: string }) {
  const expert = useExpert();
  const groups: Income[] = ["modeste", "moyen", "aise"];
  const max = Math.max(...groups.flatMap((g) => [effort[g], reference[g]]), 1) * 1.15;
  return (
    <div className="effort">
      {groups.map((g) => (
        <div key={g} className="effort-row" title={`${INCOME[g]} : ${fr(effort[g])} % (repère ${referenceName} : ${fr(reference[g])} %)`}>
          <span>{INCOME[g]}</span>
          <div className="effort-track">
            <div className="effort-bar" style={{ width: `${Math.max(0, (100 * effort[g]) / max)}%` }} />
            <div className="effort-mark" style={{ left: `${(100 * reference[g]) / max}%` }} />
          </div>
          <b>{fr(effort[g])} %</b>
        </div>
      ))}
      <p className="effort-note">
        <svg width="10" height="12" aria-hidden><line x1="5" x2="5" y1="0" y2="12" stroke={COLOR.muted} strokeWidth="2" /></svg>
        repère : {referenceName}, journée entière
        {expert && (
          <span className="gini">
            <Rich>Gini</Rich> <b>{fr(effort.gini, 2)}</b> (repère {fr(reference.gini, 2)})
          </span>
        )}
      </p>
    </div>
  );
}
