import { useEffect, useMemo, useState } from "react";
import {
  CalendarBlank,
  CheckCircle,
  ClipboardText,
  Drop,
  Hospital,
  MagnifyingGlass,
} from "@phosphor-icons/react";

import { useAuth } from "@/components/auth/auth-context";
import { AuthGate } from "@/components/auth/auth-gate";
import { DonorNavbar } from "@/components/ui/donor-navbar";
import { api } from "@/lib/api";
import type { DonorProfile } from "@/types";

interface DonationHistoryItem {
  id: string;
  date: string;
  hospital: string;
  units: number;
  recipient?: string;
  status: string;
}

function statusPillClasses(status: string): string {
  const normalized = status.trim().toLowerCase();
  if (normalized === "completed" || normalized === "verified" || normalized === "donated") {
    return "border-emerald-200 bg-emerald-50 text-emerald-700";
  }
  if (normalized === "pending" || normalized === "scheduled") {
    return "border-amber-200 bg-amber-50 text-amber-800";
  }
  if (normalized === "cancelled" || normalized === "declined") {
    return "border-blood-200 bg-blood-50 text-blood-700";
  }
  return "border-ink-900/10 bg-bone-100 text-ink-700";
}

function formatDonationDate(value: string): string {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export default function DonorHistoryPage() {
  const { user } = useAuth();
  const donor = user && "blood_group" in user ? (user as DonorProfile) : null;
  const [history, setHistory] = useState<DonationHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("all");

  useEffect(() => {
    if (!donor) return;
    const controller = new AbortController();

    api
      .get<DonationHistoryItem[]>("/donors/me/donation-history", controller.signal)
      .then((data) => setHistory(Array.isArray(data) ? data : []))
      .catch(() => setHistory([]))
      .finally(() => setLoading(false));

    return () => controller.abort();
  }, [donor]);

  const totalUnits = useMemo(
    () => history.reduce((sum, item) => sum + (Number(item.units) || 0), 0),
    [history]
  );

  const latestDonationDate = useMemo(() => {
    if (history.length > 0) {
      const sorted = [...history].sort(
        (a, b) => new Date(b.date).getTime() - new Date(a.date).getTime()
      );
      return formatDonationDate(sorted[0].date);
    }
    if (donor?.last_donation_date) {
      return formatDonationDate(donor.last_donation_date);
    }
    return "No record";
  }, [history, donor?.last_donation_date]);

  const availableStatuses = useMemo(() => {
    const set = new Set<string>();
    for (const item of history) {
      if (item.status) set.add(item.status.trim().toLowerCase());
    }
    return Array.from(set);
  }, [history]);

  const filteredHistory = useMemo(() => {
    const q = query.trim().toLowerCase();
    return history.filter((item) => {
      const matchesStatus =
        statusFilter === "all" || item.status.trim().toLowerCase() === statusFilter;
      if (!matchesStatus) return false;
      if (!q) return true;
      return (
        item.hospital.toLowerCase().includes(q) ||
        (item.recipient ?? "").toLowerCase().includes(q) ||
        item.status.toLowerCase().includes(q)
      );
    });
  }, [history, query, statusFilter]);

  return (
    <AuthGate>
      <div className="min-h-[100dvh] bg-bone-50 text-ink-900">
        <DonorNavbar />

        <main className="container-shell pb-12 pt-24 md:pb-16 md:pt-28">
          {donor && (
            <div className="space-y-6">
              {/* Header */}
              <header className="relative isolate overflow-hidden rounded-[2rem] bg-ink-950 px-6 py-8 text-bone-50 md:px-10 md:py-10">
                <div className="pointer-events-none absolute inset-0" aria-hidden="true">
                  <div className="absolute inset-0 bg-[radial-gradient(62%_90%_at_85%_15%,rgba(163,42,42,0.36),transparent_70%)]" />
                  <div className="grid-dots absolute inset-0 opacity-[0.1] [mask-image:radial-gradient(85%_80%_at_50%_50%,black,transparent)]" />
                </div>

                <div className="relative grid gap-7 md:grid-cols-[minmax(0,1fr)_20rem] md:items-end">
                  <div>
                    <span className="inline-flex items-center gap-2 rounded-full border border-bone-50/15 bg-bone-50/10 px-3.5 py-1.5 text-[11px] font-semibold uppercase tracking-[0.16em] text-bone-200 backdrop-blur-md">
                      <span className="size-1.5 rounded-full bg-blood-400" aria-hidden="true" />
                      Donation record
                    </span>
                    <h1 className="mt-5 font-display text-3xl font-bold leading-[1.08] tracking-tight text-bone-50 sm:text-4xl md:text-5xl">
                      Donation History
                    </h1>
                    <p className="mt-3 max-w-[52ch] text-sm leading-relaxed text-bone-200/75 md:text-base">
                      A verified log of your blood donations, units contributed, and hospital visits.
                    </p>
                  </div>

                  <div className="grid grid-cols-2 gap-3">
                    <div className="rounded-2xl border border-bone-50/15 bg-bone-50/10 px-4 py-4 backdrop-blur-md">
                      <span className="block text-[10px] font-semibold uppercase tracking-[0.16em] text-bone-200/70">
                        Blood group
                      </span>
                      <span className="mt-2 flex items-center gap-2 text-xl font-bold text-bone-50">
                        <Drop size={18} weight="fill" className="text-blood-400" />
                        {donor.blood_group}
                      </span>
                    </div>
                    <div className="rounded-2xl border border-bone-50/15 bg-bone-50/10 px-4 py-4 backdrop-blur-md">
                      <span className="block text-[10px] font-semibold uppercase tracking-[0.16em] text-bone-200/70">
                        Total units
                      </span>
                      <span className="mt-2 block font-display text-xl font-bold tabular-nums text-bone-50">
                        {totalUnits}
                      </span>
                    </div>
                  </div>
                </div>
              </header>

              {/* Summary Strip */}
              <section className="grid grid-cols-1 gap-3 sm:grid-cols-3 sm:gap-4">
                <div className="flex items-center gap-4 rounded-[14px] border border-ink-900/10 bg-bone-100/60 p-5">
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-blood-600/15 bg-blood-50 text-blood-600">
                    <CheckCircle size={22} weight="fill" />
                  </span>
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-500">
                      Total Donations
                    </p>
                    <p className="mt-1 font-display text-2xl font-bold tabular-nums text-ink-950">
                      {history.length}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-4 rounded-[14px] border border-ink-900/10 bg-bone-100/60 p-5">
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-ink-900/10 bg-bone-50 text-blood-600">
                    <Drop size={22} weight="fill" />
                  </span>
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-500">
                      Units Contributed
                    </p>
                    <p className="mt-1 font-display text-2xl font-bold tabular-nums text-ink-950">
                      {totalUnits}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-4 rounded-[14px] border border-ink-900/10 bg-bone-100/60 p-5">
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-ink-900/10 bg-bone-50 text-ink-700">
                    <CalendarBlank size={22} weight="bold" />
                  </span>
                  <div className="min-w-0">
                    <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-500">
                      Last Donation
                    </p>
                    <p className="mt-1 truncate font-display text-xl font-bold text-ink-950">
                      {latestDonationDate}
                    </p>
                  </div>
                </div>
              </section>

              {/* Log Section */}
              <section className="overflow-hidden rounded-[14px] border border-ink-900/10 bg-bone-50">
                <div className="flex flex-col gap-3 border-b border-ink-900/10 bg-bone-100/50 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
                  <div>
                    <h2 className="font-display text-base font-semibold tracking-tight text-ink-950">
                      Donation Log
                    </h2>
                    <p className="text-xs text-ink-500">
                      {loading
                        ? "Loading records..."
                        : `${filteredHistory.length} of ${history.length} record${history.length === 1 ? "" : "s"}`}
                    </p>
                  </div>

                  {history.length > 0 && (
                    <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
                      {availableStatuses.length > 1 && (
                        <div className="flex flex-wrap gap-1.5">
                          {["all", ...availableStatuses].map((status) => (
                            <button
                              key={status}
                              type="button"
                              onClick={() => setStatusFilter(status)}
                              className={`rounded-full px-3 py-1.5 text-xs font-semibold capitalize transition-colors ${
                                statusFilter === status
                                  ? "bg-ink-950 text-bone-50"
                                  : "border border-ink-900/10 bg-bone-50 text-ink-600 hover:bg-bone-200/70"
                              }`}
                            >
                              {status}
                            </button>
                          ))}
                        </div>
                      )}

                      <div className="relative">
                        <MagnifyingGlass
                          size={15}
                          className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-400"
                        />
                        <input
                          type="search"
                          value={query}
                          onChange={(e) => setQuery(e.target.value)}
                          placeholder="Search hospital or recipient..."
                          aria-label="Search donation history"
                          className="h-9 w-full rounded-[10px] border border-ink-900/12 bg-bone-50 pl-8 pr-3 text-xs text-ink-900 placeholder:text-ink-400 focus:border-ink-900/30 focus:outline-none sm:w-56"
                        />
                      </div>
                    </div>
                  )}
                </div>

                {loading ? (
                  <div className="divide-y divide-ink-900/5 px-6 py-2">
                    {[1, 2, 3].map((row) => (
                      <div key={row} className="flex items-center justify-between py-4">
                        <div className="space-y-2">
                          <div className="h-4 w-44 animate-pulse rounded bg-bone-200" />
                          <div className="h-3 w-28 animate-pulse rounded bg-bone-200/70" />
                        </div>
                        <div className="h-6 w-20 animate-pulse rounded-full bg-bone-200" />
                      </div>
                    ))}
                  </div>
                ) : history.length === 0 ? (
                  <div className="flex flex-col items-center justify-center px-6 py-14 text-center">
                    <span className="flex h-12 w-12 items-center justify-center rounded-2xl border border-ink-900/10 bg-bone-100 text-ink-500">
                      <ClipboardText size={24} weight="duotone" />
                    </span>
                    <h3 className="mt-4 font-display text-lg font-semibold tracking-tight text-ink-950">
                      No donations recorded yet
                    </h3>
                    <p className="mt-1.5 max-w-sm text-sm leading-relaxed text-ink-500">
                      Once you respond to a request and complete a donation, your verified record will appear here.
                    </p>
                  </div>
                ) : filteredHistory.length === 0 ? (
                  <div className="px-6 py-12 text-center">
                    <p className="text-sm font-medium text-ink-700">No matching records found.</p>
                    <button
                      type="button"
                      onClick={() => {
                        setQuery("");
                        setStatusFilter("all");
                      }}
                      className="mt-3 text-xs font-semibold text-blood-700 hover:underline"
                    >
                      Clear filters
                    </button>
                  </div>
                ) : (
                  <>
                    {/* Desktop Table */}
                    <div className="hidden overflow-x-auto sm:block">
                      <table className="w-full text-left text-sm">
                        <thead>
                          <tr className="border-b border-ink-900/10 text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-400">
                            <th className="px-6 py-3.5">Date</th>
                            <th className="px-6 py-3.5">Hospital</th>
                            <th className="px-6 py-3.5">Recipient</th>
                            <th className="px-6 py-3.5">Units</th>
                            <th className="px-6 py-3.5">Status</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-ink-900/8">
                          {filteredHistory.map((item) => (
                            <tr key={item.id} className="transition-colors hover:bg-bone-100/70">
                              <td className="whitespace-nowrap px-6 py-4 font-medium tabular-nums text-ink-700">
                                {formatDonationDate(item.date)}
                              </td>
                              <td className="px-6 py-4">
                                <div className="flex items-center gap-2.5 font-semibold text-ink-950">
                                  <Hospital size={16} className="shrink-0 text-ink-400" />
                                  <span>{item.hospital}</span>
                                </div>
                              </td>
                              <td className="px-6 py-4 text-ink-600">{item.recipient || "—"}</td>
                              <td className="whitespace-nowrap px-6 py-4 font-medium tabular-nums text-ink-800">
                                {item.units} unit{item.units === 1 ? "" : "s"}
                              </td>
                              <td className="px-6 py-4">
                                <span
                                  className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize ${statusPillClasses(
                                    item.status
                                  )}`}
                                >
                                  {item.status}
                                </span>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>

                    {/* Mobile Cards */}
                    <div className="divide-y divide-ink-900/8 sm:hidden">
                      {filteredHistory.map((item) => (
                        <div key={item.id} className="p-4">
                          <div className="flex items-start justify-between gap-3">
                            <div className="min-w-0">
                              <p className="truncate text-sm font-semibold text-ink-950">
                                {item.hospital}
                              </p>
                              <p className="mt-0.5 text-xs text-ink-500">
                                Recipient: {item.recipient || "—"}
                              </p>
                            </div>
                            <span
                              className={`shrink-0 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold capitalize ${statusPillClasses(
                                item.status
                              )}`}
                            >
                              {item.status}
                            </span>
                          </div>
                          <div className="mt-3 flex items-center gap-3 text-xs text-ink-500">
                            <span className="tabular-nums">{formatDonationDate(item.date)}</span>
                            <span className="h-1 w-1 rounded-full bg-ink-300" aria-hidden="true" />
                            <span className="font-medium tabular-nums text-ink-700">
                              {item.units} unit{item.units === 1 ? "" : "s"}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </>
                )}
              </section>
            </div>
          )}
        </main>
      </div>
    </AuthGate>
  );
}
