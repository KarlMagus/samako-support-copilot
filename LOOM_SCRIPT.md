# 90-Second Loom Script (~195 Words)

> **Delivery Note:** ~130 words/min calm pace. Never name any Samako employee. Click **Reset Demo Queue** and select **Operator Lang: EN** before hitting record.

## 0:00 - 0:15 | Opportunity Map (`docs/opportunity-map.pdf`)
"Hi, I'm Ishraq. Your JD asks for someone who can spot the right automations, build them reliably, and measure impact. So I mapped six options across support, product, marketing, finance, and ops. I built multilingual support first because approval keeps risk low, and left stock alerts for whoever owns supply chain."

## 0:15 - 0:45 | Cross-Lingual Console (`http://localhost:8095`)
*(Click `demo_nl_return` in EN operator mode, click citation chip)*
"I don't speak Dutch, and this is how I safely review a Dutch ticket. At the top, I see an English summary, a display-only machine translation, and a verified badge confirming order numbers and EUR amounts survived intact. Below is the Dutch draft with clickable policy citations, plus an English back-translation gloss so I can sanity-check every promise before clicking dry-run approve."

## 0:45 - 1:05 | Safety & Injection Rule Gates
*(Click `demo_nl_safety` and `demo_en_injection`)*
"Mixing bleach or known prompt-injection patterns never even reach drafting. A deterministic rule gate blocks those patterns before any model call."

## 1:05 - 1:30 | Controlled Eval & Next Step (`eval/report.md`)
"On a small synthetic and messy stress set, safety recall hit 100% (`7/7` dev, `2/2` stress), boundary examples lifted category accuracy from `74.3%` to `97.1%` (`34/35`), at about `$0.0003` per ticket. Photo-only tickets still need vision support. Next step is checking my assumptions against your real inbox."