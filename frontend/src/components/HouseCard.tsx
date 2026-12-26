import { ChartLegend, LineChart } from "../charts/LineChart";
import { useExpert } from "../settings";
import { COLOR, fr, hourLabel, INCOME } from "../theme";
import type { BuildingState, Description, HouseCardData } from "../types";
import { about, said } from "../words";

const KIND: Record<string, { text: string; color: string }> = {
  p2p: { text: "voisin", color: COLOR.p2p },
  don: { text: "don", color: COLOR.solidarity },
  social: { text: "prix social", color: COLOR.solidarity },
  batterie_solidaire: { text: "solidaire", color: COLOR.solidarity },
};

interface Props {
  card: HouseCardData;
  description: Description;
  live?: BuildingState;
  step: number;
  onClose: () => void;
}

/** Fiche d'une maison : sa journée, ses appareils, ses échanges et le « pourquoi » de sa dernière décision. */
export function HouseCard({ card, description, live, step, onClose }: Props) {
  const { labels } = description;
  const expert = useExpert();
  const tags = [
    card.income && `Revenus ${INCOME[card.income].toLowerCase()}`,
    card.pv_kwp > 0 && (expert ? `${fr(card.pv_kwp)} kWc` : "panneaux solaires"),
    card.battery_kwh > 0 && `batterie ${fr(card.battery_kwh, 0)} kWh`,
  ].filter(Boolean);
  return (
    <aside className="house-card" aria-label={`Fiche : ${card.label}`}>
      <header>
        <div><h2>{card.label}</h2><p>{tags.join(" · ")}</p></div>
        <button className="icon" onClick={onClose} aria-label="Fermer la fiche">✕</button>
      </header>
      <blockquote>{card.explanation || "Rien à signaler : la journée commence."}</blockquote>
      <div className="facts">
        <div><span>Facture</span><b>{fr(card.bill, 2)} DH</b></div>
        <div><span>Vendu</span><b>{fr(card.sold_kwh)} kWh</b></div>
        <div><span>Acheté aux voisins</span><b>{fr(card.bought_kwh)} kWh</b></div>
        <div><span>Réputation</span><b>{fr(card.reputation, 2)}{live?.excluded && <em className="alert-text"> écartée</em>}</b></div>
      </div>
      <h3>Sa journée</h3>
      <div className="card-chart">
        <LineChart labels={labels} unit="kW" label="Production et consommation" ticks={3} now={step}
          series={[
            { name: "Consommation", values: card.load, color: COLOR.ink },
            { name: "Solaire", values: card.pv, color: COLOR.solarEdge, area: true },
          ]} />
      </div>
      <ChartLegend items={[{ name: "Consommation", color: COLOR.ink }, { name: "Solaire", color: COLOR.solarEdge }]} />
      {card.soc.length > 0 && (
        <>
          <div className="card-chart small">
            <LineChart labels={labels} unit="%" label="Niveau de la batterie" ticks={2} max={100} now={step}
              series={[{ name: "Batterie", values: card.soc.map((s) => 100 * s), color: COLOR.battery, area: true, digits: 0 }]} />
          </div>
          <ChartLegend items={[{ name: "Niveau de la batterie (%)", color: COLOR.battery }]} />
        </>
      )}
      {card.tasks.length > 0 && (
        <>
          <h3>Ses appareils</h3>
          <Planning card={card} steps={labels.length} step={step} labels={labels} />
        </>
      )}
      <h3>Derniers échanges</h3>
      {card.trades.length === 0 ? <p className="empty">Aucun échange pour l'instant.</p> : (
        <table>
          <tbody>
            {card.trades.map((t, i) => {
              const kind = KIND[t.kind] ?? KIND.p2p;
              return (
                <tr key={i}>
                  <td>{hourLabel(t.time)}</td>
                  <td>{t.sale ? "vend à" : "achète à"} {t.with}</td>
                  <td className="num">{fr(t.kwh, 2)} kWh</td>
                  <td className="num">{t.price > 0 ? `${fr(t.price, 2)} DH` : "gratuit"}</td>
                  <td><i className="dot" style={{ background: kind.color }} />{kind.text}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      <h3>Ses messages{expert && " FIPA-ACL"}</h3>
      <ul className="acl">
        {card.messages.map((m, i) => (
          <li key={i}>{expert ? <><code>{m.performative}</code> {m.sender} → {m.receiver} <small>{m.content}</small></> : <>{m.sender} {said(m.performative)} <small>à {m.receiver} {about(m)}</small></>}</li>
        ))}
      </ul>
    </aside>
  );
}

/** Planning des appareils : une ligne par appareil, un segment par créneau de fonctionnement. */
function Planning({ card, steps, step, labels }: { card: HouseCardData; steps: number; step: number; labels: string[] }) {
  return (
    <div className="planning">
      {card.tasks.map((t, i) => (
        <div key={i} className="plan-row" title={`${t.reason} ; échéance ${hourLabel(labels[t.deadline])}`}>
          <span>{t.label}</span>
          <svg viewBox={`0 0 ${steps} 10`} preserveAspectRatio="none" aria-hidden>
            <rect width={steps} height={10} fill={COLOR.street} />
            {t.plan.map((s) => <rect key={s} x={s} width={1.02} height={10} fill={s <= step ? COLOR.ink : COLOR.off} />)}
            <line x1={step + 1} x2={step + 1} y1={0} y2={10} stroke={COLOR.ink} strokeWidth={0.5} />
          </svg>
          <small>{t.plan.length > 0 ? hourLabel(labels[t.plan[0]]) : "–"}</small>
        </div>
      ))}
    </div>
  );
}
