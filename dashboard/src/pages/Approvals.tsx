import { useState } from "react";
import { api, ApiError } from "../api";
import { actionLabel, formatDateTime } from "../format";
import type { Approval, ApprovalStatus, Session } from "../types";
import { useResource } from "../useResource";

const FILTERS: { value: ApprovalStatus | "all"; label: string }[] = [
  { value: "pending", label: "Waiting" },
  { value: "approved_simulated", label: "Approved" },
  { value: "rejected", label: "Rejected" },
  { value: "all", label: "All" },
];

const STATUS_LABELS: Record<ApprovalStatus, string> = {
  pending: "Waiting for review",
  approved_simulated: "Approved (simulated)",
  rejected: "Rejected",
};

export function ApprovalsPage({ session, onSessionEnded }: {
  session: Session;
  onSessionEnded: () => void;
}) {
  const [filter, setFilter] = useState<ApprovalStatus | "all">("pending");
  const path = filter === "all" ? "/approvals" : `/approvals?status=${filter}`;
  const [approvals, reload] = useResource<Approval[]>(path, onSessionEnded);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  async function review(approval: Approval, decision: "approve" | "reject") {
    setBusyId(approval.id);
    setMessage(null);
    try {
      const result = await api<Approval>(`/approvals/${approval.id}/review`, {
        method: "POST",
        body: { decision },
      });
      setMessage({
        tone: "ok",
        text: `${actionLabel(result.action)} request from ${result.requested_by} ${
          decision === "approve" ? "approved. Execution is simulated: nothing was refunded or deleted." : "rejected."
        }`,
      });
      await reload();
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) return onSessionEnded();
      setMessage({ tone: "error", text: error instanceof ApiError ? error.message : String(error) });
    } finally {
      setBusyId(null);
    }
  }

  return (
    <section>
      <header className="page-header">
        <h1>Approvals</h1>
        <p className="page-lede">
          Refunds and data purges never run on the assistant's say-so. They wait here for a
          second administrator; you cannot review a request you made yourself.
        </p>
      </header>

      <div className="segmented" role="group" aria-label="Filter requests">
        {FILTERS.map((f) => (
          <button
            key={f.value}
            type="button"
            aria-pressed={filter === f.value}
            onClick={() => {
              setFilter(f.value);
              setMessage(null);
            }}
          >
            {f.label}
          </button>
        ))}
      </div>

      {message && (
        <p className={message.tone === "ok" ? "inline-success" : "inline-error"} role="status">
          {message.text}
        </p>
      )}

      <section className="panel card">
        {approvals.state === "loading" && <p className="muted">Loading requests</p>}
        {approvals.state === "error" && (
          <p className="inline-error" role="alert">{approvals.error.message}</p>
        )}
        {approvals.state === "ready" && approvals.data.length === 0 && (
          <p className="empty-note">
            {filter === "pending"
              ? "Nothing is waiting for review. New refund and purge requests from the assistant appear here."
              : "No requests match this filter."}
          </p>
        )}
        {approvals.state === "ready" && approvals.data.length > 0 && (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Requested</th>
                  <th scope="col">Action</th>
                  <th scope="col">Requested by</th>
                  <th scope="col">Status</th>
                  <th scope="col"><span className="visually-hidden">Review</span></th>
                </tr>
              </thead>
              <tbody>
                {approvals.data.map((a) => {
                  const own = a.requested_by === session.username;
                  return (
                    <tr key={a.id}>
                      <td>{formatDateTime(a.created_at)}</td>
                      <td>
                        {actionLabel(a.action)}
                        {a.order_id !== null && <span className="cell-sub">Order {a.order_id}</span>}
                      </td>
                      <td>{a.requested_by}{own && <span className="cell-sub">You</span>}</td>
                      <td>
                        {STATUS_LABELS[a.status]}
                        {a.reviewed_by && (
                          <span className="cell-sub">
                            by {a.reviewed_by}, {formatDateTime(a.reviewed_at)}
                          </span>
                        )}
                      </td>
                      <td className="actions-cell">
                        <div className="row-actions">
                        {a.status === "pending" &&
                          (own ? (
                            <span className="muted">Needs another administrator</span>
                          ) : (
                            <>
                              <button
                                type="button"
                                className="button-primary"
                                disabled={busyId === a.id}
                                onClick={() => void review(a, "approve")}
                              >
                                Approve
                              </button>
                              <button
                                type="button"
                                className="button-quiet"
                                disabled={busyId === a.id}
                                onClick={() => void review(a, "reject")}
                              >
                                Reject
                              </button>
                            </>
                          ))}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </section>
  );
}
