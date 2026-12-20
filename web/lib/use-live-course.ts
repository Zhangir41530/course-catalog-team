"use client";

import { useEffect, useRef, useState } from "react";

// RT-04: the course page listens to GET /ws and updates the counters without a
// reload. The browser never sees the JWT: it gets a one-time ticket from our
// own Route Handler (RT-02) and puts only the ticket in the address.

export type LiveStatus = "off" | "connecting" | "online" | "reconnecting";
export type LiveCounts = { likes?: number; enrolled?: number };

const WS_URL = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws";
const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const PING_MS = 25_000;
const MAX_DELAY_S = 30;

type Event = { type?: string; courseId?: string; likes?: number; enrolled?: number };

export function useLiveCourse(courseId: string, enabled: boolean, apply: (counts: LiveCounts) => void): LiveStatus {
  const [status, setStatus] = useState<LiveStatus>(enabled ? "connecting" : "off");
  const applyRef = useRef(apply);
  useEffect(() => {
    applyRef.current = apply;
  });

  useEffect(() => {
    if (!enabled) return;
    let socket: WebSocket | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;
    let pingTimer: ReturnType<typeof setInterval> | undefined;
    let attempt = 0;
    let dropped = false;
    let stopped = false;

    // after a reconnect, events missed while offline are re-read through REST
    async function reread() {
      try {
        const res = await fetch(`${API_URL}/courses/${encodeURIComponent(courseId)}`, { cache: "no-store" });
        if (!res.ok) return;
        const course = (await res.json()) as { likes: number; enrolledCount: number };
        applyRef.current({ likes: course.likes, enrolled: course.enrolledCount });
      } catch {
        // the next event will bring the numbers anyway
      }
    }

    function scheduleRetry() {
      if (stopped) return;
      dropped = true;
      setStatus("reconnecting");
      const delay = Math.min(MAX_DELAY_S, 2 ** attempt); // 1, 2, 4 … 30 s
      attempt += 1;
      retryTimer = setTimeout(() => void connect(), delay * 1000);
    }

    async function connect() {
      if (stopped) return;
      let ticket: string;
      try {
        const res = await fetch("/api/ws-ticket", { method: "POST", cache: "no-store" });
        if (res.status === 401) {
          setStatus("off"); // the session is over: no more tries until the next sign-in
          return;
        }
        if (!res.ok) throw new Error(`ticket ${res.status}`);
        ticket = ((await res.json()) as { ticket: string }).ticket;
      } catch {
        scheduleRetry();
        return;
      }
      if (stopped) return;

      const ws = new WebSocket(`${WS_URL}?ticket=${encodeURIComponent(ticket)}`);
      socket = ws;
      ws.onopen = () => {
        attempt = 0;
        setStatus("online");
        if (dropped) {
          dropped = false;
          void reread();
        }
        pingTimer = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: "ping" }));
        }, PING_MS);
      };
      ws.onmessage = (message) => {
        let event: Event;
        try {
          event = JSON.parse(String(message.data)) as Event;
        } catch {
          return;
        }
        if (event.courseId !== courseId) return;
        if (event.type === "course.liked" && typeof event.likes === "number") {
          applyRef.current({ likes: event.likes });
        } else if (
          (event.type === "enrollment.created" || event.type === "enrollment.deleted") &&
          typeof event.enrolled === "number"
        ) {
          applyRef.current({ enrolled: event.enrolled });
        }
      };
      ws.onclose = () => {
        clearInterval(pingTimer);
        if (socket === ws) socket = null;
        scheduleRetry();
      };
    }

    void connect();
    return () => {
      // leaving the page closes the connection (RT-04)
      stopped = true;
      clearTimeout(retryTimer);
      clearInterval(pingTimer);
      socket?.close(1000);
    };
  }, [courseId, enabled]);

  return status;
}
