import { Button } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";

const checks = [
  {
    title: "Insufficient client funds",
    body: "A proposed owner disbursement is compared with the cash independently available for that client.",
  },
  {
    title: "Duplicate expenses",
    body: "Repeated vendor invoices and fees already taken, then deducted again, are identified for review.",
  },
  {
    title: "Incorrect management fees",
    body: "Proposed management fees and GST are checked against an independent recalculation.",
  },
  {
    title: "Restricted tenant deposits",
    body: "Tenant deposits and related restricted amounts stay ring-fenced and are not treated as owner income.",
  },
  {
    title: "Missing receipts",
    body: "A vendor expense without supporting invoice evidence can block the related disbursement.",
  },
  {
    title: "Outdated banking evidence",
    body: "Bank evidence that is too old for the verification date prevents the related draws from proceeding.",
  },
];

export function ProductIntroduction() {
  return (
    <>
      <section className="border-b border-rl-border">
        <Container className="py-16 md:py-24">
          <p className="text-sm font-medium tracking-[0.14em] text-rl-text-subtle">
            Rocket Recon
          </p>
          <h1 className="mt-4 max-w-[18ch] text-3xl font-semibold tracking-tight text-rl-text sm:text-4xl md:text-5xl">
            Independent verification of proposed owner disbursements
          </h1>
          <p className="mt-6 max-w-2xl text-base leading-relaxed text-rl-text-muted md:text-lg">
            Rocket Recon is the commercial name of Rocket Financial Integrity. It is
            an independent, software-first bookkeeping verification and financial
            control product for a British Columbia real estate brokerage and
            property management business.
          </p>
          <p className="mt-4 max-w-2xl text-base leading-relaxed text-rl-text-muted">
            The accounting package proposes a disbursement. Rocket Recon
            independently recalculates the amount from bank evidence and the
            books, then shows whether the proposal is ready for a person to
            review. Human authority is retained. Buildium remains the ledger,
            and payments stay manual.
          </p>
          <p className="mt-4 max-w-2xl text-base leading-relaxed text-rl-text-muted">
            The demonstration on this page displays precomputed verification
            results. The validated verification engine was run ahead of time for
            each bundled synthetic scenario, and the page displays those stored
            results. Rocket Recon cannot approve, release, or execute payments.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Button href="#demonstration">Open the demonstration</Button>
            <Button href="#how-it-works" variant="secondary">
              How verification works
            </Button>
          </div>
        </Container>
      </section>

      <section id="how-it-works" className="scroll-mt-20 border-b border-rl-border">
        <Container className="py-16 md:py-20">
          <h2 className="text-sm font-medium tracking-[0.14em] text-rl-text-subtle">
            What Rocket Recon checks
          </h2>
          <p className="mt-4 max-w-2xl text-base leading-relaxed text-rl-text-muted">
            Rocket Recon performs three-way trust reconciliation of the bank, the
            trust register, and client balances. It then compares each proposed
            owner disbursement with an independent calculation and the supporting
            evidence.
          </p>
          <div className="mt-10 grid gap-4 md:grid-cols-2">
            {checks.map((item) => (
              <article
                key={item.title}
                className="rounded-2xl border border-rl-border bg-rl-surface p-6"
              >
                <h3 className="text-lg font-semibold tracking-tight text-rl-text">
                  {item.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-rl-text-muted">
                  {item.body}
                </p>
              </article>
            ))}
          </div>
        </Container>
      </section>

      <section className="border-b border-rl-border">
        <Container className="py-16 md:py-20">
          <h2 className="text-sm font-medium uppercase tracking-[0.14em] text-rl-text-subtle">
            Control boundary
          </h2>
          <div className="mt-8 grid gap-4 md:grid-cols-3">
            <article className="rounded-2xl border border-rl-border bg-rl-surface p-6">
              <h3 className="text-lg font-semibold text-rl-text">
                Verification, not payment
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-rl-text-muted">
                Rocket Recon verifies proposed transactions. It cannot approve,
                release, or execute payments. A result of ready for human review
                is not financial approval.
              </p>
            </article>
            <article className="rounded-2xl border border-rl-border bg-rl-surface p-6">
              <h3 className="text-lg font-semibold text-rl-text">
                Buildium remains the ledger
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-rl-text-muted">
                Buildium remains the system of record. Rocket Recon does not replace
                the ledger, and this preview is not connected to live Buildium
                or banking systems.
              </p>
            </article>
            <article className="rounded-2xl border border-rl-border bg-rl-surface p-6">
              <h3 className="text-lg font-semibold text-rl-text">
                Isolated demonstration
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-rl-text-muted">
                The public demonstration displays precomputed results for bundled
                synthetic scenarios only. The validated engine was run ahead of
                time, and this page shows those stored results. It has no
                banking access, no financial-record uploads, and no connection
                to Rocket Core or live financial systems.
              </p>
            </article>
          </div>
        </Container>
      </section>
    </>
  );
}
