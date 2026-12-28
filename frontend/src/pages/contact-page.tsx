import { useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle, EnvelopeSimple, MapPin, PaperPlaneRight, ShieldCheck } from "@phosphor-icons/react";
import { Navbar } from "@/components/ui/navbar";

export default function ContactPage() {
  const [submitted, setSubmitted] = useState(false);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [topic, setTopic] = useState("General inquiry");
  const [message, setMessage] = useState("");

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim() || !email.trim() || !message.trim()) return;
    setSubmitted(true);
  }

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
                Contact &amp; Support
              </span>
              <h1 className="mt-4 font-display text-3xl font-bold tracking-tight text-bone-50 sm:text-4xl">
                Get in touch with BloodCoord
              </h1>
              <p className="mt-3 text-sm leading-relaxed text-bone-200/75 sm:text-base">
                Questions about donor verification, hospital coordination, or account privacy? Reach out and our team will respond promptly.
              </p>
            </div>
          </header>

          <div className="grid gap-8 lg:grid-cols-[19rem_minmax(0,1fr)]">
            <aside className="space-y-4">
              <div className="rounded-[14px] border border-ink-900/10 bg-bone-100/70 p-5">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-blood-50 text-blood-600">
                  <EnvelopeSimple size={20} weight="fill" />
                </span>
                <h2 className="mt-3 font-display text-sm font-semibold text-ink-950">Email Support</h2>
                <p className="mt-1 text-xs leading-relaxed text-ink-500">
                  For account help, hospital onboarding, or feedback.
                </p>
                <a
                  href="mailto:mouzanraza.web.expert@gmail.com"
                  className="mt-2.5 inline-block break-all text-xs font-semibold text-blood-700 hover:underline"
                >
                  mouzanraza.web.expert@gmail.com
                </a>
              </div>

              <div className="rounded-[14px] border border-ink-900/10 bg-bone-100/70 p-5">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-bone-50 text-ink-800">
                  <ShieldCheck size={20} weight="fill" />
                </span>
                <h2 className="mt-3 font-display text-sm font-semibold text-ink-950">Emergency Note</h2>
                <p className="mt-1 text-xs leading-relaxed text-ink-500">
                  BloodCoord connects donors and requesters, but in life-threatening emergencies always contact your nearest hospital blood bank or emergency services immediately.
                </p>
              </div>

              <div className="rounded-[14px] border border-ink-900/10 bg-bone-100/70 p-5">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-bone-50 text-ink-800">
                  <MapPin size={20} weight="fill" />
                </span>
                <h2 className="mt-3 font-display text-sm font-semibold text-ink-950">Quick Links</h2>
                <div className="mt-2 flex flex-col gap-1.5 text-xs font-medium text-ink-600">
                  <Link to="/guidelines" className="hover:text-blood-700">Donation Guidelines &amp; Eligibility</Link>
                  <Link to="/privacy" className="hover:text-blood-700">Privacy Policy</Link>
                  <Link to="/terms" className="hover:text-blood-700">Terms of Service</Link>
                </div>
              </div>
            </aside>

            <section className="rounded-[14px] border border-ink-900/10 bg-bone-50 p-6 sm:p-8">
              {submitted ? (
                <div className="flex flex-col items-center justify-center py-10 text-center">
                  <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
                    <CheckCircle size={30} weight="fill" />
                  </span>
                  <h2 className="mt-4 font-display text-xl font-semibold text-ink-950">
                    Message received
                  </h2>
                  <p className="mt-2 max-w-sm text-sm leading-relaxed text-ink-600">
                    Thank you, {name}. We have noted your inquiry regarding{" "}
                    <span className="font-medium text-ink-900">{topic}</span> and will reply to{" "}
                    <span className="font-medium text-ink-900">{email}</span>.
                  </p>
                  <button
                    type="button"
                    onClick={() => {
                      setSubmitted(false);
                      setMessage("");
                    }}
                    className="mt-6 rounded-full border border-ink-900/15 px-5 py-2.5 text-xs font-semibold text-ink-800 transition-colors hover:bg-bone-100"
                  >
                    Send another message
                  </button>
                </div>
              ) : (
                <form onSubmit={handleSubmit} className="space-y-5">
                  <div>
                    <h2 className="font-display text-xl font-semibold tracking-tight text-ink-950">
                      Send us a message
                    </h2>
                    <p className="mt-1 text-sm text-ink-500">
                      Fill out the form below and we will get back to you.
                    </p>
                  </div>

                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <label htmlFor="contact-name" className="text-xs font-semibold uppercase tracking-wider text-ink-500">
                        Your Name
                      </label>
                      <input
                        id="contact-name"
                        type="text"
                        required
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        placeholder="Ayesha Khan"
                        className="mt-1.5 w-full rounded-[10px] border border-ink-900/12 bg-bone-100/60 px-4 py-2.5 text-sm text-ink-900 outline-none focus:border-blood-600 focus:bg-bone-50"
                      />
                    </div>
                    <div>
                      <label htmlFor="contact-email" className="text-xs font-semibold uppercase tracking-wider text-ink-500">
                        Email Address
                      </label>
                      <input
                        id="contact-email"
                        type="email"
                        required
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        placeholder="you@gmail.com"
                        className="mt-1.5 w-full rounded-[10px] border border-ink-900/12 bg-bone-100/60 px-4 py-2.5 text-sm text-ink-900 outline-none focus:border-blood-600 focus:bg-bone-50"
                      />
                    </div>
                  </div>

                  <div>
                    <label htmlFor="contact-topic" className="text-xs font-semibold uppercase tracking-wider text-ink-500">
                      Topic
                    </label>
                    <select
                      id="contact-topic"
                      value={topic}
                      onChange={(e) => setTopic(e.target.value)}
                      className="mt-1.5 w-full rounded-[10px] border border-ink-900/12 bg-bone-100/60 px-4 py-2.5 text-sm text-ink-900 outline-none focus:border-blood-600 focus:bg-bone-50"
                    >
                      <option value="General inquiry">General inquiry</option>
                      <option value="Donor eligibility & account">Donor eligibility &amp; account</option>
                      <option value="Hospital / requester coordination">Hospital / requester coordination</option>
                      <option value="Privacy or data deletion">Privacy or data deletion</option>
                      <option value="Report an issue">Report an issue</option>
                    </select>
                  </div>

                  <div>
                    <label htmlFor="contact-message" className="text-xs font-semibold uppercase tracking-wider text-ink-500">
                      Message
                    </label>
                    <textarea
                      id="contact-message"
                      required
                      rows={5}
                      value={message}
                      onChange={(e) => setMessage(e.target.value)}
                      placeholder="How can we help?"
                      className="mt-1.5 w-full rounded-[10px] border border-ink-900/12 bg-bone-100/60 px-4 py-2.5 text-sm text-ink-900 outline-none focus:border-blood-600 focus:bg-bone-50"
                    />
                  </div>

                  <button
                    type="submit"
                    className="inline-flex items-center gap-2 rounded-full bg-blood-600 px-6 py-3 text-sm font-semibold text-white transition-colors hover:bg-blood-500"
                  >
                    <PaperPlaneRight size={16} weight="fill" />
                    Send Message
                  </button>
                </form>
              )}
            </section>
          </div>
        </div>
      </main>
    </div>
  );
}
