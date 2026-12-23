import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Bell,
  ChatCircleDots,
  ClipboardText,
  Drop,
  MapPin,
  Plus,
} from "@phosphor-icons/react";

import { useAuth } from "@/components/auth/auth-context";
import { AuthGate } from "@/components/auth/auth-gate";
import { RequesterNavbar } from "@/components/ui/requester-navbar";
import { api } from "@/lib/api";
import { requestsApi } from "@/lib/requests";
import type { BloodRequest, Notification, RequesterProfile } from "@/types";

const STATUS_STYLES: Record<string, string> = {
  PENDING: "border-blue-600/20 bg-blue-50 text-blue-700",
  MATCHING: "border-amber-600/20 bg-amber-50 text-amber-800",
  FULFILLED: "border-emerald-600/20 bg-emerald-50 text-emerald-700",
  CLOSED: "border-ink-900/15 bg-bone-100 text-ink-600",
};

const URGENCY_STYLES: Record<string, string> = {
  CRITICAL: "border-blood-600/20 bg-blood-50 text-blood-700",
  URGENT: "border-amber-600/20 bg-amber-50 text-amber-800",
  NORMAL: "border-emerald-600/20 bg-emerald-50 text-emerald-700",
};

export default function RequesterDashboardPage() {
  const { user } = useAuth();
  const requester =
    user && "address" in user && !("blood_group" in user)
      ? (user as RequesterProfile)
      : null;

  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [requests, setRequests] = useState<BloodRequest[]>([]);
  const [loadingNotifications, setLoadingNotifications] = useState(true);
  const [loadingRequests, setLoadingRequests] = useState(true);

  useEffect(() => {
    const controller = new AbortController();
    api
      .get<Notification[]>("/requesters/me/notifications", controller.signal)
      .then((data) => setNotifications(Array.isArray(data) ? data : []))
      .catch(() => setNotifications([]))
      .finally(() => setLoadingNotifications(false));
    return () => controller.abort();
  }, []);

  useEffect(() => {
    let active = true;
    requestsApi
      .listMine()
      .then((data) => {
        if (active) setRequests(Array.isArray(data) ? data : []);
      })
      .catch(() => {
        if (active) setRequests([]);
      })
      .finally(() => {
        if (active) setLoadingRequests(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const activeCount = useMemo(
    () =>
      requests.filter((r) => r.status === "PENDING").length,
    [requests]
  );

  const fulfilledCount = useMemo(
    () => requests.filter((r) => r.status === "FULFILLED").length,
    [requests]
  );

  return (
    <AuthGate>
      <div className="min-h-[100dvh] bg-bone-50 text-ink-900">
        <RequesterNavbar />

        <main className="container-shell pb-12 pt-24 md:pb-16 md:pt-28">
          {requester && (
            <div className="space-y-5 md:space-y-6">
              {/* Hero Header */}
              <header className="relative isolate overflow-hidden rounded-[2rem] bg-ink-950 px-6 py-8 text-bone-50 md:px-10 md:py-10">
                <div className="pointer-events-none absolute inset-0" aria-hidden="true">
                  <div className="absolute inset-0 bg-[radial-gradient(62%_90%_at_85%_15%,rgba(163,42,42,0.36),transparent_70%)]" />
                  <div className="grid-dots absolute inset-0 opacity-[0.1] [mask-image:radial-gradient(85%_80%_at_50%_50%,black,transparent)]" />
                </div>

                <div className="relative grid gap-7 md:grid-cols-[minmax(0,1fr)_20rem] md:items-end">
                  <div>
                    <span className="inline-flex items-center gap-2 rounded-full border border-bone-50/15 bg-bone-50/10 px-3.5 py-1.5 text-[11px] font-semibold uppercase tracking-[0.16em] text-bone-200 backdrop-blur-md">
                      <span className="size-1.5 rounded-full bg-blood-400" aria-hidden="true" />
                      Requester response desk
                    </span>
                    <h1 className="mt-5 max-w-[18ch] font-display text-3xl font-bold leading-[1.06] tracking-tight text-bone-50 sm:text-4xl md:text-5xl">
                      Good to see you, {requester.name.split(" ")[0]}.
                    </h1>
                    <p className="mt-3 max-w-[50ch] text-sm leading-relaxed text-bone-200/75 md:text-base">
                      Coordinate urgent blood requests and donor matches in one place.
                    </p>
                  </div>

                  <div className="grid grid-cols-2 gap-3">
                    <div className="rounded-2xl border border-bone-50/15 bg-bone-50/10 px-4 py-4 backdrop-blur-md">
                      <span className="block text-[10px] font-semibold uppercase tracking-[0.16em] text-bone-200/70">
                        Active requests
                      </span>
                      <span className="mt-2 flex items-center gap-2 text-xl font-bold tabular-nums text-bone-50">
                        <Drop size={18} weight="fill" className="text-blood-400" />
                        {activeCount}
                      </span>
                    </div>
                    <div className="rounded-2xl border border-bone-50/15 bg-bone-50/10 px-4 py-4 backdrop-blur-md">
                      <span className="block text-[10px] font-semibold uppercase tracking-[0.16em] text-bone-200/70">
                        Fulfilled
                      </span>
                      <span className="mt-2 block text-xl font-bold tabular-nums text-bone-50">
                        {fulfilledCount}
                      </span>
                    </div>
                  </div>
                </div>
              </header>

              {/* Primary Action Band */}
              <section className="overflow-hidden rounded-[1.25rem] border border-blood-100 bg-blood-50">
                <div className="grid items-center gap-4 p-5 md:grid-cols-[minmax(0,1fr)_auto] md:px-7 md:py-6">
                  <div className="flex items-center gap-4">
                    <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-blood-600 text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.25)]">
                      <Plus size={24} weight="bold" />
                    </span>
                    <div>
                      <p className="font-display text-lg font-semibold tracking-tight text-ink-950">
                        Need blood donors quickly?
                      </p>
                      <p className="mt-1 text-sm text-ink-600">
                        Post a request to alert verified matching donors near your hospital.
                      </p>
                    </div>
                  </div>
                  <Link
                    to="/dashboard/requester/requests"
                    className="group inline-flex items-center justify-center gap-2 rounded-full bg-blood-600 px-6 py-3.5 text-sm font-semibold text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.25)] transition-colors hover:bg-blood-500 active:translate-y-[1px]"
                  >
                    Create blood request
                    <ArrowRight
                      size={18}
                      weight="bold"
                      className="transition-transform group-hover:translate-x-0.5"
                    />
                  </Link>
                </div>
              </section>

              {/* Quick Route Actions */}
              <nav className="grid gap-4 sm:grid-cols-3" aria-label="Requester quick actions">
                <DashboardRoute
                  to="/dashboard/requester/requests"
                  icon={<ClipboardText size={22} weight="duotone" />}
                  label="My requests"
                  detail="Post & manage requests"
                />
                <DashboardRoute
                  to="/dashboard/requester/chats"
                  icon={<ChatCircleDots size={22} weight="duotone" />}
                  label="Messages"
                  detail="Chat with donors"
                />
                <DashboardRoute
                  to="/dashboard/requester/profile"
                  icon={<MapPin size={22} weight="duotone" />}
                  label="Profile"
                  detail="Account & location"
                />
              </nav>

              {/* Live Updates + Recent Requests */}
              <div className="grid gap-5 lg:grid-cols-[19rem_minmax(0,1fr)]">
                <section className="overflow-hidden rounded-[1.25rem] bg-ink-950 text-bone-50">
                  <div className="flex items-center justify-between border-b border-bone-50/10 px-5 py-4">
                    <h2 className="font-display text-base font-semibold tracking-tight">
                      Live updates
                    </h2>
                    <Bell size={18} weight="duotone" className="text-blood-400" />
                  </div>
                  <div className="max-h-[22rem] overflow-y-auto">
                    {loadingNotifications ? (
                      <div className="animate-pulse px-5 py-5">
                        <div className="h-3 w-24 rounded bg-bone-50/15" />
                        <div className="mt-3 h-16 rounded-[12px] bg-bone-50/10" />
                      </div>
                    ) : notifications.length === 0 ? (
                      <div className="px-5 py-8 text-sm text-bone-200/60">
                        No updates right now.
                      </div>
                    ) : (
                      notifications.slice(0, 6).map((item) => (
                        <article
                          key={item.id}
                          className={`border-b border-bone-50/10 px-5 py-4 last:border-b-0 ${
                            item.is_read ? "" : "bg-bone-50/[0.06]"
                          }`}
                        >
                          <div className="flex items-start gap-3">
                            <span
                              className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${
                                item.is_read ? "bg-bone-50/30" : "bg-blood-400"
                              }`}
                            />
                            <div className="min-w-0">
                              <p className="text-sm font-semibold text-bone-50">{item.title}</p>
                              <p className="mt-1 line-clamp-2 text-xs leading-5 text-bone-200/70">
                                {item.message}
                              </p>
                              <time className="mt-2 block text-[10px] uppercase tracking-[0.12em] text-bone-200/45">
                                {getTimeAgo(item.created_at)}
                              </time>
                            </div>
                          </div>
                        </article>
                      ))
                    )}
                  </div>
                </section>

                <section className="overflow-hidden rounded-[1.25rem] border border-ink-900/10 bg-bone-50">
                  <div className="flex items-center justify-between border-b border-ink-900/10 px-5 py-4 md:px-6">
                    <div>
                      <h2 className="font-display text-base font-semibold tracking-tight text-ink-950">
                        Recent blood requests
                      </h2>
                      <p className="mt-0.5 text-xs text-ink-500">
                        Status and urgency of your posted requests
                      </p>
                    </div>
                    <Link
                      to="/dashboard/requester/requests"
                      className="hidden items-center gap-1 text-xs font-semibold text-blood-700 hover:text-blood-600 sm:flex"
                    >
                      Manage all
                      <ArrowRight size={14} weight="bold" />
                    </Link>
                  </div>

                  <div className="overflow-x-auto">
                    {loadingRequests ? (
                      <div className="px-6 py-8">
                        <div className="h-12 animate-pulse rounded-[12px] bg-ink-900/5" />
                      </div>
                    ) : requests.length === 0 ? (
                      <div className="flex flex-col items-center justify-center gap-3 px-6 py-10 text-center">
                        <p className="text-sm text-ink-500">No blood requests posted yet.</p>
                        <Link
                          to="/dashboard/requester/requests"
                          className="inline-flex items-center gap-2 rounded-full bg-blood-600 px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-blood-500"
                        >
                          <Plus size={16} weight="bold" />
                          Create your first blood request
                        </Link>
                      </div>
                    ) : (
                      <table className="w-full min-w-[600px] text-left text-sm">
                        <thead>
                          <tr className="border-b border-ink-900/10 text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-400">
                            <th className="px-5 py-3 md:px-6">Hospital</th>
                            <th className="px-5 py-3 md:px-6">Blood Type</th>
                            <th className="px-5 py-3 md:px-6">Units</th>
                            <th className="px-5 py-3 md:px-6">Urgency</th>
                            <th className="px-5 py-3 md:px-6">Status</th>
                            <th className="px-5 py-3 md:px-6">Posted</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-ink-900/10">
                          {requests.slice(0, 6).map((req) => (
                            <tr
                              key={req.public_id}
                              className="transition-colors hover:bg-blood-50/50"
                            >
                              <td className="px-5 py-4 font-semibold text-ink-900 md:px-6">
                                {req.hospital}
                              </td>
                              <td className="px-5 py-4 md:px-6">
                                <span className="inline-flex items-center rounded-full border border-blood-600/20 bg-blood-50 px-2.5 py-0.5 text-xs font-semibold text-blood-700">
                                  {req.blood_type}
                                </span>
                              </td>
                              <td className="px-5 py-4 tabular-nums text-ink-600 md:px-6">
                                {req.units_needed}
                              </td>
                              <td className="px-5 py-4 md:px-6">
                                <span
                                  className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                                    URGENCY_STYLES[req.urgency] ||
                                    "border-ink-900/10 bg-bone-100 text-ink-700"
                                  }`}
                                >
                                  {req.urgency}
                                </span>
                              </td>
                              <td className="px-5 py-4 md:px-6">
                                <span
                                  className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                                    STATUS_STYLES[req.status] ||
                                    "border-ink-900/10 bg-bone-100 text-ink-700"
                                  }`}
                                >
                                  {req.status}
                                </span>
                              </td>
                              <td className="px-5 py-4 tabular-nums text-ink-500 md:px-6">
                                {new Date(req.created_at).toLocaleDateString()}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    )}
                  </div>
                </section>
              </div>
            </div>
          )}
        </main>
      </div>
    </AuthGate>
  );
}

function DashboardRoute({
  to,
  icon,
  label,
  detail,
}: {
  to: string;
  icon: React.ReactNode;
  label: string;
  detail: string;
}) {
  return (
    <Link
      to={to}
      className="group flex items-center justify-between gap-4 rounded-[1.25rem] border border-ink-900/10 bg-bone-50 p-5 transition-colors hover:border-blood-600/30"
    >
      <div className="flex items-center gap-3.5">
        <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-blood-100 text-blood-600 transition-colors group-hover:bg-blood-600 group-hover:text-white">
          {icon}
        </span>
        <div>
          <p className="font-display text-sm font-semibold tracking-tight text-ink-950">
            {label}
          </p>
          <p className="mt-0.5 text-xs text-ink-500">{detail}</p>
        </div>
      </div>
      <ArrowRight
        size={17}
        weight="bold"
        className="shrink-0 text-ink-400 transition-transform group-hover:translate-x-0.5 group-hover:text-blood-600"
      />
    </Link>
  );
}

function getTimeAgo(dateStr: string): string {
  const date = new Date(dateStr);
  const seconds = Math.floor((Date.now() - date.getTime()) / 1000);
  if (seconds < 60) return "Just now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days < 7) return `${days}d ago`;
  return date.toLocaleDateString();
}
