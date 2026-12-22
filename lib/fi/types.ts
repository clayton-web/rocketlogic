export type Eligibility =
  | "ELIGIBLE_FOR_HUMAN_REVIEW"
  | "BLOCKED"
  | "NEEDS_INVESTIGATION"
  | "NO_DISBURSEMENT_REQUIRED";

export type ScenarioSummary = {
  scenario_id: string;
  title: string;
  summary: string;
  theme: string;
  featured: boolean;
};

export type CatalogPayload = {
  synthetic_data: boolean;
  featured: ScenarioSummary[];
  scenarios: ScenarioSummary[];
};

export type Reason = {
  kind?: string;
  plain?: string;
  presentation_note?: string;
  engine_message?: string;
  message?: string;
};

export type OwnerExplanation = {
  eligibility: Eligibility;
  status_label: string;
  status_summary: string;
  headline: string;
  reasons: Reason[];
  failed_control_ids: string[];
  approval_boundary: string;
  eligible_for_human_review: boolean;
  financially_approved: boolean;
};

export type OwnerResult = {
  owner_id: string;
  property_id: string;
  buildium_proposed_amount: string;
  independent_eligible_disbursement: string;
  variance: string;
  eligibility: Eligibility;
  failed_control_ids: string[];
  opening_unrestricted_owner_balance: string;
  verified_settled_owner_receipts: string;
  owner_borne_restricted_carveouts: string;
  independently_calculated_fees_and_gst: string;
  verified_paid_vendor_expenses: string;
  outstanding_unpaid_obligations: string;
  current_period_prior_disbursements: string;
  required_reserve: string;
  explanation: OwnerExplanation;
};

export type VendorBill = {
  bill_id: string;
  owner_id: string;
  vendor_name: string;
  invoice_number: string;
  total: string;
  status: string;
  invoice_doc_present: boolean;
};

export type RestrictedLiability = {
  liability_id: string;
  owner_id: string;
  liability_type: string;
  closing_amount: string;
};

export type DownloadItem = {
  name: string;
  label: string;
  href: string;
};

export type DemoRun = {
  run_id: string;
  scenario_id: string;
  scenario: ScenarioSummary;
  synthetic_data: boolean;
  approval_boundary: string;
  headline: string;
  verification_cutoff_date: string;
  period_start: string;
  period_end: string;
  eligibility_counts: Record<string, number>;
  owners: OwnerResult[];
  three_way_reconciliation: Record<
    string,
    {
      leg1_adjusted_bank: string;
      leg2_register: string;
      leg3_principal_sum: string;
      legs_agree: boolean;
      recomputation: { recomputed_sum: string };
    }
  >;
  pooled_available_funds: Record<
    string,
    {
      available_balance: string;
      distributable_available: string;
      restricted_deposits_held: string;
      unidentified_suspense_held: string;
      approved_unpaid_vendor_bills: string;
      proposed_owner_draws: string;
      pooled_available_surplus: string;
      ok: boolean;
    }
  >;
  banking_status: Record<
    string,
    {
      closing_balance: string;
      available_balance: string;
      generated_at?: string;
      freshness_ok: boolean;
      cutoff_ok: boolean;
    }
  >;
  stage_a_failures: Array<Reason & { control_id?: string; plain?: string; message?: string }>;
  evidence: {
    vendor_bills: VendorBill[];
    restricted_liabilities: RestrictedLiability[];
  };
  downloads: DownloadItem[];
};

export const ALLOWED_DOWNLOADS = [
  "verification_run_summary.json",
  "owner_verification_results.json",
  "owner_verification_results.csv",
  "verification_report.md",
  "verification_report.html",
  "trace_log.jsonl",
] as const;

export const SCENARIO_ID_RE = /^[A-Za-z0-9][A-Za-z0-9_]{0,80}$/;
export const DOWNLOAD_NAME_RE = /^[A-Za-z0-9._-]{1,80}$/;
