export type HealthStatus = {
  status: string;
  privacy_mode: boolean;
  mock_mode: boolean;
};

export type SampleCase = {
  id: string;
  title: string;
  subtitle: string;
  lender: string;
  account_mask: string;
  dispute_opened_date: string;
  ref_date: string;
  io_reviewed: boolean;
  expected_stage: "stage_1_day0" | "stage_2_overdue";
  input: string;
};

export type Tradeline = {
  bureau: string;
  lender: string;
  account_mask: string;
  account_type: string;
  status: string;
  balance_inr: number;
  dpd: number;
  guarantor: boolean;
};

export type NocRecord = {
  lender: string;
  account_mask: string;
  status: string;
  balance_inr: number;
  closure_date?: string | null;
  dpd: number;
  guarantor_released: boolean;
};

export type Discrepancy = {
  field: string;
  bureau: string;
  account_mask: string;
  report_value: string;
  noc_value: string;
  severity: "high" | "medium" | "low";
  summary: string;
};

export type BureauStatus = {
  bureau: "CIBIL" | "Experian" | "CRIF High Mark" | "Equifax";
  status: "Mismatch" | "Matched" | "No matching NOC" | "Not uploaded";
  detail: string;
  account_mask: string | null;
};

export type Citation = {
  id: string;
  code: string;
  title: string;
  url: string;
  summary?: string;
};

export type TraceEvent = {
  node: string;
  status: string;
  tier_used: string | null;
  ms: number;
  summary?: string;
  error?: string;
  result?: string;
  interrupt?: InterruptPayload;
};

export type InterruptPayload = {
  case_id: string;
  days_elapsed: number;
  overdue_days: number;
  penalty_inr: number;
  io_reviewed: boolean;
  io_gate_status: string;
  max_consequential_inr: number;
  max_harassment_inr: number;
};

export type LenderContact = {
  name: string;
  category: string;
  nodal_channel: string;
  grievance_url: string;
  pno_email?: string | null;
  matched: boolean;
};

export type BureauContact = {
  name: string;
  full_name: string;
  portal_url: string;
  nodal_email: string;
  pno_email: string;
  io_channel: string;
  matched: boolean;
};

export type ResolvedContacts = {
  lender: LenderContact;
  bureau: BureauContact;
};

export type RunState = {
  run_id?: string;
  case_id?: string;
  stage?: "stage_1_day0" | "stage_2_overdue";
  privacy_mode?: boolean;
  pii_redactions?: Record<string, number>;
  report_tradelines?: Tradeline[];
  noc_records?: NocRecord[];
  discrepancies?: Discrepancy[];
  bureau_matrix?: BureauStatus[];
  dispute_opened_date?: string | null;
  ref_date?: string;
  io_reviewed?: boolean;
  days_elapsed?: number;
  overdue_days?: number;
  penalty_inr?: number;
  admissible_for_rbios?: boolean;
  admissibility_reason?: string;
  io_gate_status?: string;
  consequential_loss_inr?: number;
  loss_note?: string;
  approved?: boolean;
  total_claim_inr?: number;
  resolved_contacts?: ResolvedContacts;
  is_psu_bank?: boolean;
  rti_annexure_md?: string | null;
  dossier_md?: string;
  citations?: Citation[];
  result?: string;
};

export type RunSnapshot = {
  run_id: string;
  events: TraceEvent[];
  state: RunState;
  interrupted: boolean;
};
