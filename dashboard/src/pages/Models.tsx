import { formatDateTime, providerLabel, titleCase } from "../format";
import type { ApprovedModel, RegistryVersion } from "../types";
import { useResource } from "../useResource";

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}

export function ModelsPage({ onSessionEnded }: { onSessionEnded: () => void }) {
  const [model] = useResource<ApprovedModel>("/model/status", onSessionEnded);
  const [registry] = useResource<RegistryVersion[]>("/model/registry", onSessionEnded);

  return (
    <section>
      <header className="page-header">
        <h1>Models</h1>
        <p className="page-lede">
          The assistant only uses the single Production version that passed evaluation,
          was approved by a reviewer and has fresh monitoring results. Approval itself
          happens through the evaluation gate (<code>promote_model.py</code>), not here.
        </p>
      </header>

      <section className="panel card" aria-labelledby="production-title">
        <header className="panel-header">
          <h2 id="production-title">In production</h2>
        </header>
        {model.state === "loading" && <p className="muted">Checking the registry</p>}
        {model.state === "error" && (
          <p className="inline-error" role="alert">
            No model can be used right now: {model.error.message}
          </p>
        )}
        {model.state === "ready" && (
          <dl className="field-grid">
            <Field label="Model" value={model.data.model_id} />
            <Field label="Provider" value={providerLabel(model.data.provider)} />
            <Field label="Registry version" value={model.data.version} />
            <Field label="Risk tier" value={titleCase(model.data.risk_tier)} />
            <Field label="Approved by" value={model.data.approved_by} />
            <Field label="Approved" value={formatDateTime(model.data.approved_at)} />
            <Field label="Monitoring" value={titleCase(model.data.monitor_status)} />
            <Field label="Last monitoring check" value={formatDateTime(model.data.monitor_checked_at)} />
            <Field label="Evaluation evidence" value={model.data.evaluation_run_id} />
          </dl>
        )}
      </section>

      <section className="panel card" aria-labelledby="registry-title">
        <header className="panel-header">
          <h2 id="registry-title">Registered versions</h2>
        </header>
        {registry.state === "error" && (
          <p className="inline-error" role="alert">{registry.error.message}</p>
        )}
        {registry.state === "ready" && registry.data.length === 0 && (
          <p className="empty-note">No versions are registered. Run register_model.py to add the candidates.</p>
        )}
        {registry.state === "ready" && registry.data.length > 0 && (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col" className="numeric">Version</th>
                  <th scope="col">Model</th>
                  <th scope="col">Stage</th>
                  <th scope="col">Risk</th>
                  <th scope="col">Approval</th>
                  <th scope="col">Monitoring</th>
                  <th scope="col">Approved</th>
                </tr>
              </thead>
              <tbody>
                {registry.data.map((v) => (
                  <tr key={v.version}>
                    <td className="numeric">{v.version}</td>
                    <td>
                      {v.model_id ?? "Unknown"}
                      <span className="cell-sub">{providerLabel(v.provider)}</span>
                    </td>
                    <td>{v.stage}</td>
                    <td>{titleCase(v.risk_tier)}</td>
                    <td>
                      {titleCase(v.approval_status)}
                      {v.revocation_reason && <span className="cell-sub">{v.revocation_reason}</span>}
                    </td>
                    <td>{v.monitor_status ? titleCase(v.monitor_status) : "Not run"}</td>
                    <td>
                      {v.approved_by ? (
                        <>
                          {v.approved_by}
                          <span className="cell-sub">{formatDateTime(v.approved_at)}</span>
                        </>
                      ) : (
                        "Not approved"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </section>
  );
}
