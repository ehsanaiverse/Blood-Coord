import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "../../components/auth/auth-context";
import { ErrorPopup } from "../../components/ui/error-popup";
import { authApi } from "../../lib/auth-client";

export default function VerifyEmailPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { login } = useAuth();

  const role = searchParams.get("role") === "requester" ? "requester" : "donor";
  const email = searchParams.get("email") || "";
  const [code, setCode] = useState("");
  const [missingEmail] = useState(!email);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [resending, setResending] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(120);

  useEffect(() => {
    if (secondsLeft <= 0) return;
    const timer = window.setTimeout(() => setSecondsLeft((seconds) => seconds - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [secondsLeft]);

  async function handleResend() {
    if (missingEmail) return;
    setError("");
    setResending(true);
    try {
      await authApi.resendOtp(role, email);
      setSecondsLeft(120);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to resend code.");
    } finally {
      setResending(false);
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      if (missingEmail) {
        setError("Verification link is missing your email. Please sign in or resend a code.");
        setLoading(false);
        return;
      }
      await authApi.verifyEmail(role, email, code);

      // Auto-login using the password kept from signup in this tab
      const password = sessionStorage.getItem("bc_signup_password");
      sessionStorage.removeItem("bc_signup_password");

      if (password) {
        if (role === "donor") {
          await authApi.loginDonor(email, password);
        } else {
          await authApi.loginRequester(email, password);
        }
        login(role);
        navigate(role === "donor" ? "/dashboard/donor" : "/dashboard/requester");
      } else {
        navigate(`/login?role=${role}&verified=1`);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Verification failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-bone-50 flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-white rounded-2xl shadow-ink-100/50 p-8">
        <h1 className="text-2xl font-bold text-ink-900 mb-2">Verify Email Address</h1>
        <p className="text-ink-500 mb-6">
          Enter the 6-digit verification code sent to {email}
        </p>

        <ErrorPopup message={error} onClose={() => setError("")} />

        <form onSubmit={handleSubmit}>
          <input
            type="text"
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
            placeholder="000000"
            className="w-full text-center text-3xl tracking-[0.5em] font-mono border-2 border-ink-200 rounded-xl p-4 mb-4 focus:border-blood-500 focus:outline-none"
            maxLength={6}
            autoFocus
          />
          <button
            type="submit"
            disabled={loading || code.length !== 6}
            className="w-full bg-blood-600 text-white rounded-xl py-3 font-semibold hover:bg-blood-700 transition disabled:opacity-50"
          >
            {loading ? "Verifying..." : "Verify & Continue"}
          </button>
        </form>
        <div className="mt-4 text-center text-sm text-ink-600">
          <Link
            to={`/login?role=${role}`}
            className="mb-3 block font-semibold text-blood-600 hover:underline"
          >
            Already verified? Sign in
          </Link>
          {missingEmail ? null : secondsLeft > 0 ? (
            <p>Resend code in {Math.floor(secondsLeft / 60)}:{String(secondsLeft % 60).padStart(2, "0")}</p>
          ) : (
            <button
              type="button"
              onClick={handleResend}
              disabled={resending}
              className="font-semibold text-blood-600 hover:underline disabled:opacity-50"
            >
              {resending ? "Sending..." : "Resend code"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
