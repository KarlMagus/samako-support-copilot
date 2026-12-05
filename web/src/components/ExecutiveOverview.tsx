import { useState } from "react";
import {
  ArrowRight,
  ExternalLink,
  Layers,
  PlayCircle,
  ShieldCheck,
  TrendingUp,
} from "lucide-react";
import {
  HELDOUT_METRICS,
  LOOM_URL,
  REPO_BASE_URL,
  ROI_SCENARIOS,
} from "../data/frozenFixtures";
import { Badge } from "./ui/badge";
import { cn } from "../lib/utils";
import { isPortfolioMode, neutralizeSamako } from "../lib/portfolioMode";

export function ExecutiveOverview() {
  const portfolioMode = isPortfolioMode();
  const [scenarioIdx, setScenarioIdx] = useState(1); // Base Case
  const [hourlyEur, setHourlyEur] = useState(28);

  const sc = ROI_SCENARIOS[scenarioIdx];
  const weeklyHours = Math.round(
    (sc.ticketsPerWeek * (sc.acceptedPct / 100) * sc.minutesSaved) / 60
  );
  const weeklyEur = Math.round((weeklyHours * hourlyEur) / 10) * 10;

  return (
    <div className="space-y-6 pb-16">
      <div className="rounded-2xl border border-border bg-card p-6 shadow-xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Badge variant="info">1-Page Executive Memo</Badge>
          <div className="flex flex-wrap gap-2">
            <a
              href={LOOM_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-[36px] items-center gap-1.5 rounded-lg border border-border bg-muted px-3 py-1.5 text-xs font-semibold text-foreground hover:border-primary"
            >
              <PlayCircle className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              Watch Loom Walkthrough
              <ExternalLink className="h-3 w-3 text-muted-foreground" aria-hidden="true" />
            </a>
            <a
              href={REPO_BASE_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-[36px] items-center gap-1.5 rounded-lg border border-border bg-muted px-3 py-1.5 text-xs font-semibold text-foreground hover:border-primary"
            >
              GitHub Repo (v2.1-frozen)
              <ExternalLink className="h-3 w-3 text-muted-foreground" aria-hidden="true" />
            </a>
          </div>
        </div>

        <h2 className="text-2xl font-bold tracking-tight text-foreground">
          {portfolioMode
            ? "Cross-Lingual (NL/DE/EN) Customer Support Copilot: Scoping to Honest Evaluation"
            : "Samako AI Automation Proof-of-Work: From Scoping to Honest Measurement"}
        </h2>
        <p className="text-sm leading-relaxed text-muted-foreground max-w-3xl">
          {neutralizeSamako(
            "Built to demonstrate the full loop requested in Samako's AI Automation Specialist role: identifying high-leverage workflows across DTC e-commerce operations (Shopify, 3PL fulfillment, ClickUp/Slack, and multilingual support), shipping a reliable human-in-the-loop automation with Python, n8n, Gemini, and hybrid RAG, and measuring both successes and real edge-case misses honestly on synthetic data.",
            portfolioMode
          )}
        </p>
      </div>

      {/* End-to-End Architecture */}
      <div className="rounded-2xl border border-border bg-card p-6 shadow-xs space-y-4">
        <div className="flex items-center gap-2">
          <Layers className="h-4 w-4 text-primary" aria-hidden="true" />
          <h3 className="text-base font-bold text-foreground">
            End-to-End Production Architecture
          </h3>
        </div>
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-6">
          {[
            {
              step: "1. Trigger",
              title: "n8n Webhook",
              desc: "Captures helpdesk / marketplace tickets and posts to FastAPI.",
            },
            {
              step: "2. Guard",
              title: "Safety & PII Gate",
              desc: "Redacts PII, deduplicates retries, blocks hazards in <1 ms.",
            },
            {
              step: "3. Triage",
              title: "Gemini Classifier",
              desc: "Detects NL/DE/EN, sets category, enforces EUR & legal rules.",
            },
            {
              step: "4. Ground",
              title: "Hybrid Policy RAG",
              desc: "BM25 + Gemini embeddings retrieve exact KB policy chunks.",
            },
            {
              step: "5. Verify",
              title: "5-Point Checker",
              desc: "Confirms verbatim quotes and number/EUR parity before UI.",
            },
            {
              step: "6. Review",
              title: "Human Approval",
              desc: "Cross-lingual gloss + SQLite audit log; dry-run only in demo.",
            },
          ].map((node) => (
            <div
              key={node.step}
              className="rounded-xl border border-border bg-muted/50 p-3 space-y-1"
            >
              <div className="text-[11px] font-bold uppercase text-primary">
                {node.step}
              </div>
              <div className="text-sm font-bold text-foreground">{node.title}</div>
              <p className="text-xs leading-relaxed text-muted-foreground">
                {node.desc}
              </p>
            </div>
          ))}
        </div>
      </div>

      {/* Locked Eval + Editable ROI */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="rounded-2xl border border-border bg-card p-6 shadow-xs lg:col-span-6 space-y-4">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-primary" aria-hidden="true" />
            <h3 className="text-base font-bold text-foreground">
              Locked Evaluation Summary (v2.1-frozen, n=30)
            </h3>
          </div>
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            {HELDOUT_METRICS.map((m) => (
              <div
                key={m.label}
                className="rounded-xl border border-border bg-muted/40 p-3 space-y-0.5"
              >
                <div className="text-[11px] font-semibold text-muted-foreground">
                  {m.label}
                </div>
                <div className="text-base font-bold text-foreground">{m.value}</div>
                <div className="text-[11px] text-muted-foreground">{m.ci}</div>
              </div>
            ))}
          </div>
          <p className="text-xs text-muted-foreground">
            Backed by 40 automated <code>pytest</code> checks (unit, contract, grounding,
            property, and static zero-network outbound tests).
          </p>
        </div>

        <div className="rounded-2xl border border-border bg-card p-6 shadow-xs lg:col-span-6 space-y-4">
          <div className="flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-primary" aria-hidden="true" />
            <h3 className="text-base font-bold text-foreground">
              Editable Impact Model (Assumptions [A] - Not Measured Yet)
            </h3>
          </div>

          <div className="flex flex-wrap gap-2">
            {ROI_SCENARIOS.map((item, idx) => (
              <button
                key={item.key}
                type="button"
                onClick={() => setScenarioIdx(idx)}
                className={cn(
                  "min-h-[38px] rounded-lg px-3 py-1.5 text-xs font-semibold cursor-pointer",
                  idx === scenarioIdx
                    ? "border-2 border-primary bg-primary/10 text-foreground"
                    : "border border-border bg-muted/60 text-muted-foreground hover:text-foreground"
                )}
              >
                {item.label} ({item.ticketsPerWeek}/wk)
              </button>
            ))}
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="hourly-eur"
              className="flex items-center justify-between text-xs font-semibold text-foreground"
            >
              <span>Loaded support hourly rate (EUR)</span>
              <span>EUR {hourlyEur}/h</span>
            </label>
            <input
              id="hourly-eur"
              type="range"
              min={18}
              max={45}
              value={hourlyEur}
              onChange={(e) => setHourlyEur(Number(e.target.value))}
              className="w-full accent-primary cursor-pointer"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="rounded-xl border border-border bg-muted/50 p-3.5">
              <div className="text-xs font-semibold text-muted-foreground">
                Estimated Time Saved
              </div>
              <div className="text-2xl font-bold text-foreground">
                ~{weeklyHours} hrs/wk
              </div>
              <div className="text-[11px] text-muted-foreground">
                {sc.acceptedPct}% accepted &middot; {sc.minutesSaved} min/draft
              </div>
            </div>
            <div className="rounded-xl border border-border bg-muted/50 p-3.5">
              <div className="text-xs font-semibold text-muted-foreground">
                Estimated Capacity Value
              </div>
              <div className="text-2xl font-bold text-primary">
                ~EUR {weeklyEur}/wk
              </div>
              <div className="text-[11px] text-muted-foreground">
                Real week-1 inbox volume decides actual ROI
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Week 1 Validation Plan */}
      <div className="rounded-2xl border border-border bg-card p-6 shadow-xs space-y-3">
        <h3 className="text-base font-bold text-foreground">
          Week-1 Validation Plan (Before Turning Anything On in Production)
        </h3>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          {[
            {
              title: "1. Real Inbox Baseline",
              body: "Audit 200 real NL/DE/EN tickets across Shopify, Bol.com, and Amazon to replace synthetic assumptions with real volume and refund thresholds.",
            },
            {
              title: "2. Fix Known Misses First",
              body: "Ship the 4 documented v2.1-frozen fixes (embedded injection patterns, bleach-free negation, cancellation scope, and grounding drop/retry) plus paid zero-retention API terms.",
            },
            {
              title: "3. Co-Design Phase-2 Ops",
              body: "Work with whoever owns supply chain and support to connect real SKU classification rules (Bundle, A/B test, Key backorders) to ClickUp and Slack.",
            },
          ].map((item) => (
            <div
              key={item.title}
              className="rounded-xl border border-border bg-muted/40 p-4 space-y-1.5"
            >
              <div className="flex items-center gap-1.5 text-sm font-bold text-foreground">
                <ArrowRight className="h-3.5 w-3.5 text-primary shrink-0" aria-hidden="true" />
                <span>{item.title}</span>
              </div>
              <p className="text-xs leading-relaxed text-muted-foreground">{item.body}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Client Co-Build & Platform Handover */}
      <div className="rounded-2xl border border-border bg-card p-6 shadow-xs space-y-3">
        <h3 className="text-base font-bold text-foreground">
          Client Co-Build &amp; Data Platform Handover (Demonstrate -&gt; Co-Build -&gt; Client Owns)
        </h3>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="rounded-xl border border-border bg-muted/40 p-4 space-y-1.5">
            <div className="text-sm font-bold text-foreground">1. Key-User &amp; Support Team Enablement</div>
            <p className="text-xs leading-relaxed text-muted-foreground">
              Support leads maintain NL/DE/EN policy markdown chunks, safety keywords, and prompt-regression cases
              using the 1-page Opportunity Map and labeling rubric with zero Python edits needed.
            </p>
          </div>
          <div className="rounded-xl border border-border bg-muted/40 p-4 space-y-1.5">
            <div className="text-sm font-bold text-foreground">2. Pilot-to-Platform Production Readiness</div>
            <p className="text-xs leading-relaxed text-muted-foreground">
              To promote from SQLite pilot to enterprise production, Platform Engineers wire live Zendesk/Shopify
              credentials, OAuth RBAC, persistent vector/lakehouse storage, and automated 30-ticket CI gates.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
