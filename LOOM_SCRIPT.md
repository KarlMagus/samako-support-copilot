# 90-Second Loom Script

> **Delivery Note:** ~130 words/min calm pace (~196 spoken words). Never name any Samako employee or title. Click **Reset Demo Queue** and select **Operator Lang: EN** before recording.

## 0:00 - 0:15 | Opportunity Map (`docs/opportunity-map.pdf`)
"Hi, I'm Ishraq. Your role asks for someone who can spot what's worth automating, build it properly, and measure it. So I mapped six options across marketing, finance, ops, and support. I built multilingual support first because approval keeps risk low, and left stock alerts to scope with whoever owns supply chain."

## 0:15 - 0:45 | Cross-Lingual Console (`http://localhost:8095`)
*(Click `demo_nl_return` in EN mode, click the citation chip)*
"I don't speak Dutch, so I built the console around how I'd review a Dutch ticket safely. At the top is a one-line English summary, a translation, and a check that order numbers and amounts still match. Below is the Dutch draft with highlighted policy lines, plus an English back-translation before clicking dry-run approve."

## 0:45 - 1:05 | Known-Pattern Rule Gates
*(Click `demo_nl_safety` and `demo_en_injection`)*
"For safety questions like mixing bleach, and known prompt-injection patterns, a rule gate catches them before any model call and hands them straight to a human with no draft."

## 1:05 - 1:30 | Locked Held-Out Eval & Next Steps (`eval/report.md`)
"On 30 held-out tickets I hadn't tuned on, safety recall was nine out of nine and non-escalated category accuracy was nine out of nine, at about $0.00025 per ticket. It also missed a few things, including two injection phrasings and an over-broad bleach match, listed in the report with fixes. I'd validate this on your real tickets next."
