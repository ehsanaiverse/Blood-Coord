import { Suspense, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowLeft, CheckCircle } from "@phosphor-icons/react";
import { AuthShell } from "@/components/ui/auth-shell";
import { Button, Field, PasswordInput, TextInput } from "@/components/ui/form";
import { ErrorPopup } from "@/components/ui/error-popup";
import { PasswordStrength } from "@/components/ui/password-strength";
import { authApi } from "@/lib/auth-client";
import {
  EMAIL_ERROR_MESSAGE,
  GMAIL_EMAIL_PATTERN,
  PASSWORD_ERROR_MESSAGE,
  isGmailEmail,
  isStrongPassword,
} from "@/lib/validation";

type Role = "donor" | "requester";
type Step = "email" | "code" | "password" | "done";

function ForgotPasswordInner() {
  const [searchParams] = useSearchParams();
  const role: Role = searchParams.get("role") === "requester" ? "requester" : "donor";

  const [step, setStep] = useState<Step>("email");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  async function handleSendCode(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const normalizedEmail = email.trim().toLowerCase();
      if (!isGmailEmail(normalizedEmail)) {
        setError(EMAIL_ERROR_MESSAGE);
        setLoading(false);
        return;
      }
      if (role === "donor") {
        await authApi.forgotPasswordDonor(normalizedEmail);
      } else {
        await authApi.forgotPasswordRequester(normalizedEmail);
      }
      setEmail(normalizedEmail);
      setStep("code");
      setSuccess("A verification code has been sent to your email.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setLoading(false);
    }
  }

  async function handleVerifyCode(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (code.trim().length !== 6) {
        setError("Enter the 6-digit verification code.");
        setLoading(false);
        return;
      }
      if (role === "donor") {
        await authApi.verifyResetCodeDonor(email, code);
      } else {
        await authApi.verifyResetCodeRequester(email, code);
      }
      setStep("password");
      setSuccess(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid code.");
    } finally {
      setLoading(false);
    }
  }

  async function handleResetPassword(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (!isStrongPassword(newPassword)) {
        setError(PASSWORD_ERROR_MESSAGE);
        setLoading(false);
        return;
      }
      if (role === "donor") {
        await authApi.resetPasswordDonor(email, code, newPassword);
      } else {
        await authApi.resetPasswordRequester(email, code, newPassword);
      }
      setStep("done");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reset password.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <ErrorPopup message={error} onClose={() => setError(null)} />
      <Link
        to="/login"
        className="inline-flex items-center gap-1.5 text-sm text-ink-500 hover:text-ink-800"
      >
        <ArrowLeft size={16} weight="bold" />
        Back to login
      </Link>

      {step === "email" && (
        <form onSubmit={handleSendCode} noValidate className="flex flex-col gap-5">
          {success ? (
            <div className="rounded-xl border border-emerald-600/20 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
              {success}
            </div>
          ) : null}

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
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </Field>

          <Button type="submit" fullWidth loading={loading}>
            Send reset code
          </Button>
        </form>
      )}

      {step === "code" && (
        <form onSubmit={handleVerifyCode} noValidate className="flex flex-col gap-5">
          {success ? (
            <div className="rounded-xl border border-emerald-600/20 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
              {success}
            </div>
          ) : null}

          <Field label="Verification code" htmlFor="code">
            <TextInput
              id="code"
              name="code"
              required
              pattern="\d{6}"
              maxLength={6}
              placeholder="000000"
              autoComplete="one-time-code"
              value={code}
              onChange={(e) => setCode(e.target.value)}
            />
          </Field>

          <Button type="submit" fullWidth loading={loading}>
            Verify code
          </Button>
        </form>
      )}

      {step === "password" && (
        <form onSubmit={handleResetPassword} noValidate className="flex flex-col gap-5">
          <Field label="New password" htmlFor="new_password">
            <PasswordInput
              id="new_password"
              name="new_password"
              required
              minLength={8}
              autoComplete="new-password"
              placeholder="••••••••"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
            />
          </Field>
          <PasswordStrength password={newPassword} />

          <Button type="submit" fullWidth loading={loading}>
            Reset password
          </Button>
        </form>
      )}

      {step === "done" && (
        <div className="flex flex-col items-center gap-4 py-4 text-center">
          <CheckCircle size={48} weight="fill" className="text-emerald-600" />
          <p className="text-sm text-ink-600">Password reset successfully.</p>
          <Link
            to="/login"
            className="rounded-full bg-blood-600 px-6 py-2.5 text-sm font-semibold text-white hover:bg-blood-500"
          >
            Sign in
          </Link>
        </div>
      )}
    </div>
  );
}

export default function ForgotPasswordPage() {
  return (
    <AuthShell
      title="Reset password"
      subtitle="Enter your email address and we'll send you a verification code."
    >
      <Suspense fallback={null}>
        <ForgotPasswordInner />
      </Suspense>
    </AuthShell>
  );
}
