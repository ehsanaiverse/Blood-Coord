import { Link } from "react-router-dom";
import { Navbar } from "@/components/ui/navbar";

const terms = [
  {
    title: "1. Platform Purpose",
    body: "BloodCoord is a voluntary blood-donation coordination platform that connects verified donors with requesters in need. BloodCoord is not a hospital, blood bank, or medical provider.",
  },
  {
    title: "2. Medical & Clinical Screening Disclaimer",
    body: "Eligibility checks on BloodCoord are self-reported indicators only. All blood typing, infectious disease screening, hemoglobin testing, and transfusion procedures must be performed by licensed medical professionals at an accredited hospital or blood bank.",
  },
  {
    title: "3. Voluntary & Non-Commercial Use",
    body: "Blood donation coordinated through BloodCoord must remain strictly voluntary and non-commercial. Buying, selling, or soliciting payment for blood or donor referrals is strictly prohibited and will result in immediate account termination.",
  },
  {
    title: "4. Accurate Information & Respectful Conduct",
    body: "Users agree to provide truthful medical, identity, and hospital details, respond promptly to requests they accept, and communicate respectfully inside in-app chat threads.",
  },
  {
    title: "5. Abuse, Spam & Security",
    body: "Automated scraping, brute-force attempts, harassment, or sending false emergency blood requests are prohibited. We enforce rate limits and reserve the right to suspend accounts that misuse the platform.",
  },
];

export default function TermsPage() {
  return (
    <div className="min-h-[100dvh] bg-bone-50 text-ink-900">
      <Navbar />

      <main className="container-shell pb-20 pt-28 md:pt-32">
        <div className="mx-auto max-w-3xl space-y-8">
          <header className="border-b border-ink-900/10 pb-6">
            <span className="inline-flex items-center gap-2 rounded-full border border-blood-200 bg-blood-50 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-blood-700">
              Platform Terms
            </span>
            <h1 className="mt-4 font-display text-3xl font-bold tracking-tight text-ink-950 sm:text-4xl">
              Terms of Service
            </h1>
            <p className="mt-2 text-sm text-ink-500">
              Last updated: December 2026
            </p>
          </header>

          <div className="space-y-6">
            {terms.map((item) => (
              <section
                key={item.title}
                className="rounded-[14px] border border-ink-900/10 bg-bone-100/50 p-6"
              >
                <h2 className="font-display text-lg font-semibold tracking-tight text-ink-950">
                  {item.title}
                </h2>
                <p className="mt-2 text-sm leading-relaxed text-ink-600">
                  {item.body}
                </p>
              </section>
            ))}
          </div>

          <div className="rounded-[14px] border border-ink-900/10 bg-bone-50 p-6 text-sm text-ink-600">
            Have questions about these terms?{" "}
            <Link to="/contact" className="font-semibold text-blood-700 hover:underline">
              Contact us
            </Link>
            .
          </div>
        </div>
      </main>
    </div>
  );
}
