// Rôle : faire glisser l'écran d'un état mesuré au suivant (ADR-037).
// Le moteur calcule un état par quart d'heure : c'est le rythme du marché et des données. Entre deux états, l'écran
// montre un mélange des deux ; à l'arrêt, il montre toujours l'état mesuré, sans mélange. Aucun résultat n'en dépend.
import { useEffect, useReducer } from "react";
import type { BuildingState, Flow, State, StepMessage } from "../types";

const LATE = 1.08; // l'écran suit avec un léger retard : une petite irrégularité du serveur ne se voit pas
const SETTLE_S = 0.35; // fin du trajet quand la lecture s'arrête
const JUMP_S = 0.7; // saut vers une autre heure
const FAR = 3; // au-delà de ce retard (onglet resté caché), on rattrape d'un coup

const mix = (a: number, b: number, f: number) => a + (b - a) * f;

/** Nombres communs aux deux objets, mélangés ; tout le reste vient du premier. */
function mixNumbers<T extends object>(a: T, b: T | undefined, f: number): T {
  if (!b) return a;
  const out = { ...a } as Record<string, unknown>;
  for (const [key, value] of Object.entries(b)) {
    if (typeof value === "number" && typeof out[key] === "number") out[key] = mix(out[key] as number, value, f);
  }
  return out as T;
}

/** Un échange qui apparaît ou disparaît grandit ou s'efface au lieu de surgir. */
function mixFlows(a: Flow[], b: Flow[], f: number): Flow[] {
  const name = (x: Flow) => `${x.from}>${x.to}>${x.kind}`;
  const next = new Map(b.map((x) => [name(x), x]));
  const kept = a.map((x) => {
    const y = next.get(name(x));
    next.delete(name(x));
    return { ...x, kw: mix(x.kw, y?.kw ?? 0, f) };
  });
  return [...kept, ...[...next.values()].map((y) => ({ ...y, kw: y.kw * f }))];
}

/** État affiché entre `a` et `b`. Les mots, alertes et messages restent ceux de `held` : ils ne se mélangent pas. */
export function blend<T extends State>(a: T, b: T, f: number, held: T = a): T {
  const later = new Map(b.buildings.map((x) => [x.id, x]));
  const earlier = new Map(a.buildings.map((x) => [x.id, x]));
  const discrete = held.series_kw;
  return {
    ...held,
    at: mix(a.step, b.step, f),
    buildings: held.buildings.map((x): BuildingState => {
      const [p, q] = [earlier.get(x.id) ?? x, later.get(x.id) ?? x];
      return { ...mixNumbers(p, q, f), car_on: x.car_on, excluded: x.excluded, cheater: x.cheater, vital_ok: x.vital_ok };
    }),
    flows: mixFlows(a.flows, b.flows, f),
    transformer_kw: mix(a.transformer_kw, b.transformer_kw, f),
    series_kw: b.series_kw.length > discrete.length ? b.series_kw : discrete,
    effort: mixNumbers(a.effort, b.effort, f),
    totals: mixNumbers(a.totals, b.totals, f),
    community: a.community && b.community ? mixNumbers(a.community, b.community, f) : held.community,
  };
}

const ease = (t: number) => (t < 0.5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2);

/** Position de l'écran dans la journée, en pas. Avance à chaque image tant qu'il reste du chemin. */
export class Glide {
  /** L'écran est entre deux états. */
  moving = false;
  private at = 0;
  private track: StepMessage[] = []; // états reçus, du plus ancien encore utile au dernier
  private jump: { from: StepMessage; start: number } | null = null;
  private gap = 0.25; // secondes entre deux états
  private rate = 0; // pas par seconde
  private arrived = 0;
  private before = 0; // instant de l'image précédente
  private frame = 0;
  private cache: StepMessage | null = null;
  private readonly watchers = new Set<() => void>();
  private readonly calm = matchMedia("(prefers-reduced-motion: reduce)");

  /** `onShow` reçoit l'état mesuré à afficher, chaque fois qu'il change. */
  constructor(private readonly onShow: (state: StepMessage) => void) {}

  watch(draw: () => void): () => void {
    this.watchers.add(draw);
    return () => void this.watchers.delete(draw);
  }

  clear() {
    cancelAnimationFrame(this.frame);
    this.frame = 0;
    this.track = [];
    this.jump = this.cache = null;
    this.moving = false;
  }

  /** Vitesse demandée au serveur, en pas par seconde. */
  pace(speed: number) {
    this.gap = 1 / speed;
    this.arrived = 0;
    if (this.moving && !this.jump) this.rate = speed / LATE;
  }

