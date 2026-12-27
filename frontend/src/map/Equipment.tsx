import { COLOR, fr } from "../theme";
import type { Description, State } from "../types";
import { Chip } from "./BuildingTile";
import { type Layout, strokeFor } from "./layout";

const BOX = { w: 124, h: 92 };

function Box({ x, y, children, label, alert }: { x: number; y: number; children: React.ReactNode; label: string; alert?: boolean }) {
  return (
    <g transform={`translate(${x - BOX.w / 2} ${y - BOX.h / 2})`} role="img" aria-label={label}>
      <rect width={BOX.w} height={BOX.h} rx={12} fill={COLOR.surface} stroke={alert ? COLOR.alert : COLOR.border} strokeWidth={alert ? 2.5 : 1} />
      {children}
    </g>
  );
}

export function loadStatus(ratio: number): { color: string; text: string } {
  if (ratio > 1) return { color: COLOR.alert, text: "surcharge" };
  if (ratio > 0.8) return { color: COLOR.warning, text: "chargé" };
  return { color: COLOR.good, text: "normal" };
}

/** Réseau national : une prise, barrée pendant un blackout. */
export function NationalGrid({ layout, state }: { layout: Layout; state: State | null }) {
  const { x, y } = layout.grid;
  const on = state?.grid ?? true;
  const kw = Math.abs(state?.transformer_kw ?? 0);
  const top = y + 34;
  const bottom = layout.transformer.y - BOX.h / 2;
  return (
    <g>
      <line x1={x} y1={top} x2={x} y2={bottom} stroke={on ? COLOR.border : COLOR.alert} strokeWidth={on ? 2 : 1.5} strokeDasharray={on ? undefined : "4 5"} />
      {on && kw > 0.1 && <line x1={x} y1={top} x2={x} y2={bottom} stroke={COLOR.grid} strokeWidth={strokeFor(kw)} />}
      <g transform={`translate(${x - 62} ${y - 34})`} role="img" aria-label={on ? "Réseau national" : "Réseau national coupé"}>
        <rect width={124} height={68} rx={12} fill={COLOR.surface} stroke={on ? COLOR.border : COLOR.alert} strokeWidth={on ? 1 : 2.5} />
        <g transform="translate(50 9)" stroke={on ? COLOR.grid : COLOR.alert} strokeWidth={2} fill="none" strokeLinecap="round" strokeLinejoin="round">
          <path d="M8 1v6M16 1v6M4 7h16v5a8 8 0 0 1-16 0zM12 20v7" />
          {!on && <path d="M0 27 24 1" strokeWidth={2.6} />}
        </g>
        <text x={62} y={55} textAnchor="middle" className={on ? "node-name" : "node-name alert-text"}>{on ? "Réseau national" : "Réseau coupé"}</text>
      </g>
    </g>
  );
}

/** Transformateur : jauge de charge verte, orange puis rouge au-delà de la capacité. */
export function Transformer({ layout, capacity, state, bubble }: { layout: Layout; capacity: number; state: State | null; bubble?: string }) {
  const { x, y } = layout.transformer;
  const kw = state?.transformer_kw ?? 0;
  const ratio = Math.abs(kw) / capacity;
  const status = loadStatus(ratio);
  const width = BOX.w - 24;
  const scale = 1.3; // la jauge montre jusqu'à 130 % de la capacité
  return (
    <g>
      <Box x={x} y={y} label={`Transformateur : ${fr(Math.abs(kw))} kW sur ${capacity} kW`} alert={ratio > 1}>
        <text x={12} y={20} className="node-name">Transformateur</text>
        <text x={12} y={42} className="node-value">{fr(Math.abs(kw), 0)}<tspan className="node-unit"> / {fr(capacity, 0)} kW</tspan></text>
        <rect x={12} y={52} width={width} height={9} rx={4.5} fill={COLOR.buySoft} />
        <rect x={12} y={52} width={width * Math.min(1, ratio / scale)} height={9} rx={4.5} fill={status.color} style={{ transition: "width 250ms, fill 250ms" }} />
        <line x1={12 + width / scale} x2={12 + width / scale} y1={48} y2={65} stroke={COLOR.ink} strokeWidth={1.5} />
        <circle cx={16} cy={78} r={4} fill={state?.grid === false ? COLOR.off : status.color} />
        <text x={25} y={82} className="node-note">{state?.grid === false ? "hors tension" : kw < -0.5 ? `${status.text}, exporte` : status.text}</text>
      </Box>
      {bubble && <Chip x={x} y={y - BOX.h / 2} text={bubble} color={COLOR.ink} />}
    </g>
  );
}

/** Batterie commune du quartier (ou serveur central, dans la configuration centralisée). */
export function CommunityBattery({ layout, description, state }: { layout: Layout; description: Description; state: State | null }) {
  const { x, y } = layout.battery;
  if (!description.community_battery) return null;
  const soc = state?.community?.soc ?? 0.5;
  const power = state?.community?.charging ?? 0;
  const note = power > 0.05 ? `se charge, ${fr(power)} kW` : power < -0.05 ? `fournit ${fr(-power)} kW` : "au repos";
  return (
    <Box x={x} y={y} label={`Batterie commune : ${fr(soc * 100, 0)} %`}>
      <text x={12} y={20} className="node-name">Batterie commune</text>
      <text x={12} y={42} className="node-value">{fr(soc * 100, 0)}<tspan className="node-unit"> %</tspan></text>
      <rect x={12} y={52} width={BOX.w - 24} height={9} rx={4.5} fill={COLOR.batterySoft} />
      <rect x={12} y={52} width={(BOX.w - 24) * soc} height={9} rx={4.5} fill={COLOR.battery} style={{ transition: "width 250ms" }} />
      <text x={12} y={82} className="node-note">{note}</text>
    </Box>
  );
}

/** Serveur central : n'existe que dans les configurations C3 et C3R. */
export function CentralServer({ layout, state }: { layout: Layout; state: State | null }) {
  if (state?.server === null || state?.server === undefined) return null;
  const alive = state.server;
  const x = layout.battery.x;
  const y = (layout.transformer.y + layout.battery.y) / 2;
  return (
    <g transform={`translate(${x - 62} ${y - 15})`} role="img" aria-label={alive ? "Serveur central actif" : "Serveur central en panne"}>
      <rect width={124} height={30} rx={9} fill={alive ? COLOR.surface : COLOR.alertSoft} stroke={alive ? COLOR.border : COLOR.alert} strokeWidth={alive ? 1 : 2.2} />
      <text x={62} y={19.5} textAnchor="middle" className={alive ? "node-name" : "node-name alert-text"}>{alive ? "Serveur central" : "Serveur en panne"}</text>
    </g>
  );
}
