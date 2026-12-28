import { Link } from "react-router-dom";
import { Navbar } from "@/components/ui/navbar";

const sections = [
  {
    title: "1. Information We Collect",
    body: "When you register as a donor or requester on BloodCoord, we collect only the information needed to coordinate safe blood donations: your name, verified Gmail address, city/area location, and—for donors—age, gender, blood group, weight, health status, and donation history.",
  },
  {
    title: "2. How We Use Your Information",
    body: "Your profile details are used strictly to match compatible and eligible donors with active blood requests, send email verification and security codes, deliver in-app notifications, and maintain accurate donation cooldown records (120 days between donations).",
  },
  {
    title: "3. Private In-App Communication",
    body: "BloodCoord uses private, authenticated in-app chat threads so donors and requesters can coordinate hospital visits without publicly exposing personal contact numbers or email addresses.",
  },
  {
    title: "4. Security & Authentication",
    body: "Sessions are protected using short-lived HTTP-only cookies, CSRF double-submit tokens, password hashing (bcrypt), and rate limiting on login and verification endpoints. We never sell, rent, or share your personal health or contact data with third-party advertisers.",
  },
  {
    title: "5. Data Retention & Account Deletion",
    body: "You can update your availability or profile details at any time from your dashboard. You may also permanently delete your account from your Profile page using email OTP confirmation, which removes your personal profile and session access.",
  },
];

export default function PrivacyPage() {
  return (
    <div className="min-h-[100dvh] bg-bone-50 text-ink-900">
      <Navbar />

      <main className="container-shell pb-20 pt-28 md:pt-32">
        <div className="mx-auto max-w-3xl space-y-8">
          <header className="border-b border-ink-900/10 pb-6">
            <span className="inline-flex items-center gap-2 rounded-full border border-blood-200 bg-blood-50 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-blood-700">
              Legal &amp; Privacy
            </span>
            <h1 className="mt-4 font-display text-3xl font-bold tracking-tight text-ink-950 sm:text-4xl">
              Privacy Policy
            </h1>
            <p className="mt-2 text-sm text-ink-500">
              Last updated: December 2026
            </p>
          </header>

          <div className="space-y-6">
            {sections.map((section) => (
              <section
                key={section.title}
                className="rounded-[14px] border border-ink-900/10 bg-bone-100/50 p-6"
              >
                <h2 className="font-display text-lg font-semibold tracking-tight text-ink-950">
                  {section.title}
                </h2>
                <p className="mt-2 text-sm leading-relaxed text-ink-600">
                  {section.body}
                </p>
              </section>
            ))}
          </div>

          <div className="rounded-[14px] border border-ink-900/10 bg-bone-50 p-6 text-sm text-ink-600">
            Questions about this policy?{" "}
            <Link to="/contact" className="font-semibold text-blood-700 hover:underline">
              Contact our team
            </Link>
            .
          </div>
        </div>
      </main>
    </div>
  );
}
