import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { authApi } from "@/lib/auth-client";
import { Button, Field, PasswordInput, TextInput } from "@/components/ui/form";
import { ErrorPopup } from "@/components/ui/error-popup";
import { PasswordStrength } from "@/components/ui/password-strength";
import {
  EMAIL_ERROR_MESSAGE,
  GMAIL_EMAIL_PATTERN,
  PASSWORD_ERROR_MESSAGE,
  isGmailEmail,
  isStrongPassword,
} from "@/lib/validation";

export function RequesterSignupForm() {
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
    if (!String(form.get("name") ?? "").trim() || !String(form.get("address") ?? "").trim()) {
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
      email,
      address: String(form.get("address") ?? "").trim(),
      password: submittedPassword,
      confirm_password: submittedConfirmPassword,
    };

    try {
      await authApi.signupRequester(payload);
      sessionStorage.setItem("bc_signup_password", payload.password);
      navigate(`/verify-email?role=requester&email=${encodeURIComponent(payload.email)}`);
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
        <TextInput id="name" name="name" required minLength={2} maxLength={100} placeholder="e.g. Ali Raza" />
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

      <Field label="Address" htmlFor="address">
        <TextInput id="address" name="address" required minLength={3} placeholder="e.g. habib caloni burewala" />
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

      <Button type="submit" fullWidth loading={loading}>
        Create requester account
      </Button>

      <p className="text-center text-sm text-ink-600">
        Already registered?{" "}
        <Link to="/login?role=requester" className="font-semibold text-blood-600 hover:underline">
          Sign in
        </Link>
      </p>
    </form>
    </>
  );
}
