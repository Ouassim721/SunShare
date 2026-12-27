import { useCallback, useEffect, useRef, useState } from "react";
import type { GameBriefing, GameResult, GameTurn, InitMessage, ServerMessage, SimEvent, StepMessage } from "../types";
import { type Command, type Connection, connectLive, connectReplay, fetchRest, recording } from "./connection";

export interface Simulation {
  status: "connexion" | "direct" | "hors-ligne" | "coupee";
  init: InitMessage | null;
  state: StepMessage | null;
  events: SimEvent[];
  playing: boolean;
  finished: boolean;
  error: string | null;
  game: GameBriefing | null;
  gameTurn: GameTurn | null;
  gameResult: GameResult | null;
  send: (command: Command) => void;
  clearError: () => void;
}

/** Relie l'interface au serveur : l'état affiché est toujours le dernier message reçu. */
export function useSimulation(): Simulation {
  const connection = useRef<Connection | null>(null);
  const [status, setStatus] = useState<Simulation["status"]>("connexion");
  const [init, setInit] = useState<InitMessage | null>(null);
  const [state, setState] = useState<StepMessage | null>(null);
  const [events, setEvents] = useState<SimEvent[]>([]);
  const [playing, setPlaying] = useState(false);
  const [finished, setFinished] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [game, setGame] = useState<GameBriefing | null>(null);
  const [gameTurn, setGameTurn] = useState<GameTurn | null>(null);
  const [gameResult, setGameResult] = useState<GameResult | null>(null);

  const receive = useCallback((message: ServerMessage) => {
    switch (message.type) {
      case "init":
        setInit(message);
        setState(null);
        setEvents([]);
        setGame(null);
        setGameTurn(null);
        setGameResult(null);
        setFinished(false);
        break;
      case "step":
        setState(message);
        setEvents((old) => [
          ...old.filter((e) => e.step < message.step),
          ...message.events,
        ]);
        break;
      case "paused":
        setPlaying(false);
        setFinished(message.finished);
        break;
      case "game":
        setGame(message);
        break;
      case "game_turn":
        setGameTurn(message);
        break;
      case "game_result":
        setGameResult(message);
        break;
      case "error":
        setError(message.text);
        setPlaying(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    const offline = recording();
    if (offline) {
      connection.current = connectReplay(offline, receive);
      setStatus("hors-ligne");
    } else {
      connectLive(receive, () => setStatus("coupee"))
        .then((link) => {
          if (!active) return link.close();
          connection.current = link;
          setStatus("direct");
        })
        .catch(() => active && setStatus("coupee"));
    }
    return () => {
      active = false;
      connection.current?.close();
    };
  }, [receive]);

  const send = useCallback((command: Command) => {
    setError(null);
    if (command.cmd === "play" || command.cmd === "game_action") setPlaying(true);
    connection.current?.send(command);
  }, []);

  return {
    status, init, state, events, playing, finished, error, game, gameTurn, gameResult, send,
    clearError: () => setError(null),
  };
}

/** Charge un contenu fixe de l'API une seule fois. */
export function useRest<T>(name: string): T | null {
  const [data, setData] = useState<T | null>(null);
  useEffect(() => {
    let active = true;
    fetchRest<T>(name).then((value) => active && setData(value)).catch(() => undefined);
    return () => {
      active = false;
    };
  }, [name]);
  return data;
}
