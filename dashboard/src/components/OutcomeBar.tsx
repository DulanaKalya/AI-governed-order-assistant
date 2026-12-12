import { CircleAlert, CircleCheck, CircleX } from "lucide-react";
import { useState } from "react";
import type { RequestSummary } from "../types";
import { formatPercent } from "../format";

/**
 * Part-to-whole of agent request outcomes as one stacked bar.
 * Status colours (validated for colour-vision deficiency) always ship with
 * an icon and a label; the counts table doubles as the accessible view.
 */
const OUTCOMES = [
  { key: "successful", label: "Successful", tone: "good", Icon: CircleCheck },
  { key: "security_rejections", label: "Rejected by a control", tone: "warning", Icon: CircleAlert },
  { key: "service_failures", label: "Service failure", tone: "critical", Icon: CircleX },
] as const;

export function OutcomeBar({ summary }: { summary: RequestSummary }) {
  const [hovered, setHovered] = useState<string | null>(null);
  const total = summary.total_requests;

  if (total === 0) {
    return (
      <p className="empty-note">
        No agent requests in this window yet. Ask the assistant something on the Chat page.
      </p>
    );
  }

  return (
    <figure className="outcomes">
      <div className="outcome-bar" role="presentation">
        {OUTCOMES.map(({ key, label, tone }) => {
          const count = summary[key];
          if (count === 0) return null;
          return (
            <div
              key={key}
              className={`outcome-segment tone-${tone}`}
              style={{ flexGrow: count }}
              onMouseEnter={() => setHovered(key)}
              onMouseLeave={() => setHovered(null)}
              title={`${label}: ${count} (${formatPercent(count / total)})`}
            >
              {hovered === key && (
                <span className="outcome-tip" role="tooltip">
                  {label}: {count} of {total} ({formatPercent(count / total)})
                </span>
              )}
            </div>
          );
        })}
      </div>

      <table className="outcome-table">
        <caption className="visually-hidden">Agent request outcomes</caption>
        <tbody>
          {OUTCOMES.map(({ key, label, tone, Icon }) => (
            <tr key={key} className={hovered === key ? "is-hovered" : undefined}>
              <th scope="row">
                <Icon aria-hidden size={16} className={`icon-${tone}`} />
                {label}
              </th>
              <td>{summary[key]}</td>
              <td className="muted">{formatPercent(summary[key] / total)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
