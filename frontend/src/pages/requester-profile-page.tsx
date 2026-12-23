import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Check,
  CheckCircle,
  EnvelopeSimple,
  MapPin,
  Pencil,
  Shield,
  SignOut,
  Trash,
  User,
  X,
} from "@phosphor-icons/react";

import { useAuth } from "@/components/auth/auth-context";
import { AuthGate } from "@/components/auth/auth-gate";
import { ConfirmModal } from "@/components/ui/confirm-modal";
import { DeleteAccountModal } from "@/components/ui/delete-account-modal";
import { RequesterNavbar } from "@/components/ui/requester-navbar";
import { api } from "@/lib/api";
import type { RequesterProfile } from "@/types";

export default function RequesterProfilePage() {
  const { user, logout, refresh } = useAuth();
  const navigate = useNavigate();
  const requester =
    user && "address" in user && !("blood_group" in user)
      ? (user as RequesterProfile)
      : null;
  const savedTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (savedTimeoutRef.current) clearTimeout(savedTimeoutRef.current);
    };
  }, []);

  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [showLogout, setShowLogout] = useState(false);
  const [showDeleteAccount, setShowDeleteAccount] = useState(false);
  const [formData, setFormData] = useState({
    name: requester?.name || "",
    address: requester?.address || "",
  });

  useEffect(() => {
    if (requester) {
      setFormData({
        name: requester.name,
        address: requester.address,
      });
    }
  }, [requester]);

  function handleChange(e: React.ChangeEvent<HTMLInputElement>) {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));
    setSaved(false);
    setSaveError(null);
  }

  async function handleSave() {
    setSaving(true);
    setSaved(false);
    setSaveError(null);
    try {
      await api.patch("/requesters/me", formData);
      await refresh();
      setSaved(true);
      setEditing(false);
      if (savedTimeoutRef.current) clearTimeout(savedTimeoutRef.current);
      savedTimeoutRef.current = setTimeout(() => setSaved(false), 3000);
    } catch (err) {
      setSaveError(
        err instanceof Error ? err.message : "Could not save profile changes."
      );
    } finally {
      setSaving(false);
    }
  }

  function handleCancel() {
    if (requester) {
      setFormData({
        name: requester.name,
        address: requester.address,
      });
    }
    setSaveError(null);
    setEditing(false);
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

                <div className="relative grid gap-7 md:grid-cols-[minmax(0,1fr)_20rem] md:items-end">
                  <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
                    <span className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl bg-blood-600 font-display text-2xl font-bold text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.25)] sm:h-20 sm:w-20 sm:text-3xl">
                      {requester.name.charAt(0).toUpperCase()}
                    </span>
                    <div className="min-w-0">
                      <span className="inline-flex items-center gap-2 rounded-full border border-bone-50/15 bg-bone-50/10 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-bone-200">
                        <span className="size-1.5 rounded-full bg-blood-400" aria-hidden="true" />
                        Requester Profile
                      </span>
                      <h1 className="mt-2.5 truncate font-display text-2xl font-bold tracking-tight text-bone-50 sm:text-3xl md:text-4xl">
                        {requester.name}
                      </h1>
                      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-bone-200/75 sm:text-sm">
                        <span className="inline-flex items-center gap-1.5">
                          <MapPin size={14} weight="fill" className="text-blood-400" />
                          {requester.address}
                        </span>
                        {requester.email ? (
                          <span className="inline-flex items-center gap-1.5">
                            <EnvelopeSimple size={14} weight="fill" className="text-bone-200/60" />
                            {requester.email}
                          </span>
                        ) : null}
                      </div>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-3">
                    <div className="rounded-2xl border border-bone-50/15 bg-bone-50/10 px-4 py-4 backdrop-blur-md">
                      <span className="block text-[10px] font-semibold uppercase tracking-[0.16em] text-bone-200/70">
                        Account role
                      </span>
                      <span className="mt-2 block text-sm font-bold text-bone-50">
                        Blood Requester
                      </span>
                    </div>
                    <div className="rounded-2xl border border-bone-50/15 bg-bone-50/10 px-4 py-4 backdrop-blur-md">
                      <span className="block text-[10px] font-semibold uppercase tracking-[0.16em] text-bone-200/70">
                        Verification
                      </span>
                      <span className="mt-2 flex items-center gap-1.5 text-sm font-bold text-bone-50">
                        <CheckCircle size={16} weight="fill" className="text-emerald-400" />
                        Verified
                      </span>
                    </div>
                  </div>
                </div>
              </header>

              {/* Main Grid */}
              <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_21rem]">
                {/* Left Column: Personal Info */}
                <section className="overflow-hidden rounded-[14px] border border-ink-900/10 bg-bone-50">
                  <div className="flex items-center justify-between border-b border-ink-900/10 bg-bone-100/60 px-6 py-4">
                    <div>
                      <h2 className="font-display text-base font-semibold tracking-tight text-ink-950">
                        Personal Information
                      </h2>
                      <p className="text-xs text-ink-500">
                        Keep your name and hospital/city details up to date.
                      </p>
                    </div>

                    {!editing ? (
                      <button
                        type="button"
                        onClick={() => {
                          setSaved(false);
                          setSaveError(null);
                          setEditing(true);
                        }}
                        className="inline-flex items-center gap-1.5 rounded-[10px] border border-ink-900/12 bg-bone-50 px-3.5 py-2 text-xs font-semibold text-ink-800 transition-colors hover:bg-bone-200/70"
                      >
                        <Pencil size={14} weight="bold" />
                        Edit
                      </button>
                    ) : (
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={handleCancel}
                          className="inline-flex items-center gap-1 rounded-[10px] border border-ink-900/12 bg-bone-50 px-3 py-2 text-xs font-semibold text-ink-600 transition-colors hover:bg-bone-200/70"
                        >
                          <X size={14} weight="bold" />
                          Cancel
                        </button>
                        <button
                          type="button"
                          onClick={handleSave}
                          disabled={saving}
                          className="inline-flex items-center gap-1.5 rounded-[10px] bg-blood-600 px-3.5 py-2 text-xs font-semibold text-white transition-colors hover:bg-blood-500 disabled:opacity-50"
                        >
                          {saving ? (
                            <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                          ) : (
                            <Check size={14} weight="bold" />
                          )}
                          Save changes
                        </button>
                      </div>
                    )}
                  </div>

                  <div className="p-6">
                    {saveError && (
                      <div className="mb-5 rounded-[10px] border border-blood-600/20 bg-blood-50 px-4 py-3 text-sm font-medium text-blood-700">
                        {saveError}
                      </div>
                    )}
                    {saved && (
                      <div className="mb-5 rounded-[10px] border border-emerald-600/20 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-700">
                        Profile updated successfully!
                      </div>
                    )}

                    <div className="grid gap-5">
                      <div>
                        <label
                          htmlFor="requester-name"
                          className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-500"
                        >
                          Full Name
                        </label>
                        {editing ? (
                          <input
                            id="requester-name"
                            type="text"
                            name="name"
                            value={formData.name}
                            onChange={handleChange}
                            className="mt-1.5 w-full rounded-[10px] border border-ink-900/15 bg-bone-100/60 px-4 py-2.5 text-sm font-medium text-ink-900 outline-none focus:border-blood-600 focus:bg-bone-50"
                          />
                        ) : (
                          <div className="mt-1.5 flex items-center gap-3 rounded-[10px] border border-ink-900/8 bg-bone-100/60 px-4 py-3">
                            <User size={17} className="shrink-0 text-ink-400" />
                            <span className="text-sm font-medium text-ink-900">
                              {requester.name}
                            </span>
                          </div>
                        )}
                      </div>

                      <div>
                        <label
                          htmlFor="requester-address"
                          className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-500"
                        >
                          City / Address
                        </label>
                        {editing ? (
                          <input
                            id="requester-address"
                            type="text"
                            name="address"
                            value={formData.address}
                            onChange={handleChange}
                            className="mt-1.5 w-full rounded-[10px] border border-ink-900/15 bg-bone-100/60 px-4 py-2.5 text-sm font-medium text-ink-900 outline-none focus:border-blood-600 focus:bg-bone-50"
                          />
                        ) : (
                          <div className="mt-1.5 flex items-center gap-3 rounded-[10px] border border-ink-900/8 bg-bone-100/60 px-4 py-3">
                            <MapPin size={17} className="shrink-0 text-ink-400" />
                            <span className="text-sm font-medium text-ink-900">
                              {requester.address}
                            </span>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                </section>

                {/* Right Column: Account & Session */}
                <aside className="flex flex-col gap-5">
                  <section className="overflow-hidden rounded-[14px] border border-ink-900/10 bg-bone-50">
                    <div className="border-b border-ink-900/10 bg-bone-100/60 px-5 py-3.5">
                      <h3 className="font-display text-sm font-semibold tracking-tight text-ink-950">
                        Account Details
                      </h3>
                    </div>
                    <div className="divide-y divide-ink-900/8 px-5">
                      <div className="flex items-center justify-between py-3.5">
                        <div className="flex items-center gap-2.5 text-xs text-ink-500">
                          <Shield size={16} className="text-ink-400" />
                          <span>Role</span>
                        </div>
                        <span className="rounded-full border border-blood-200 bg-blood-50 px-2.5 py-0.5 text-xs font-semibold text-blood-700">
                          Blood Requester
                        </span>
                      </div>

                      {requester.email ? (
                        <div className="flex items-center justify-between gap-3 py-3.5">
                          <div className="flex items-center gap-2.5 text-xs text-ink-500">
                            <EnvelopeSimple size={16} className="text-ink-400" />
                            <span>Email</span>
                          </div>
                          <span className="truncate text-xs font-semibold text-ink-900">
                            {requester.email}
                          </span>
                        </div>
                      ) : null}

                      <div className="flex items-center justify-between py-3.5">
                        <div className="flex items-center gap-2.5 text-xs text-ink-500">
                          <User size={16} className="text-ink-400" />
                          <span>Requester ID</span>
                        </div>
                        <span className="font-mono text-xs font-medium text-ink-700">
                          {requester.public_id.slice(0, 12)}…
                        </span>
                      </div>
                    </div>
                  </section>

                  <button
                    type="button"
                    onClick={() => setShowLogout(true)}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-[12px] border border-ink-900/15 bg-bone-50 px-5 py-3 text-sm font-semibold text-ink-700 transition-colors hover:border-blood-600/30 hover:bg-blood-50 hover:text-blood-700"
                  >
                    <SignOut size={17} weight="bold" />
                    Sign out
                  </button>

                  <button
                    type="button"
                    onClick={() => setShowDeleteAccount(true)}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-[12px] border border-blood-600/25 bg-blood-50/70 px-5 py-3 text-sm font-semibold text-blood-700 transition-colors hover:border-blood-600/50 hover:bg-blood-50"
                  >
                    <Trash size={17} weight="bold" />
                    Delete Account
                  </button>
                </aside>
              </div>
            </div>
          )}
        </main>
      </div>

      <ConfirmModal
        open={showLogout}
        title="Sign out"
        message="Are you sure you want to sign out?"
        confirmLabel="Sign out"
        cancelLabel="Cancel"
        danger
        onConfirm={() => {
          logout();
          navigate("/");
        }}
        onCancel={() => setShowLogout(false)}
      />

      <DeleteAccountModal
        open={showDeleteAccount}
        role="requester"
        onClose={() => setShowDeleteAccount(false)}
        onDeleted={() => {
          setShowDeleteAccount(false);
          logout();
          navigate("/");
        }}
      />
    </AuthGate>
  );
}
