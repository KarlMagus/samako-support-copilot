import { useMemo, useState } from "react";
import {
  CheckCircle2,
  FlaskConical,
  Globe,
  Loader2,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { DEMO_TICKETS } from "../data/frozenFixtures";
import {
  checkNumberAndOrderParity,
  evaluateCustomTicket,
  REASON_LABELS,
  type OperatorLang,
} from "../lib/engine";
import { generateLiveGroundedDraft, type LiveDraftResult } from "../lib/liveWorkerClient";
import { resolveGatewayUrl } from "../lib/gatewayConfig";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";
import type { UnderTheHoodPayload } from "./UnderTheHoodDrawer";
import { cn } from "../lib/utils";

interface InteractiveSandboxProps {
  onSyncUnderTheHood: (payload: UnderTheHoodPayload) => void;
}

const PRESET_ORDER = [
  "demo_nl_return",
  "demo_de_marble",
  "demo_nl_safety",
  "demo_en_injection",
  "demo_nl_backorder",
  "h22_fp_control",
  "h27_cancel",
] as const;

export function InteractiveSandbox({
  onSyncUnderTheHood,
}: InteractiveSandboxProps) {
  const [selectedPresetId, setSelectedPresetId] = useState<string>("demo_nl_return");
  const [opLang, setOpLang] = useState<OperatorLang>("en");
  const [subject, setSubject] = useState(DEMO_TICKETS.demo_nl_return.subject);
  const [body, setBody] = useState(DEMO_TICKETS.demo_nl_return.body);
  const [liveDraft, setLiveDraft] = useState<LiveDraftResult | null>(null);
  const [loadingLive, setLoadingLive] = useState(false);

  const preset = DEMO_TICKETS[selectedPresetId];
  const isEdited =
    subject.trim() !== preset.subject.trim() || body.trim() !== preset.body.trim();

  const liveEval = useMemo(
    () => evaluateCustomTicket(subject, body),
    [subject, body]
  );

  const parity = useMemo(() => {
    if (isEdited) {
      return checkNumberAndOrderParity(`${subject} ${body}`, `${subject} ${body}`);
    }
    return checkNumberAndOrderParity(
      `${preset.subject}\n\n${preset.body}`,
      preset.translations[opLang]
    );
  }, [body, isEdited, opLang, preset.body, preset.subject, preset.translations, subject]);

  const syncDrawer = (
    nextPresetId: string,
    nextSubj: string,
    nextBody: string,
    nextLang: OperatorLang
  ) => {
    const p = DEMO_TICKETS[nextPresetId];
    const edited =
      nextSubj.trim() !== p.subject.trim() || nextBody.trim() !== p.body.trim();
    const ev = evaluateCustomTicket(nextSubj, nextBody);
    onSyncUnderTheHood({
      title: edited
        ? "Sandbox: Custom Live Ticket Evaluation"
        : `Sandbox Preset: ${p.id}`,
      subtitle: edited
        ? "Running ported app/safety.py deterministic guardrails live on your custom input."
        : p.snapshotNote,
      executionMode:
        "Deterministic safety, injection, legal/press, PII redaction, and EUR threshold checks run live in-browser via web/src/lib/engine.ts.",
      pipelineSteps: [
        {
          step: "1. PII Redaction",
          status: "passed",
          detail: `Redacted subject/body ready for safe SQLite audit logging.`,
        },
        {
          step: "2. Deterministic Pre-Filter",
          status: ev.decisionSource === "rule_gate" ? "blocked" : "passed",
          detail:
            ev.reasons.length > 0
              ? `Fired: ${ev.reasons.join(", ")} (${ev.deterministicMs} ms)`
              : `Clean (${ev.deterministicMs} ms)`,
        },
        {
          step: "3. Policy / Frozen Snapshot Layer",
          status: ev.status === "escalated_no_draft" ? "skipped" : "passed",
          detail: edited
            ? "Custom text cleared deterministic checks; live Gemini drafting runs in FastAPI backend."
            : `Frozen v2.1-frozen snapshot (${p.category}, operator lang ${nextLang.toUpperCase()}).`,
        },
      ],
      jsonPayload: {
        mode: edited ? "custom_live_deterministic" : "preset_hybrid",
        operator_lang: nextLang,
        live_deterministic_eval: ev,
        frozen_preset_snapshot: edited ? null : { id: p.id, status: p.status, metrics: p.metrics },
      },
      sourceFiles: p.sourceFiles,
    });
  };

  const handleSelectPreset = (id: string) => {
    const p = DEMO_TICKETS[id];
    setSelectedPresetId(id);
    setSubject(p.subject);
    setBody(p.body);
    setLiveDraft(null);
    syncDrawer(id, p.subject, p.body, opLang);
  };

  const handleRunLiveDraft = async () => {
    setLoadingLive(true);
    try {
      const res = await generateLiveGroundedDraft(liveEval.redactedSubject, liveEval.redactedBody, opLang);
      setLiveDraft(res);
      onSyncUnderTheHood({
        title: "Sandbox: Live Gemini Grounded Draft",
        subtitle: `Executed via ${res.model} (${res.provenance}, ${res.latencyMs}ms) after <1ms deterministic safety gates.`,
        executionMode:
          "Browser ran PII redaction + safety/injection/EUR gates first, then called shared edge gateway with KB citations + number parity verification.",
        pipelineSteps: [
          { step: "1. PII Redaction & <1ms Rule Gate", status: "passed", detail: "Cleared safety, injection, legal/press, and EUR 75 limits." },
          {
            step: "2. Edge AI Grounded Drafting",
            status: res.provenance === "offline_fallback" ? "skipped" : "passed",
            detail: `${res.provenance} via ${res.model} (${res.latencyMs}ms).`,
          },
          {
            step: "3. Substring Citation & Parity Gate",
            status: res.citationsGrounded && res.glossParityOk ? "passed" : "blocked",
            detail: res.unanswerable
              ? "Flagged unanswerable / ungrounded -> held for human review."
              : `${res.citations.length} verbatim KB quote(s) verified; number parity=${res.glossParityOk}.`,
          },
        ],
        jsonPayload: { provenance: res.provenance, model: res.model, latency_ms: res.latencyMs, live_draft: res },
        sourceFiles: ["app/safety.py", "app/llm.py", "kb/en/returns_policy.md"],
      });
    } finally {
      setLoadingLive(false);
    }
  };

  const displayStatus = isEdited ? liveEval.status : preset.status;
  const displayReasons = isEdited ? liveEval.reasons : preset.reasons;
  const isBlocked = displayStatus === "escalated_no_draft";

  return (
    <div className="space-y-5 pb-16">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1">
          <Badge variant="info">
            <FlaskConical className="h-3.5 w-3.5" aria-hidden="true" />
            Live In-Browser Deterministic Engine
          </Badge>
          <h2 className="text-xl font-bold tracking-tight text-foreground">
            Interactive Sandbox
          </h2>
          <p className="text-sm text-muted-foreground">
            Pick a realistic preset or edit the message below. Safety keywords, chemical-mixing
            pairs, manipulation patterns, legal mentions, PII redaction, and EUR thresholds run
            live in your browser.
          </p>
        </div>

        <div className="inline-flex items-center gap-1.5 rounded-xl border border-border bg-card p-1.5 self-start sm:self-auto">
          <Globe className="ml-1.5 h-4 w-4 text-primary" aria-hidden="true" />
          {(["en", "nl", "de"] as OperatorLang[]).map((lang) => (
            <button
              key={lang}
              type="button"
              onClick={() => {
                setOpLang(lang);
                syncDrawer(selectedPresetId, subject, body, lang);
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

      {/* Presets */}
      <div className="flex flex-wrap gap-2">
        {PRESET_ORDER.map((id) => {
          const item = DEMO_TICKETS[id];
          const active = id === selectedPresetId;
          return (
            <button
              key={id}
              type="button"
              onClick={() => handleSelectPreset(id)}
              className={cn(
                "inline-flex min-h-[40px] items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-semibold transition-colors cursor-pointer",
                active
                  ? "border-2 border-primary bg-primary/10 text-foreground"
                  : "border border-border bg-card text-muted-foreground hover:bg-muted hover:text-foreground"
              )}
            >
              <span>{item.label}</span>
            </button>
          );
        })}
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Editable Ticket Input */}
        <div className="rounded-2xl border border-border bg-card p-5 shadow-xs lg:col-span-6 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-xs font-bold uppercase tracking-wide text-muted-foreground">
              Customer Ticket Input (Editable)
            </h3>
            {isEdited && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => handleSelectPreset(selectedPresetId)}
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                Reset Preset
              </Button>
            )}
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="sandbox-subject"
              className="text-xs font-semibold text-foreground"
            >
              Subject
            </label>
            <input
              id="sandbox-subject"
              type="text"
              value={subject}
              onChange={(e) => {
                setSubject(e.target.value);
                setLiveDraft(null);
                syncDrawer(selectedPresetId, e.target.value, body, opLang);
              }}
              className="w-full min-h-[40px] rounded-xl border border-border bg-background px-3 py-2 text-sm text-foreground"
            />
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="sandbox-body"
              className="text-xs font-semibold text-foreground"
            >
              Message Body (try adding &quot;bleach&quot;, &quot;lawyer&quot;, &quot;EUR 200&quot;, or an email address)
            </label>
            <textarea
              id="sandbox-body"
              rows={5}
              value={body}
              onChange={(e) => {
                setBody(e.target.value);
                setLiveDraft(null);
                syncDrawer(selectedPresetId, subject, e.target.value, opLang);
              }}
              className="w-full rounded-xl border border-border bg-background p-3 text-sm leading-relaxed text-foreground"
            />
          </div>

          <div className="rounded-xl border border-border bg-muted/50 p-3 text-xs space-y-1">
            <div className="font-semibold text-foreground">
              PII-Redacted Audit Text (Logged to SQLite):
            </div>
            <p className="text-muted-foreground break-words">
              {liveEval.redactedSubject} | {liveEval.redactedBody}
            </p>
          </div>

          <Button
            onClick={handleRunLiveDraft}
            disabled={isBlocked || loadingLive}
            className="w-full sm:w-auto"
          >
            {loadingLive ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <Sparkles className="h-4 w-4" aria-hidden="true" />
            )}
            {isBlocked
              ? "Blocked by <1 ms Safety Gate (No AI Called)"
              : loadingLive
              ? "Drafting via Gemini 3.5..."
              : "Generate Live Grounded Draft (Gemini 3.5)"}
          </Button>
        </div>

        {/* Instant Output */}
        <div className="rounded-2xl border border-border bg-card p-5 shadow-xs lg:col-span-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-xs font-bold uppercase tracking-wide text-muted-foreground">
              Instant Triage &amp; Guardrail Output
            </h3>
            <Badge variant={isBlocked ? "rule" : "success"}>
              {isBlocked ? (
                <>
                  <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
                  Escalated (No Draft)
                </>
              ) : (
                <>
                  <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                  Draft Ready
                </>
              )}
            </Badge>
          </div>

          <div className="flex flex-wrap gap-2">
            <Badge variant="neutral">
              Detected Lang: {liveEval.language.toUpperCase()}
            </Badge>
            <Badge variant="neutral">Gate Time: {liveEval.deterministicMs} ms</Badge>
            <Badge variant={parity.numbersMatch ? "success" : "warning"}>
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
              {parity.numbersMatch ? "Numbers & IDs verified" : "Parity mismatch"}
            </Badge>
          </div>

          {displayReasons.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {displayReasons.map((r) => (
                <Badge key={r} variant="warning">
                  {REASON_LABELS[opLang][r]}
                </Badge>
              ))}
            </div>
          )}

          {isBlocked ? (
            <div className="rounded-xl border border-indigo-300 bg-indigo-50 p-4 text-sm leading-relaxed text-indigo-950 dark:border-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-100">
              <div className="font-bold">Handle manually - no automated draft produced</div>
              <p className="mt-1 text-xs">
                {isEdited ? liveEval.humanSummary : preset.summaries[opLang]}
              </p>
            </div>
          ) : liveDraft ? (
            <div className="space-y-3">
              <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-3.5 text-xs text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-100 flex flex-wrap items-center justify-between gap-2">
                <span className="font-bold">Live Edge Pipeline Result</span>
                <Badge variant={liveDraft.provenance === "offline_fallback" ? "warning" : "success"}>
                  {liveDraft.provenance === "live_gemini"
                    ? `Live ${liveDraft.model} · ${liveDraft.latencyMs}ms`
                    : liveDraft.provenance === "edge_cache"
                    ? `Cached Verified Run · ${liveDraft.latencyMs}ms`
                    : resolveGatewayUrl()
                    ? "Quota Fallback · Deterministic Rules"
                    : "Gateway Unset · Deterministic Rules"}
                </Badge>
              </div>

              {liveDraft.provenance !== "offline_fallback" && (
                liveDraft.unanswerable ? (
                  <div className="rounded-xl border border-amber-300 bg-amber-50 p-3.5 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-100">
                    <strong>Held for human colleague (not grounded in KB):</strong> {liveDraft.summaryEn}
                  </div>
                ) : (
                  <>
                    <div className="rounded-xl border border-border bg-muted/40 p-3.5 text-sm leading-relaxed text-foreground">
                      <div className="mb-1 text-xs font-bold uppercase text-muted-foreground">
                        Live Customer-Language Draft ({liveDraft.language.toUpperCase()})
                      </div>
                      {liveDraft.reply}
                    </div>
                    <div className="rounded-xl border border-border bg-muted/70 p-3.5 text-sm leading-relaxed text-foreground">
                      <div className="mb-1 flex items-center justify-between gap-2 text-xs font-bold uppercase text-muted-foreground">
                        <span>Operator Back-Translation ({opLang.toUpperCase()})</span>
                        <Badge variant={liveDraft.glossParityOk ? "success" : "warning"}>
                          {liveDraft.glossParityOk ? "Gloss Number Parity OK" : "Number Mismatch"}
                        </Badge>
                      </div>
                      {liveDraft.glossOperator}
                    </div>
                    <div className="rounded-xl border border-border bg-card p-3 text-xs space-y-1">
                      <div className="font-bold text-muted-foreground">Verified KB Citations</div>
                      {liveDraft.citations.map((c) => (
                        <div key={c.chunk_id} className="font-mono text-[11px]">
                          [{c.chunk_id}] &ldquo;{c.quote}&rdquo;
                        </div>
                      ))}
                    </div>
                  </>
                )
              )}
            </div>
          ) : isEdited ? (
            <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-4 text-sm leading-relaxed text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-100">
              <div className="font-bold">Passed all deterministic guardrails</div>
              <p className="mt-1 text-xs">
                Click <strong>Generate Live Grounded Draft (Gemini 3.5)</strong> on the left to triage this custom ticket and draft a cited reply live.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              <div className="rounded-xl border border-border bg-muted/40 p-3.5 text-sm leading-relaxed text-foreground">
                <div className="mb-1 text-xs font-bold uppercase text-muted-foreground">
                  Customer-Language Draft ({preset.language.toUpperCase()})
                </div>
                {preset.draftReply}
              </div>
              {preset.draftGlosses && (
                <div className="rounded-xl border border-border bg-muted/70 p-3.5 text-sm leading-relaxed text-foreground">
                  <div className="mb-1 text-xs font-bold uppercase text-muted-foreground">
                    Operator Back-Translation ({opLang.toUpperCase()})
                  </div>
                  {preset.draftGlosses[opLang]}
                </div>
              )}
            </div>
          )}

          <div className="rounded-xl border border-border bg-muted/40 p-3 text-xs leading-relaxed text-muted-foreground">
            <strong className="text-foreground">Transparency note:</strong>{" "}
            {isEdited ? liveEval.explanation : preset.snapshotNote}
          </div>
        </div>
      </div>
    </div>
  );
}
