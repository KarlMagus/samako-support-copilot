# Samako AI Automation Opportunity Map [A]

> **Assumptions Note:** Every score, volume figure, and operational detail below is an explicit hypothesis (**[A]**) inferred from the public job description. This map is designed to be reviewed and corrected with Samako's team in week 1 before committing build time.

## Scoring Rubric (1 to 5)

- **Impact:** 5 = highest weekly hours saved or revenue/CX protection **[A]**
- **Effort:** 5 = easiest to ship cleanly in week 1-2 (1 = hardest) **[A]**
- **Risk:** 5 = lowest operational/brand risk with human-in-the-loop (1 = highest) **[A]**
- **Priority Score:** `Impact + Effort + Risk` (max 15)

## Candidate Matrix

| # | Candidate Automation | Dept | Impact | Effort | Risk | Score | Decision & Rationale |
|---|---|---|---|---|---|---|---|
| 1 | **Multilingual Support Triage & Grounded Drafting (NL/DE/EN)** | Support | 5 | 4 | 5 | **14** | **BUILT IN THIS POC.** High repetitive ticket volume across NL/DE DTC + marketplaces **[A]**; human approval queue keeps risk low while proving LLMs + RAG + safety gates. |
| 2 | **Bol.com, Amazon & Shopify Review Mining -> Product/Listing Fixes** | Product | 4 | 4 | 5 | **13** | **Next (Phase 2).** Clustering negative reviews into recurring packaging/leakage or unclear-instruction themes feeds directly into listing updates. |
| 3 | **Internal SOP & Onboarding Q&A over ClickUp / Docs** | Ops | 4 | 4 | 5 | **13** | **Next (Phase 2).** Helpful for onboarding new staff without interrupting operators; relies on clean internal SOP exports. |
| 4 | **Localized Ad & Listing Copy Variants with Brand-Voice Check** | Marketing | 3 | 4 | 4 | **11** | **Later (Phase 3).** Easy to prototype, but lower ROI without Samako's real brand-voice guide and conversion baseline. |
| 5 | **Supplier, Freight & 3PL Invoice Extraction + PO Matching** | Finance | 4 | 3 | 3 | **10** | **Later (Phase 3).** Meaningful time saver, but requires real invoice templates and strict ERP/accounting tolerance rules. |
| 6 | **PO & Multi-Channel Stock Exception Digest** | Ops | 4 | 2 | 3 | **9** | **Do NOT build solo.** Supply chain already has active ownership; should only be scoped jointly with whoever owns supply chain using real lead times and 3PL feeds. |

## First-Week Discovery Questions

1. Which helpdesk holds support tickets today (e.g., Gorgias, Zendesk, Freshdesk, Gmail)?
2. What is the real weekly ticket split across NL, DE, and EN, and across Shopify vs Bol.com vs Amazon?
3. What EUR refund/compensation threshold should always require a human lead?
4. Are there any internal SOPs or existing planners we should integrate with rather than replace?
