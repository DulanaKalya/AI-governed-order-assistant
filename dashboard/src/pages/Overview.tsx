import { CircleAlert, CircleCheck, CircleX, RefreshCw, TriangleAlert } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api";
import { OutcomeBar } from "../components/OutcomeBar";
import { formatDateTime, formatLatency, formatPercent, formatTime } from "../format";
import type { Approval, ApprovedModel, MonitoringReport, OperationalState } from "../types";
import { useResource, type Resource } from "../useResource";

type Tone = "good" | "warning" | "critical";

const TONE_ICON = { good: CircleCheck, warning: CircleAlert, critical: CircleX };

function LedgerRow({ label, tone, value, detail }: {
  label: string;
  tone: Tone;
  value: string;
  detail?: ReactNode;
}) {
  const Icon = TONE_ICON[tone];
  return (
    <div className="ledger-row">
      <dt>{label}</dt>
      <dd>
        <span className="ledger-value">
          <Icon aria-hidden size={17} className={`icon-${tone}`} />
          {value}
        </span>
        {detail && <span className="ledger-detail">{detail}</span>}
      </dd>
    </div>
  );
}

function modelRow(model: Resource<ApprovedModel>) {
  if (model.state === "loading") return <LedgerRow label="Production model" tone="warning" value="Checking" />;
  if (model.state === "error") {
    return (
      <LedgerRow
        label="Production model"
        tone="critical"
        value="Inference blocked"
        detail={model.error.message}
      />
    );
  }
  const m = model.data;
  return (
    <LedgerRow
      label="Production model"
      tone="good"
      value={`${m.model_id}, version ${m.version}`}
      detail={`Approved by ${m.approved_by}, ${m.risk_tier ?? "unclassified"} risk, monitoring ${m.monitor_status.replace("_", " ")}`}
    />
  );
}

function KillSwitch({ state, onChanged }: { state: OperationalState; onChanged: () => void }) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const suspend = state.enabled;

  async function apply() {
    setBusy(true);
    setError(null);
    try {
      await api("/ops/kill-switch", { method: "POST", body: { enabled: !suspend } });
      setConfirming(false);
      onChanged();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className={`kill-switch card ${suspend ? "" : "is-suspended"}`} aria-labelledby="kill-switch-title">
      <div>
        <h2 id="kill-switch-title">Emergency stop</h2>
        <p>
          {suspend
            ? "Stops all new model calls, agent actions and approval reviews at once. Requests already in progress are not cancelled."
            : `The agent is suspended. ${state.updated_by} stopped it on ${formatDateTime(state.updated_at)}.`}
        </p>
        {error && <p className="inline-error" role="alert">{error}</p>}
      </div>

      {confirming ? (
        <div className="confirm">
          <span>{suspend ? "Suspend the agent for everyone?" : "Resume the agent for everyone?"}</span>
          <button type="button" className={suspend ? "button-danger" : "button-primary"} onClick={() => void apply()} disabled={busy}>
            {suspend ? "Suspend agent" : "Resume agent"}
          </button>
          <button type="button" className="button-quiet" onClick={() => setConfirming(false)} disabled={busy}>
            Cancel
          </button>
        </div>
      ) : (
        <button type="button" className={suspend ? "button-danger" : "button-primary"} onClick={() => setConfirming(true)}>
          {suspend ? "Suspend agent" : "Resume agent"}
        </button>
      )}
    </section>
  );
}

export function OverviewPage({ onSessionEnded }: { onSessionEnded: () => void }) {
  const [state, reloadState] = useResource<OperationalState>("/ops/status", onSessionEnded);
  const [report, reloadReport] = useResource<MonitoringReport>("/ops/report", onSessionEnded);
  const [model, reloadModel] = useResource<ApprovedModel>("/model/status", onSessionEnded);
  const [pending, reloadPending] = useResource<Approval[]>("/approvals?status=pending", onSessionEnded);
  const [updatedAt, setUpdatedAt] = useState(() => new Date());

  function refresh() {
    void Promise.all([reloadState(), reloadReport(), reloadModel(), reloadPending()]);
    setUpdatedAt(new Date());
  }

  const failure = [state, report, pending].find((r) => r.state === "error");

  return (
    <section>
      <header className="page-header page-header-row">
        <div>
          <h1>Governance overview</h1>
          <p className="page-lede">Live state of the controls around the ShopEase assistant.</p>
        </div>
        <button type="button" className="button-quiet" onClick={refresh}>
          <RefreshCw aria-hidden size={15} /> Refresh
          <span className="muted"> (updated {formatTime(updatedAt)})</span>
        </button>
      </header>

      {failure?.state === "error" && (
        <p className="inline-error" role="alert">{failure.error.message}</p>
      )}

      <div className="overview-grid">
        <dl className="ledger card" aria-label="Control status">
          {state.state === "ready" && (
            <LedgerRow
              label="Agent execution"
              tone={state.data.enabled ? "good" : "critical"}
              value={state.data.enabled ? "Running" : "Suspended"}
              detail={`Last changed by ${state.data.updated_by}, ${formatDateTime(state.data.updated_at)}`}
            />
          )}
          {modelRow(model)}
          {report.state === "ready" && (
            <LedgerRow
              label="Audit log"
              tone={report.data.audit_chain.valid ? "good" : "critical"}
              value={report.data.audit_chain.valid ? "Hash chain intact" : "Tampering detected"}
              detail={`${report.data.audit_chain.total_events} recorded events`}
            />
          )}
          {pending.state === "ready" && (
            <LedgerRow
              label="Human review"
              tone={pending.data.length ? "warning" : "good"}
              value={pending.data.length ? `${pending.data.length} waiting for review` : "Nothing waiting"}
              detail={pending.data.length ? <Link to="/approvals">Review requests</Link> : undefined}
            />
          )}
        </dl>

        {state.state === "ready" && <KillSwitch state={state.data} onChanged={refresh} />}
      </div>

      {report.state === "ready" && (
        <section className="panel card" aria-labelledby="requests-title">
          <header className="panel-header">
            <h2 id="requests-title">Agent requests, last {report.data.window_hours} hours</h2>
            <p className="muted">
              {report.data.agent_requests.total_requests} requests, average{" "}
              {formatLatency(report.data.agent_requests.average_latency_ms)}, failure rate{" "}
              {formatPercent(report.data.agent_requests.failure_rate)}
            </p>
          </header>
          <OutcomeBar summary={report.data.agent_requests} />

          {report.data.alerts.length > 0 && (
            <ul className="alerts">
              {report.data.alerts.map((alert) => (
                <li key={alert.message} className={`alert alert-${alert.severity}`}>
                  <TriangleAlert aria-hidden size={16} />
                  <span>
                    <strong>{alert.severity === "critical" ? "Critical" : "Warning"}:</strong> {alert.message}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </section>
  );
}
