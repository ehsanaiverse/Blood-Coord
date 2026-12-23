import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { authApi } from "@/lib/auth-client";
import { Button, Field, PasswordInput, Select, TextInput } from "@/components/ui/form";
import { ErrorPopup } from "@/components/ui/error-popup";
import { PasswordStrength } from "@/components/ui/password-strength";
import {
  EMAIL_ERROR_MESSAGE,
  GMAIL_EMAIL_PATTERN,
  PASSWORD_ERROR_MESSAGE,
  isGmailEmail,
  isStrongPassword,
} from "@/lib/validation";
import type { BloodGroup } from "@/types";

const BLOOD_GROUPS: BloodGroup[] = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];
const GENDERS = ["male", "female", "other"];

export function DonorSignupForm() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setLoading(true);

    const form = new FormData(e.currentTarget);
    const submittedPassword = String(form.get("password") ?? "");
    const submittedConfirmPassword = String(form.get("confirm_password") ?? "");
    const email = String(form.get("email") ?? "").trim().toLowerCase();
    if (!String(form.get("name") ?? "").trim() || !String(form.get("gender") ?? "") || !String(form.get("blood_group") ?? "") || !String(form.get("address") ?? "").trim() || !form.get("age")) {
      setError("Please fill in all required fields.");
      setLoading(false);
      return;
    }
    if (!isGmailEmail(email)) {
      setError(EMAIL_ERROR_MESSAGE);
      setLoading(false);
      return;
    }
    if (!isStrongPassword(submittedPassword)) {
      setError(PASSWORD_ERROR_MESSAGE);
      setLoading(false);
      return;
    }
    if (submittedPassword !== submittedConfirmPassword) {
      setError("Password and confirm password do not match.");
      setLoading(false);
      return;
    }
    const payload = {
      name: String(form.get("name") ?? "").trim(),
      age: Number(form.get("age")),
      gender: String(form.get("gender") ?? ""),
      blood_group: String(form.get("blood_group") ?? "") as BloodGroup,
      email,
      address: String(form.get("address") ?? "").trim(),
      password: submittedPassword,
      confirm_password: submittedConfirmPassword,
      weight: form.get("weight") ? Number(form.get("weight")) : undefined,
      health_status: String(form.get("health_status") ?? "").trim() || undefined,
    };

    try {
      await authApi.signupDonor(payload);
      sessionStorage.setItem("bc_signup_password", payload.password);
      navigate(`/verify-email?role=donor&email=${encodeURIComponent(payload.email)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
    <ErrorPopup message={error} onClose={() => setError(null)} />
    <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-5">
      <Field label="Full name" htmlFor="name">
        <TextInput id="name" name="name" required minLength={2} maxLength={100} placeholder="e.g. Ayesha Khan" />
      </Field>

      <div className="grid grid-cols-2 gap-4">
        <Field label="Age" htmlFor="age">
          <TextInput id="age" name="age" type="number" required min={18} max={65} placeholder="22" />
        </Field>
        <Field label="Gender" htmlFor="gender">
          <Select id="gender" name="gender" required>
            <option value="">Select</option>
            {GENDERS.map((g) => (
              <option key={g} value={g}>
                {g.charAt(0).toUpperCase() + g.slice(1)}
              </option>
            ))}
          </Select>
        </Field>
      </div>

      <Field label="Blood group" htmlFor="blood_group">
        <Select id="blood_group" name="blood_group" required>
          <option value="">Select</option>
          {BLOOD_GROUPS.map((b) => (
            <option key={b} value={b}>
              {b}
            </option>
          ))}
        </Select>
      </Field>

      <Field label="Email address" htmlFor="email">
        <TextInput
          id="email"
          name="email"
          type="email"
          required
          pattern={GMAIL_EMAIL_PATTERN}
          title={EMAIL_ERROR_MESSAGE}
          placeholder="you@gmail.com"
          autoComplete="email"
        />
      </Field>

      <Field label="Address / area" htmlFor="address">
        <TextInput
          id="address"
          name="address"
          required
          minLength={3}
          placeholder="Town, city, locality"
        />
      </Field>

      <Field label="Password" htmlFor="password">
        <PasswordInput
          id="password"
          name="password"
          type="password"
          required
          minLength={8}
          placeholder="••••••••"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete="new-password"
        />
      </Field>
      <PasswordStrength password={password} />

      <Field label="Confirm password" htmlFor="confirm_password">
        <PasswordInput
          id="confirm_password"
          name="confirm_password"
          type="password"
          required
          minLength={8}
          placeholder="••••••••"
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          autoComplete="new-password"
        />
      </Field>

      <details className="text-sm text-ink-600">
        <summary className="cursor-pointer text-left font-medium text-ink-700">Optional medical details</summary>
        <div className="mt-4 flex flex-col gap-4">
          <Field label="Weight (kg)" htmlFor="weight">
            <TextInput id="weight" name="weight" type="number" min={30} max={300} placeholder="65" />
          </Field>
          <Field label="Health status" htmlFor="health_status">
            <TextInput id="health_status" name="health_status" placeholder="Optional" />
          </Field>
        </div>
      </details>

      <Button type="submit" fullWidth loading={loading}>
        Create donor profile
      </Button>

      <p className="text-center text-sm text-ink-600">
        Already registered?{" "}
        <Link to="/login?role=donor" className="font-semibold text-blood-600 hover:underline">
          Sign in
        </Link>
      </p>
    </form>
    </>
  );
}
