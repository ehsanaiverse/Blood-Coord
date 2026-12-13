import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "../../components/auth/auth-context";
import { authApi } from "../../lib/auth-client";

export default function VerifyPhonePage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { login } = useAuth();

  const role = (searchParams.get("role") as "donor" | "requester") || "donor";
  const phone = searchParams.get("phone") || "";
  const email = searchParams.get("email") || "";
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("");

  const handleResend = async () => {
    setError("");
    setNotice("");
    try {
      setNotice(await authApi.resendEmailCode(role, phone));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not resend the code.");
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      // Verify the emailed code (uses the shared CSRF-aware fetch helper)
      await authApi.verifyEmailCode(role, phone, code);

      // Auto-login using stored password
      const password = sessionStorage.getItem("bc_signup_password") || "";
      sessionStorage.removeItem("bc_signup_password");
      if (!password) {
        // Email is verified but the password isn't available (e.g. page reload).
        navigate(`/login?role=${role}&created=1`);
        return;
      }

      if (role === "donor") {
        await authApi.loginDonor(phone, password);
      } else {
        await authApi.loginRequester(phone, password);
      }

      login(role);
      navigate(role === "donor" ? "/dashboard/donor" : "/dashboard/requester");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Verification failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-bone-50 flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-white rounded-2xl shadow-ink-100/50 p-8">
        <h1 className="text-2xl font-bold text-ink-900 mb-2">Verify Your Email</h1>
        <p className="text-ink-500 mb-6">
          We sent a 6-digit verification code to {email || "your email"}. Enter it below.
        </p>

        {error && (
          <div className="bg-red-50 text-red-700 p-3 rounded-lg mb-4 text-sm">
            {error}
          </div>
        )}

        {notice && (
          <div className="bg-emerald-50 text-emerald-700 p-3 rounded-lg mb-4 text-sm">
            {notice}
          </div>
        )}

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
          <button
            type="button"
            onClick={handleResend}
            className="w-full mt-3 text-sm font-semibold text-blood-600 hover:underline"
          >
            Resend code
          </button>
        </form>
      </div>
    </div>
  );
}
