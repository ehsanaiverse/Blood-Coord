import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ArrowClockwise,
  CheckCircle,
  ClipboardText,
  Drop,
  Hospital,
  MagnifyingGlass,
  Plus,
  Users,
} from "@phosphor-icons/react";

import { useAuth } from "@/components/auth/auth-context";
import { AuthGate } from "@/components/auth/auth-gate";
import { CreateRequestModal } from "@/components/ui/create-request-modal";
import { DonorFoundModal } from "@/components/ui/donor-found-modal";
import { DonorSelectionModal } from "@/components/ui/donor-selection-modal";
import { RequesterNavbar } from "@/components/ui/requester-navbar";
import { requestsApi } from "@/lib/requests";
import type { BloodRequest, DonorRequest, RequesterProfile } from "@/types";

const URGENCY_STYLES: Record<string, string> = {
  CRITICAL: "border-blood-600/20 bg-blood-50 text-blood-700",
  URGENT: "border-amber-600/20 bg-amber-50 text-amber-800",
  NORMAL: "border-emerald-600/20 bg-emerald-50 text-emerald-700",
};

const STATUS_STYLES: Record<string, string> = {
  PENDING: "border-blue-600/20 bg-blue-50 text-blue-700",
  MATCHING: "border-amber-600/20 bg-amber-50 text-amber-800",
  MATCHED: "border-emerald-600/20 bg-emerald-50 text-emerald-700",
  FULFILLED: "border-emerald-600/20 bg-emerald-50 text-emerald-700",
  CLOSED: "border-ink-900/15 bg-bone-100 text-ink-600",
};

const CONNECTION_STATUS_STYLES: Record<string, string> = {
  PENDING: "border-blue-600/20 bg-blue-50 text-blue-700",
  ACCEPTED: "border-emerald-600/20 bg-emerald-50 text-emerald-700",
  REJECTED: "border-blood-600/20 bg-blood-50 text-blood-700",
  COMPLETED: "border-ink-900/15 bg-bone-100 text-ink-600",
};

