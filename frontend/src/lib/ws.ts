"use client";

import { useEffect, useRef, useState } from "react";

export interface LiveTick {
  instrument_token: number;
  symbol: string;
  last_price: number;
  change_pct: number;
  volume: number;
  oi: number;
  received_at: string;
}

export interface SystemStateEvent {
  status: "OK" | "LOCKED" | "KILLED";
  reason?: string | null;
}

export function useLiveFeed() {
  const [ticks, setTicks] = useState<Record<string, LiveTick>>({});
  const [wsConnected, setWsConnected] = useState(false);
  const [systemState, setSystemState] = useState<SystemStateEvent>({ status: "OK" });
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    let active = true;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

    const apiBase =
      process.env.NEXT_PUBLIC_API_URL ||
      (typeof window !== "undefined" ? `${window.location.protocol}//${window.location.host}` : "http://localhost:8000");
    const wsUrl = apiBase.replace(/^http/, "ws") + "/ws/live";

    const connect = () => {
      if (!active) return;
      try {
        const ws = new WebSocket(wsUrl);
        wsRef.current = ws;

        ws.onopen = () => {
          if (active) setWsConnected(true);
        };

        ws.onmessage = (event) => {
          try {
            const msg = JSON.parse(event.data);
            if (msg.type === "tick" && msg.data?.symbol) {
              setTicks((prev) => ({
                ...prev,
                [msg.data.symbol]: msg.data as LiveTick,
              }));
            } else if (msg.type === "system_state" && msg.data?.status) {
              setSystemState(msg.data as SystemStateEvent);
            }
          } catch {
            // ignore malformed frame
          }
        };

        ws.onclose = () => {
          if (!active) return;
          setWsConnected(false);
          reconnectTimer = setTimeout(connect, 3000);
        };
      } catch {
        if (active) {
          setWsConnected(false);
          reconnectTimer = setTimeout(connect, 3000);
        }
      }
    };

    connect();
    return () => {
      active = false;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      wsRef.current?.close();
    };
  }, []);

  return { ticks, wsConnected, systemState };
}
