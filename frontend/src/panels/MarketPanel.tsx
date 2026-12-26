import { ChartLegend } from "../charts/LineChart";
import { useSize } from "../charts/useSize";
import { COLOR, fr } from "../theme";
import type { MarketData, OrderLine } from "../types";

const PAD = { left: 44, right: 16, top: 14, bottom: 34 };

/** Carnet d'ordres du pas : escaliers de l'offre et de la demande, prix d'équilibre à leur croisement. */
export function MarketPanel({ data }: { data?: MarketData }) {
  const { ref, width, height } = useSize<HTMLDivElement>();
  if (!data) return <p className="empty">Chargement…</p>;
  const total = (orders: OrderLine[]) => orders.reduce((sum, o) => sum + o.kwh, 0);
  if (data.sales.length + data.bids.length === 0) return <p className="empty">Aucun ordre à ce pas : le marché dort, ou cette configuration n'en a pas.</p>;
  const xMax = Math.max(total(data.sales), total(data.bids), 0.1) * 1.03;
  const yMax = Math.max(...data.sales.map((o) => o.price), ...data.bids.map((o) => o.price), 0.5) * 1.12;
  const x = (kwh: number) => PAD.left + ((width - PAD.left - PAD.right) * kwh) / xMax;
  const y = (price: number) => PAD.top + (height - PAD.top - PAD.bottom) * (1 - price / yMax);
  const stairs = (orders: OrderLine[]) => {
    let q = 0;
    return orders.map((o, i) => {
      const from = q;
      q += o.kwh;
      return `${i ? "L" : "M"}${x(from)} ${y(o.price)}L${x(q)} ${y(o.price)}`;
    }).join("");
  };
  return (
    <div className="split">
      <div>
        <div className="panel-chart" ref={ref}>
          {width > 0 && (
            <svg width={width} height={height} role="img" aria-label="Courbes d'offre et de demande">
              {[0, 0.5, 1, 1.5].filter((p) => p < yMax).map((p) => (
                <g key={p}>
                  <line x1={PAD.left} x2={width - PAD.right} y1={y(p)} y2={y(p)} stroke={p ? COLOR.line : COLOR.axis} />
                  <text x={PAD.left - 6} y={y(p) + 4} textAnchor="end" className="tick">{fr(p)}</text>
                </g>
              ))}
              <text x={PAD.left} y={9} className="tick">DH/kWh</text>
              <text x={width - PAD.right} y={height - 6} textAnchor="end" className="tick">quantité cumulée : {fr(xMax / 1.03)} kWh</text>
              <path d={stairs(data.bids)} fill="none" stroke={COLOR.ink} strokeWidth={2} strokeLinejoin="round" />
              <path d={stairs(data.sales)} fill="none" stroke={COLOR.solarEdge} strokeWidth={2} strokeLinejoin="round" />
              {data.price !== null && (
                <g>
                  <line x1={PAD.left} x2={width - PAD.right} y1={y(data.price)} y2={y(data.price)} stroke={COLOR.muted} strokeWidth={1.5} strokeDasharray="6 4" />
                  <text x={PAD.left + 6} y={y(data.price) - 6} className="tick strong">Prix d'équilibre : {fr(data.price, 2)} DH/kWh</text>
                </g>
              )}
            </svg>
          )}
        </div>
        <ChartLegend items={[{ name: "Offre (ventes)", color: COLOR.solarEdge }, { name: "Demande (achats)", color: COLOR.ink }]} />
      </div>
      <div className="orders">
        <p>{fr(data.traded_kwh)} kWh échangés ce quart d'heure, au même prix pour tous.</p>
        <Orders title="Ventes" orders={data.sales} />
        <Orders title="Achats" orders={data.bids} />
      </div>
    </div>
  );
}

function Orders({ title, orders }: { title: string; orders: OrderLine[] }) {
  return (
    <div>
      <h4>{title} ({orders.length})</h4>
      <table>
        <tbody>
          {orders.map((o, i) => (
            <tr key={i}><td>{o.agent}</td><td className="num">{fr(o.kwh, 2)} kWh</td><td className="num">{fr(o.price, 2)} DH</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
