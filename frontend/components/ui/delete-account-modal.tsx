import { useEffect, useRef, useState } from "react";
import { EnvelopeSimple, Trash, WarningCircle, X } from "@phosphor-icons/react";

import { accountApi, type AccountRole } from "@/lib/account";

type Step = "sending" | "verify" | "confirm" | "error";

interface DeleteAccountModalProps {
  open: boolean;
  role: AccountRole;
  onClose: () => void;
  onDeleted: () => void;
}

function errorMessage(err: unknown, fallback: string): string {
  return err instanceof Error ? err.message : fallback;
}

export function DeleteAccountModal({
  open,
  role,
  onClose,
  onDeleted,
}: DeleteAccountModalProps) {
  const [step, setStep] = useState<Step>("sending");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const codeInputRef = useRef<HTMLInputElement>(null);
  const requestRef = useRef<AbortController | null>(null);

  async function sendCode() {
    requestRef.current?.abort();
    const controller = new AbortController();
    requestRef.current = controller;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await accountApi.requestAccountDeletion(role, controller.signal);
      setEmail(res.email);
      setCode("");
      setStep("verify");
      setNotice("A 6-digit verification code has been sent to your email.");
    } catch (err) {
      if (!controller.signal.aborted) {
        setError(errorMessage(err, "Could not send the verification code. Please try again."));
        setStep("error");
      }
    } finally {
      if (requestRef.current === controller) {
        requestRef.current = null;
        setBusy(false);
      }
    }
  }

  useEffect(() => {
    if (!open) {
      requestRef.current?.abort();
      requestRef.current = null;
      return;
    }
    setStep("sending");
    setEmail("");
    setCode("");
    setNotice(null);
    void sendCode();

    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("keydown", handleEscape);
      requestRef.current?.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, role]);

  useEffect(() => {
    if (step === "verify") {
      codeInputRef.current?.focus();
    }
  }, [step]);

  if (!open) return null;

  async function handleVerify() {
    const trimmed = code.trim();
    if (!trimmed) {
      setError("Please enter the 6-digit code from your email.");
      return;
    }
    requestRef.current?.abort();
    const controller = new AbortController();
    requestRef.current = controller;
    setBusy(true);
    setError(null);
    try {
      await accountApi.verifyAccountDeletionCode(role, trimmed, controller.signal);
      setStep("confirm");
    } catch (err) {
      if (!controller.signal.aborted) {
        setError(errorMessage(err, "Invalid or expired code. Please try again."));
      }
    } finally {
      if (requestRef.current === controller) {
        requestRef.current = null;
        setBusy(false);
      }
    }
  }

  async function handleDelete() {
    requestRef.current?.abort();
    const controller = new AbortController();
    requestRef.current = controller;
    setBusy(true);
    setError(null);
    try {
      await accountApi.confirmAccountDeletion(role, code.trim(), controller.signal);
      onDeleted();
    } catch (err) {
      if (!controller.signal.aborted) {
        setError(errorMessage(err, "Could not delete your account. Please try again."));
      }
    } finally {
      if (requestRef.current === controller) {
        requestRef.current = null;
        setBusy(false);
      }
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-ink-900/50 backdrop-blur-sm" onClick={onClose} />
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="delete-account-title"
        className="relative w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl"
      >
        <button
          type="button"
          onClick={onClose}
          className="absolute right-4 top-4 text-ink-400 transition hover:text-ink-600"
          aria-label="Close"
        >
          <X size={20} />
        </button>

        <div className="mb-4 flex items-center gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blood-50 text-blood-600">
            <Trash size={20} weight="bold" />
          </span>
          <h3 id="delete-account-title" className="text-lg font-semibold text-ink-900">
            Delete account
          </h3>
        </div>

        {step === "sending" ? (
          <div className="space-y-4">
            <p className="text-sm leading-relaxed text-ink-500">
              Sending a verification code to your email address…
            </p>
            <div className="flex items-center gap-2 text-xs text-ink-500">
              <span className="h-4 w-4 animate-spin rounded-full border-2 border-blood-200 border-t-blood-600" />
              Please wait
            </div>
          </div>
        ) : null}

        {step === "error" ? (
          <div className="space-y-4">
            <div className="flex items-start gap-2.5 rounded-xl border border-blood-600/20 bg-blood-50 px-4 py-3 text-sm text-blood-700">
              <WarningCircle size={18} weight="fill" className="mt-0.5 shrink-0" />
              <span>{error}</span>
            </div>
            <div className="flex justify-end gap-3">
              <button
                type="button"
                onClick={onClose}
                className="rounded-xl bg-ink-100 px-4 py-2 text-sm font-medium text-ink-700 transition hover:bg-ink-200"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => void sendCode()}
                disabled={busy}
                className="rounded-xl bg-blood-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-blood-700 disabled:opacity-60"
              >
                Try again
              </button>
            </div>
          </div>
        ) : null}

        {step === "verify" ? (
          <div className="space-y-4">
            <div className="flex items-start gap-2.5 rounded-xl border border-ink-900/10 bg-bone-100/70 px-4 py-3 text-sm text-ink-600">
              <EnvelopeSimple size={18} className="mt-0.5 shrink-0 text-blood-600" />
              <span>
                {notice ?? "A verification code has been sent to your email."}{" "}
                <strong className="font-semibold text-ink-900">{email}</strong>
              </span>
            </div>

            <div>
              <label
                htmlFor="delete-account-code"
                className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-500"
              >
                6-digit verification code
              </label>
              <input
                ref={codeInputRef}
                id="delete-account-code"
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                value={code}
                onChange={(e) => {
                  setCode(e.target.value.replace(/\D/g, "").slice(0, 6));
                  setError(null);
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !busy) void handleVerify();
                }}
                placeholder="123456"
                className="mt-1.5 w-full rounded-xl border border-ink-900/15 bg-bone-50 px-4 py-3 text-center font-mono text-lg font-semibold tracking-[0.3em] text-ink-900 outline-none focus:border-blood-600"
              />
            </div>

            {error ? (
              <p className="text-sm font-medium text-blood-700" role="alert">
                {error}
              </p>
            ) : null}

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <button
                type="button"
                onClick={() => void sendCode()}
                disabled={busy}
                className="text-xs font-semibold text-ink-500 underline-offset-2 transition hover:text-blood-700 hover:underline disabled:opacity-60"
              >
                Resend code
              </button>
              <div className="flex gap-3">
                <button
                  type="button"
                  onClick={onClose}
                  className="rounded-xl bg-ink-100 px-4 py-2 text-sm font-medium text-ink-700 transition hover:bg-ink-200"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={() => void handleVerify()}
                  disabled={busy}
                  className="rounded-xl bg-ink-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-ink-800 disabled:opacity-60"
                >
                  {busy ? "Verifying…" : "Verify code"}
                </button>
              </div>
            </div>
          </div>
        ) : null}

        {step === "confirm" ? (
          <div className="space-y-4">
            <p className="text-sm leading-relaxed text-ink-600">
              Code verified. Deleting your account will permanently remove your profile,
              blood requests, connections, chats, and notifications. This cannot be undone.
            </p>
            {error ? (
              <p className="text-sm font-medium text-blood-700" role="alert">
                {error}
              </p>
            ) : null}
            <div className="flex justify-end gap-3 pt-1">
              <button
                type="button"
                onClick={onClose}
                disabled={busy}
                className="rounded-xl bg-ink-100 px-4 py-2 text-sm font-medium text-ink-700 transition hover:bg-ink-200 disabled:opacity-60"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => void handleDelete()}
                disabled={busy}
                className="inline-flex items-center gap-1.5 rounded-xl bg-blood-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blood-700 disabled:opacity-60"
              >
                <Trash size={15} weight="bold" />
                {busy ? "Deleting…" : "Delete Account"}
              </button>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
}
