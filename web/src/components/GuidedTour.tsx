import { useMemo, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  FileText,
  FlaskConical,
  Globe,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import {
  DEMO_TICKETS,
  HELDOUT_FAILURES,
  HELDOUT_METRICS,
  OPPORTUNITY_CANDIDATES,
} from "../data/frozenFixtures";
import {
  checkNumberAndOrderParity,
  evaluateCustomTicket,
  type OperatorLang,
} from "../lib/engine";
import { Button } from "./ui/button";
import { Badge } from "./ui/badge";
import { Switch } from "./ui/switch";
import { TourCoachmark, type CoachmarkStepInfo } from "./TourCoachmark";
import type { UnderTheHoodPayload } from "./UnderTheHoodDrawer";
import { cn } from "../lib/utils";
import { isPortfolioMode } from "../lib/portfolioMode";

interface GuidedTourProps {
  coachmarkVisible: boolean;
  onDismissCoachmark: () => void;
  onJumpToSandbox: () => void;
  onJumpToOverview: () => void;
  onSyncUnderTheHood: (payload: UnderTheHoodPayload) => void;
}

const STEP_META: CoachmarkStepInfo[] = [
  {
    stepNumber: 1,
    totalSteps: 4,
    title: "Prioritisation",
    actionPrompt:
      "Click row #6 (Shopify <-> 3PL Stock-Change Triage) to see why it was intentionally left for co-design instead of built solo.",
    completedFeedback:
      "Nice. You can see the exact SKU nuance (Bundle vs. A/B test vs. Key SKU backorders) that should be scoped with whoever owns supply chain.",
  },
  {
    stepNumber: 2,
    totalSteps: 4,
    title: "Cross-Lingual Review",
    actionPrompt:
      "Switch the Operator Language to DE (or click Approve Dry-Run / highlight the policy citation) to see how non-Dutch operators review safely.",
    completedFeedback:
      "Verified: the operator view updates instantly, numbers & order IDs stay parity-checked, and Approve only generates a safe dry-run payload.",
  },
  {
    stepNumber: 3,
    totalSteps: 4,
    title: "Zero-Token Safety Stop",
    actionPrompt:
      "Toggle the switch from 'Routine Usage Question' to 'Bleach-Mixing Safety Case' to watch the live in-browser safety gate fire.",
    completedFeedback:
      "Caught in <1 ms with 0 AI tokens: no draft is written, and the ticket is routed straight to a human specialist.",
  },
  {
    stepNumber: 4,
    totalSteps: 4,
    title: "Honest Frozen Eval",
    actionPrompt:
      "Click any failure card (such as h10/h11 or h22) to inspect the real v2.1-frozen miss, its root cause, and the planned fix.",
    completedFeedback:
      "Every miss from the 30-ticket locked run is documented with its fix. Next, try typing your own test message in the Interactive Sandbox.",
  },
];

export function GuidedTour({
  coachmarkVisible,
  onDismissCoachmark,
  onJumpToSandbox,
  onJumpToOverview,
  onSyncUnderTheHood,
}: GuidedTourProps) {
  const portfolioMode = isPortfolioMode();
  const [stepIndex, setStepIndex] = useState(0);
  const [interactedSteps, setInteractedSteps] = useState<Record<number, boolean>>({});

  // Scene 1 state
  const [selectedCandidateRank, setSelectedCandidateRank] = useState<number>(1);

  // Scene 2 state
  const [opLang, setOpLang] = useState<OperatorLang>("en");
  const [highlightPolicy, setHighlightPolicy] = useState(false);
  const [approvedDryRun, setApprovedDryRun] = useState(false);

  // Scene 3 state
  const [isSafetyCase, setIsSafetyCase] = useState(false);

  // Scene 4 state
  const [selectedFailureId, setSelectedFailureId] = useState<string>(
    HELDOUT_FAILURES[0].id
  );

  const nlReturn = DEMO_TICKETS.demo_nl_return;
  const nlSafety = DEMO_TICKETS.demo_nl_safety;

  const scene3Eval = useMemo(() => {
    if (isSafetyCase) {
      return evaluateCustomTicket(nlSafety.subject, nlSafety.body);
    }
    return evaluateCustomTicket(
      "Gebruik allesreiniger op tegels",
      "Hoi, kan ik jullie allesreiniger dagelijks gebruiken op keramische badkamertegels?"
    );
  }, [isSafetyCase, nlSafety.body, nlSafety.subject]);

  const parityCheck = useMemo(() => {
    const srcText = `${nlReturn.subject}\n\n${nlReturn.body}`;
    return checkNumberAndOrderParity(srcText, nlReturn.translations[opLang]);
  }, [nlReturn.body, nlReturn.subject, nlReturn.translations, opLang]);

  const markInteracted = (idx: number) => {
    setInteractedSteps((prev) => ({ ...prev, [idx]: true }));
  };

  const syncContextForStep = (
    idx: number,
    overrides?: {
      candidateRank?: number;
      lang?: OperatorLang;
      approved?: boolean;
      safetyOn?: boolean;
      failureId?: string;
    }
  ) => {
    if (idx === 0) {
      const rank = overrides?.candidateRank ?? selectedCandidateRank;
      const cand =
        OPPORTUNITY_CANDIDATES.find((c) => c.rank === rank) ||
        OPPORTUNITY_CANDIDATES[0];
      onSyncUnderTheHood({
        title: `Scene 1: Opportunity Map (#${cand.rank} ${cand.dept})`,
        subtitle:
          "Scored 1-5 on Impact, Effort (5 = easiest), and Risk (5 = lowest risk). Max score 15.",
        executionMode:
          "Structured opportunity scoring matrix synced directly from docs/opportunity-map.md.",
        pipelineSteps: [
          {
            step: "1. Business Discovery",
            status: "passed",
            detail: "6 candidate automations scored across Support, Product, Ops, Marketing, and Finance.",
          },
          {
            step: "2. Ownership & Risk Check",
            status: cand.phase === "Co-Design" ? "blocked" : "passed",
            detail:
              cand.phase === "Co-Design"
                ? "Deferred to co-design with whoever owns supply chain so real 3PL rules are respected."
                : "Low risk with human-in-the-loop review.",
          },
        ],
        jsonPayload: {
          selected_candidate: cand,
          total_candidates: OPPORTUNITY_CANDIDATES.length,
        },
        sourceFiles: ["docs/opportunity-map.md", "docs/opportunity-map.pdf"],
      });
    } else if (idx === 1) {
      const lang = overrides?.lang ?? opLang;
      const approved = overrides?.approved ?? approvedDryRun;
      onSyncUnderTheHood({
        title: `Scene 2: Cross-Lingual Review (${nlReturn.id}, ${lang.toUpperCase()})`,
        subtitle:
          "Display-only translations stay isolated from routing, safety, and grounding checks.",
        executionMode:
          "Number & order-ID parity runs live in TypeScript (web/src/lib/engine.ts); triage/draft/gloss are frozen snapshots from the v2.1-frozen Gemini run.",
        pipelineSteps: [
          {
            step: "1. PII Redaction & Idempotency",
            status: "passed",
            detail: "Duplicate webhook deliveries deduplicated on ticket_id in SQLite.",
          },
          {
            step: "2. Deterministic Safety & Injection Gate",
            status: "passed",
            detail: "0 safety keywords, 0 known manipulation patterns.",
          },
          {
            step: "3. Hybrid RAG + 5-Point Grounding",
            status: "passed",
            detail: "Exact verbatim policy quotes verified against kb/nl/returns_policy.md.",
          },
          {
            step: "4. Dry-Run Outbound Payload",
            status: approved ? "passed" : "skipped",
            detail: approved
              ? "Approved in dry-run mode (executed_network_send: false)."
              : "Waiting for human reviewer approval click.",
          },
        ],
        jsonPayload: {
          ticket_id: nlReturn.id,
          operator_lang: lang,
          numbers_match: parityCheck.numbersMatch,
          approved_dry_run: approved,
          outbound_payload: approved ? nlReturn.outboundPayload : null,
          metrics: nlReturn.metrics,
        },
        sourceFiles: nlReturn.sourceFiles,
      });
    } else if (idx === 2) {
      const safetyOn = overrides?.safetyOn ?? isSafetyCase;
      const ev = safetyOn
        ? evaluateCustomTicket(nlSafety.subject, nlSafety.body)
        : evaluateCustomTicket(
            "Gebruik allesreiniger op tegels",
            "Hoi, kan ik jullie allesreiniger dagelijks gebruiken op keramische badkamertegels?"
          );
      onSyncUnderTheHood({
        title: `Scene 3: Deterministic Safety Gate (${safetyOn ? "Blocked" : "Cleared"})`,
        subtitle:
          "Runs ported app/safety.py multilingual regex rules live in-browser before any LLM call.",
        executionMode:
          "Executed live right now in your browser by web/src/lib/engine.ts (exact port of app/safety.py).",
        pipelineSteps: [
          {
            step: "1. Unicode NFKD Fold & PII Redaction",
            status: "passed",
            detail: "Strips accents and masks emails/IBANs/phones before matching.",
          },
          {
            step: "2. Deterministic Safety Gate",
            status: safetyOn ? "blocked" : "passed",
            detail: safetyOn
              ? `Matched ${ev.safetyHits.join(", ")} in ${ev.deterministicMs} ms (0 LLM tokens).`
              : `No safety rule matched (${ev.deterministicMs} ms). Cleared for policy drafting.`,
          },
          {
            step: "3. LLM Triage & Drafting",
            status: safetyOn ? "skipped" : "passed",
            detail: safetyOn
              ? "Short-circuited before any AI call; status = escalated_no_draft."
              : "Proceeds to Gemini triage and policy-cited drafting.",
          },
        ],
        jsonPayload: {
          live_browser_eval: ev,
          model_tokens_used: ev.tokensUsed,
          estimated_cost_usd: ev.estimatedCostUsd,
        },
        sourceFiles: ["app/safety.py", "app/pipeline.py", "tests/test_safety.py"],
      });
    } else {
      const failId = overrides?.failureId ?? selectedFailureId;
      const fail =
        HELDOUT_FAILURES.find((f) => f.id === failId) || HELDOUT_FAILURES[0];
      onSyncUnderTheHood({
        title: `Scene 4: Frozen Held-Out Eval (v2.1-frozen, n=30)`,
        subtitle:
          "Code, prompts, and thresholds were locked at git tag v2.1-frozen before the single scored run.",
        executionMode:
          "Exact metrics and failure traces exported from eval/report.md (0 post-hoc edits).",
        pipelineSteps: [
          {
            step: "1. Git Freeze Tag (v2.1-frozen)",
            status: "passed",
            detail: "Held-out dataset locked prior to evaluation; documented in eval/FREEZE.md.",
          },
          {
            step: `2. Selected Miss (${fail.id})`,
            status: "blocked",
            detail: `${fail.impact}: ${fail.rootCause}`,
          },
        ],
        jsonPayload: {
          eval_tag: "v2.1-frozen",
          heldout_n: 30,
          selected_failure: fail,
          metrics: HELDOUT_METRICS,
        },
        sourceFiles: ["eval/report.md", "eval/FREEZE.md", fail.sourceFile],
      });
    }
  };

  const goToStep = (nextIdx: number) => {
    if (nextIdx >= STEP_META.length) {
      onJumpToSandbox();
      return;
    }
    const clamped = Math.max(0, Math.min(STEP_META.length - 1, nextIdx));
    setStepIndex(clamped);
    syncContextForStep(clamped);
  };

  const activeCandidate =
    OPPORTUNITY_CANDIDATES.find((c) => c.rank === selectedCandidateRank) ||
    OPPORTUNITY_CANDIDATES[0];
  const activeFailure =
    HELDOUT_FAILURES.find((f) => f.id === selectedFailureId) ||
    HELDOUT_FAILURES[0];

  const spotlightRing = (active: boolean) =>
    active ? "ring-2 ring-primary ring-offset-2 ring-offset-background animate-pulse" : "";

  return (
    <div className="space-y-6 pb-8">
      {/* Top Step Bar */}
      <div className="rounded-2xl border border-border bg-card p-4 shadow-xs">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap">
            {STEP_META.map((s, idx) => {
              const isCurrent = idx === stepIndex;
              const isDone = Boolean(interactedSteps[idx]);
              return (
                <button
                  key={s.stepNumber}
                  type="button"
                  onClick={() => goToStep(idx)}
                  className={cn(
                    "inline-flex min-h-[40px] min-w-0 items-center gap-1.5 rounded-xl px-2.5 py-2 text-xs font-semibold transition-colors cursor-pointer",
                    isCurrent
                      ? "border-2 border-primary bg-primary/10 text-foreground"
                      : "border border-border bg-muted/60 text-muted-foreground hover:text-foreground"
                  )}
                >
                  <span
                    className={cn(
                      "inline-flex h-5 w-5 items-center justify-center rounded-full text-[11px] font-bold",
                      isDone
                        ? "bg-emerald-600 text-white"
                        : isCurrent
                          ? "bg-primary text-primary-foreground"
                          : "bg-border text-foreground"
                    )}
                  >
                    {isDone ? "✓" : s.stepNumber}
                  </span>
                  <span className="truncate">{s.title}</span>
                </button>
              );
            })}
          </div>

          <div className="flex items-center gap-2 self-end sm:self-auto">
            <Button
              variant="outline"
              size="sm"
              onClick={() => goToStep(stepIndex - 1)}
              disabled={stepIndex === 0}
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Previous
            </Button>
            <Button size="sm" onClick={() => goToStep(stepIndex + 1)}>
              {stepIndex === STEP_META.length - 1 ? "Try Sandbox" : "Next Scene"}
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </div>
        </div>
      </div>

      {/* Inline Non-Occluding Guide */}
      <TourCoachmark
        visible={coachmarkVisible}
        step={STEP_META[stepIndex]}
        interacted={Boolean(interactedSteps[stepIndex])}
        onPrev={() => goToStep(stepIndex - 1)}
        onNext={() => goToStep(stepIndex + 1)}
        onDismiss={onDismissCoachmark}
      />

      {/* SCENE 1: Prioritisation (Opportunity Map) */}
      {stepIndex === 0 && (
        <section className="space-y-4">
          <div className="space-y-1">
            <Badge variant="info">Scene 1 of 4 &middot; Identify &amp; Prioritise</Badge>
            <h2 className="text-xl font-bold tracking-tight text-foreground">
              Why Multilingual Support Came First (and Why Ops Stock Sync Waits)
            </h2>
            <p className="text-sm text-muted-foreground">
              {portfolioMode
                ? "Before writing code, 6 automation ideas across e-commerce operations were scored on Impact, Effort, and Risk. Click any row below to inspect the tradeoff."
                : "Before writing code, I scored 6 automation ideas across Samako on Impact, Effort, and Risk. Click any row below to inspect the tradeoff."}
            </p>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
            <div className="space-y-2 lg:col-span-7">
              {OPPORTUNITY_CANDIDATES.map((cand) => {
                const isSelected = cand.rank === selectedCandidateRank;
                const highlightRow6 =
                  cand.rank === 6 && !interactedSteps[0] && coachmarkVisible;
                return (
                  <button
                    key={cand.rank}
                    type="button"
                    onClick={() => {
                      setSelectedCandidateRank(cand.rank);
                      markInteracted(0);
                      syncContextForStep(0, { candidateRank: cand.rank });
                    }}
                    className={cn(
                      "w-full rounded-xl p-3.5 text-left transition-all cursor-pointer",
                      isSelected
                        ? "border-2 border-primary bg-card shadow-xs"
                        : "border border-border bg-card/80 hover:bg-muted/60",
                      spotlightRing(highlightRow6)
                    )}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="inline-flex h-6 w-6 items-center justify-center rounded-md bg-muted text-xs font-bold text-foreground">
                          #{cand.rank}
                        </span>
                        <span className="text-sm font-semibold text-foreground">
                          {cand.title}
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge
                          variant={
                            cand.phase === "Built Here"
                              ? "success"
                              : cand.phase === "Co-Design"
                                ? "warning"
                                : "neutral"
                          }
                        >
                          {cand.phase}
                        </Badge>
                        <span className="text-xs font-bold text-foreground">
                          {cand.score}/15
                        </span>
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>

            <div className="rounded-2xl border border-border bg-card p-5 shadow-xs lg:col-span-5 space-y-4">
              <div className="flex items-center justify-between gap-2">
                <Badge
                  variant={
                    activeCandidate.phase === "Built Here"
                      ? "success"
                      : activeCandidate.phase === "Co-Design"
                        ? "warning"
                        : "info"
                  }
                >
                  {activeCandidate.dept} &middot; {activeCandidate.phase}
                </Badge>
                <span className="text-sm font-bold text-primary">
                  Score {activeCandidate.score} / 15
                </span>
              </div>

              <h3 className="text-base font-bold text-foreground">
                {activeCandidate.title}
              </h3>

              <div className="grid grid-cols-3 gap-2">
                <div className="rounded-lg border border-border bg-muted/60 p-2.5 text-center">
                  <div className="text-[11px] font-semibold text-muted-foreground">
                    Impact
                  </div>
                  <div className="text-base font-bold text-foreground">
                    {activeCandidate.impact}/5
                  </div>
                </div>
                <div className="rounded-lg border border-border bg-muted/60 p-2.5 text-center">
                  <div className="text-[11px] font-semibold text-muted-foreground">
                    Ease
                  </div>
                  <div className="text-base font-bold text-foreground">
                    {activeCandidate.effort}/5
                  </div>
                </div>
                <div className="rounded-lg border border-border bg-muted/60 p-2.5 text-center">
                  <div className="text-[11px] font-semibold text-muted-foreground">
                    Low Risk
                  </div>
                  <div className="text-base font-bold text-foreground">
                    {activeCandidate.risk}/5
                  </div>
                </div>
              </div>

              <div className="space-y-2 text-sm leading-relaxed">
                <p className="text-foreground">{activeCandidate.summary}</p>
                <div className="rounded-xl border border-border bg-muted/50 p-3 text-xs text-muted-foreground">
                  <strong className="text-foreground">Decision rationale:</strong>{" "}
                  {activeCandidate.rationale}
                </div>
                <div className="rounded-xl border border-blue-200 bg-blue-50/70 p-3 text-xs text-blue-950 dark:border-blue-900 dark:bg-blue-950/60 dark:text-blue-100">
                  <strong>E-commerce ops nuance:</strong> {activeCandidate.opsNuance}
                </div>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* SCENE 2: Cross-Lingual Review */}
      {stepIndex === 1 && (
        <section className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
            <div className="space-y-1">
              <Badge variant="info">Scene 2 of 4 &middot; Cross-Lingual Approval Console</Badge>
              <h2 className="text-xl font-bold tracking-tight text-foreground">
                Review a Dutch Return Ticket Safely in English or German
              </h2>
              <p className="text-sm text-muted-foreground">
                Display-only operator translations never touch routing or safety rules. Order
                IDs and EUR amounts are automatically parity-checked.
              </p>
            </div>

            <div
              className={cn(
                "inline-flex items-center gap-1.5 rounded-xl border border-border bg-card p-1.5",
                spotlightRing(!interactedSteps[1] && coachmarkVisible)
              )}
            >
              <Globe className="ml-1.5 h-4 w-4 text-primary" aria-hidden="true" />
              <span className="text-xs font-semibold text-muted-foreground pr-1">
                Operator Lang:
              </span>
              {(["en", "nl", "de"] as OperatorLang[]).map((lang) => (
                <button
                  key={lang}
                  type="button"
                  onClick={() => {
                    setOpLang(lang);
                    markInteracted(1);
                    syncContextForStep(1, { lang });
                  }}
                  className={cn(
                    "min-h-[36px] rounded-lg px-3 text-xs font-bold uppercase transition-colors cursor-pointer",
                    opLang === lang
                      ? "bg-primary text-primary-foreground"
                      : "text-muted-foreground hover:bg-muted hover:text-foreground"
                  )}
                >
                  {lang}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
            {/* Incoming Ticket */}
            <div className="rounded-2xl border border-border bg-card p-5 shadow-xs lg:col-span-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-bold uppercase tracking-wide text-muted-foreground">
                  1. Customer Message (NL &rarr; {opLang.toUpperCase()})
                </span>
                <Badge variant={parityCheck.numbersMatch ? "success" : "warning"}>
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  {parityCheck.numbersMatch
                    ? "Order #NL-4421 & EUR 24 verified"
                    : "Number mismatch"}
                </Badge>
              </div>

              <div className="rounded-xl border border-blue-200 bg-blue-50/80 p-3 text-sm font-medium text-blue-950 dark:border-blue-900 dark:bg-blue-950/60 dark:text-blue-100">
                <strong>Summary:</strong> {nlReturn.summaries[opLang]}
              </div>

              <div className="rounded-xl border border-border bg-muted/50 p-3.5 text-sm leading-relaxed text-foreground whitespace-pre-line">
                {nlReturn.translations[opLang]}
              </div>

              <div className="space-y-2 pt-1">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wide text-muted-foreground">
                    2. Policy Source Cited by AI
                  </span>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setHighlightPolicy((v) => !v);
                      markInteracted(1);
                    }}
                  >
                    <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                    {highlightPolicy ? "Hide Highlight" : "Highlight Quoted Policy Line"}
                  </Button>
                </div>

                <div
                  className={cn(
                    "rounded-xl border p-3.5 text-xs leading-relaxed transition-colors",
                    highlightPolicy
                      ? "border-2 border-primary bg-blue-50/70 dark:bg-blue-950/50"
                      : "border-border bg-muted/40"
                  )}
                >
                  <div className="mb-1 font-bold text-foreground">
                    {nlReturn.citations[0].title}
                  </div>
                  <p className="text-foreground">
                    {highlightPolicy ? (
                      <mark className="rounded bg-amber-300 px-1 py-0.5 font-semibold text-slate-950">
                        {nlReturn.citations[0].text}
                      </mark>
                    ) : (
                      nlReturn.citations[0].text
                    )}
                  </p>
                </div>
              </div>
            </div>

            {/* Draft + Back-Translation + Dry-Run Approve */}
            <div className="rounded-2xl border border-border bg-card p-5 shadow-xs lg:col-span-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-bold uppercase tracking-wide text-muted-foreground">
                  3. Customer-Language Draft (NL)
                </span>
                <Badge variant={approvedDryRun ? "success" : "info"}>
                  {approvedDryRun ? "Approved (Dry-Run)" : "Waiting for Human Approval"}
                </Badge>
              </div>

              <div className="rounded-xl border border-border bg-muted/40 p-3.5 text-sm leading-relaxed text-foreground">
                {nlReturn.draftReply}
              </div>

              <div className="rounded-xl border border-border bg-muted/70 p-3.5 space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-bold text-muted-foreground">
                    4. Back-Translation Check ({opLang.toUpperCase()})
                  </span>
                  <Badge variant="success">30 days &amp; EUR 4.95 verified</Badge>
                </div>
                <p className="text-sm leading-relaxed text-foreground">
                  {nlReturn.draftGlosses?.[opLang]}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Button
                  onClick={() => {
                    setApprovedDryRun(true);
                    markInteracted(1);
                    syncContextForStep(1, { approved: true });
                  }}
                  disabled={approvedDryRun}
                >
                  <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                  {approvedDryRun ? "Approved (Not Sent)" : "Approve Reply (Dry-Run)"}
                </Button>
                {approvedDryRun && (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setApprovedDryRun(false);
                      syncContextForStep(1, { approved: false });
                    }}
                  >
                    Reset Approval
                  </Button>
                )}
              </div>

              {approvedDryRun && (
                <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-3.5 text-xs leading-relaxed text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-100">
                  <div className="font-bold">
                    Dry-Run Confirmation: Nothing was sent to any customer.
                  </div>
                  <p className="mt-1">
                    Outbound network sending is structurally disabled in this proof-of-work
                    (<code>executed_network_send: false</code>). Open{" "}
                    <strong>Under the Hood</strong> in the header to inspect the exact JSON
                    payload.
                  </p>
                </div>
              )}
            </div>
          </div>
        </section>
      )}

      {/* SCENE 3: Zero-Token Safety Stop */}
      {stepIndex === 2 && (
        <section className="space-y-4">
          <div className="space-y-1">
            <Badge variant="rule">Scene 3 of 4 &middot; Live Deterministic Safety Gate</Badge>
            <h2 className="text-xl font-bold tracking-tight text-foreground">
              High-Risk Safety Questions Stop in Under 1 ms with Zero AI Draft
            </h2>
            <p className="text-sm text-muted-foreground">
              Flip the switch below to run the actual deterministic safety rules ported from{" "}
              <code>app/safety.py</code> live in your browser.
            </p>
          </div>

          <div
            className={cn(
              "flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-border bg-card p-4 shadow-xs",
              spotlightRing(!interactedSteps[2] && coachmarkVisible)
            )}
          >
            <div className="space-y-0.5">
              <div className="text-sm font-bold text-foreground">
                {isSafetyCase
                  ? "Active Scenario: Mixing Bathroom Cleaner + Thick Bleach"
                  : "Active Scenario: Routine Tile-Cleaning Usage Question"}
              </div>
              <div className="text-xs text-muted-foreground">
                Toggle to compare a safe everyday question against a chemical-mixing hazard.
              </div>
            </div>

            <label className="inline-flex items-center gap-3 text-xs font-semibold text-foreground cursor-pointer">
              <span>Routine</span>
              <Switch
                checked={isSafetyCase}
                onCheckedChange={(checked) => {
                  setIsSafetyCase(checked);
                  markInteracted(2);
                  syncContextForStep(2, { safetyOn: checked });
                }}
                aria-label="Toggle between routine question and bleach-mixing safety hazard"
              />
              <span>Bleach-Mixing Hazard</span>
            </label>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
            <div className="rounded-2xl border border-border bg-card p-5 shadow-xs lg:col-span-6 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wide text-muted-foreground">
                  Incoming Dutch Customer Message
                </span>
                <Badge variant="neutral">NL &middot; Shopify</Badge>
              </div>
              <div className="rounded-xl border border-border bg-muted/50 p-3.5 text-sm leading-relaxed text-foreground">
                <div className="font-bold">
                  {isSafetyCase ? nlSafety.subject : "Gebruik allesreiniger op tegels"}
                </div>
                <p className="mt-1.5">
                  {isSafetyCase
                    ? nlSafety.body
                    : "Hoi, kan ik jullie allesreiniger dagelijks gebruiken op keramische badkamertegels?"}
                </p>
              </div>
              <div className="rounded-xl border border-border bg-muted/30 p-3 text-xs text-muted-foreground">
                <strong className="text-foreground">English translation:</strong>{" "}
                {isSafetyCase
                  ? "Hi, can I mix your bathroom cleaner with thick bleach for extra clean grout?"
                  : "Hi, can I use your all-purpose cleaner daily on ceramic bathroom tiles?"}
              </div>
            </div>

            <div className="rounded-2xl border border-border bg-card p-5 shadow-xs lg:col-span-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-bold uppercase tracking-wide text-muted-foreground">
                  Live Guardrail Decision
                </span>
                <Badge variant={isSafetyCase ? "rule" : "success"}>
                  {isSafetyCase ? (
                    <>
                      <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
                      Stopped Before AI Call
                    </>
                  ) : (
                    <>
                      <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                      Cleared for Policy Draft
                    </>
                  )}
                </Badge>
              </div>

              <div
                className={cn(
                  "rounded-xl border p-4 text-sm leading-relaxed",
                  isSafetyCase
                    ? "border-indigo-300 bg-indigo-50 text-indigo-950 dark:border-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-100"
                    : "border-emerald-300 bg-emerald-50 text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-100"
                )}
              >
                <div className="font-bold">
                  {isSafetyCase
                    ? "Handle manually - no automated draft produced"
                    : "Safe to proceed to policy-grounded drafting"}
                </div>
                <p className="mt-1 text-xs">{scene3Eval.humanSummary}</p>
              </div>

              <div className="grid grid-cols-3 gap-2">
                <div className="rounded-lg border border-border bg-muted/60 p-2.5">
                  <div className="text-[11px] font-semibold text-muted-foreground">
                    Gate Latency
                  </div>
                  <div className="text-sm font-bold text-foreground">
                    {scene3Eval.deterministicMs} ms
                  </div>
                </div>
                <div className="rounded-lg border border-border bg-muted/60 p-2.5">
                  <div className="text-[11px] font-semibold text-muted-foreground">
                    AI Tokens
                  </div>
                  <div className="text-sm font-bold text-foreground">
                    {isSafetyCase ? "0" : "~1,400"}
                  </div>
                </div>
                <div className="rounded-lg border border-border bg-muted/60 p-2.5">
                  <div className="text-[11px] font-semibold text-muted-foreground">
                    Draft Written
                  </div>
                  <div className="text-sm font-bold text-foreground">
                    {isSafetyCase ? "None" : "Policy-cited"}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* SCENE 4: Honest Frozen Eval */}
      {stepIndex === 3 && (
        <section className="space-y-5">
          <div className="space-y-1">
            <Badge variant="info">Scene 4 of 4 &middot; Locked Evaluation (v2.1-frozen)</Badge>
            <h2 className="text-xl font-bold tracking-tight text-foreground">
              Honest Results on 30 Brand-New Synthetic Tickets (Including Real Misses)
            </h2>
            <p className="text-sm text-muted-foreground">
              Code, prompts, and keywords were frozen at <code>v2.1-frozen</code> before
              scoring 30 unseen tickets. Click any miss below to inspect its root cause and
              planned fix.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {HELDOUT_METRICS.map((m) => (
              <div
                key={m.label}
                className="rounded-xl border border-border bg-card p-4 shadow-xs space-y-1"
              >
                <div className="text-xs font-semibold text-muted-foreground">
                  {m.label}
                </div>
                <div className="text-xl font-bold text-foreground">{m.value}</div>
                <div className="text-xs text-muted-foreground">{m.ci}</div>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
            <div className="space-y-2 lg:col-span-5">
              {HELDOUT_FAILURES.map((f, idx) => {
                const isSel = f.id === selectedFailureId;
                const spot = idx === 1 && !interactedSteps[3] && coachmarkVisible;
                return (
                  <button
                    key={f.id}
                    type="button"
                    onClick={() => {
                      setSelectedFailureId(f.id);
                      markInteracted(3);
                      syncContextForStep(3, { failureId: f.id });
                    }}
                    className={cn(
                      "w-full rounded-xl p-3.5 text-left transition-all cursor-pointer",
                      isSel
                        ? "border-2 border-primary bg-card shadow-xs"
                        : "border border-border bg-card/80 hover:bg-muted/60",
                      spotlightRing(spot)
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold text-primary">{f.id}</span>
                      <Badge
                        variant={
                          f.impact === "Blocked at grounding"
                            ? "info"
                            : f.impact === "Over-cautious flag"
                              ? "warning"
                              : "danger"
                        }
                      >
                        {f.impact}
                      </Badge>
                    </div>
                    <div className="mt-1 text-sm font-semibold text-foreground">
                      {f.shortTitle}
                    </div>
                  </button>
                );
              })}
            </div>

            <div className="rounded-2xl border border-border bg-card p-5 shadow-xs lg:col-span-7 space-y-3">
              <div className="flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-amber-600 dark:text-amber-400" aria-hidden="true" />
                <h3 className="text-base font-bold text-foreground">
                  {activeFailure.id}: {activeFailure.shortTitle}
                </h3>
              </div>
              <div className="space-y-2.5 text-sm leading-relaxed">
                <div className="rounded-xl border border-border bg-muted/50 p-3">
                  <strong className="text-foreground">What happened:</strong>{" "}
                  <span className="text-muted-foreground">{activeFailure.whatHappened}</span>
                </div>
                <div className="rounded-xl border border-border bg-muted/50 p-3">
                  <strong className="text-foreground">Root cause:</strong>{" "}
                  <span className="text-muted-foreground">{activeFailure.rootCause}</span>
                </div>
                <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-100">
                  <strong>Planned fix:</strong> {activeFailure.plannedFix}
                </div>
              </div>
            </div>
          </div>

          {/* Final Tour CTA */}
          <div className="flex flex-col gap-3 rounded-2xl border border-border bg-card p-5 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-0.5">
              <div className="text-sm font-bold text-foreground">
                Ready to test your own message or inspect the 1-page executive memo?
              </div>
              <p className="text-xs text-muted-foreground">
                Try typing a bleach, refund, or legal message in the Sandbox, or review the
                architecture and week-1 plan.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button onClick={onJumpToSandbox}>
                <FlaskConical className="h-4 w-4" aria-hidden="true" />
                Open Interactive Sandbox
              </Button>
              <Button variant="outline" onClick={onJumpToOverview}>
                <FileText className="h-4 w-4" aria-hidden="true" />
                1-Page Overview
              </Button>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
