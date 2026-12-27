// Types des données envoyées par l'API (voir src/sunshare/api/snapshot.py).

export type FlowKind = "p2p" | "batterie" | "reseau" | "solidaire";
export type Income = "modeste" | "moyen" | "aise";

export interface BuildingInfo {
  id: string;
  label: string;
  kind: "maison" | "commerce" | "ecole" | "sante" | "pompe";
  column: number;
  row: number;
  income: Income | null;
  priority: boolean;
  vital: boolean;
  pv_kwp: number;
  battery_kwh: number;
  car: boolean;
  azimuth?: number; // orientation des panneaux, 180 = sud
  tilt?: number;
}

export interface BuildingState {
  id: string;
  pv: number;
  load: number;
  import: number;
  export: number;
  lost: number;
  net: number;
  charging: number;
  unserved: number;
  car_on: boolean;
  soc?: number;
  reputation?: number;
  excluded?: boolean;
  cheater?: boolean;
  vital_ok?: boolean;
}

export interface Flow {
  from: string;
  to: string;
  kind: FlowKind;
  kw: number;
}

export type Effort = Record<Income | "gini", number>;

export interface Description {
  configuration: { code: string; title: string };
  reference: { code: string; title: string };
  scenario: { name: string; title: string };
  neighborhood: string;
  city: string;
  seed: number;
  steps: number;
  steps_per_day: number;
  labels: string[];
  columns: number;
  capacity_kw: number;
  periods: string[];
  retail: number[];
  sun: number[];
  cloud: number[];
  temp: number[];
  sun_azimuth?: number[];
  sun_elevation?: number[];
  sunrise: number;
  sunset: number;
  community_battery: boolean;
  central_server: boolean;
  buildings: BuildingInfo[];
  reference_kw: number[];
  reference_effort: Effort;
}

export interface Totals {
  lost_kwh: number;
  shared_kwh: number;
  solidarity_kwh: number;
  self_pct: number | null;
  overload_h: number;
  import_kwh: number;
  messages: number;
  raw_kb: number;
  cheat_loss_dh: number;
  vital_missing_kwh: number;
  vital_need_kwh: number;
  cfp: number;
  moved_kwh: number;
}

export interface SimEvent {
  step: number;
  kind: string;
  text: string;
  agent?: string | null;
}

export interface State {
  facts?: Record<string, number>; // absents des journées enregistrées avant la version 2
  step: number;
  at?: number; // position entre deux pas, pendant le glissement (api/glide.ts)
  label: string;
  period: string;
  grid: boolean;
  server: boolean | null;
  buildings: BuildingState[];
  flows: Flow[];
  price: number | null;
  retail: number;
  buyback: number;
  transformer_kw: number;
  series_kw: number[];
  forecast_kw: number[];
  effort: Effort;
  totals: Totals;
  bubbles: Record<string, string>;
  hosts: Record<string, string>; // service commun -> maison élue pour l'héberger (A10)
  events: SimEvent[];
  messages_now: number;
  community?: { soc: number; charging: number };
}

export interface HouseCardData {
  id: string;
  label: string;
  agent: string;
  income: Income | null;
  priority: boolean;
  pv_kwp: number;
  battery_kwh: number;
  pv: number[];
  load: number[];
  soc: number[];
  tasks: { label: string; kw: number; plan: number[]; done: boolean; reason: string; deadline: number }[];
  trades: { time: string; sale: boolean; with: string; kwh: number; price: number; kind: string }[];
  sold_kwh: number;
  bought_kwh: number;
  bill: number;
  reputation: number;
  explanation: string;
  messages: AclMessage[];
}

export interface AclMessage {
  step: number;
  time: string;
  performative: string;
  sender: string;
  receiver: string;
  ontology: string;
  content: string;
}

export interface OrderLine {
  agent: string;
  kwh: number;
  price: number;
  purpose: string;
}

export interface MarketData {
  sales: OrderLine[];
  bids: OrderLine[];
  price: number | null;
  traded_kwh: number;
}

export interface InitMessage extends Description {
  type: "init";
  request: StartRequest;
  other?: Description;
}

export interface StepMessage extends State {
  type: "step";
  other?: State;
  card?: HouseCardData | null;
  market?: MarketData;
  acl?: AclMessage[];
}

export type GameRole = "maison" | "chef"; // une maison, ou toutes à la fois (A17)

export interface GameBriefing {
  type: "game";
  role: GameRole;
  opponent: string;
  opponents: { id: string; label: string }[];
  house: { id: string | null; label: string; count: number; pv_kwp: number; battery_kwh: number; soc: number };
  tasks: {
    id: string;
    label: string;
    count: number;
    kw: number;
    steps: number;
    earliest: number;
    latest: number;
    habit: number;
  }[];
  forecast: { load: number[]; pv: number[] };
  rounds: number;
}

export interface GameScore {
  bill: number;
  wear: number;
  stock: number;
  cost: number;
  comfort_failures: number;
  sold_kwh: number;
  grid_kwh: number;
  co2_kg: number;
  penalty?: number; // surcharge du transformateur, seulement pour le chef
  peak_kw?: number;
}

/** Bilan d'un tour : ce que l'adversaire aurait fait à votre place, et les deux coûts à cette heure. */
export interface GameTurn {
  type: "game_turn";
  round: number;
  choice: string;
  advice: string;
  advice_pct: number;
  agreement_pct: number;
  reason: string;
  you: number;
  agent: number;
  soc: number;
  price: number;
}

export interface GameResult {
  type: "game_result";
  role: GameRole;
  opponent: string;
  opponent_label: string;
  you: GameScore;
  agent: GameScore;
  winner: "vous" | "agent";
  agent_plan: { label: string; start: string }[];
}

export type ServerMessage =
  | InitMessage
  | StepMessage
  | GameBriefing
  | GameTurn
  | GameResult
  | { type: "paused"; finished: boolean }
  | { type: "error"; text: string };

export interface StartRequest {
  configuration: string;
  scenario: string;
  neighborhood?: string;
  seed?: number;
  reference?: string;
  overrides?: Record<string, unknown>;
  compare?: string | null;
}

export interface Moment {
  label: string;
  hour?: number;
  event?: string;
  vue?: "ensemble" | "rue" | "transformateur" | "sante"; // cadrage 3D de ce moment
}

export interface Act {
  number: number;
  title: string;
  configuration: string;
  reference: string;
  scenario?: string;
  labels?: [string, string];
  problem: string;
  solution: string;
  watch: string;
  problems: string[];
  focus: "duck" | "transformer" | "bills";
  kpi: string[];
  panel?: PanelName | "federated" | "policy"; // les deux derniers renvoient aux Concepts
  game?: boolean;
  moments: Moment[];
  overrides?: Record<string, unknown>;
  variants?: { label: string; configuration: string; overrides?: Record<string, unknown> }[];
}

export interface Story {
  scenario: string;
  seed: number;
  acts: Act[];
}

export type PanelName = "market" | "messages";
