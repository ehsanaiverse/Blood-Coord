import { useEffect, useId, useRef } from "react";
import { createPortal } from "react-dom";
import { WarningCircle, X } from "@phosphor-icons/react";

function recoveryHint(message: string): string | null {
  const lower = message.toLowerCase();
  if (lower.includes("@gmail.com")) {
    return "Use a Gmail address, such as you@gmail.com.";
  }
  if (lower.includes("different password")) {
    return null;
  }
  if (lower.includes("password")) {
    return "Use 8 or more characters with uppercase, lowercase, a number, and a symbol.";
  }
  if (lower.includes("email verification required")) {
    return "Enter the code sent to your inbox, or request a new code.";
  }
  if (lower.includes("too many attempts")) {
    return "Wait five minutes, then try again.";
  }
  return null;
}

function popupTitle(message: string): string {
  const lower = message.toLowerCase();
  if (lower.includes("email verification required")) return "Verify your email";
  if (lower.includes("password") || lower.includes("match")) return "Check your password";
  if (lower.includes("gmail") || lower.includes("email")) return "Check your email";
  if (lower.includes("too many attempts")) return "Please pause briefly";
  if (lower.includes("fill") || lower.includes("required")) return "Complete the required fields";
  return "Something needs attention";
}

export function ErrorPopup({
  message,
  action,
  onClose,
}: {
  message: string | null | undefined;
  action?: { label: string; onClick: () => void; disabled?: boolean };
  onClose: () => void;
}) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;
  const titleId = useId();
  const messageId = useId();
  const hintId = useId();

  useEffect(() => {
    if (!message) return;
    const previouslyFocused = document.activeElement as HTMLElement | null;
    const focusTimer = window.setTimeout(() => dialogRef.current?.focus(), 0);

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onCloseRef.current();
      if (event.key === "Tab" && dialogRef.current) {
        const focusable = Array.from(
          dialogRef.current.querySelectorAll<HTMLElement>(
            'button:not([disabled]), [href], input:not([disabled]), [tabindex]:not([tabindex="-1"])'
          )
        );
        if (focusable.length === 0) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    };
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.clearTimeout(focusTimer);
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", handleKeyDown);
      previouslyFocused?.focus();
    };
  }, [message]);

  if (!message) return null;

  const hint = recoveryHint(message);
  const title = popupTitle(message);

  const modal = (
    <div className="fixed inset-0 z-[80] flex items-center justify-center p-4 sm:p-6">
      <div
        className="absolute inset-0 bg-ink-950/50 backdrop-blur-[3px]"
        onClick={onClose}
        aria-hidden="true"
      />
      <div
        ref={dialogRef}
        tabIndex={-1}
        role="alertdialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={hint ? `${messageId} ${hintId}` : messageId}
        className="animate-popup-in relative w-full max-w-[26.5rem] overflow-hidden rounded-[14px] border border-ink-900/12 bg-bone-50 text-left shadow-[0_24px_60px_-15px_rgba(26,20,16,0.35),0_4px_16px_-4px_rgba(26,20,16,0.08)] focus:outline-none"
      >
        <div className="h-1 w-full bg-blood-600" aria-hidden="true" />

        <button
          type="button"
          onClick={onClose}
          aria-label="Close error"
          className="absolute right-3.5 top-4 inline-flex h-8 w-8 items-center justify-center rounded-lg text-ink-400 transition-colors hover:bg-ink-900/5 hover:text-ink-800"
        >
          <X size={18} weight="bold" />
        </button>

        <div className="px-6 pb-5 pt-6">
          <div className="flex items-start gap-4">
            <span
              className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl border border-blood-600/15 bg-blood-50 text-blood-600"
              aria-hidden="true"
            >
              <WarningCircle size={30} weight="fill" />
            </span>

            <div className="min-w-0 flex-1 pr-7">
              <p
                id={titleId}
                className="text-[11px] font-bold uppercase tracking-[0.14em] text-blood-700"
              >
                {title}
              </p>
              <p
                id={messageId}
                className="mt-1.5 text-[17px] font-semibold leading-snug tracking-[-0.02em] text-ink-950"
              >
                {message}
              </p>
              {hint ? (
                <p id={hintId} className="mt-2 text-sm leading-relaxed text-ink-600">
                  {hint}
                </p>
              ) : null}
            </div>
          </div>
        </div>

        <div className="flex flex-col-reverse gap-2 border-t border-ink-900/10 bg-bone-100/75 px-6 py-4 sm:flex-row sm:items-center sm:justify-end sm:gap-2.5">
          {action ? (
            <button
              type="button"
              onClick={action.onClick}
              disabled={action.disabled}
              className="inline-flex min-h-10 items-center justify-center rounded-[10px] border border-ink-900/15 bg-bone-50 px-4 py-2 text-sm font-semibold text-ink-800 transition-colors hover:bg-bone-200/70 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {action.label}
            </button>
          ) : null}
          <button
            type="button"
            onClick={onClose}
            className="inline-flex min-h-10 items-center justify-center rounded-[10px] bg-blood-600 px-5 py-2 text-sm font-semibold text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.25)] transition-colors hover:bg-blood-500"
          >
            Try again
          </button>
        </div>
      </div>
    </div>
  );

  return typeof document !== "undefined" ? createPortal(modal, document.body) : modal;
}
