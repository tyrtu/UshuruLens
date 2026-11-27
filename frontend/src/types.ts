/**
 * TypeScript interfaces mirroring the UshuruLens REST API responses.
 *
 * Money values are serialised by the backend as fixed two-decimal **strings** in KES
 * (never floats), so they are typed as `string` throughout.
 */

export type Role = "admin" | "analyst";

export type ReviewStatus = "OPEN" | "IN_REVIEW" | "RESOLVED" | "DISMISSED";
export type ReviewStatusFilter = ReviewStatus | "NONE";
export type Severity = "low" | "medium" | "high";
export type ReviewOutcome =
  | "NEEDS_MORE_INFORMATION"
  | "EXPLANATION_RECORDED"
  | "DATA_ISSUE"
  | "NO_ACTION";

/** Transition names surfaced by `available_transitions` on a flag. */
export type FlagTransition =
  | "start-review"
  | "notes"
  | "outcome"
  | "resolve"
  | "dismiss"
  | "reopen"
  | "assign";

export interface User {
  id: number;
  username: string;
  full_name: string;
  email?: string | null;
  role: Role;
  is_active?: boolean;
  last_login_at?: string | null;
}

export interface UserListItem extends User {
  created_at: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface PageMeta {
  page: number;
  page_size: number;
  total: number;
  pages: number;
}

export interface Paginated<T> {
  items: T[];
  meta: PageMeta;
}

export interface FilterOption {
  value: string;
  label: string;
  count?: number | null;
}

export interface FilterOptions {
  sectors: FilterOption[];
  counties: FilterOption[];
  channels: FilterOption[];
  transaction_statuses: FilterOption[];
  size_categories: FilterOption[];
  business_statuses: FilterOption[];
  severities: FilterOption[];
  flag_statuses: FilterOption[];
  outcomes: FilterOption[];
  review_statuses: FilterOption[];
  rule_codes: FilterOption[];
  dq_codes: FilterOption[];
  audit_actions: FilterOption[];
  sort_fields: string[];
}

export interface Rule {
  code: string;
  title: string;
  description: string;
  rule_version: string;
  thresholds: Record<string, unknown>;
}

export interface Notice {
  disclaimer: string;
  non_affiliation: string;
}

export interface BusinessBrief {
  id: number;
  business_ref: string;
  name: string;
  sector: string | null;
  county: string;
  size_category: string;
  status: string;
}

export interface BusinessListItem {
  id: number;
  business_ref: string;
  name: string;
  sector: string | null;
  county: string;
  size_category: string;
  status: string;
  registered_on: string;
  registration_age_months: number;
  simulated_identifier: string;
  transaction_count: number;
  total_value: string;
  indicator_count: number;
}

export interface BusinessStats {
  transaction_count: number;
  total_value: string;
  average_transaction: string;
  indicator_count: number;
  flagged_transaction_count: number;
  open_indicator_count: number;
  resolved_indicator_count: number;
  data_quality_issue_count: number;
  first_transaction_at?: string | null;
  last_transaction_at?: string | null;
}

export interface BusinessActivityPoint {
  period: string;
  transaction_count: number;
  total_value: string;
}

export interface BusinessDetail {
  business: BusinessListItem;
  stats: BusinessStats;
  activity: BusinessActivityPoint[];
  recent_transactions: Transaction[];
  indicators: FlagListItem[];
  data_quality: DataQualityBrief[];
  provenance: string;
}

export interface TransactionFlagBrief {
  id: number;
  public_id: string;
  severity: Severity;
  status: ReviewStatus;
  outcome?: ReviewOutcome | null;
  primary_rule_code: string;
  title: string;
  is_current: boolean;
}

export interface Transaction {
  id: number;
  transaction_ref: string;
  external_ref?: string | null;
  occurred_at: string | null;
  amount: string;
  declared_amount?: string | null;
  sector?: string | null;
  payment_channel?: string | null;
  status?: string | null;
  business: BusinessBrief;
  flags: TransactionFlagBrief[];
}

export interface FlagExplanation {
  flag_public_id: string;
  rule_code: string;
  rule_version: string;
  severity: Severity;
  title: string;
  description: string;
  explanation: string;
  matched_values: Record<string, unknown>;
  review_status: ReviewStatus;
}

export interface DataQualityBrief {
  id: number;
  check_code: string;
  check_name: string;
  severity: Severity;
  message: string;
  remediation_hint: string;
}

export interface TransactionDetail {
  transaction: Transaction;
  dataset_label?: string | null;
  provenance: string;
  rule_explanations: FlagExplanation[];
  data_quality: DataQualityBrief[];
}

export interface FlagListItem {
  id: number;
  public_id: string;
  scope: string;
  severity: Severity;
  status: ReviewStatus;
  outcome?: ReviewOutcome | null;
  primary_rule_code: string;
  title: string;
  record_ref: string;
  occurred_at?: string | null;
  amount?: string | null;
  sector?: string | null;
  business_ref?: string | null;
  business_name?: string | null;
  assigned_to_username?: string | null;
  is_current: boolean;
  created_at: string;
}

export interface RuleMatch {
  rule_code: string;
  rule_version: string;
  severity: Severity;
  description: string;
  explanation: string;
  matched_values: Record<string, unknown>;
}

export interface ReviewEvent {
  id: number;
  event_type: string;
  from_status?: ReviewStatus | null;
  to_status?: ReviewStatus | null;
  outcome?: ReviewOutcome | null;
  note?: string | null;
  actor_username: string;
  actor_user_id: number;
  created_at: string;
}

export interface FlagDetail extends FlagListItem {
  explanation: string;
  matched_values: Record<string, unknown>;
  rule_matches: RuleMatch[];
  transaction?: Transaction | null;
  business?: BusinessBrief | null;
  review_events: ReviewEvent[];
  resolved_at?: string | null;
  resolved_by_username?: string | null;
  available_transitions: FlagTransition[];
}

export interface CountItem {
  key: string;
  label: string;
  count: number;
  value?: string | null;
}

export interface DatasetInfo {
  id: number;
  label: string;
  seed: number;
  is_active: boolean;
  counts: Record<string, unknown>;
  created_at: string;
}

export interface AnalysisRun {
  id: number;
  status: string;
  rule_version: string;
  dataset_batch_id: number;
  started_at?: string | null;
  finished_at?: string | null;
  records_scanned: number;
  flags_created: number;
  flags_updated: number;
  dq_findings_created: number;
  notes?: string | null;
  config: Record<string, unknown>;
}

export interface DashboardKpis {
  total_businesses: number;
  total_transactions: number;
  total_value: string;
  flagged_transactions: number;
  flagged_businesses: number;
  flag_rate: number;
  open_review_items: number;
  records_with_dq_issues: number;
}

export interface DashboardSummary {
  dataset?: DatasetInfo | null;
  last_analysis?: AnalysisRun | null;
  generated_at: string;
  filters: {
    date_from?: string | null;
    date_to?: string | null;
    sector?: string | null;
    county?: string | null;
    flag_status?: string | null;
  };
  kpis: DashboardKpis;
  flags_by_rule: CountItem[];
  flags_by_severity: CountItem[];
  review_status: CountItem[];
  sectors: CountItem[];
  flags_by_sector: CountItem[];
  channels: CountItem[];
}

export interface TrendPoint {
  period: string;
  transaction_count: number;
  transaction_value: string;
  flagged_transactions: number;
}

export interface DashboardTrends {
  granularity: string;
  points: TrendPoint[];
}

export interface DQCheckSummary {
  code: string;
  name: string;
  severity: Severity;
  description: string;
  remediation_hint: string;
  finding_count: number;
  affected_records: number;
}

export interface DQDefinition {
  code: string;
  name: string;
  description: string;
  severity: Severity;
  remediation_hint: string;
}

export interface DQFinding {
  id: number;
  check_code: string;
  check_name: string;
  severity: Severity;
  record_ref: string;
  message: string;
  remediation_hint: string;
  transaction_id?: number | null;
  business_id?: number | null;
}

export interface DQSummary {
  records_checked: number;
  records_with_issues: number;
  total_findings: number;
  checks: DQCheckSummary[];
  definitions: DQDefinition[];
}

export interface AuditLogEntry {
  id: number;
  actor_user_id?: number | null;
  actor_username: string;
  action: string;
  target_type?: string | null;
  target_id?: string | null;
  log_metadata: Record<string, unknown>;
  ip_address?: string | null;
  created_at: string;
}

export interface SeedResponse {
  dataset: DatasetInfo;
  analysis?: AnalysisRun | null;
  message: string;
}

export interface ResetResponse {
  message: string;
  removed: Record<string, number>;
}

export interface ImportResponse {
  dataset: DatasetInfo;
  analysis?: AnalysisRun | null;
  message: string;
  warnings: string[];
}
