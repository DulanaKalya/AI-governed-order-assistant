import { Check, X } from "lucide-react";

/**
 * The governance checks a request moves through, in evaluation order.
 * Branch-specific checks (data masking or human approval) only appear when
 * the agent reports that they ran.
 */
const PIPELINE = [
  "identity",
  "guardrails_input",
  "kill_switch",
  "model_approval",
  "model_policy",
  "route_policy",
  "tool_policy",
  "runtime",
  "data_masking",
  "human_approval",
  "guardrails_output",
] as const;

const BRANCH_ONLY = new Set(["data_masking", "human_approval"]);

const LABELS: Record<string, string> = {
  identity: "Identity",
  guardrails_input: "Input check",
  kill_switch: "Kill switch",
  model_approval: "Model approval",
  model_policy: "Model access",
  model_inference: "Model call",
  route_policy: "Agent access",
  tool_policy: "Tool access",
  runtime: "Runtime limits",
  data_masking: "PII masking",
  human_approval: "Human review",
  guardrails_output: "Output check",
};

type StepState = "passed" | "blocked" | "skipped";
type Step = { control: string; state: StepState };

const STATE_TEXT: Record<StepState, string> = {
  passed: "passed",
  blocked: "blocked the request",
  skipped: "not reached",
};

function stepsFor(passed: string[] | undefined, blockedAt: string | null): Step[] {
  if (passed) {
    return passed.map((control) => ({ control, state: "passed" }));
  }

  if (!blockedAt) return [];

  // A model call failure happens right after model access is granted.
  const position =
    blockedAt === "model_inference"
      ? PIPELINE.indexOf("model_policy") + 1
      : PIPELINE.indexOf(blockedAt as (typeof PIPELINE)[number]);

  if (position < 0) return [];

  const generic = (c: string) => !BRANCH_ONLY.has(c) && c !== blockedAt;
  return [
    ...PIPELINE.slice(0, position).filter(generic).map((control) => ({ control, state: "passed" as const })),
    { control: blockedAt, state: "blocked" as const },
    // The rest of the chain the request never reached.
    ...PIPELINE.slice(position).filter(generic).map((control) => ({ control, state: "skipped" as const })),
  ];
}

export function ControlTrail({
  passed,
  blockedAt = null,
}: {
  passed?: string[];
  blockedAt?: string | null;
}) {
  const steps = stepsFor(passed, blockedAt);
  if (steps.length === 0) return null;

  const passedCount = steps.filter((step) => step.state === "passed").length;
  const checks = `${passedCount} ${passedCount === 1 ? "check" : "checks"}`;
  const summary = blockedAt
    ? `Stopped at ${LABELS[blockedAt] ?? blockedAt} after ${checks} passed`
    : `Passed ${checks}`;

  return (
    <div className="trail">
      <p className="trail-summary">{summary}</p>
      <div className="chain-scroll">
        <ol className="chain" aria-label={summary}>
          {steps.map((step) => (
            <li key={step.control} className={`chain-step chain-${step.state}`}>
              <span className="chain-node" aria-hidden>
                {step.state === "passed" && <Check size={13} strokeWidth={3} />}
                {step.state === "blocked" && <X size={13} strokeWidth={3} />}
              </span>
              <span className="chain-label">
                {LABELS[step.control] ?? step.control}
                <span className="visually-hidden"> {STATE_TEXT[step.state]}</span>
              </span>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
