"use client";

import { useEffect, useMemo, useState } from "react";
import type {
  CatalogPayload,
  DemoRun,
  OwnerResult,
  Reason,
  ScenarioSummary,
} from "@/lib/fi/types";
import { cn } from "@/lib/utils";

type ViewState = "empty" | "ready" | "loading" | "error" | "results";

function money(value: string | null | undefined) {
  if (value === null || value === undefined || value === "") return "—";
  const text = String(value);
  const negative = text.startsWith("-");
  const raw = negative ? text.slice(1) : text;
  const [whole, frac = "00"] = raw.split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${negative ? "-" : ""}$${grouped}.${frac.padEnd(2, "0")}`;
}

function statusClass(eligibility: string) {
  if (eligibility === "ELIGIBLE_FOR_HUMAN_REVIEW") {
    return "bg-rl-success/12 text-rl-success ring-rl-success/35";
  }
  if (eligibility === "BLOCKED") {
    return "bg-rl-red/12 text-rl-red ring-rl-red/35";
  }
  if (eligibility === "NEEDS_INVESTIGATION") {
    return "bg-rl-yellow/12 text-rl-yellow ring-rl-yellow/35";
  }
  return "bg-rl-surface-soft text-rl-text-muted ring-rl-border";
}

export function DemoApp() {
  const [catalog, setCatalog] = useState<CatalogPayload | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [run, setRun] = useState<DemoRun | null>(null);
  const [ownerId, setOwnerId] = useState<string | null>(null);
  const [view, setView] = useState<ViewState>("empty");
  const [error, setError] = useState<string>("");
  const [errorDetails, setErrorDetails] = useState<string[]>([]);

  useEffect(() => {
    let cancelled = false;
    fetch("/api/fi/scenarios")
      .then(async (response) => {
        if (!response.ok) throw new Error("Could not load scenarios.");
        return (await response.json()) as CatalogPayload;
      })
      .then((payload) => {
        if (!cancelled) setCatalog(payload);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError("Scenarios could not be loaded.");
          setErrorDetails([String(err)]);
          setView("error");
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const selectedMeta = useMemo(
    () => catalog?.scenarios.find((item) => item.scenario_id === selected) ?? null,
    [catalog, selected],
  );

  const featured = catalog?.scenarios.filter((item) => item.featured) ?? [];
  const remaining = catalog?.scenarios.filter((item) => !item.featured) ?? [];
  const selectedOwner = run?.owners.find((row) => row.owner_id === ownerId) ?? null;

  function selectScenario(scenarioId: string) {
    setSelected(scenarioId);
    setOwnerId(null);
    setRun(null);
    setView("ready");
  }

  async function runVerification() {
    if (!selected) return;
    setView("loading");
    try {
      const response = await fetch("/api/fi/verify", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scenario_id: selected }),
      });
      const payload = (await response.json()) as DemoRun & {
        error?: string;
        details?: string[];
      };
      if (!response.ok) {
        setError(payload.error || "Verification failed.");
        setErrorDetails(payload.details || []);
        setView("error");
        return;
      }
      const focus = payload.owners.find(
        (row) =>
          row.eligibility === "BLOCKED" || row.eligibility === "NEEDS_INVESTIGATION",
      );
      setRun(payload);
      setOwnerId(focus ? focus.owner_id : payload.owners[0]?.owner_id ?? null);
      setView("results");
    } catch (err) {
      setError("The demonstration could not be reached.");
      setErrorDetails([String(err)]);
      setView("error");
    }
  }

  return (
    <section id="demonstration" className="scroll-mt-20">
      <div className="mx-auto w-full max-w-[1280px] px-4 py-16 md:px-8 md:py-20">
        <p className="text-sm font-medium uppercase tracking-[0.14em] text-rl-text-subtle">
          RocketFI demonstration
        </p>
        <h2 className="mt-3 text-3xl font-semibold tracking-tight text-rl-text">
          Owner disbursement verification
        </h2>
        <p className="mt-4 max-w-3xl text-base leading-relaxed text-rl-text-muted">
          Select a bundled synthetic scenario and review the stored verification
          result. The validated verification engine was run ahead of time for
          each scenario, and this page displays those precomputed results. It
          does not recalculate draws, approve payments, or connect to live
          systems. RocketFI cannot approve, release, or execute payments.
        </p>

        <ol className="mt-6 grid gap-3 text-sm text-rl-text-muted md:grid-cols-3">
          <li className="rounded-xl border border-rl-border bg-rl-surface px-4 py-3">
            1. Select a synthetic scenario
          </li>
          <li className="rounded-xl border border-rl-border bg-rl-surface px-4 py-3">
            2. Show the precomputed result
          </li>
          <li className="rounded-xl border border-rl-border bg-rl-surface px-4 py-3">
            3. Review figures, exceptions, and evidence
          </li>
        </ol>

        <div className="mt-10 grid gap-6 lg:grid-cols-[280px_minmax(0,1fr)]">
          <aside className="rounded-2xl border border-rl-border bg-rl-surface p-4">
            <h3 className="text-sm font-semibold text-rl-text">Scenarios</h3>
            <p className="mt-2 text-sm leading-relaxed text-rl-text-muted">
              Representative cases for accounting staff, brokerage management,
              and prospective clients.
            </p>
            <div className="mt-4 flex flex-col gap-2">
              {featured.map((item) => (
                <ScenarioButton
                  key={item.scenario_id}
                  item={item}
                  active={item.scenario_id === selected}
                  onSelect={selectScenario}
                />
              ))}
            </div>
            <details className="mt-4">
              <summary className="cursor-pointer text-sm text-rl-text-muted">
                All synthetic scenarios
              </summary>
              <div className="mt-3 flex flex-col gap-2">
                {remaining.map((item) => (
                  <ScenarioButton
                    key={item.scenario_id}
                    item={item}
                    active={item.scenario_id === selected}
                    onSelect={selectScenario}
                  />
                ))}
              </div>
            </details>
          </aside>

          <div className="min-w-0">
            {view === "empty" ? (
              <Panel>
                <h3 className="text-xl font-semibold text-rl-text">
                  Select a scenario to begin
                </h3>
                <p className="mt-3 text-sm leading-relaxed text-rl-text-muted">
                  Each case was verified ahead of time by the validated engine.
                  This page displays those stored results. It does not
                  recalculate draws, approve payments, or connect to live
                  systems.
                </p>
                <ul className="mt-4 list-disc space-y-2 pl-5 text-sm text-rl-text-muted">
                  <li>Proposed amount versus independently calculated disbursement</li>
                  <li>Three-way reconciliation of bank, register, and client balances</li>
                  <li>
                    Bank balances, with restricted tenant funds shown separately
                    and not treated as distributable
                  </li>
                  <li>Plain-language reasons when a disbursement is blocked or needs investigation</li>
                </ul>
              </Panel>
            ) : null}

            {view === "ready" && selectedMeta ? (
              <Panel>
                <p className="text-xs uppercase tracking-[0.14em] text-rl-text-subtle">
                  {selectedMeta.scenario_id}
                </p>
                <h3 className="mt-2 text-xl font-semibold text-rl-text">
                  {selectedMeta.title}
                </h3>
                <p className="mt-3 text-sm leading-relaxed text-rl-text-muted">
                  {selectedMeta.summary}
                </p>
                <div className="mt-6 flex flex-wrap items-center gap-4">
                  <button
                    type="button"
                    onClick={runVerification}
                    className="inline-flex min-h-11 items-center justify-center rounded-full bg-rl-red px-6 text-sm font-semibold text-white transition-colors hover:bg-rl-red-hover"
                  >
                    Show precomputed result
                  </button>
                  <span className="text-sm text-rl-text-muted">
                    The validated verification engine was run ahead of time for
                    this bundled synthetic scenario. This page displays that
                    stored result. It cannot approve, release, or execute
                    payments.
                  </span>
                </div>
              </Panel>
            ) : null}

            {view === "loading" ? (
              <Panel>
                <h3 className="text-xl font-semibold text-rl-text">
                  Loading the stored verification result…
                </h3>
                <p className="mt-3 text-sm text-rl-text-muted">
                  The validated verification engine was run ahead of time for
                  this synthetic scenario. The page is displaying that stored
                  result.
                </p>
              </Panel>
            ) : null}

            {view === "error" ? (
              <Panel>
                <h3 className="text-xl font-semibold text-rl-text">
                  Verification could not be completed
                </h3>
                <p className="mt-3 text-sm text-rl-text-muted">{error}</p>
                {errorDetails.length ? (
                  <ul className="mt-3 list-disc pl-5 text-sm text-rl-text-muted">
                    {errorDetails.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                ) : null}
              </Panel>
            ) : null}

            {view === "results" && run ? (
              <Results
                run={run}
                ownerId={ownerId}
                selectedOwner={selectedOwner}
                onSelectOwner={setOwnerId}
              />
            ) : null}
          </div>
        </div>
      </div>
    </section>
  );
}

function ScenarioButton({
  item,
  active,
  onSelect,
}: {
  item: ScenarioSummary;
  active: boolean;
  onSelect: (id: string) => void;
}) {
  return (
    <button
      type="button"
      onClick={() => onSelect(item.scenario_id)}
      className={cn(
        "rounded-xl border px-3 py-3 text-left transition-colors",
        active
          ? "border-rl-blue bg-rl-surface-raised"
          : "border-rl-border bg-rl-bg hover:border-rl-border-strong",
      )}
    >
      <small className="block text-[11px] uppercase tracking-[0.12em] text-rl-text-subtle">
        {item.scenario_id}
      </small>
      <strong className="mt-1 block text-sm text-rl-text">{item.title}</strong>
      <span className="mt-1 block text-xs leading-relaxed text-rl-text-muted">
        {item.summary}
      </span>
    </button>
  );
}

function Results({
  run,
  ownerId,
  selectedOwner,
  onSelectOwner,
}: {
  run: DemoRun;
  ownerId: string | null;
  selectedOwner: OwnerResult | null;
  onSelectOwner: (id: string) => void;
}) {
  const counts = [
    ["ELIGIBLE_FOR_HUMAN_REVIEW", "Ready for human review"],
    ["BLOCKED", "Blocked"],
    ["NEEDS_INVESTIGATION", "Needs investigation"],
    ["NO_DISBURSEMENT_REQUIRED", "No disbursement required"],
  ] as const;

  return (
    <div className="space-y-4">
      <Panel>
        <div className="flex flex-col gap-6 lg:flex-row lg:justify-between">
          <div>
            <p className="text-xs uppercase tracking-[0.14em] text-rl-text-subtle">
              {run.scenario_id}
            </p>
            <h3 className="mt-2 text-2xl font-semibold text-rl-text">
              {run.scenario.title}
            </h3>
            <p className="mt-3 text-sm leading-relaxed text-rl-text-muted">
              {run.headline}
            </p>
            <p className="mt-3 text-sm leading-relaxed text-rl-yellow">
              {run.approval_boundary}
            </p>
          </div>
          <dl className="grid gap-3 text-sm sm:grid-cols-3 lg:grid-cols-1">
            <div>
              <dt className="text-rl-text-subtle">Cutoff</dt>
              <dd className="text-rl-text">{run.verification_cutoff_date}</dd>
            </div>
            <div>
              <dt className="text-rl-text-subtle">Period</dt>
              <dd className="text-rl-text">
                {run.period_start} to {run.period_end}
              </dd>
            </div>
            <div>
              <dt className="text-rl-text-subtle">Run</dt>
              <dd className="font-mono text-rl-text">{run.run_id.slice(0, 8)}</dd>
            </div>
          </dl>
        </div>
      </Panel>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {counts.map(([key, label]) => (
          <div
            key={key}
            className="rounded-2xl border border-rl-border bg-rl-surface px-4 py-4"
          >
            <b className="block text-2xl text-rl-text">
              {run.eligibility_counts[key] || 0}
            </b>
            <span className="text-sm text-rl-text-muted">{label}</span>
          </div>
        ))}
      </div>

      <Panel>
        <h3 className="text-lg font-semibold text-rl-text">
          Consolidated owner disbursements
        </h3>
        <p className="mt-2 text-sm text-rl-text-muted">
          Proposed amounts come from the accounting package. Independent amounts
          come from the verification engine.
        </p>
        <div className="mt-4 overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead className="text-rl-text-subtle">
              <tr>
                <th className="px-3 py-2 font-medium">Owner</th>
                <th className="px-3 py-2 font-medium">Property</th>
                <th className="px-3 py-2 text-right font-medium">Proposed</th>
                <th className="px-3 py-2 text-right font-medium">
                  Independently calculated
                </th>
                <th className="px-3 py-2 text-right font-medium">Difference</th>
                <th className="px-3 py-2 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {run.owners.map((owner) => (
                <tr
                  key={owner.owner_id}
                  onClick={() => onSelectOwner(owner.owner_id)}
                  className={cn(
                    "cursor-pointer border-t border-rl-border",
                    owner.owner_id === ownerId ? "bg-rl-surface-raised" : "",
                  )}
                >
                  <td className="px-3 py-3 text-rl-text">{owner.owner_id}</td>
                  <td className="px-3 py-3 text-rl-text-muted">{owner.property_id}</td>
                  <td className="px-3 py-3 text-right text-rl-text">
                    {money(owner.buildium_proposed_amount)}
                  </td>
                  <td className="px-3 py-3 text-right text-rl-text">
                    {money(owner.independent_eligible_disbursement)}
                  </td>
                  <td className="px-3 py-3 text-right text-rl-text">
                    {money(owner.variance)}
                  </td>
                  <td className="px-3 py-3">
                    <span
                      className={cn(
                        "inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ring-1",
                        statusClass(owner.eligibility),
                      )}
                    >
                      {owner.explanation.status_label}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel>
        <h3 className="text-lg font-semibold text-rl-text">Three-way reconciliation</h3>
        <p className="mt-2 text-sm text-rl-text-muted">
          Leg 1 is the adjusted bank balance. Leg 2 is the trust register. Leg 3
          is the sum of client principal balances.
        </p>
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          {Object.entries(run.three_way_reconciliation).map(([accountId, proof]) => (
            <article
              key={accountId}
              className="rounded-xl border border-rl-border bg-rl-bg p-4"
            >
              <h4 className="font-semibold text-rl-text">{accountId}</h4>
              <KeyValue label="Adjusted bank" value={money(proof.leg1_adjusted_bank)} />
              <KeyValue label="Trust register" value={money(proof.leg2_register)} />
              <KeyValue label="Client principals" value={money(proof.leg3_principal_sum)} />
              <KeyValue
                label="Independently recomputed client balances"
                value={money(proof.recomputation.recomputed_sum)}
              />
              <p className="mt-3 text-xs leading-relaxed text-rl-text-muted">
                This fourth check rebuilds each client balance from the books and
                compares that total with the trust register.
              </p>
              <p className={proof.legs_agree ? "mt-2 text-sm text-rl-success" : "mt-2 text-sm text-rl-red"}>
                {proof.legs_agree ? "Legs agree" : "Legs do not agree"}
              </p>
            </article>
          ))}
        </div>
      </Panel>

      <Panel>
        <h3 className="text-lg font-semibold text-rl-text">
          Bank balances and restricted funds
        </h3>
        <p className="mt-2 text-sm text-rl-text-muted">
          Restricted tenant deposits are not distributable. They stay
          ring-fenced and are not treated as cash that can be paid to an owner.
        </p>
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          {Object.entries(run.pooled_available_funds).map(([accountId, proof]) => (
            <article
              key={accountId}
              className="rounded-xl border border-rl-border bg-rl-bg p-4"
            >
              <h4 className="font-semibold text-rl-text">{accountId}</h4>
              <KeyValue
                label="Reported bank available balance (includes restricted funds)"
                value={money(proof.available_balance)}
              />
              <KeyValue
                label="Bank available balance used in this check (includes restricted funds)"
                value={money(proof.distributable_available)}
              />
              <KeyValue
                label="Restricted deposits held (not distributable)"
                value={money(proof.restricted_deposits_held)}
              />
              <KeyValue
                label="Unidentified suspense"
                value={money(proof.unidentified_suspense_held)}
              />
              <KeyValue
                label="Unpaid bills"
                value={money(proof.approved_unpaid_vendor_bills)}
              />
              <KeyValue
                label="Proposed owner draws"
                value={money(proof.proposed_owner_draws)}
              />
              <KeyValue
                label="Surplus after restricted funds, holds, and proposed draws"
                value={money(proof.pooled_available_surplus)}
              />
              <p className={proof.ok ? "mt-3 text-sm text-rl-success" : "mt-3 text-sm text-rl-red"}>
                {proof.ok
                  ? "After restricted funds are set aside, the remaining cash covers the proposed draws. Restricted deposits are not included in that cash. A client can still be blocked for an owner-level reason."
                  : "After restricted funds are set aside, the remaining cash does not cover the proposed draws."}
              </p>
            </article>
          ))}
        </div>
      </Panel>

      <Panel>
        <h3 className="text-lg font-semibold text-rl-text">Banking evidence</h3>
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          {Object.entries(run.banking_status).map(([accountId, status]) => (
            <article
              key={accountId}
              className="rounded-xl border border-rl-border bg-rl-bg p-4"
            >
              <h4 className="font-semibold text-rl-text">{accountId}</h4>
              <KeyValue label="Closing balance" value={money(status.closing_balance)} />
              <KeyValue
                label="Bank available balance (includes restricted funds)"
                value={money(status.available_balance)}
              />
              <KeyValue label="Export generated" value={status.generated_at || "—"} />
              <KeyValue
                label="Freshness"
                value={status.freshness_ok ? "Current" : "Outdated"}
                tone={status.freshness_ok ? "ok" : "bad"}
              />
              <KeyValue
                label="Reporting cutoff"
                value={status.cutoff_ok ? "Matches cutoff" : "Cutoff mismatch"}
                tone={status.cutoff_ok ? "ok" : "bad"}
              />
            </article>
          ))}
        </div>
      </Panel>

      <Panel>
        <h3 className="text-lg font-semibold text-rl-text">
          Exceptions, missing evidence, and blocked reasons
        </h3>
        <div className="mt-4 space-y-4">
          <Exceptions run={run} />
        </div>
      </Panel>

      <Panel>
        <h3 className="text-lg font-semibold text-rl-text">
          Individual owner verification
        </h3>
        {!selectedOwner ? (
          <p className="mt-3 text-sm text-rl-text-muted">
            Select an owner in the table above to see the independent roll-forward
            and supporting records.
          </p>
        ) : (
          <OwnerDetail run={run} owner={selectedOwner} />
        )}
      </Panel>

      <Panel>
        <h3 className="text-lg font-semibold text-rl-text">
          Download verification reports and audit records
        </h3>
        <p className="mt-2 text-sm text-rl-text-muted">
          These files are the review package written by the verification engine
          for this synthetic scenario.
        </p>
        <ul className="mt-4 space-y-2">
          {run.downloads.map((item) => (
            <li key={item.name}>
              <a
                href={item.href}
                download={item.name}
                className="text-sm text-rl-blue transition-colors hover:text-rl-text"
              >
                {item.label}
              </a>
            </li>
          ))}
        </ul>
      </Panel>
    </div>
  );
}

function Exceptions({ run }: { run: DemoRun }) {
  const ownerBlocks = run.owners.filter(
    (owner) => (owner.explanation.reasons || []).length > 0,
  );
  if (!ownerBlocks.length && !run.stage_a_failures.length) {
    return (
      <p className="text-sm text-rl-text-muted">
        No exceptions, missing evidence, or blocked reasons were returned for
        this run.
      </p>
    );
  }

  return (
    <>
      {ownerBlocks.map((owner) => (
        <div key={owner.owner_id}>
          <h4 className="font-medium text-rl-text">
            {owner.owner_id} · {owner.explanation.status_label}
          </h4>
          <ReasonList reasons={owner.explanation.reasons} />
          <AuditDetails
            reasons={owner.explanation.reasons}
            controlIds={owner.failed_control_ids}
          />
        </div>
      ))}
      {run.stage_a_failures.length ? (
        <div>
          <h4 className="font-medium text-rl-text">Account-level findings</h4>
          {run.stage_a_failures.map((failure, index) => (
            <div
              key={`${failure.control_id ?? "stage"}-${index}`}
              className="mt-2 rounded-lg border border-rl-border bg-rl-bg px-3 py-2 text-sm text-rl-text-muted"
            >
              {failure.plain || failure.message}
            </div>
          ))}
          <AuditDetails
            reasons={run.stage_a_failures}
            controlIds={run.stage_a_failures
              .map((item) => item.control_id)
              .filter((value): value is string => Boolean(value))}
          />
        </div>
      ) : null}
    </>
  );
}

function OwnerDetail({ run, owner }: { run: DemoRun; owner: OwnerResult }) {
  const bills = (run.evidence.vendor_bills || []).filter(
    (row) => row.owner_id === owner.owner_id,
  );
  const liabilities = (run.evidence.restricted_liabilities || []).filter(
    (row) => row.owner_id === owner.owner_id,
  );

  return (
    <div className="mt-4 grid gap-6 lg:grid-cols-2">
      <div>
        <span
          className={cn(
            "inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ring-1",
            statusClass(owner.eligibility),
          )}
        >
          {owner.explanation.status_label}
        </span>
        <p className="mt-3 text-sm leading-relaxed text-rl-text-muted">
          {owner.explanation.status_summary}
        </p>
        <KeyValue
          label="Opening unrestricted balance"
          value={money(owner.opening_unrestricted_owner_balance)}
        />
        <KeyValue
          label="Verified settled receipts"
          value={money(owner.verified_settled_owner_receipts)}
        />
        <KeyValue
          label="Restricted carve-outs"
          value={money(owner.owner_borne_restricted_carveouts)}
        />
        <KeyValue
          label="Independent fees and GST"
          value={money(owner.independently_calculated_fees_and_gst)}
        />
        <KeyValue
          label="Verified paid expenses"
          value={money(owner.verified_paid_vendor_expenses)}
        />
        <KeyValue
          label="Unpaid obligations held back"
          value={money(owner.outstanding_unpaid_obligations)}
        />
        <KeyValue
          label="Prior disbursements"
          value={money(owner.current_period_prior_disbursements)}
        />
        <KeyValue label="Required reserve" value={money(owner.required_reserve)} />
        <KeyValue
          label="Independently calculated disbursement"
          value={money(owner.independent_eligible_disbursement)}
        />
        <KeyValue
          label="Proposed disbursement"
          value={money(owner.buildium_proposed_amount)}
        />
        <KeyValue label="Difference" value={money(owner.variance)} />
      </div>
      <div>
        <h4 className="font-medium text-rl-text">Why this result</h4>
        {owner.explanation.reasons.length ? (
          <ReasonList reasons={owner.explanation.reasons} />
        ) : (
          <p className="mt-2 text-sm text-rl-text-muted">No owner-level exceptions.</p>
        )}
        <AuditDetails
          reasons={owner.explanation.reasons}
          controlIds={owner.failed_control_ids}
        />
        <p className="mt-4 text-sm text-rl-yellow">{owner.explanation.approval_boundary}</p>
        <h4 className="mt-6 font-medium text-rl-text">Supporting vendor bills</h4>
        {bills.length ? (
          bills.map((bill) => (
            <KeyValue
              key={bill.bill_id}
              label={`${bill.bill_id} · ${bill.vendor_name} · ${bill.invoice_number}`}
              value={`${money(bill.total)} · ${bill.status}${bill.invoice_doc_present ? "" : " · invoice missing"}`}
            />
          ))
        ) : (
          <p className="mt-2 text-sm text-rl-text-muted">No vendor bills for this owner.</p>
        )}
        <h4 className="mt-6 font-medium text-rl-text">Restricted liabilities</h4>
        {liabilities.length ? (
          liabilities.map((row) => (
            <KeyValue
              key={row.liability_id}
              label={`${row.liability_id} · ${row.liability_type}`}
              value={money(row.closing_amount)}
            />
          ))
        ) : (
          <p className="mt-2 text-sm text-rl-text-muted">
            No restricted liabilities for this owner.
          </p>
        )}
      </div>
    </div>
  );
}

function ReasonList({ reasons }: { reasons: Reason[] }) {
  return (
    <div className="mt-2 space-y-2">
      {reasons.map((reason, index) => (
        <div
          key={`${reason.plain ?? "reason"}-${index}`}
          className="rounded-lg border border-rl-border bg-rl-bg px-3 py-2 text-sm text-rl-text-muted"
        >
          {reason.plain}
        </div>
      ))}
    </div>
  );
}

function AuditDetails({
  reasons,
  controlIds,
}: {
  reasons: Reason[];
  controlIds: string[];
}) {
  const lines = reasons
    .map((reason) => reason.presentation_note || reason.engine_message || reason.message || "")
    .filter(Boolean);
  const controls = controlIds.filter(Boolean);
  if (!lines.length && !controls.length) return null;
  return (
    <details className="mt-3 text-sm text-rl-text-muted">
      <summary className="cursor-pointer">Audit details</summary>
      {controls.length ? (
        <p className="mt-2">Control references: {controls.join(", ")}</p>
      ) : null}
      {lines.length ? (
        <ul className="mt-2 list-disc pl-5">
          {lines.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      ) : null}
    </details>
  );
}

function KeyValue({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone?: "ok" | "bad";
}) {
  return (
    <div className="mt-2 flex items-start justify-between gap-4 text-sm">
      <span className="text-rl-text-muted">{label}</span>
      <b
        className={cn(
          "text-right font-medium",
          tone === "ok" ? "text-rl-success" : tone === "bad" ? "text-rl-red" : "text-rl-text",
        )}
      >
        {value}
      </b>
    </div>
  );
}

function Panel({ children }: { children: React.ReactNode }) {
  return (
    <section className="rounded-2xl border border-rl-border bg-rl-surface p-5 md:p-6">
      {children}
    </section>
  );
}
