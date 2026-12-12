const dateTime = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "short",
});

const time = new Intl.DateTimeFormat(undefined, { timeStyle: "short" });

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "Not recorded";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : dateTime.format(date);
}

export function formatTime(date: Date): string {
  return time.format(date);
}

export function formatPercent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

export function formatLatency(ms: number): string {
  return ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${Math.round(ms)} ms`;
}

const ROLE_LABELS: Record<string, string> = {
  admin: "Administrator",
  "support-rep": "Support representative",
};

export function roleLabel(role: string): string {
  return ROLE_LABELS[role] ?? role;
}

const AGENT_LABELS: Record<string, string> = {
  order_agent: "Order agent",
  billing_agent: "Billing agent",
  admin_agent: "Admin agent",
  unsupported: "Supervisor",
};

export function agentLabel(agent: string): string {
  return AGENT_LABELS[agent] ?? agent;
}

const ACTION_LABELS: Record<string, string> = {
  issue_refund: "Refund",
  purge_customer_data: "Purge customer data",
};

export function actionLabel(action: string): string {
  return ACTION_LABELS[action] ?? action;
}

const PROVIDER_LABELS: Record<string, string> = {
  openai: "OpenAI",
  groq: "Groq",
};

export function providerLabel(provider: string | null | undefined): string {
  if (!provider) return "Unknown provider";
  return PROVIDER_LABELS[provider] ?? provider;
}

export function titleCase(value: string | null | undefined): string {
  if (!value) return "Not recorded";
  const text = value.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}
