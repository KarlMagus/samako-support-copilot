# Builder Walkthrough Loom Script (~4:30 - 5:00)

> **Delivery Note:** Calm, natural builder pace (~130 words/min, `605` spoken words, ~`4:40` speaking / ~`5:00` with clicks). This is a technical proof-of-work walkthrough showing how you think, build, and test for the AI Automation Specialist role, not a product pitch.
> **Before recording:** Start the server (`python -m uvicorn app.main:app --port 8095`), click **Reset Demo Queue**, set **Operator Lang: EN**, and have three browser tabs ready:
> 1. `docs/opportunity-map.pdf`
> 2. `README.md` (at the Architecture diagram; you will scroll down to the 30-ticket results table at the end)
> 3. `http://localhost:8095` (with `demo_nl_return` selected)

## 0:00 - 0:55 | Why I Built This & How I Prioritised

`[CLICK / SCREEN: Tab 1 - docs/opportunity-map.pdf on the 6-idea matrix]`

"Hi, I'm Ishraq. Your AI Automation Specialist role asks for someone who can spot what's worth automating across the business, build reliable workflows with Python, APIs, n8n, LLMs, and RAG, and measure whether they actually work. Instead of just sending a resume, I built a small working proof-of-work to show how I actually work through that loop. Everything here uses made-up tickets and policies inferred from the job description. I started by scoring six automation ideas across support, product, ops, marketing, and finance. I chose multilingual customer support first because it's repetitive and keeping a human approval step keeps risk low. I intentionally left stock planning alone, because that's better designed with whoever already runs supply chain."

## 0:55 - 2:10 | How the Automation & AI Pipeline Works

`[CLICK / SCREEN: Tab 2 - README.md showing the Architecture flowchart]`

"Here's how the automation actually works under the hood. An n8n workflow receives an incoming ticket and sends it to a Python FastAPI service. First, the backend redacts personal info, enforces idempotency so duplicate webhook retries never create duplicate drafts, and runs fast deterministic checks for safety issues like mixing cleaning chemicals and known prompt-manipulation patterns before calling any AI model. Next, Gemini classifies the ticket, detects whether it's Dutch, German, or English, writes a one-line summary, and applies strict policy rules so high refund amounts, legal mentions, or photo-only messages go straight to a person with no draft. For routine tickets, hybrid search combining keywords and Gemini embeddings pulls the matching policy sections from the knowledge base, Gemini drafts a reply in the customer's language with exact quotes, and a five-point grounding check verifies those quotes actually exist in the policy before anything reaches a reviewer. Every decision is stored in SQLite with an append-only audit log."

## 2:10 - 3:25 | Live App Walkthrough

`[CLICK / SCREEN: Tab 3 - http://localhost:8095 in EN mode on demo_nl_return. Scroll smoothly past the summary, translation, Dutch draft, and English back-translation, click the cited policy button to highlight the yellow lines, then click Approve (Dry-Run) to show the dry-run JSON payload]`

"Here's the approval console I built on top of it. I don't speak Dutch, so while building this I realized an operator reviewing foreign-language tickets still needs a safe way to check them. At the top is a one-line English summary, a display-only translation that never touches routing or safety logic, and an automatic check that order numbers and euro amounts still match. Below that is the Dutch draft written from policy, an English back-translation right underneath it, and clickable citations that highlight the exact policy lines the model quoted. When I click Approve, nothing actually sends to a customer in this demo; it generates a dry-run payload with network sending disabled so you can inspect the exact output."

`[CLICK / SCREEN: Click the Escalated tab, then click demo_nl_safety (bleach mixing) to show the no-draft stop box and 0 tokens / 0 ms footer]`

"And if a customer asks whether they can mix bleach with a bathroom cleaner, the deterministic safety check catches it immediately with zero AI tokens, writes no draft, and hands it straight to a person."

## 3:25 - 4:45 | Testing, Honest Failures & Next Step

`[CLICK / SCREEN: Switch back to Tab 2 - README.md scrolled to the 30-ticket evaluation table and Known Issues and Next Steps]`

"To actually test this instead of guessing, I froze the code and ran it on 30 new made-up tickets it had never seen, alongside 40 automated pytest checks. All nine safety questions went to a person, language detection was 30 out of 30, and average API cost came out to fractions of a cent per ticket. The test also surfaced real misses that I kept visible in the report: two of three attempts to trick the AI into a free refund or discount got a draft instead of stopping, one cancellation request that should have gone to a person got a reply, one harmless question about a bleach-free product was escalated unnecessarily, and one draft failed the citation check and was automatically blocked from approval. Every miss is documented in the repo with its cause and planned fix. Because all of this uses made-up data, I haven't measured real time saved yet. In week one, I'd sit with your team, test this against real tickets and your actual helpdesk, and confirm what's worth taking into production."
