# 90-Second Loom Script (~195 Words)

> **Delivery Note:** ~130 words/min calm pace. Never name any Samako employee or title. Click **Reset Demo Queue** and select **Operator Lang: EN** before recording.

## 0:00 - 0:15 | Opportunity Map (`docs/opportunity-map.pdf`)
"Hi, I'm Ishraq. Your JD asks for someone who can spot the right automations, build them reliably, and measure impact. So I mapped six options across support, product, marketing, finance, and ops. I built multilingual support first because human approval keeps risk low, and left stock alerts for whoever owns supply chain."

## 0:15 - 0:45 | Cross-Lingual Console (`http://localhost:8095`)
*(Click `demo_nl_return` in EN mode, click citation chip)*
"I don't speak Dutch, and this is how I safely review a Dutch ticket. At the top, I get an English summary, a display-only translation, and a badge verifying order numbers and amounts match. Below is the Dutch draft with highlighted policy sources, plus an English back-translation gloss so I can check every claim before dry-run approval."

## 0:45 - 1:05 | Known-Pattern Rule Gates
*(Click `demo_nl_safety` and `demo_en_injection`)*
"Safety questions like mixing bleach, plus known prompt-injection patterns, are matched by a rule gate before any model call and handed to a human."

## 1:05 - 1:30 | Locked Held-Out Eval & Next Steps (`eval/report.md`)
"On 30 held-out tickets I hadn't tuned on, safety recall was nine out of nine, non-escalated category accuracy was nine out of nine, at about $0.00025 per ticket. It also failed in a few ways, including two injection phrasings that got past the rule gate and an over-broad bleach match, and those are listed in the report with fixes. I'd validate it on your real tickets next."
