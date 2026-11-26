# 90-Second Loom Script

> **Delivery Note:** ~135 words/min calm pace. Never name any Samako employee or title. Click **Reset Demo Queue** and select **Operator Lang: EN** before recording.

## 0:00 - 0:15 | Opportunity Map (`docs/opportunity-map.pdf`)
"Hi, I'm Ishraq. Your role asks for someone who can figure out what is actually worth automating, build it properly, and measure whether it works. So I mapped six options across support, product, marketing, finance, and ops. I built multilingual support first because human approval keeps the risk low, and I left stock alerts unbuilt so we could scope that with whoever owns supply chain."

## 0:15 - 0:45 | Cross-Lingual Console (`http://localhost:8095`)
*(Click `demo_nl_return` in EN mode, click the citation chip)*
"I don't speak Dutch, so I built the console around how I'd actually review a Dutch ticket safely. At the top, I get a one-line English summary, a machine translation, and a check confirming the order numbers and amounts still match. Below that is the Dutch draft with the exact policy lines highlighted, plus an English back-translation so I can check every claim before clicking dry-run approve."

## 0:45 - 1:05 | Known-Pattern Rule Gates
*(Click `demo_nl_safety` and `demo_en_injection`)*
"For safety questions like mixing bleach, and for known prompt-injection patterns, a rule gate catches them before any model call and hands them straight to a human with no draft."

## 1:05 - 1:30 | Locked Held-Out Eval & Next Steps (`eval/report.md`)
"On 30 held-out tickets I hadn't tuned on, safety recall was nine out of nine and non-escalated category accuracy was nine out of nine, at about $0.00025 per ticket. It also failed in a few real ways, including two injection phrasings that got past the rule gate and an over-broad bleach match, and those are all listed in the report with fixes. I'd love to validate this on your real tickets next."
