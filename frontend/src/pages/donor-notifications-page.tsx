import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Bell,
  ChatCircleDots,
  Check,
  CheckCircle,
  Drop,
} from "@phosphor-icons/react";

import { useAuth } from "@/components/auth/auth-context";
import { AuthGate } from "@/components/auth/auth-gate";
import { DonorNavbar } from "@/components/ui/donor-navbar";
import { api } from "@/lib/api";
import type { DonorProfile, Notification } from "@/types";

export default function DonorNotificationsPage() {
  const { user } = useAuth();
  const donor = user && "blood_group" in user ? (user as DonorProfile) : null;

  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<"all" | "unread">("all");
  const [markingAll, setMarkingAll] = useState(false);

  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      const data = await api.get<Notification[]>("/donors/me/notifications", signal);
      setNotifications(Array.isArray(data) ? data : []);
    } catch {
      setNotifications([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!donor) return;
    const controller = new AbortController();
    load(controller.signal);
    const interval = window.setInterval(() => load(), 15000);
    return () => {
      controller.abort();
      window.clearInterval(interval);
    };
  }, [donor, load]);

  const unreadCount = useMemo(
    () => notifications.filter((n) => !n.is_read).length,
    [notifications]
  );

  const visibleNotifications = useMemo(
    () => (filter === "unread" ? notifications.filter((n) => !n.is_read) : notifications),
    [notifications, filter]
  );

  async function markAsRead(id: number) {
    try {
      await api.patch(`/donors/me/notifications/${id}/read`, {});
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
      );
    } catch {
      // ignore
    }
  }

  async function markAllAsRead() {
    setMarkingAll(true);
    try {
      await api.post("/donors/me/notifications/read-all", {});
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } catch {
      // ignore
    } finally {
      setMarkingAll(false);
    }
  }

  return (
    <AuthGate>
      <div className="min-h-[100dvh] bg-bone-50 text-ink-900">
        <DonorNavbar />

        <main className="container-shell pb-12 pt-24 md:pb-16 md:pt-28">
          {donor && (
            <div className="space-y-6">
              {/* Hero Header */}
              <header className="relative isolate overflow-hidden rounded-[2rem] bg-ink-950 px-6 py-8 text-bone-50 md:px-10 md:py-10">
                <div className="pointer-events-none absolute inset-0" aria-hidden="true">
                  <div className="absolute inset-0 bg-[radial-gradient(62%_90%_at_85%_15%,rgba(163,42,42,0.36),transparent_70%)]" />
                  <div className="grid-dots absolute inset-0 opacity-[0.1] [mask-image:radial-gradient(85%_80%_at_50%_50%,black,transparent)]" />
                </div>

                <div className="relative flex flex-col gap-6 md:flex-row md:items-end md:justify-between">
                  <div>
                    <span className="inline-flex items-center gap-2 rounded-full border border-bone-50/15 bg-bone-50/10 px-3.5 py-1.5 text-[11px] font-semibold uppercase tracking-[0.16em] text-bone-200 backdrop-blur-md">
                      <span className="size-1.5 rounded-full bg-blood-400" aria-hidden="true" />
                      Alerts &amp; activity
                    </span>
                    <h1 className="mt-5 font-display text-3xl font-bold leading-[1.08] tracking-tight text-bone-50 sm:text-4xl md:text-5xl">
                      Notifications
                    </h1>
                    <p className="mt-3 max-w-[52ch] text-sm leading-relaxed text-bone-200/75 md:text-base">
                      Stay updated on new blood requests, requester messages, and donation updates.
                    </p>
                  </div>

                  <div className="flex items-center gap-3">
                    <div className="rounded-2xl border border-bone-50/15 bg-bone-50/10 px-5 py-3.5 backdrop-blur-md">
                      <span className="block text-[10px] font-semibold uppercase tracking-[0.16em] text-bone-200/70">
                        Unread alerts
                      </span>
                      <span className="mt-1.5 flex items-center gap-2 text-xl font-bold tabular-nums text-bone-50">
                        <Bell size={18} weight="fill" className="text-blood-400" />
                        {unreadCount}
                      </span>
                    </div>
                  </div>
                </div>
              </header>

              {/* Notifications List */}
              <section className="overflow-hidden rounded-[14px] border border-ink-900/10 bg-bone-50">
                <div className="flex flex-col gap-3 border-b border-ink-900/10 bg-bone-100/60 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
                  <div className="flex items-center gap-2">
                    {(["all", "unread"] as const).map((tab) => (
                      <button
                        key={tab}
                        type="button"
                        onClick={() => setFilter(tab)}
                        className={`rounded-full px-3.5 py-1.5 text-xs font-semibold capitalize transition-colors ${
                          filter === tab
                            ? "bg-ink-950 text-bone-50"
                            : "border border-ink-900/10 bg-bone-50 text-ink-600 hover:bg-bone-200/70"
                        }`}
                      >
                        {tab === "unread" ? `Unread (${unreadCount})` : `All (${notifications.length})`}
                      </button>
                    ))}
                  </div>

                  {unreadCount > 0 && (
                    <button
                      type="button"
                      onClick={markAllAsRead}
                      disabled={markingAll}
                      className="inline-flex items-center gap-1.5 self-start rounded-[10px] border border-ink-900/12 bg-bone-50 px-3.5 py-2 text-xs font-semibold text-ink-800 transition-colors hover:bg-bone-200/70 disabled:opacity-50 sm:self-auto"
                    >
                      <Check size={14} weight="bold" />
                      Mark all as read
                    </button>
                  )}
                </div>

                {loading ? (
                  <div className="divide-y divide-ink-900/5 px-6 py-2">
                    {[1, 2, 3].map((row) => (
                      <div key={row} className="flex items-center justify-between py-4">
                        <div className="space-y-2">
                          <div className="h-4 w-48 animate-pulse rounded bg-bone-200" />
                          <div className="h-3 w-72 animate-pulse rounded bg-bone-200/70" />
                        </div>
                        <div className="h-8 w-24 animate-pulse rounded-full bg-bone-200" />
                      </div>
                    ))}
                  </div>
                ) : visibleNotifications.length === 0 ? (
                  <div className="flex flex-col items-center justify-center px-6 py-14 text-center">
                    <span className="flex h-12 w-12 items-center justify-center rounded-2xl border border-ink-900/10 bg-bone-100 text-ink-500">
                      <Bell size={24} weight="duotone" />
                    </span>
                    <h2 className="mt-4 font-display text-lg font-semibold tracking-tight text-ink-950">
                      {filter === "unread" ? "No unread notifications" : "No notifications yet"}
                    </h2>
                    <p className="mt-1.5 max-w-sm text-sm text-ink-500">
                      When a requester sends you a blood request or message, it will appear here immediately.
                    </p>
                  </div>
                ) : (
                  <div className="divide-y divide-ink-900/8">
                    {visibleNotifications.map((item) => {
                      const isRequest = item.type === "request";
                      const isChat = item.type === "chat_message";
                      return (
                        <article
                          key={item.id}
                          className={`flex flex-col gap-4 px-5 py-4 transition-colors sm:flex-row sm:items-center sm:justify-between sm:px-6 ${
                            item.is_read ? "bg-bone-50" : "bg-blood-50/45"
                          }`}
                        >
                          <div className="flex items-start gap-3.5">
                            <span
                              className={`mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border ${
                                isRequest
                                  ? "border-blood-600/20 bg-blood-50 text-blood-600"
                                  : isChat
                                    ? "border-ink-900/10 bg-bone-100 text-ink-800"
                                    : "border-emerald-600/20 bg-emerald-50 text-emerald-700"
                              }`}
                            >
                              {isRequest ? (
                                <Drop size={18} weight="fill" />
                              ) : isChat ? (
                                <ChatCircleDots size={18} weight="fill" />
                              ) : (
                                <CheckCircle size={18} weight="fill" />
                              )}
                            </span>

                            <div className="min-w-0">
                              <div className="flex items-center gap-2">
                                <h3 className="text-sm font-semibold text-ink-950">
                                  {item.title}
                                </h3>
                                {!item.is_read && (
                                  <span
                                    className="h-2 w-2 rounded-full bg-blood-600"
                                    title="Unread"
                                  />
                                )}
                              </div>
                              <p className="mt-1 text-sm text-ink-600">{item.message}</p>
                              <time className="mt-1.5 block text-[11px] uppercase tracking-[0.12em] text-ink-400">
                                {new Date(item.created_at).toLocaleString()}
                              </time>
                            </div>
                          </div>

                          <div className="flex shrink-0 items-center gap-2 pl-13 sm:pl-0">
                            {!item.is_read && (
                              <button
                                type="button"
                                onClick={() => markAsRead(item.id)}
                                className="rounded-full border border-ink-900/12 bg-bone-50 px-3 py-1.5 text-xs font-semibold text-ink-700 transition-colors hover:bg-bone-200/70"
                              >
                                Mark read
                              </button>
                            )}
                            {isRequest && (
                              <Link
                                to="/dashboard/donor/requests"
                                onClick={() => !item.is_read && markAsRead(item.id)}
                                className="inline-flex items-center gap-1.5 rounded-full bg-blood-600 px-3.5 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-blood-500"
                              >
                                View request
                                <ArrowRight size={13} weight="bold" />
                              </Link>
                            )}
                            {isChat && (
                              <Link
                                to="/dashboard/donor/chats"
                                onClick={() => !item.is_read && markAsRead(item.id)}
                                className="inline-flex items-center gap-1.5 rounded-full bg-ink-950 px-3.5 py-1.5 text-xs font-semibold text-bone-50 transition-colors hover:bg-blood-600"
                              >
                                Open chat
                                <ArrowRight size={13} weight="bold" />
                              </Link>
                            )}
                          </div>
                        </article>
                      );
                    })}
                  </div>
                )}
              </section>
            </div>
          )}
        </main>
      </div>
    </AuthGate>
  );
}
