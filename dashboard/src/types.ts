export type Role = "admin" | "support-rep";

export interface Session {
  username: string;
  role: Role;
}

export interface ModelSummary {
  name: string;
  version: string;
  provider: string;
  model_id: string;
  risk_tier: string | null;
}

export interface ApprovedModel extends ModelSummary {
  stage: string;
  approval_status: string;
  approved_by: string;
  approved_at: string | null;
  monitor_status: string;
  monitor_checked_at: string | null;
  evaluation_run_id: string;
}

export interface ChatReply {
  agent: string;
  status: string;
  answer: string;
  model: ModelSummary;
  controls: string[];
  data?: Record<string, unknown>;
}

export type ApprovalStatus = "pending" | "approved_simulated" | "rejected";

export interface Approval {
  id: string;
  action: "issue_refund" | "purge_customer_data";
  order_id: number | null;
  requested_by: string;
  reviewed_by: string | null;
  status: ApprovalStatus;
  created_at: string;
  reviewed_at: string | null;
}

export interface OperationalState {
  enabled: boolean;
  updated_by: string;
  updated_at: string;
}

export interface RequestSummary {
  total_requests: number;
  successful: number;
  security_rejections: number;
  service_failures: number;
  failure_rate: number;
  rejection_rate: number;
  average_latency_ms: number;
}

export interface MonitoringReport {
  generated_at: string;
  window_hours: number;
  agent_requests: RequestSummary;
  all_governed_requests: RequestSummary;
  audit_chain: { valid: boolean; total_events: number };
  agent_status: "enabled" | "suspended" | "unknown";
  status: "operational" | "alert";
  alerts: { severity: string; message: string }[];
}

export interface RegistryVersion {
  version: string;
  stage: string;
  status: string;
  provider: string | null;
  model_id: string | null;
  risk_tier: string | null;
  approval_status: string | null;
  approved_by: string | null;
  approved_at: string | null;
  monitor_status: string | null;
  monitor_checked_at: string | null;
  revocation_reason: string | null;
}
