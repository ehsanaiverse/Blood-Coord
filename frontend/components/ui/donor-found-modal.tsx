import { useEffect, useState } from "react";
import { CheckCircle, Drop, WarningCircle, X } from "@phosphor-icons/react";

import type { BloodRequest, DonorRequest } from "@/types";

interface DonorFoundModalProps {
  request: BloodRequest | null;
  donors: DonorRequest[];
  submitting: boolean;
  error: string | null;
  onConfirm: (donorPublicId?: string) => void;
  onCancel: () => void;
}

export function DonorFoundModal({
  request,
  donors,
  submitting,
  error,
  onConfirm,
  onCancel,
}: DonorFoundModalProps) {
  const [selectedPublicId, setSelectedPublicId] = useState("");

  useEffect(() => {
    if (request) {
      setSelectedPublicId(donors.length === 1 ? donors[0].donor_public_id : "");
    }
  }, [request, donors]);

  useEffect(() => {
    if (!request) return;
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !submitting) onCancel();
    };
    document.addEventListener("keydown", handleEscape);
    return () => document.removeEventListener("keydown", handleEscape);
  }, [request, submitting, onCancel]);

  if (!request) return null;

  const canConfirm =
    !submitting && (donors.length === 0 || Boolean(selectedPublicId));

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="absolute inset-0 bg-ink-900/50 backdrop-blur-sm"
        onClick={() => !submitting && onCancel()}
      />
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="donor-found-title"
        className="relative w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl"
      >
        <button
          type="button"
          onClick={onCancel}
          disabled={submitting}
          className="absolute right-4 top-4 text-ink-400 transition hover:text-ink-600 disabled:opacity-50"
          aria-label="Close"
        >
          <X size={20} />
        </button>

        <div className="mb-3 flex items-center gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blood-50 text-blood-600">
            <CheckCircle size={20} weight="fill" />
          </span>
          <h3 id="donor-found-title" className="text-lg font-semibold text-ink-900">
            Mark donor found
          </h3>
        </div>

        <p className="text-sm leading-relaxed text-ink-500">
          Select the donor who gave blood for the request at{" "}
          <strong className="font-semibold text-ink-900">{request.hospital}</strong>.
          Only that donor will get a completed donation in their history, and all
          chats for this request will be deleted.
        </p>

        {donors.length > 0 ? (
          <div className="mt-5 space-y-2" role="radiogroup" aria-label="Donor who donated blood">
            {donors.map((donor) => {
              const checked = selectedPublicId === donor.donor_public_id;
              return (
                <button
                  key={donor.public_id}
                  type="button"
                  role="radio"
                  aria-checked={checked}
                  disabled={submitting}
                  onClick={() => setSelectedPublicId(donor.donor_public_id)}
                  className={`flex w-full items-center gap-3 rounded-xl border px-4 py-3 text-left transition ${
                    checked
                      ? "border-blood-600 bg-blood-50/60"
                      : "border-ink-900/12 bg-bone-50 hover:bg-bone-100/70"
                  }`}
                >
                  <span
                    className={`flex h-4 w-4 shrink-0 items-center justify-center rounded-full border-2 ${
                      checked ? "border-blood-600" : "border-ink-300"
                    }`}
                  >
                    {checked ? <span className="h-2 w-2 rounded-full bg-blood-600" /> : null}
                  </span>
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-blood-600/10 text-blood-700">
                    <Drop size={15} weight="fill" />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-semibold text-ink-900">
                      {donor.donor_name || "Matched donor"}
                    </span>
                    <span className="block text-xs text-ink-500">
                      {donor.donor_blood_group || donor.blood_type} ·{" "}
                      {donor.hospital}
                    </span>
                  </span>
                </button>
              );
            })}
          </div>
        ) : (
          <p className="mt-5 rounded-xl border border-amber-600/20 bg-amber-50 px-4 py-3 text-xs leading-relaxed text-amber-800">
            No accepted donors are connected to this request. Marking it fulfilled
            will not add a donation record to any donor&apos;s history.
          </p>
        )}

        {error ? (
          <div className="mt-4 flex items-start gap-2 rounded-xl border border-blood-600/20 bg-blood-50 px-4 py-3 text-sm text-blood-700">
            <WarningCircle size={18} weight="fill" className="mt-0.5 shrink-0" />
            <span>{error}</span>
          </div>
        ) : null}

        <div className="mt-6 flex justify-end gap-3">
          <button
            type="button"
            onClick={onCancel}
            disabled={submitting}
            className="rounded-xl bg-ink-100 px-4 py-2 text-sm font-medium text-ink-700 transition hover:bg-ink-200 disabled:opacity-60"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={() => onConfirm(donors.length > 0 ? selectedPublicId : undefined)}
            disabled={!canConfirm}
            className="inline-flex items-center gap-1.5 rounded-xl bg-blood-600 px-4 py-2 text-sm font-semibold text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.25)] transition hover:bg-blood-500 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <CheckCircle size={15} weight="fill" />
            {submitting ? "Updating…" : "Donor Found"}
          </button>
        </div>
      </div>
    </div>
  );
}