export default function RequesterRequestsPage() {
  const { user } = useAuth();
  const requester =
    user && "address" in user && !("blood_group" in user)
      ? (user as RequesterProfile)
      : null;

  const [showCreateModal, setShowCreateModal] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const [requests, setRequests] = useState<BloodRequest[]>([]);
  const [requestsLoading, setRequestsLoading] = useState(true);
  const [connections, setConnections] = useState<DonorRequest[]>([]);
  const [connectionsLoading, setConnectionsLoading] = useState(true);
  const [fulfillTarget, setFulfillTarget] = useState<BloodRequest | null>(null);
  const [fulfilling, setFulfilling] = useState(false);
  const [fulfillError, setFulfillError] = useState<string | null>(null);
  const [withdrawingId, setWithdrawingId] = useState<string | null>(null);
  const [resendTarget, setResendTarget] = useState<BloodRequest | null>(null);
  const [cancelTarget, setCancelTarget] = useState<BloodRequest | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const [cancelError, setCancelError] = useState<string | null>(null);

  const loadData = useCallback(async (signal?: AbortSignal) => {
    setRequestsLoading(true);
    setConnectionsLoading(true);
    const [reqsResult, connsResult] = await Promise.allSettled([
      requestsApi.listMine(signal),
      requestsApi.listConnections(signal),
    ]);
    if (signal?.aborted) return;

    setRequests(
      reqsResult.status === "fulfilled" && Array.isArray(reqsResult.value)
        ? reqsResult.value
        : []
    );
    setConnections(
      connsResult.status === "fulfilled" && Array.isArray(connsResult.value)
        ? connsResult.value
        : []
    );
    setRequestsLoading(false);
    setConnectionsLoading(false);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    loadData(controller.signal);
    return () => controller.abort();
  }, [loadData, refreshKey]);

  const activeCount = useMemo(
    () =>
      requests.filter((r) => r.status === "PENDING").length,
    [requests]
  );

  const acceptedCount = useMemo(
    () => connections.filter((c) => c.status === "ACCEPTED").length,
    [connections]
  );

  const fulfillDonors = useMemo(
    () =>
      fulfillTarget
        ? connections.filter(
            (c) =>
              c.blood_request_public_id === fulfillTarget.public_id &&
              c.status === "ACCEPTED"
          )
        : [],
    [connections, fulfillTarget]
  );

  async function handleConfirmFulfilled(donorPublicId?: string) {
    if (!fulfillTarget) return;
    setFulfilling(true);
    setFulfillError(null);
    try {
      await requestsApi.updateStatus(
        fulfillTarget.public_id,
        "FULFILLED",
        donorPublicId
      );
      setFulfillTarget(null);
      setRefreshKey((k) => k + 1);
    } catch {
      setFulfillError("Could not mark the donor as found. Please try again.");
    } finally {
      setFulfilling(false);
    }
  }

  async function handleWithdraw(conn: DonorRequest) {
    setWithdrawingId(conn.public_id);
    try {
      await requestsApi.withdrawRequest(conn.public_id);
      setRefreshKey((k) => k + 1);
    } catch {
      // ignore transient error
    } finally {
      setWithdrawingId(null);
    }
  }

  async function handleConfirmCancel() {
    if (!cancelTarget) return;
    setCancelling(true);
    setCancelError(null);
    try {
      await requestsApi.updateStatus(cancelTarget.public_id, "CLOSED");
      setCancelTarget(null);
      setRefreshKey((k) => k + 1);
    } catch {
      setCancelError("Could not cancel the request. Please try again.");
    } finally {
      setCancelling(false);
    }
  }

  return (
    <AuthGate>
      <div className="min-h-[100dvh] bg-bone-50 text-ink-900">
        <RequesterNavbar />

        <main className="container-shell pb-12 pt-24 md:pb-16 md:pt-28">
          {requester && (
            <div className="space-y-6">
              {/* Hero Header */}
              <header className="relative isolate overflow-hidden rounded-[2rem] bg-ink-950 px-6 py-8 text-bone-50 md:px-10 md:py-10">
                <div className="pointer-events-none absolute inset-0" aria-hidden="true">
                  <div className="absolute inset-0 bg-[radial-gradient(62%_90%_at_85%_15%,rgba(163,42,42,0.36),transparent_70%)]" />
                  <div className="grid-dots absolute inset-0 opacity-[0.1] [mask-image:radial-gradient(85%_80%_at_50%_50%,black,transparent)]" />
                </div>

                <div className="relative grid gap-7 md:grid-cols-[minmax(0,1fr)_22rem] md:items-end">
                  <div>
                    <span className="inline-flex items-center gap-2 rounded-full border border-bone-50/15 bg-bone-50/10 px-3.5 py-1.5 text-[11px] font-semibold uppercase tracking-[0.16em] text-bone-200 backdrop-blur-md">
                      <span className="size-1.5 rounded-full bg-blood-400" aria-hidden="true" />
                      Request management
                    </span>
                    <h1 className="mt-5 font-display text-3xl font-bold leading-[1.08] tracking-tight text-bone-50 sm:text-4xl md:text-5xl">
                      My Blood Requests
                    </h1>
                    <p className="mt-3 max-w-[52ch] text-sm leading-relaxed text-bone-200/75 md:text-base">
                      Create new blood requests, monitor urgency, and track donor responses in real time.
                    </p>
                  </div>

                  <div className="flex flex-col gap-3">
                    <div className="grid grid-cols-2 gap-3">
                      <div className="rounded-2xl border border-bone-50/15 bg-bone-50/10 px-4 py-3.5 backdrop-blur-md">
                        <span className="block text-[10px] font-semibold uppercase tracking-[0.16em] text-bone-200/70">
                          Active requests
                        </span>
                        <span className="mt-1.5 flex items-center gap-2 text-xl font-bold tabular-nums text-bone-50">
                          <Drop size={18} weight="fill" className="text-blood-400" />
                          {activeCount}
                        </span>
                      </div>
                      <div className="rounded-2xl border border-bone-50/15 bg-bone-50/10 px-4 py-3.5 backdrop-blur-md">
                        <span className="block text-[10px] font-semibold uppercase tracking-[0.16em] text-bone-200/70">
                          Matched donors
                        </span>
                        <span className="mt-1.5 flex items-center gap-2 text-xl font-bold tabular-nums text-bone-50">
                          <Users size={18} weight="fill" className="text-emerald-400" />
                          {acceptedCount}
                        </span>
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={() => setShowCreateModal(true)}
                      className="inline-flex w-full items-center justify-center gap-2 rounded-full bg-blood-600 px-6 py-3.5 text-sm font-semibold text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.25)] transition-colors hover:bg-blood-500 active:translate-y-[1px]"
                    >
                      <Plus size={18} weight="bold" />
                      New Blood Request
                    </button>
                  </div>
                </div>
              </header>

              {/* Blood Requests Table / Cards */}
              <RequesterRequestsList
                requests={requests}
                loading={requestsLoading}
                connections={connections}
                onNewRequest={() => setShowCreateModal(true)}
                onMarkDonorFound={(req) => {
                  setFulfillError(null);
                  setFulfillTarget(req);
                }}
                onResend={(req) => setResendTarget(req)}
                onCancelRequest={(req) => { setCancelError(null); setCancelTarget(req); }}
              />

              {/* Donor Responses / Connection Status */}
              <ConnectionStatusList
                connections={connections}
                loading={connectionsLoading}
                withdrawingId={withdrawingId}
                pendingRequestIds={new Set(
                  requests
                    .filter((r) => r.status === "PENDING")
                    .map((r) => r.public_id)
                )}
                onWithdraw={handleWithdraw}
                onResend={(conn) => {
                  const req = requests.find(
                    (r) => r.public_id === conn.blood_request_public_id
                  );
                  if (req) setResendTarget(req);
                }}
              />
            </div>
          )}
        </main>
      </div>

      {showCreateModal && (
        <CreateRequestModal
          onClose={() => setShowCreateModal(false)}
          onCreated={() => {
            setShowCreateModal(false);
            setRefreshKey((k) => k + 1);
          }}
        />
      )}

      <DonorFoundModal
        request={fulfillTarget}
        donors={fulfillDonors}
        submitting={fulfilling}
        error={fulfillError}
        onConfirm={handleConfirmFulfilled}
        onCancel={() => {
          setFulfillTarget(null);
          setFulfillError(null);
        }}
      />

      {cancelTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink-950/60 p-4" role="dialog" aria-modal="true" aria-label="Cancel blood request">
          <div className="w-full max-w-sm rounded-2xl bg-bone-50 p-6 shadow-xl">
            <h2 className="font-display text-lg font-semibold text-ink-950">Cancel this blood request?</h2>
            <p className="mt-2 text-sm leading-relaxed text-ink-600">
              {cancelTarget.blood_type} request at {cancelTarget.hospital} will be closed and donors will no longer see it.
            </p>
            {cancelError && <p className="mt-3 text-sm font-medium text-blood-700">{cancelError}</p>}
            <div className="mt-5 flex gap-2">
              <button
                type="button"
                onClick={() => setCancelTarget(null)}
                disabled={cancelling}
                className="flex-1 rounded-full border border-ink-900/15 px-4 py-2.5 text-sm font-semibold text-ink-700 transition-colors hover:bg-bone-100 disabled:opacity-60"
              >
                Keep request
              </button>
              <button
                type="button"
                onClick={handleConfirmCancel}
                disabled={cancelling}
                className="flex-1 rounded-full bg-blood-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-blood-500 disabled:opacity-60"
              >
                {cancelling ? "Cancelling…" : "Cancel request"}
              </button>
            </div>
          </div>
        </div>
      )}

      {resendTarget && (
        <DonorSelectionModal
          requestPublicId={resendTarget.public_id}
          onNotified={() => setRefreshKey((k) => k + 1)}
          onClose={() => {
            setResendTarget(null);
            setRefreshKey((k) => k + 1);
          }}
        />
      )}
    </AuthGate>
  );
}

