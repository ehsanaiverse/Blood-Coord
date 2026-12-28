import { lazy, Suspense, Component, type ReactNode } from "react";
import { Routes, Route, Navigate, useLocation, Outlet } from "react-router-dom";
import { AuthProvider, useAuth } from "../components/auth/auth-context";
import { ChatWebSocketProvider } from "../components/chat/ws-context";
import { HealthPoller } from "../components/ui/health-poller";
import { Footer } from "../components/sections/footer";

import { NotFoundPage } from "./components/not-found-page";

const LandingPage = lazy(() => import("./pages/landing-page"));
const LoginPage = lazy(() => import("./pages/login-page"));
const SignupPage = lazy(() => import("./pages/signup-page"));
const ForgotPasswordPage = lazy(() => import("./pages/forgot-password-page"));
const DonorDashboardPage = lazy(() => import("./pages/donor-dashboard-page"));
const DonorProfilePage = lazy(() => import("./pages/donor-profile-page"));
const DonorRequestsPage = lazy(() => import("./pages/donor-requests-page"));
const DonorNotificationsPage = lazy(() => import("./pages/donor-notifications-page"));
const DonorHistoryPage = lazy(() => import("./pages/donor-history-page"));
const DonorChatsPage = lazy(() => import("./pages/donor-chats-page"));
const RequesterDashboardPage = lazy(() => import("./pages/requester-dashboard-page"));
const RequesterProfilePage = lazy(() => import("./pages/requester-profile-page"));
const RequesterRequestsPage = lazy(() => import("./pages/requester-requests-page"));
const RequesterChatsPage = lazy(() => import("./pages/requester-chats-page"));
const VerifyEmailPage = lazy(() => import("./pages/verify-email-page"));
const ChatPage = lazy(() => import("./pages/chat-page"));
const ContactPage = lazy(() => import("./pages/contact-page"));
const PrivacyPage = lazy(() => import("./pages/privacy-page"));
const TermsPage = lazy(() => import("./pages/terms-page"));
const GuidelinesPage = lazy(() => import("./pages/guidelines-page"));

function ProtectedRoute({ allowedRole }: { allowedRole: "donor" | "requester" }) {
  const { role, loading } = useAuth();

  if (loading) return null;

  if (!role) {
    return <Navigate to="/login" replace />;
  }

  if (role !== allowedRole) {
    return <Navigate to={role === "requester" ? "/dashboard/requester" : "/dashboard/donor"} replace />;
  }

  return <Outlet />;
}

function AuthRequired({ children }: { children: ReactNode }) {
  const { role, loading } = useAuth();
  if (loading) return null;
  if (!role) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function PageLoader() {
  return (
    <div className="flex min-h-[100dvh] items-center justify-center">
      <div className="h-8 w-8 animate-spin rounded-full border-2 border-ink-900/15 border-t-blood-600" />
    </div>
  );
}

class ErrorBoundary extends Component<{ children: ReactNode }, { hasError: boolean }> {
  state = { hasError: false };

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error: Error, errorInfo: React.ErrorInfo) {
    console.error("React error boundary:", error, errorInfo);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-[100dvh] flex-col items-center justify-center gap-4 text-center">
          <p className="text-lg font-medium text-ink-900">Something went wrong.</p>
          <button
            onClick={() => {
              this.setState({ hasError: false });
              window.location.href = "/";
            }}
            className="rounded-lg bg-blood-600 px-4 py-2 text-sm font-medium text-white hover:bg-blood-700"
          >
            Go to Home
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

function DashboardRedirect() {
  const { role, loading } = useAuth();
  if (loading) return <PageLoader />;
  if (role === "requester") {
    return <Navigate to="/dashboard/requester" replace />;
  }
  return <Navigate to="/dashboard/donor" replace />;
}

const HIDE_FOOTER_PATHS = ["/chat", "/login", "/signup", "/verify-email", "/forgot-password", "/dashboard"];

export function App() {
  const { pathname } = useLocation();
  const showFooter = !HIDE_FOOTER_PATHS.some((p) => pathname.startsWith(p));

  return (
    <AuthProvider>
      <ChatWebSocketProvider>
      <ErrorBoundary>
        <Suspense fallback={<PageLoader />}>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/contact" element={<ContactPage />} />
            <Route path="/privacy" element={<PrivacyPage />} />
            <Route path="/terms" element={<TermsPage />} />
            <Route path="/guidelines" element={<GuidelinesPage />} />

            <Route path="/login" element={<LoginPage />} />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/signup" element={<SignupPage />} />
            <Route path="/signup-donor" element={<Navigate to="/signup?role=donor" replace />} />
            <Route path="/signup-requester" element={<Navigate to="/signup?role=requester" replace />} />
            <Route path="/verify-email" element={<VerifyEmailPage />} />

            <Route path="/dashboard" element={<DashboardRedirect />} />
            <Route path="/dashboard/donor" element={<ProtectedRoute allowedRole="donor" />}>
              <Route index element={<DonorDashboardPage />} />
              <Route path="profile" element={<DonorProfilePage />} />
              <Route path="requests" element={<DonorRequestsPage />} />
              <Route path="notifications" element={<DonorNotificationsPage />} />
              <Route path="history" element={<DonorHistoryPage />} />
              <Route path="chats" element={<DonorChatsPage />} />
            </Route>
            <Route path="/dashboard/requester" element={<ProtectedRoute allowedRole="requester" />}>
              <Route index element={<RequesterDashboardPage />} />
              <Route path="profile" element={<RequesterProfilePage />} />
              <Route path="requests" element={<RequesterRequestsPage />} />
              <Route path="chats" element={<RequesterChatsPage />} />
            </Route>

            <Route path="/chat/:chatId" element={
              <AuthRequired><ChatPage /></AuthRequired>
            } />

            <Route path="*" element={<NotFoundPage />} />
          </Routes>
          {showFooter && <Footer />}
        </Suspense>
      </ErrorBoundary>
      <HealthPoller />
      </ChatWebSocketProvider>
    </AuthProvider>
  );
}