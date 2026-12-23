import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Calendar,
  Check,
  CheckCircle,
  Clock,
  Drop,
  EnvelopeSimple,
  Heart,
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
import { DonorNavbar } from "@/components/ui/donor-navbar";
import { api } from "@/lib/api";
import type { DonorProfile } from "@/types";

export default function DonorProfilePage() {
  const { user, refresh, logout } = useAuth();
  const navigate = useNavigate();
  const donor = user && "blood_group" in user ? (user as DonorProfile) : null;
  const savedTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (savedTimeoutRef.current) clearTimeout(savedTimeoutRef.current);
    };
  }, []);

  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [togglingAvailability, setTogglingAvailability] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [showLogout, setShowLogout] = useState(false);
  const [showDeleteAccount, setShowDeleteAccount] = useState(false);
  const [formData, setFormData] = useState({
    name: donor?.name || "",
    age: donor?.age || 0,
    gender: donor?.gender || "",
    address: donor?.address || "",
    weight: donor?.weight || 0,
    health_status: donor?.health_status || "",
    available_to_donate: donor?.available_to_donate || false,
  });

  useEffect(() => {
    if (donor) {
      setFormData({
        name: donor.name,
        age: donor.age,
        gender: donor.gender,
        address: donor.address,
        weight: donor.weight || 0,
        health_status: donor.health_status || "",
        available_to_donate: donor.available_to_donate,
      });
    }
  }, [donor]);

  function handleChange(
    e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>
  ) {
    const { name, value, type } = e.target;
    setFormData((prev) => ({
      ...prev,
      [name]:
        type === "checkbox"
          ? (e.target as HTMLInputElement).checked
          : type === "number"
            ? Number(value)
            : value,
    }));
    setSaved(false);
    setSaveError(null);
  }

  async function handleToggleAvailable() {
    if (togglingAvailability) return;
    const newValue = !formData.available_to_donate;
    setFormData((prev) => ({ ...prev, available_to_donate: newValue }));
    setSaved(false);
    setSaveError(null);
    setTogglingAvailability(true);
    try {
      await api.patch("/donors/me", { available_to_donate: newValue });
      await refresh();
    } catch (err) {
      setFormData((prev) => ({ ...prev, available_to_donate: !newValue }));
      setSaveError(err instanceof Error ? err.message : "Could not update availability.");
    } finally {
      setTogglingAvailability(false);
    }
  }

  async function handleSave() {
    setSaving(true);
    setSaved(false);
    setSaveError(null);
    try {
      await api.patch("/donors/me", formData);
      await refresh();
      setSaved(true);
      setEditing(false);
      if (savedTimeoutRef.current) clearTimeout(savedTimeoutRef.current);
      savedTimeoutRef.current = setTimeout(() => setSaved(false), 3000);
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Could not save profile changes.");
    } finally {
      setSaving(false);
    }
  }

  function handleCancel() {
    if (donor) {
      setFormData({
        name: donor.name,
        age: donor.age,
        gender: donor.gender,
        address: donor.address,
        weight: donor.weight || 0,
        health_status: donor.health_status || "",
        available_to_donate: donor.available_to_donate,
      });
    }
    setSaveError(null);
    setEditing(false);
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

                <div className="relative grid gap-7 md:grid-cols-[minmax(0,1fr)_20rem] md:items-end">
                  <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
                    <span className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl bg-blood-600 font-display text-2xl font-bold text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.25)] sm:h-20 sm:w-20 sm:text-3xl">
                      {donor.name.charAt(0).toUpperCase()}
                    </span>
                    <div className="min-w-0">
                      <span className="inline-flex items-center gap-2 rounded-full border border-bone-50/15 bg-bone-50/10 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-bone-200">
                        <span className="size-1.5 rounded-full bg-blood-400" aria-hidden="true" />
                        Donor Profile
                      </span>
                      <h1 className="mt-2.5 truncate font-display text-2xl font-bold tracking-tight text-bone-50 sm:text-3xl md:text-4xl">
                        {donor.name}
                      </h1>
                      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-bone-200/75 sm:text-sm">
                        <span className="inline-flex items-center gap-1.5">
                          <MapPin size={14} weight="fill" className="text-blood-400" />
                          {donor.address}
                        </span>
                        {donor.email ? (
                          <span className="inline-flex items-center gap-1.5">
                            <EnvelopeSimple size={14} weight="fill" className="text-bone-200/60" />
                            {donor.email}
                          </span>
                        ) : null}
                      </div>
                    </div>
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
                        Eligibility
                      </span>
                      <span className="mt-2 flex items-center gap-1.5 text-sm font-bold text-bone-50">
                        {donor.eligible_status ? (
                          <>
                            <CheckCircle size={16} weight="fill" className="text-emerald-400" />
                            Eligible
                          </>
                        ) : (
                          <>
                            <Clock size={16} weight="fill" className="text-amber-400" />
                            Review
                          </>
                        )}
                      </span>
                    </div>
                  </div>
                </div>
              </header>

              {/* Main Grid */}
              <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_21rem]">
                {/* Left Column: Personal & Health Info */}
                <section className="overflow-hidden rounded-[14px] border border-ink-900/10 bg-bone-50">
                  <div className="flex items-center justify-between border-b border-ink-900/10 bg-bone-100/60 px-6 py-4">
                    <div>
                      <h2 className="font-display text-base font-semibold tracking-tight text-ink-950">
                        Personal &amp; Health Information
                      </h2>
                      <p className="text-xs text-ink-500">
                        Keep your details accurate for faster hospital matching.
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
                          htmlFor="profile-name"
                          className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-500"
                        >
                          Full Name
                        </label>
                        {editing ? (
                          <input
                            id="profile-name"
                            type="text"
                            name="name"
                            value={formData.name}
                            onChange={handleChange}
                            className="mt-1.5 w-full rounded-[10px] border border-ink-900/15 bg-bone-100/60 px-4 py-2.5 text-sm font-medium text-ink-900 outline-none focus:border-blood-600 focus:bg-bone-50"
                          />
                        ) : (
                          <div className="mt-1.5 flex items-center gap-3 rounded-[10px] border border-ink-900/8 bg-bone-100/60 px-4 py-3">
                            <User size={17} className="shrink-0 text-ink-400" />
                            <span className="text-sm font-medium text-ink-900">{donor.name}</span>
                          </div>
                        )}
                      </div>

                      <div className="grid gap-5 sm:grid-cols-2">
                        <div>
                          <label
                            htmlFor="profile-age"
                            className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-500"
                          >
                            Age
                          </label>
                          {editing ? (
                            <input
                              id="profile-age"
                              type="number"
                              name="age"
                              min={18}
                              max={65}
                              value={formData.age}
                              onChange={handleChange}
                              className="mt-1.5 w-full rounded-[10px] border border-ink-900/15 bg-bone-100/60 px-4 py-2.5 text-sm font-medium tabular-nums text-ink-900 outline-none focus:border-blood-600 focus:bg-bone-50"
                            />
                          ) : (
                            <div className="mt-1.5 flex items-center gap-3 rounded-[10px] border border-ink-900/8 bg-bone-100/60 px-4 py-3">
                              <Calendar size={17} className="shrink-0 text-ink-400" />
                              <span className="text-sm font-medium tabular-nums text-ink-900">
                                {donor.age} years
                              </span>
                            </div>
                          )}
                        </div>

                        <div>
                          <label
                            htmlFor="profile-gender"
                            className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-500"
                          >
                            Gender
                          </label>
                          {editing ? (
                            <select
                              id="profile-gender"
                              name="gender"
                              value={formData.gender}
                              onChange={handleChange}
                              className="mt-1.5 w-full rounded-[10px] border border-ink-900/15 bg-bone-100/60 px-4 py-2.5 text-sm font-medium text-ink-900 outline-none focus:border-blood-600 focus:bg-bone-50"
                            >
                              <option value="male">Male</option>
                              <option value="female">Female</option>
                              <option value="other">Other</option>
                            </select>
                          ) : (
                            <div className="mt-1.5 flex items-center gap-3 rounded-[10px] border border-ink-900/8 bg-bone-100/60 px-4 py-3">
                              <User size={17} className="shrink-0 text-ink-400" />
                              <span className="text-sm font-medium capitalize text-ink-900">
                                {donor.gender}
                              </span>
                            </div>
                          )}
                        </div>
                      </div>

                      <div className="grid gap-5 sm:grid-cols-2">
                        <div>
                          <label
                            htmlFor="profile-weight"
                            className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-500"
                          >
                            Weight (kg)
                          </label>
                          {editing ? (
                            <input
                              id="profile-weight"
                              type="number"
                              name="weight"
                              min={30}
                              max={300}
                              value={formData.weight}
                              onChange={handleChange}
                              className="mt-1.5 w-full rounded-[10px] border border-ink-900/15 bg-bone-100/60 px-4 py-2.5 text-sm font-medium tabular-nums text-ink-900 outline-none focus:border-blood-600 focus:bg-bone-50"
                            />
                          ) : (
                            <div className="mt-1.5 flex items-center gap-3 rounded-[10px] border border-ink-900/8 bg-bone-100/60 px-4 py-3">
                              <Heart size={17} className="shrink-0 text-ink-400" />
                              <span className="text-sm font-medium tabular-nums text-ink-900">
                                {donor.weight ? `${donor.weight} kg` : "Not set"}
                              </span>
                            </div>
                          )}
                        </div>

                        <div>
                          <label
                            htmlFor="profile-health"
                            className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-500"
                          >
                            Health Status
                          </label>
                          {editing ? (
                            <input
                              id="profile-health"
                              type="text"
                              name="health_status"
                              value={formData.health_status}
                              onChange={handleChange}
                              placeholder="e.g. Healthy"
                              className="mt-1.5 w-full rounded-[10px] border border-ink-900/15 bg-bone-100/60 px-4 py-2.5 text-sm font-medium text-ink-900 outline-none focus:border-blood-600 focus:bg-bone-50"
                            />
                          ) : (
                            <div className="mt-1.5 flex items-center gap-3 rounded-[10px] border border-ink-900/8 bg-bone-100/60 px-4 py-3">
                              <Heart size={17} className="shrink-0 text-ink-400" />
                              <span className="text-sm font-medium text-ink-900">
                                {donor.health_status || "Not specified"}
                              </span>
                            </div>
                          )}
                        </div>
                      </div>

                      <div>
                        <label
                          htmlFor="profile-address"
                          className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-500"
                        >
                          City / Address
                        </label>
                        {editing ? (
                          <textarea
                            id="profile-address"
                            name="address"
                            value={formData.address}
                            onChange={handleChange}
                            rows={2}
                            className="mt-1.5 w-full rounded-[10px] border border-ink-900/15 bg-bone-100/60 px-4 py-2.5 text-sm font-medium text-ink-900 outline-none focus:border-blood-600 focus:bg-bone-50"
                          />
                        ) : (
                          <div className="mt-1.5 flex items-center gap-3 rounded-[10px] border border-ink-900/8 bg-bone-100/60 px-4 py-3">
                            <MapPin size={17} className="shrink-0 text-ink-400" />
                            <span className="text-sm font-medium text-ink-900">{donor.address}</span>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                </section>

                {/* Right Column: Readiness, Account & Session */}
                <aside className="flex flex-col gap-5">
                  {/* Availability Card */}
                  <section className="rounded-[14px] border border-ink-900/10 bg-bone-100/70 p-5">
                    <div className="flex items-start justify-between gap-4">
                      <div>
                        <h3 className="font-display text-base font-semibold tracking-tight text-ink-950">
                          Donation Availability
                        </h3>
                        <p className="mt-1 text-xs leading-relaxed text-ink-500">
                          {formData.available_to_donate
                            ? "Your profile is visible to matching blood requests."
                            : "You are paused from receiving new request matches."}
                        </p>
                      </div>
                      <button
                        type="button"
                        role="switch"
                        aria-checked={formData.available_to_donate}
                        aria-label="Available to donate"
                        disabled={togglingAvailability}
                        onClick={handleToggleAvailable}
                        className={`relative mt-0.5 inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full transition-colors disabled:opacity-60 ${
                          formData.available_to_donate ? "bg-blood-600" : "bg-ink-300"
                        }`}
                      >
                        <span
                          className={`inline-block h-5 w-5 transform rounded-full bg-white shadow-sm transition-transform ${
                            formData.available_to_donate ? "translate-x-5" : "translate-x-0.5"
                          }`}
                        />
                      </button>
                    </div>
                  </section>

                  {/* Account Card */}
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
                          Blood Donor
                        </span>
                      </div>

                      <div className="flex items-center justify-between py-3.5">
                        <div className="flex items-center gap-2.5 text-xs text-ink-500">
                          <Calendar size={16} className="text-ink-400" />
                          <span>Last donation</span>
                        </div>
                        <span className="text-xs font-semibold text-ink-900">
                          {donor.last_donation_date
                            ? new Date(donor.last_donation_date).toLocaleDateString()
                            : "No record"}
                        </span>
                      </div>

                      <div className="flex items-center justify-between py-3.5">
                        <div className="flex items-center gap-2.5 text-xs text-ink-500">
                          <User size={16} className="text-ink-400" />
                          <span>Donor ID</span>
                        </div>
                        <span className="font-mono text-xs font-medium text-ink-700">
                          {donor.public_id.slice(0, 12)}…
                        </span>
                      </div>
                    </div>
                  </section>

                  {/* Sign Out */}
                  <button
                    type="button"
                    onClick={() => setShowLogout(true)}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-[12px] border border-ink-900/15 bg-bone-50 px-5 py-3 text-sm font-semibold text-ink-700 transition-colors hover:border-blood-600/30 hover:bg-blood-50 hover:text-blood-700"
                  >
                    <SignOut size={17} weight="bold" />
                    Sign out
                  </button>

                  {/* Danger Zone */}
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
        role="donor"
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
