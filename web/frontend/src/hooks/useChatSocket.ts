/**
 * Chat uchun WebSocket ulanishi: avtomatik qayta ulanish, ping va hodisalar.
 *
 * Ulanib bo'lmasa (`connected === false`) sahifa so'rovlar bilan ishlashda
 * davom etadi — chat hech qachon to'xtab qolmaydi.
 */
import { useCallback, useEffect, useRef, useState } from "react";

import { chatApi, http } from "@/lib/api";
import type { ChatEvent } from "@/types/chat";

export function useChatSocket(onEvent: (event: ChatEvent) => void) {
  const [connected, setConnected] = useState(false);
  const socketRef = useRef<WebSocket | null>(null);
  const handlerRef = useRef(onEvent);
  handlerRef.current = onEvent;

  useEffect(() => {
    let stopped = false;
    let retry = 0;
    let timer: number | undefined;
    let ping: number | undefined;

    const connect = () => {
      if (stopped) return;
      let ws: WebSocket;
      try {
        ws = new WebSocket(chatApi.socketUrl());
      } catch {
        schedule();
        return;
      }
      socketRef.current = ws;
      ws.onopen = () => {
        retry = 0;
        setConnected(true);
        ping = window.setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: "ping" }));
        }, 25_000);
      };
      ws.onmessage = (message) => {
        try {
          handlerRef.current(JSON.parse(message.data) as ChatEvent);
        } catch {
          /* noto'g'ri JSON — e'tiborsiz */
        }
      };
      ws.onclose = (event) => {
        setConnected(false);
        window.clearInterval(ping);
        if (socketRef.current === ws) socketRef.current = null;
        if (event.code === 4401) {
          // Kirish kaliti eskirgan — oddiy so'rov orqali yangilanadi, so'ng qayta ulanadi
          void http.get("/chat/unread").catch(() => undefined).finally(schedule);
          return;
        }
        schedule();
      };
      ws.onerror = () => ws.close();
    };

    const schedule = () => {
      if (stopped) return;
      retry = Math.min(retry + 1, 6);
      timer = window.setTimeout(connect, Math.min(30_000, 1000 * 2 ** (retry - 1)));
    };

    connect();
    return () => {
      stopped = true;
      window.clearTimeout(timer);
      window.clearInterval(ping);
      socketRef.current?.close();
      socketRef.current = null;
    };
  }, []);

  const send = useCallback((payload: Record<string, unknown>) => {
    const ws = socketRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(payload));
  }, []);

  return { connected, send };
}
