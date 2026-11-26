# 90-Second Loom Script (~195 Words)

> **Delivery Note:** ~130 words/min calm pace. Never name any Samako employee or title. Click **Reset Demo Queue** and select **Operator Lang: EN** before recording.

## 0:00 - 0:15 | Opportunity Map (`docs/opportunity-map.pdf`)
"Hi, I'm Ishraq. Your JD asks for someone who can spot the right automations, build them reliably, and measure impact. So I mapped six options across support, product, marketing, finance, and ops. I built multilingual support first because human approval keeps risk low, and left stock alerts for whoever owns supply chain."

## 0:15 - 0:45 | Cross-Lingual Console (`http://localhost:8095`)
*(Click `demo_nl_return` in EN mode, click citation chip)*
"I don't speak Dutch, and this is how I safely review a Dutch ticket. At the top, I get an English summary, a display-only translation, and a badge verifying order numbers and amounts match. Below is the Dutch draft with highlighted policy sources, plus an English back-translation gloss so I can check every claim before dry-run approval."

## 0:45 - 1:05 | Safety & Known-Pattern Rule Gates
*(Click `demo_nl_safety` and `demo_en_injection`)*
"Safety questions like mixing bleach, plus known prompt-injection patterns, are blocked deterministically before any model call and handed directly to a human."

## 1:05 - 1:30 | Held-Out Eval & Next Step (`eval/report.md`)
"On a locked held-out set, safety recall hit 9 out of 9, non-escalated category accuracy hit 9 out of 9, at roughly $0.00025 per ticket, while exposing two injection regex misses I report openly. Next step is checking my assumptions against your real inbox."