function RequesterRequestsList({
  requests,
  loading,
  connections,
  onNewRequest,
  onMarkDonorFound,
  onResend,
  onCancelRequest,
}: {
  requests: BloodRequest[];
  loading: boolean;
  connections: DonorRequest[];
  onNewRequest: () => void;
  onMarkDonorFound: (req: BloodRequest) => void;
  onResend: (req: BloodRequest) => void;
  onCancelRequest: (req: BloodRequest) => void;
}) {
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");

  const acceptedByRequest = useMemo(() => {
    const map = new Map<string, DonorRequest>();
    for (const conn of connections) {
      if (conn.status === "ACCEPTED") {
        map.set(conn.blood_request_public_id, conn);
      }
    }
    return map;
  }, [connections]);

  const rejectedCountsByRequest = useMemo(() => {
    const map = new Map<string, number>();
    for (const conn of connections) {
      if (conn.status === "REJECTED") {
        map.set(
          conn.blood_request_public_id,
          (map.get(conn.blood_request_public_id) ?? 0) + 1
        );
      }
    }
    return map;
  }, [connections]);

  const enriched = useMemo(
    () =>
      requests.map((req) => {
        const accepted = acceptedByRequest.get(req.public_id);
        return {
          ...req,
          displayStatus: accepted ? "MATCHED" : req.status,
        };
      }),
    [requests, acceptedByRequest]
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return enriched.filter((req) => {
      const matchesStatus =
        statusFilter === "ALL" || req.displayStatus === statusFilter;
      if (!matchesStatus) return false;
      if (!q) return true;
      return (
        req.hospital.toLowerCase().includes(q) ||
        req.blood_type.toLowerCase().includes(q) ||
        req.urgency.toLowerCase().includes(q)
      );
    });
  }, [enriched, query, statusFilter]);

  return (
    <section className="overflow-hidden rounded-[14px] border border-ink-900/10 bg-bone-50">
      <div className="flex flex-col gap-3 border-b border-ink-900/10 bg-bone-100/60 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <div>
          <h2 className="font-display text-base font-semibold tracking-tight text-ink-950">
            Blood Requests
          </h2>
          <p className="text-xs text-ink-500">
            {loading
              ? "Loading requests..."
              : `${filtered.length} of ${requests.length} request${requests.length === 1 ? "" : "s"}`}
          </p>
        </div>

        {requests.length > 0 && (
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <div className="flex flex-wrap gap-1.5">
              {["ALL", "PENDING", "MATCHING", "MATCHED", "FULFILLED", "CLOSED"].map(
                (status) => (
                  <button
                    key={status}
                    type="button"
                    onClick={() => setStatusFilter(status)}
                    className={`rounded-full px-3 py-1.5 text-[11px] font-semibold transition-colors ${
                      statusFilter === status
                        ? "bg-ink-950 text-bone-50"
                        : "border border-ink-900/10 bg-bone-50 text-ink-600 hover:bg-bone-200/70"
                    }`}
                  >
                    {status === "ALL" ? "All" : status}
                  </button>
                )
              )}
            </div>

            <div className="relative">
              <MagnifyingGlass
                size={15}
                className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-400"
              />
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search hospital or blood..."
                aria-label="Search blood requests"
                className="h-9 w-full rounded-[10px] border border-ink-900/12 bg-bone-50 pl-8 pr-3 text-xs text-ink-900 placeholder:text-ink-400 focus:border-ink-900/30 focus:outline-none sm:w-52"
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
      ) : requests.length === 0 ? (
        <div className="flex flex-col items-center justify-center px-6 py-14 text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-2xl border border-ink-900/10 bg-bone-100 text-ink-500">
            <ClipboardText size={24} weight="duotone" />
          </span>
          <h3 className="mt-4 font-display text-lg font-semibold tracking-tight text-ink-950">
            No blood requests yet
          </h3>
          <p className="mt-1.5 max-w-sm text-sm leading-relaxed text-ink-500">
            Post a blood request to notify verified matching donors in your area.
          </p>
          <button
            type="button"
            onClick={onNewRequest}
            className="mt-6 inline-flex items-center gap-2 rounded-full bg-blood-600 px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-blood-500"
          >
            <Plus size={16} weight="bold" />
            New Blood Request
          </button>
        </div>
      ) : filtered.length === 0 ? (
        <div className="px-6 py-12 text-center">
          <p className="text-sm font-medium text-ink-700">No matching requests found.</p>
          <button
            type="button"
            onClick={() => {
              setQuery("");
              setStatusFilter("ALL");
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
                  <th className="px-6 py-3.5">Hospital</th>
                  <th className="px-6 py-3.5">Blood Type</th>
                  <th className="px-6 py-3.5">Units</th>
                  <th className="px-6 py-3.5">Urgency</th>
                  <th className="px-6 py-3.5">Status</th>
                  <th className="px-6 py-3.5">Posted</th>
                  <th className="px-6 py-3.5">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ink-900/8">
                {filtered.map((req) => (
                  <tr key={req.public_id} className="transition-colors hover:bg-bone-100/70">
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-2.5 font-semibold text-ink-950">
                        <Hospital size={16} className="shrink-0 text-ink-400" />
                        <span>{req.hospital}</span>
                      </div>
                    </td>
                    <td className="px-6 py-4">
                      <span className="inline-flex items-center rounded-full border border-blood-600/20 bg-blood-50 px-2.5 py-0.5 text-xs font-semibold text-blood-700">
                        {req.blood_type}
                      </span>
                    </td>
                    <td className="px-6 py-4 tabular-nums text-ink-700">
                      {req.units_needed} unit{req.units_needed === 1 ? "" : "s"}
                    </td>
                    <td className="px-6 py-4">
                      <span
                        className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                          URGENCY_STYLES[req.urgency] ||
                          "border-ink-900/10 bg-bone-100 text-ink-700"
                        }`}
                      >
                        {req.urgency}
                      </span>
                    </td>
                    <td className="px-6 py-4">
                      <span
                        className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                          STATUS_STYLES[req.displayStatus] ||
                          "border-ink-900/10 bg-bone-100 text-ink-700"
                        }`}
                      >
                        {req.displayStatus}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-6 py-4 tabular-nums text-ink-500">
                      {new Date(req.created_at).toLocaleDateString()}
                    </td>
                    <td className="whitespace-nowrap px-6 py-4">
                      <RequestActions
                        req={req}
                        rejectedCount={rejectedCountsByRequest.get(req.public_id) ?? 0}
                        onMarkDonorFound={onMarkDonorFound}
                        onResend={onResend}
                        onCancelRequest={onCancelRequest}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Mobile Cards */}
          <div className="divide-y divide-ink-900/8 sm:hidden">
            {filtered.map((req) => (
              <div key={req.public_id} className="p-4">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-ink-950">
                      {req.hospital}
                    </p>
                    <p className="mt-1 text-xs text-ink-500">
                      {req.blood_type} · {req.units_needed} unit
                      {req.units_needed === 1 ? "" : "s"} ·{" "}
                      {new Date(req.created_at).toLocaleDateString()}
                    </p>
                  </div>
                  <span
                    className={`shrink-0 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                      STATUS_STYLES[req.displayStatus] ||
                      "border-ink-900/10 bg-bone-100 text-ink-700"
                    }`}
                  >
                    {req.displayStatus}
                  </span>
                </div>
                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
                  <span
                    className={`inline-flex rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                      URGENCY_STYLES[req.urgency] ||
                      "border-ink-900/10 bg-bone-100 text-ink-700"
                    }`}
                  >
                    {req.urgency}
                  </span>
                  <RequestActions
                    req={req}
                    rejectedCount={rejectedCountsByRequest.get(req.public_id) ?? 0}
                    onMarkDonorFound={onMarkDonorFound}
                    onResend={onResend}
                    onCancelRequest={onCancelRequest}
                  />
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

function RequestActions({
  req,
  rejectedCount,
  onMarkDonorFound,
  onResend,
  onCancelRequest,
}: {
  req: BloodRequest;
  rejectedCount: number;
  onMarkDonorFound: (req: BloodRequest) => void;
  onResend: (req: BloodRequest) => void;
  onCancelRequest: (req: BloodRequest) => void;
}) {
  if (req.status !== "PENDING") {
    return <span className="text-xs text-ink-400">—</span>;
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      <button
        type="button"
        onClick={() => onMarkDonorFound(req)}
        className="inline-flex items-center gap-1.5 rounded-full bg-blood-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.25)] transition-colors hover:bg-blood-500"
      >
        <CheckCircle size={14} weight="fill" />
        Donor Found
      </button>
      <button
        type="button"
        onClick={() => onCancelRequest(req)}
        className="inline-flex items-center gap-1.5 rounded-full border border-ink-900/15 bg-bone-50 px-3.5 py-1.5 text-xs font-semibold text-ink-700 transition-colors hover:bg-bone-100"
      >
        Cancel Request
      </button>
      {rejectedCount > 0 ? (
        <button
          type="button"
          onClick={() => onResend(req)}
          className="inline-flex items-center gap-1.5 rounded-full border border-blood-600/20 bg-blood-50 px-3.5 py-1.5 text-xs font-semibold text-blood-700 transition-colors hover:bg-blood-100"
        >
          <ArrowClockwise size={14} weight="bold" />
          Send Again
        </button>
      ) : null}
    </div>
  );
}

function ConnectionStatusList({
  connections,
  loading,
  withdrawingId,
  pendingRequestIds,
  onWithdraw,
  onResend,
}: {
  connections: DonorRequest[];
  loading: boolean;
  withdrawingId: string | null;
  pendingRequestIds: Set<string>;
  onWithdraw: (conn: DonorRequest) => void;
  onResend: (conn: DonorRequest) => void;
}) {
  return (
    <section className="overflow-hidden rounded-[14px] border border-ink-900/10 bg-bone-50">
      <div className="flex items-center justify-between border-b border-ink-900/10 bg-bone-100/60 px-5 py-4 sm:px-6">
        <div>
          <h2 className="font-display text-base font-semibold tracking-tight text-ink-950">
            Donor Responses
          </h2>
          <p className="text-xs text-ink-500">
            Match invitations and donor acceptance status
          </p>
        </div>
        {!loading && connections.length > 0 && (
          <span className="rounded-full border border-ink-900/10 bg-bone-50 px-3 py-1 text-xs font-semibold tabular-nums text-ink-600">
            {connections.length} total
          </span>
        )}
      </div>

      {loading ? (
        <div className="divide-y divide-ink-900/5 px-6 py-2">
          {[1, 2].map((row) => (
            <div key={row} className="flex items-center justify-between py-4">
              <div className="h-4 w-40 animate-pulse rounded bg-bone-200" />
              <div className="h-6 w-20 animate-pulse rounded-full bg-bone-200" />
            </div>
          ))}
        </div>
      ) : connections.length === 0 ? (
        <div className="px-6 py-12 text-center">
          <p className="text-sm text-ink-500">
            No donor responses yet. Matches will appear here once a donor responds.
          </p>
        </div>
      ) : (
        <>
          {/* Desktop Table */}
          <div className="hidden overflow-x-auto sm:block">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-ink-900/10 text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-400">
                  <th className="px-6 py-3.5">Donor</th>
                  <th className="px-6 py-3.5">Blood Type</th>
                  <th className="px-6 py-3.5">Hospital</th>
                  <th className="px-6 py-3.5">Status</th>
                  <th className="px-6 py-3.5">Sent</th>
                  <th className="px-6 py-3.5">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ink-900/8">
                {connections.map((conn) => (
                  <tr key={conn.public_id} className="transition-colors hover:bg-bone-100/70">
                    <td className="px-6 py-4">
                      <span className="inline-flex items-center gap-2.5">
                        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-blood-600/15 bg-blood-50 font-display text-xs font-bold text-blood-700">
                          {conn.blood_type}
                        </span>
                        <span className="font-medium text-ink-800">
                          {conn.donor_name || "Matched donor"}
                        </span>
                      </span>
                    </td>
                    <td className="px-6 py-4">
                      <span className="inline-flex items-center rounded-full border border-blood-600/20 bg-blood-50 px-2.5 py-0.5 text-xs font-semibold text-blood-700">
                        {conn.donor_blood_group || conn.blood_type}
                      </span>
                    </td>
                    <td className="px-6 py-4 font-medium text-ink-700">{conn.hospital}</td>
                    <td className="px-6 py-4">
                      <span
                        className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                          CONNECTION_STATUS_STYLES[conn.status] ||
                          "border-ink-900/10 bg-bone-100 text-ink-700"
                        }`}
                      >
                        {conn.status === "ACCEPTED"
                          ? "Accepted"
                          : conn.status === "REJECTED"
                            ? "Rejected"
                            : conn.status === "COMPLETED"
                              ? "Completed"
                              : "Pending"}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-6 py-4 tabular-nums text-ink-500">
                      {new Date(conn.created_at).toLocaleDateString()}
                    </td>
                    <td className="whitespace-nowrap px-6 py-4">
                      {conn.status === "PENDING" || conn.status === "ACCEPTED" ? (
                        <button
                          type="button"
                          onClick={() => onWithdraw(conn)}
                          disabled={withdrawingId === conn.public_id}
                          className="inline-flex items-center gap-1.5 rounded-full border border-ink-900/15 bg-bone-50 px-3 py-1.5 text-xs font-semibold text-ink-700 transition-colors hover:border-blood-600/30 hover:bg-blood-50 hover:text-blood-700 disabled:opacity-50"
                        >
                          {withdrawingId === conn.public_id ? "Withdrawing..." : "Withdraw"}
                        </button>
                      ) : conn.status === "REJECTED" && pendingRequestIds.has(conn.blood_request_public_id) ? (
                        <button
                          type="button"
                          onClick={() => onResend(conn)}
                          className="inline-flex items-center gap-1.5 rounded-full border border-blood-600/20 bg-blood-50 px-3 py-1.5 text-xs font-semibold text-blood-700 transition-colors hover:bg-blood-100"
                        >
                          <ArrowClockwise size={14} weight="bold" />
                          Send Again
                        </button>
                      ) : (
                        <span className="text-xs text-ink-400">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Mobile Cards */}
          <div className="divide-y divide-ink-900/8 sm:hidden">
            {connections.map((conn) => (
              <div key={conn.public_id} className="p-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold text-ink-950">
                      {conn.donor_name || "Matched donor"} (
                      {conn.donor_blood_group || conn.blood_type})
                    </p>
                    <p className="mt-0.5 text-xs text-ink-500">
                      {conn.hospital} · {new Date(conn.created_at).toLocaleDateString()}
                    </p>
                  </div>
                  <span
                    className={`shrink-0 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                      CONNECTION_STATUS_STYLES[conn.status] ||
                      "border-ink-900/10 bg-bone-100 text-ink-700"
                    }`}
                  >
                    {conn.status === "ACCEPTED"
                      ? "Accepted"
                      : conn.status === "REJECTED"
                        ? "Rejected"
                        : conn.status === "COMPLETED"
                          ? "Completed"
                          : "Pending"}
                  </span>
                </div>
                {conn.status === "PENDING" || conn.status === "ACCEPTED" ? (
                  <div className="mt-3 flex justify-end">
                    <button
                      type="button"
                      onClick={() => onWithdraw(conn)}
                      disabled={withdrawingId === conn.public_id}
                      className="inline-flex items-center gap-1.5 rounded-full border border-ink-900/15 bg-bone-50 px-3.5 py-1.5 text-xs font-semibold text-ink-700 transition-colors hover:border-blood-600/30 hover:bg-blood-50 hover:text-blood-700 disabled:opacity-50"
                    >
                      {withdrawingId === conn.public_id ? "Withdrawing..." : "Withdraw"}
                    </button>
                  </div>
                ) : conn.status === "REJECTED" && pendingRequestIds.has(conn.blood_request_public_id) ? (
                  <div className="mt-3 flex justify-end">
                    <button
                      type="button"
                      onClick={() => onResend(conn)}
                      className="inline-flex items-center gap-1.5 rounded-full border border-blood-600/20 bg-blood-50 px-3.5 py-1.5 text-xs font-semibold text-blood-700 transition-colors hover:bg-blood-100"
                    >
                      <ArrowClockwise size={14} weight="bold" />
                      Send Again
                    </button>
                  </div>
                ) : null}
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  );
}
