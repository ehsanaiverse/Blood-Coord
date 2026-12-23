import { Suspense, useState } from "react";
import { useNavigate, useSearchParams, Link } from "react-router-dom";
import { authApi } from "@/lib/auth-client";
import { useAuth } from "@/components/auth/auth-context";
import { Button, Field, PasswordInput, TextInput } from "@/components/ui/form";
import { ErrorPopup } from "@/components/ui/error-popup";
import { EMAIL_ERROR_MESSAGE, GMAIL_EMAIL_PATTERN, isGmailEmail } from "@/lib/validation";

type Role = "donor" | "requester";

function LoginFormInner() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { login } = useAuth();

  const initialRole: Role = searchParams.get("role") === "requester" ? "requester" : "donor";
  const created = searchParams.get("created") === "1";
  const verified = searchParams.get("verified") === "1";
  const [role, setRole] = useState<Role>(initialRole);
  const [loading, setLoading] = useState(false);
  const [resendingVerification, setResendingVerification] = useState(false);
  const [submittedEmail, setSubmittedEmail] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setLoading(true);

    const form = new FormData(e.currentTarget);
    const email = String(form.get("email") ?? "").trim().toLowerCase();
    const password = String(form.get("password") ?? "");
    setSubmittedEmail(email);
    if (!password) {
      setError("Please enter your password.");
      setLoading(false);
      return;
    }
    if (!isGmailEmail(email)) {
      setError(EMAIL_ERROR_MESSAGE);
      setLoading(false);
      return;
    }

    try {
      if (role === "donor") {
        await authApi.loginDonor(email, password);
      } else {
        await authApi.loginRequester(email, password);
      }

      login(role);
      navigate(role === "donor" ? "/dashboard/donor" : "/dashboard/requester");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Incorrect email or password.");
    } finally {
      setLoading(false);
    }
  }

  async function handleResendVerification() {
    if (!submittedEmail) return;
    setError(null);
    setResendingVerification(true);
    try {
      await authApi.resendOtp(role, submittedEmail);
      navigate(`/verify-email?role=${role}&email=${encodeURIComponent(submittedEmail)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to resend verification code.");
    } finally {
      setResendingVerification(false);
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <ErrorPopup
        message={error}
        onClose={() => setError(null)}
        action={
          error?.toLowerCase().includes("email verification required") && submittedEmail
            ? {
                label: resendingVerification ? "Sending code..." : "Resend verification code",
                onClick: handleResendVerification,
                disabled: resendingVerification,
              }
            : undefined
        }
      />
      <div className="grid grid-cols-2 gap-1 rounded-full border border-ink-900/10 bg-ink-900/5 p-1">
        {(["donor", "requester"] as Role[]).map((r) => (
          <button
            key={r}
            type="button"
            onClick={() => setRole(r)}
            className={
              "rounded-full px-4 py-2 text-sm font-semibold transition-colors " +
              (role === r ? "bg-bone-50 text-ink-950 shadow-sm" : "text-ink-500 hover:text-ink-800")
            }
          >
            {r === "donor" ? "Donor" : "Requester"}
          </button>
        ))}
      </div>

      {created || verified ? (
        <div className="rounded-xl border border-emerald-600/20 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
          {verified ? "Email verified. Sign in to continue." : "Account created. Sign in to continue."}
        </div>
      ) : null}

      <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-5">
        <Field label="Email address" htmlFor="email">
          <TextInput
            id="email"
            name="email"
            type="email"
            required
            pattern={GMAIL_EMAIL_PATTERN}
            title={EMAIL_ERROR_MESSAGE}
            placeholder="you@gmail.com"
            autoComplete="username"
          />
        </Field>

        <Field label="Password" htmlFor="password">
          <PasswordInput
            id="password"
            name="password"
            required
            autoComplete="current-password"
            placeholder="••••••••"
          />
        </Field>

        <Button type="submit" fullWidth loading={loading}>
          Sign in
        </Button>
      </form>

      <Link
        to={`/forgot-password?role=${role}`}
        className="text-center text-sm font-semibold text-blood-600 hover:underline"
      >
        Forgot password?
      </Link>

      <p className="text-center text-sm text-ink-600">
        New here?{" "}
        <Link
          to={role === "donor" ? "/signup-donor" : "/signup-requester"}
          className="font-semibold text-blood-600 hover:underline"
        >
          Create an account
        </Link>
      </p>
    </div>
  );
}

export function LoginForm() {
  return (
    <Suspense fallback={null}>
      <LoginFormInner />
    </Suspense>
  );
}
