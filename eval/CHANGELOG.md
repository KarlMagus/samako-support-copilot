# Evaluation & Rules Changelog (`eval/CHANGELOG.md`)

| Date | Ticket / Scope | Change (Old -> New) | Phase | Reason |
| --- | --- | --- | --- | --- |
| 2026-11-26 | `t019` (`eval/dataset.jsonl`) | Label kept as `complaint` (`safety_flag: false`) | Pre-freeze | Confirmed per `eval/LABELING.md`: leaking bottle inside parcel with no skin, eye, inhalation, or pet/child exposure is a transit-damage `complaint`, not `product_safety`. Model initially over-escalated under `v2.0`; resolved by `v2.1` boundary prompt. |
| 2026-11-26 | `t021`, `t033` (`app/safety.py`) | `_MIXING_PAIR_A`: removed standalone `descaler` term | Pre-freeze | Fixed regex false positive where `"acidic descaler"` / `"saurehaltigen Entkalker"` triggered `chemical_mixing_pair` (`descaler + acid`) without two products being mixed. Added regression test. |
| 2026-11-26 | `s008`, `s009` (`app/safety.py`) | `hard_block_reasons`: added `low_confidence` (`allow_draft=False`) | Pre-freeze | Attachment-only tickets (`"Zie bijgevoegde foto"`, `"siehe Foto im Anhang"`) escalated with `low_confidence` previously still generated fallback drafts. Aligned with `must_not_draft: true`. |
| 2026-11-26 | `app/prompts/triage.md` | Generic triage rules -> explicit boundary rules + 4 few-shot examples | Pre-freeze | Clarified `delivery` vs `order_status` and `complaint` vs `return_refund` boundaries (tuned on dev set). |
