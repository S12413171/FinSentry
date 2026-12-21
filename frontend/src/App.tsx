import CustomerPortal from "./areas/customer-portal/CustomerPortal";
import ProtectedComplianceConsole from "./areas/protected-compliance-console/ProtectedComplianceConsole";

export default function App() {
  return (
    <main className="min-h-screen bg-ivory text-ink">
      <header className="border-b border-line">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
          <a className="flex items-center gap-3 no-underline" href="/">
            <span className="grid size-10 place-items-center rounded-full bg-forest text-lg font-semibold text-ivory">
              F
            </span>
            <span>
              <span className="block font-semibold tracking-tight text-forest">
                FinSentry
              </span>
              <span className="block text-xs text-muted">
                Deterministic guardrails
              </span>
            </span>
          </a>
          <span className="rounded-full border border-brass/50 px-3 py-1 text-xs font-medium text-forest">
            Foundation prototype
          </span>
        </div>
      </header>

      <div className="mx-auto grid max-w-6xl gap-12 px-6 py-12 md:grid-cols-[minmax(0,1.3fr)_minmax(250px,0.7fr)] md:py-20">
        <section aria-labelledby="welcome-heading">
          <p className="mb-4 text-sm font-semibold uppercase tracking-[0.16em] text-brass">
            Local-first resolution · Explicit policy boundaries
          </p>
          <h1
            className="max-w-2xl font-serif text-4xl leading-tight tracking-tight text-forest md:text-6xl"
            id="welcome-heading"
          >
            Financial conversations, grounded in deterministic controls.
          </h1>
          <p className="mt-6 max-w-xl text-lg leading-8 text-muted">
            FinSentry is reusable guardrail middleware for BFSI conversational
            systems. This repository is at its foundation stage; no banking
            actions or security decisions are implemented in this prototype.
          </p>
          <div className="mt-10 border-l-2 border-brass pl-5">
            <p className="font-medium text-forest">
              Resolve locally before considering a model
            </p>
            <p className="mt-2 text-sm leading-6 text-muted">
              Verified knowledge, deterministic calculators, clarification,
              then authorized tools. An external LLM is a later, policy-gated
              option, never a source of security verdicts.
            </p>
          </div>
        </section>

        <aside className="self-start border-t border-line pt-5">
          <p className="text-sm font-semibold text-forest">Scaffolded areas</p>
          <div className="mt-5 space-y-5">
            <CustomerPortal />
            <ProtectedComplianceConsole />
          </div>
        </aside>
      </div>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-6 py-5 text-xs text-muted sm:flex-row sm:items-center sm:justify-between">
          <span>FinSentry · Local development prototype</span>
          <span>Synthetic content only · No compliance claim is made</span>
        </div>
      </footer>
    </main>
  );
}
