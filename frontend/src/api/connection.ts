// Deux sources de données, une seule interface : le serveur en direct, ou une démo enregistrée (secours).
import type { InitMessage, ServerMessage, StartRequest, StepMessage } from "../types";

export type Command = { cmd: string } & Record<string, unknown>;

export interface Connection {
  live: boolean;
  send(command: Command): void;
  close(): void;
}

/** Serveur FastAPI : chaque pas arrive par WebSocket. */
export function connectLive(onMessage: (m: ServerMessage) => void, onClose: () => void): Promise<Connection> {
  return new Promise((resolve, reject) => {
    const scheme = location.protocol === "https:" ? "wss" : "ws";
    const socket = new WebSocket(`${scheme}://${location.host}/ws`);
    socket.onmessage = (event) => onMessage(JSON.parse(event.data));
    socket.onerror = () => reject(new Error("serveur injoignable"));
    socket.onopen = () => {
      socket.onclose = onClose;
      resolve({
        live: true,
        send: (command) => socket.readyState === WebSocket.OPEN && socket.send(JSON.stringify(command)),
        close: () => {
          socket.onclose = null;
          socket.close();
        },
      });
    };
  });
}

/** Journées enregistrées par `make replay` et incluses dans la page hors ligne. */
export interface Recording {
  days: { key: string; init: InitMessage; steps: StepMessage[]; cfp: number }[];
  rest: Record<string, unknown>;
}

export const recording = (): Recording | undefined => (window as { __SUNSHARE__?: Recording }).__SUNSHARE__;

export const dayKey = (r: Pick<StartRequest, "configuration" | "scenario" | "overrides">) =>
  `${r.configuration}|${r.scenario}|${JSON.stringify(r.overrides ?? {})}`;

/** Lecteur hors ligne : rejoue les pas enregistrés, sans serveur. */
export function connectReplay(data: Recording, onMessage: (m: ServerMessage) => void): Connection {
  let day = data.days[0];
  let position = 0;
  let speed = 4;
  let timer: number | undefined;

  const show = () => onMessage(day.steps[position]);
  const finished = () => position >= day.steps.length - 1;
  const paused = () => onMessage({ type: "paused", finished: finished() });
  const stop = () => window.clearInterval(timer);
  const slot = (hour: number) => Math.round((((hour - 7 + 24) % 24) * day.steps.length) / 24);

  const play = (last: number) => {
    stop();
    timer = window.setInterval(() => {
      if (position >= last) {
        stop();
        paused();
        return;
      }
      position += 1;
      show();
    }, 1000 / speed);
  };

  const actions: Record<string, (c: Record<string, unknown>) => void> = {
    start: (c) => {
      stop();
      const key = dayKey(c as unknown as StartRequest);
      const found = data.days.find((d) => d.key === key);
      if (!found) {
        onMessage({ type: "error", text: "Cette journée n'a pas été enregistrée (mode hors ligne)." });
        return;
      }
      day = found;
      position = 0;
      onMessage(day.init);
      show();
      paused();
    },
    play: (c) => {
      const until = c.until === undefined ? day.steps.length - 1 : slot(c.until as number);
      if (until <= position) actions.goto({ hour: c.until });
      else play(until);
    },
    pause: () => {
      stop();
      paused();
    },
    step: () => {
      stop();
      if (!finished()) position += 1;
      show();
      paused();
    },
    speed: (c) => {
      speed = c.value as number;
    },
    goto: (c) => {
      stop();
      position = c.event === "cfp" ? day.cfp : slot(c.hour as number);
      show();
      paused();
    },
  };
  return {
    live: false,
    send: ({ cmd, ...rest }) => {
      const action = actions[cmd];
      if (action) action(rest);
      else if (cmd !== "panels" && cmd !== "select")
        onMessage({ type: "error", text: "Cette action demande le serveur (make demo)." });
    },
    close: stop,
  };
}

/** Contenus fixes : API en direct, ou copie embarquée hors ligne. */
export async function fetchRest<T>(name: string): Promise<T> {
  const offline = recording();
  if (offline) return offline.rest[name] as T;
  const response = await fetch(`./api/${name}`);
  if (!response.ok) throw new Error(`${name} : ${response.status}`);
  return response.json();
}
