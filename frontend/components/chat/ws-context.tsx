import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { useAuth } from "@/components/auth/auth-context";
import { api } from "@/lib/api";

export interface WsMessagePayload {
  sender_role: string;
  content: string;
  created_at: string;
}

export interface WsFrame {
  type?: string;
  thread_public_id?: string;
  thread_public_ids?: string[];
  message?: WsMessagePayload;
  detail?: string;
}

type FrameListener = (frame: WsFrame) => void;

interface ChatWebSocketContextValue {
  connected: boolean;
  unreadMessages: number;
  refreshUnreadMessages: () => void;
  setActiveThreadId: (threadId: string | null) => void;
  sendChatMessage: (threadPublicId: string, content: string) => boolean;
  markThreadRead: (threadPublicId: string) => void;
  subscribe: (listener: FrameListener) => () => void;
}

const ChatWebSocketContext = createContext<ChatWebSocketContextValue | undefined>(
  undefined
);

export function ChatWebSocketProvider({ children }: { children: ReactNode }) {
  const { role, user } = useAuth();
  const [connected, setConnected] = useState(false);
  const [unreadMessages, setUnreadMessages] = useState(0);

  const wsRef = useRef<WebSocket | null>(null);
  const listenersRef = useRef<Set<FrameListener>>(new Set());
  const activeThreadRef = useRef<string | null>(null);
  const roleRef = useRef(role);
  roleRef.current = role;

  const refreshUnreadMessages = useCallback(() => {
    if (!roleRef.current) {
      setUnreadMessages(0);
      return;
    }
    api
      .get<{ count: number }>("/chat/unread-count")
      .then((data) => setUnreadMessages(data.count ?? 0))
      .catch(() => {});
  }, []);

  const markThreadRead = useCallback(
    (threadPublicId: string) => {
      const socket = wsRef.current;
      if (socket && socket.readyState === WebSocket.OPEN) {
        socket.send(
          JSON.stringify({
            type: "mark_read",
            thread_public_id: threadPublicId,
          })
        );
      }
      window.setTimeout(refreshUnreadMessages, 150);
    },
    [refreshUnreadMessages]
  );

  const setActiveThreadId = useCallback((threadId: string | null) => {
    activeThreadRef.current = threadId;
  }, []);

  const sendChatMessage = useCallback(
    (threadPublicId: string, content: string): boolean => {
      const socket = wsRef.current;
      if (!socket || socket.readyState !== WebSocket.OPEN) {
        return false;
      }
      socket.send(
        JSON.stringify({
          type: "send_message",
          thread_public_id: threadPublicId,
          content,
        })
      );
      return true;
    },
    []
  );

  const subscribe = useCallback((listener: FrameListener) => {
    listenersRef.current.add(listener);
    return () => {
      listenersRef.current.delete(listener);
    };
  }, []);

  useEffect(() => {
    if (!role || !user) {
      wsRef.current?.close();
      wsRef.current = null;
      setConnected(false);
      setUnreadMessages(0);
      return;
    }

    let cancelled = false;
    let reconnectAttempt = 0;
    let reconnectTimer: number | undefined;
    let pingTimer: number | undefined;

    refreshUnreadMessages();

    function connect() {
      if (cancelled) return;
      const rawApiBase = ((import.meta as { env?: Record<string, string> }).env?.VITE_API_URL ?? "").replace(/\/+$/, "");
      let wsBase: string;
      if (rawApiBase) {
        wsBase = `${rawApiBase.replace(/^http:/i, "ws:").replace(/^https:/i, "wss:")}/api/v1/chat/ws`;
      } else {
        const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
        wsBase = `${protocol}//${window.location.host}/api/v1/chat/ws`;
      }
      const wsUrl = `${wsBase}?role=${role}`;
      const socket = new WebSocket(wsUrl);
      wsRef.current = socket;

      socket.onopen = () => {
        if (cancelled) {
          socket.close();
          return;
        }
        reconnectAttempt = 0;
        setConnected(true);
        refreshUnreadMessages();

        pingTimer = window.setInterval(() => {
          if (socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ type: "ping" }));
          }
        }, 25000);
      };

      socket.onmessage = (event) => {
        try {
          const frame = JSON.parse(event.data) as WsFrame;
          if (frame.type === "pong") return;

          if (frame.type === "message" && frame.message && frame.thread_public_id) {
            const isFromOther = frame.message.sender_role !== roleRef.current;
            const viewingThisThread =
              activeThreadRef.current === frame.thread_public_id;

            if (isFromOther) {
              if (viewingThisThread) {
                markThreadRead(frame.thread_public_id);
              } else {
                setUnreadMessages((prev) => prev + 1);
              }
            }
          }

          for (const listener of listenersRef.current) {
            listener(frame);
          }
        } catch {
          // ignore malformed frames
        }
      };

      socket.onclose = () => {
        if (pingTimer) window.clearInterval(pingTimer);
        if (wsRef.current === socket) wsRef.current = null;
        setConnected(false);
        if (!cancelled) {
          const delay = Math.min(1000 * 2 ** reconnectAttempt, 10000);
          reconnectAttempt += 1;
          reconnectTimer = window.setTimeout(connect, delay);
        }
      };
    }

    connect();

    return () => {
      cancelled = true;
      if (pingTimer) window.clearInterval(pingTimer);
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      wsRef.current?.close();
      wsRef.current = null;
      setConnected(false);
    };
  }, [role, user, refreshUnreadMessages, markThreadRead]);

  const value = useMemo(
    () => ({
      connected,
      unreadMessages,
      refreshUnreadMessages,
      setActiveThreadId,
      sendChatMessage,
      markThreadRead,
      subscribe,
    }),
    [
      connected,
      unreadMessages,
      refreshUnreadMessages,
      setActiveThreadId,
      sendChatMessage,
      markThreadRead,
      subscribe,
    ]
  );

  return (
    <ChatWebSocketContext.Provider value={value}>
      {children}
    </ChatWebSocketContext.Provider>
  );
}

export function useChatWebSocket() {
  const ctx = useContext(ChatWebSocketContext);
  if (!ctx) {
    throw new Error("useChatWebSocket must be used within a ChatWebSocketProvider");
  }
  return ctx;
}