  push(state: StepMessage) {
    const last = this.track.at(-1);
    const now = performance.now();
    if (last?.step === state.step) {
      this.track[this.track.length - 1] = state; // même pas, complété (fiche ou panneau ouvert)
      this.cache = null;
      this.show();
      return;
    }
    const still = !last || this.calm.matches || document.hidden;
    if (still || state.step !== last.step + 1 || state.step - this.at > FAR) {
      const from = still ? null : this.live();
      this.track = [state];
      this.jump = from && { from, start: now };
      this.at = state.step;
      this.arrived = 0;
      this.cache = null;
      this.show();
      if (this.jump) this.run();
      else this.stop();
      return;
    }
    if (this.jump) this.jump = null;
    // Rythme réel des arrivées, lissé : l'écran avance à vitesse constante, même si le calcul d'un pas est lent.
    const gap = Math.min(2 * this.gap, Math.max(this.gap / 2, (now - this.arrived) / 1000));
    if (this.arrived) this.gap = mix(this.gap, gap, 0.3);
    this.arrived = now;
    this.track.push(state);
    this.rate = (state.step - this.at) / (this.gap * LATE);
    this.run();
  }

  /** La lecture s'arrête : on termine vite le trajet, jusqu'à l'état mesuré. */
  settle() {
    const last = this.track.at(-1);
    this.arrived = 0;
    if (last && this.moving && !this.jump) this.rate = Math.max(this.rate, (last.step - this.at) / SETTLE_S);
  }

  /** Dernier état mesuré atteint, avec les panneaux les plus récents. */
  private shown(): StepMessage {
    const last = this.track[this.track.length - 1];
    const here = this.track[0];
    return here === last ? last : { ...here, card: last.card, market: last.market, acl: last.acl };
  }

  /** État à dessiner maintenant : un mélange pendant le trajet, l'état mesuré à l'arrivée. */
  live(): StepMessage {
    if (this.cache) return this.cache;
    const held = this.shown();
    if (this.jump) {
      const f = ease(Math.min(1, (performance.now() - this.jump.start) / 1000 / JUMP_S));
      this.cache = this.between(this.jump.from, held, f, held);
    } else {
      const next = this.track[1];
      this.cache = next ? this.between(held, next, Math.min(1, this.at - held.step), held) : held;
    }
    return this.cache;
  }

  private between(a: StepMessage, b: StepMessage, f: number, held: StepMessage): StepMessage {
    const state = blend(a, b, f, held);
    if (a.other && b.other && held.other) state.other = blend(a.other, b.other, f, held.other);
    return state;
  }

  private show() {
    this.onShow(this.shown());
    this.watchers.forEach((draw) => draw());
  }

  private run() {
    this.moving = true;
    if (this.frame) return;
    this.before = performance.now();
    this.frame = requestAnimationFrame(this.tick);
  }

  private stop() {
    cancelAnimationFrame(this.frame);
    this.frame = 0;
    this.moving = false;
  }

  private readonly tick = () => {
    const now = performance.now();
    const seconds = Math.min(0.1, (now - this.before) / 1000);
    this.before = now;
    this.frame = requestAnimationFrame(this.tick);
    this.cache = null;
    if (this.jump) {
      if (now - this.jump.start >= 1000 * JUMP_S) {
        this.jump = null;
        this.stop();
      }
    } else {
      const last = this.track[this.track.length - 1].step;
      this.at = Math.min(last, this.at + this.rate * seconds);
      let reached = false;
      while (this.track.length > 1 && this.track[1].step <= this.at) {
        this.track.shift();
        reached = true;
      }
      if (this.at >= last) this.stop();
      if (reached) return this.show();
    }
    this.watchers.forEach((draw) => draw());
  };
}

/** État à dessiner, rafraîchi pendant le trajet (30 fois par seconde au plus : assez pour l'œil, léger pour le PC). */
export function useLive<T extends State>(glide: Glide, state: T, pick?: (live: StepMessage) => State | undefined): T {
  const [, draw] = useReducer((n: number) => n + 1, 0);
  useEffect(() => {
    let last = 0;
    return glide.watch(() => {
      const now = performance.now();
      if (glide.moving && now - last < 30) return;
      last = now;
      draw();
    });
  }, [glide]);
  if (!glide.moving) return state;
  const live = glide.live();
  return ((pick ? pick(live) : live) as T | undefined) ?? state;
}

/** Enveloppe d'un morceau d'écran qui suit le glissement ; le reste de la page n'est pas redessiné. */
export function Live<T extends State>({ glide, state, pick, children }: { glide: Glide; state: T; pick?: (live: StepMessage) => State | undefined; children: (state: T) => React.ReactNode }) {
  return children(useLive(glide, state, pick));
}
