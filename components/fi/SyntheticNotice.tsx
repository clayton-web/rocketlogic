export function SyntheticNotice() {
  return (
    <div
      role="status"
      className="sticky top-14 z-40 border-b border-rl-yellow/30 bg-rl-bg/95 px-4 py-3 text-sm leading-relaxed text-rl-text backdrop-blur md:top-16 md:px-8"
    >
      <p className="mx-auto max-w-[1120px]">
        Synthetic demonstration data only. Rocket Recon verifies proposed
        transactions and cannot approve, release, or execute payments.
        Eligibility for human review is not financial approval. This preview has
        no banking access, financial-record uploads, or payment execution.
      </p>
    </div>
  );
}
