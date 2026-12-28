import { Link } from "react-router-dom";
import { CheckCircle, Clock, Drop, ShieldCheck } from "@phosphor-icons/react";
import { Navbar } from "@/components/ui/navbar";

const eligibilityCriteria = [
  { label: "Age", value: "18 – 65 years old" },
  { label: "Minimum Weight", value: "At least 50 kg (110 lbs)" },
  { label: "Donation Interval", value: "120 days between whole-blood donations" },
  { label: "General Health", value: "Feeling well, no active fever or infection" },
];

const compatibilityRows = [
  { recipient: "O-", donors: "O-" },
  { recipient: "O+", donors: "O-, O+" },
  { recipient: "A-", donors: "O-, A-" },
  { recipient: "A+", donors: "O-, O+, A-, A+" },
  { recipient: "B-", donors: "O-, B-" },
  { recipient: "B+", donors: "O-, O+, B-, B+" },
  { recipient: "AB-", donors: "O-, A-, B-, AB-" },
  { recipient: "AB+", donors: "All blood groups (Universal Recipient)" },
];

export default function GuidelinesPage() {
  return (
    <div className="min-h-[100dvh] bg-bone-50 text-ink-900">
      <Navbar />

      <main className="container-shell pb-20 pt-28 md:pt-32">
        <div className="mx-auto max-w-4xl space-y-10">
          <header className="relative overflow-hidden rounded-[2rem] bg-ink-950 px-6 py-10 text-bone-50 md:px-10 md:py-12">
            <div className="pointer-events-none absolute inset-0" aria-hidden="true">
              <div className="absolute inset-0 bg-[radial-gradient(62%_90%_at_85%_15%,rgba(163,42,42,0.36),transparent_70%)]" />
              <div className="grid-dots absolute inset-0 opacity-[0.1] [mask-image:radial-gradient(85%_80%_at_50%_50%,black,transparent)]" />
            </div>
            <div className="relative max-w-2xl">
              <span className="inline-flex items-center gap-2 rounded-full border border-bone-50/15 bg-bone-50/10 px-3.5 py-1.5 text-[11px] font-semibold uppercase tracking-[0.16em] text-bone-200">
                <span className="size-1.5 rounded-full bg-blood-400" aria-hidden="true" />
                Safety &amp; Eligibility
              </span>
              <h1 className="mt-4 font-display text-3xl font-bold tracking-tight text-bone-50 sm:text-4xl">
                Donation Guidelines &amp; Eligibility
              </h1>
              <p className="mt-3 text-sm leading-relaxed text-bone-200/75 sm:text-base">
                Every match on BloodCoord follows standard donor safety intervals and ABO/Rh blood compatibility rules.
              </p>
            </div>
          </header>

          {/* Eligibility Checks */}
          <section className="space-y-4">
            <div className="flex items-center gap-2.5">
              <ShieldCheck size={22} weight="fill" className="text-blood-600" />
              <h2 className="font-display text-xl font-bold tracking-tight text-ink-950">
                Basic Eligibility Checks
              </h2>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              {eligibilityCriteria.map((item) => (
                <div
                  key={item.label}
                  className="flex items-start gap-3 rounded-[14px] border border-ink-900/10 bg-bone-100/60 p-5"
                >
                  <CheckCircle size={20} weight="fill" className="mt-0.5 shrink-0 text-emerald-600" />
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wider text-ink-500">
                      {item.label}
                    </p>
                    <p className="mt-1 text-sm font-semibold text-ink-950">{item.value}</p>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Compatibility Table */}
          <section className="overflow-hidden rounded-[14px] border border-ink-900/10 bg-bone-50">
            <div className="flex items-center gap-2.5 border-b border-ink-900/10 bg-bone-100/60 px-6 py-4">
              <Drop size={18} weight="fill" className="text-blood-600" />
              <h2 className="font-display text-base font-semibold tracking-tight text-ink-950">
                Blood Group Compatibility Chart
              </h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-ink-900/10 text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-400">
                    <th className="px-6 py-3">Recipient Blood Type</th>
                    <th className="px-6 py-3">Compatible Donor Blood Types</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink-900/8">
                  {compatibilityRows.map((row) => (
                    <tr key={row.recipient} className="hover:bg-bone-100/60">
                      <td className="px-6 py-3.5">
                        <span className="inline-flex rounded-full border border-blood-600/20 bg-blood-50 px-2.5 py-0.5 text-xs font-semibold text-blood-700">
                          {row.recipient}
                        </span>
                      </td>
                      <td className="px-6 py-3.5 font-medium text-ink-700">{row.donors}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* Before & After */}
          <section className="grid gap-4 sm:grid-cols-2">
            <div className="rounded-[14px] border border-ink-900/10 bg-bone-100/50 p-6">
              <h3 className="font-display text-base font-semibold text-ink-950">Before Donating</h3>
              <ul className="mt-3 space-y-2 text-sm text-ink-600">
                <li>• Eat a healthy, iron-rich meal 2–3 hours prior.</li>
                <li>• Drink plenty of water and stay well-hydrated.</li>
                <li>• Bring a valid photo ID to the hospital blood bank.</li>
              </ul>
            </div>
            <div className="rounded-[14px] border border-ink-900/10 bg-bone-100/50 p-6">
              <div className="flex items-center gap-2">
                <Clock size={18} weight="fill" className="text-blood-600" />
                <h3 className="font-display text-base font-semibold text-ink-950">After Donating</h3>
              </div>
              <ul className="mt-3 space-y-2 text-sm text-ink-600">
                <li>• Rest for 10–15 minutes and have light refreshments.</li>
                <li>• Avoid heavy lifting or strenuous exercise for 24 hours.</li>
                <li>• Your BloodCoord cooldown automatically updates for 120 days.</li>
              </ul>
            </div>
          </section>

          <div className="flex flex-wrap items-center justify-between gap-4 rounded-[14px] border border-blood-100 bg-blood-50 p-6">
            <div>
              <p className="font-display text-base font-semibold text-ink-950">
                Ready to help save a life?
              </p>
              <p className="mt-0.5 text-sm text-ink-600">
                Register as a verified donor in under two minutes.
              </p>
            </div>
            <Link
              to="/signup-donor"
              className="rounded-full bg-blood-600 px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-blood-500"
            >
              Become a donor
            </Link>
          </div>
        </div>
      </main>
    </div>
  );
}
