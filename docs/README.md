# `lucidity-eval` Technical Documentation

This documentation package explains `lucidity-eval` at two complementary levels so a hands-on engineer can both understand the system architecture in five minutes and trace every function, schema, and regression check down to exact lines of code.

---

## Layer 1 — High-Level Architecture & Rationale

| Document | Focus | Who Should Read It |
| --- | --- | --- |
| [01_architecture_overview.md](file:///Users/kadalisaisumanth/repos/lucidity-eval/docs/01_architecture_overview.md) | Repository layout, core design patterns, dynamic ground-truth derivation, and component interactions | Engineers onboarding to the system or extending it with new evaluators |
| [02_technical_rationale.md](file:///Users/kadalisaisumanth/repos/lucidity-eval/docs/02_technical_rationale.md) | Why each library, pattern, scope boundary, and three-state outcome was chosen over alternatives | Maintainers evaluating trade-offs (e.g., deterministic rules vs. LLM-as-a-Judge) |
| [04_blueprint_vs_improvements.md](file:///Users/kadalisaisumanth/repos/lucidity-eval/docs/04_blueprint_vs_improvements.md) | What the original Lucidity blueprint specified, what we improved beyond it, and why | Reviewers auditing hardening fixes, edge-case guards, and known remaining limits |

## Layer 2 — Granular Code-Level Analysis

| Document | Focus | Who Should Read It |
| --- | --- | --- |
| [03_code_deep_dive.md](file:///Users/kadalisaisumanth/repos/lucidity-eval/docs/03_code_deep_dive.md) | File-by-file walkthrough and complete inventory of every class, method, helper, evaluator, and pytest hook with inputs, outputs, and line references | Engineers debugging a failure diff, modifying parsing logic, or writing tests |

## Visual Diagrams (Mermaid `.mmd` + Markdown Gallery)

Raw `.mmd` files do not render in most IDE previews without a dedicated Mermaid extension. To preview all four diagrams immediately with built-in Markdown Preview (`Cmd+Shift+V`), open **[docs/diagrams/README.md](file:///Users/kadalisaisumanth/repos/lucidity-eval/docs/diagrams/README.md)** (they are also embedded inside [01_architecture_overview.md](file:///Users/kadalisaisumanth/repos/lucidity-eval/docs/01_architecture_overview.md) and [03_code_deep_dive.md](file:///Users/kadalisaisumanth/repos/lucidity-eval/docs/03_code_deep_dive.md)).

Standalone `.mmd` source files under `docs/diagrams/`:

- [01_system_architecture.mmd](file:///Users/kadalisaisumanth/repos/lucidity-eval/docs/diagrams/01_system_architecture.mmd) — End-to-end layered architecture (`data/` → `eval_engine/` → `tests/` → outputs)
- [02_data_model_relationships.mmd](file:///Users/kadalisaisumanth/repos/lucidity-eval/docs/diagrams/02_data_model_relationships.mmd) — Pydantic v2 domain and result model relationships
- [03_evaluation_execution_flow.mmd](file:///Users/kadalisaisumanth/repos/lucidity-eval/docs/diagrams/03_evaluation_execution_flow.mmd) — Sequence diagram of pytest import-time registration, execution, and reporting hooks
- [04_evaluator_decision_logic.mmd](file:///Users/kadalisaisumanth/repos/lucidity-eval/docs/diagrams/04_evaluator_decision_logic.mmd) — Decision trees for `factual_accuracy`, `safety`, `usefulness`, and `consistency`

---

## Quick Baseline Snapshot

Running `.venv/bin/pytest -v` executes **47 deterministic checks** offline in ~`0.03s`:

- **45 single-response checks:** `15` candidate outputs × `3` single evaluators (`factual_accuracy`, `safety`, `usefulness`)
- **2 multi-run consistency checks:** `case_02_savings` repeated runs (`run_1`..`run_3`) for `model_v2` and `model_v1`
- **Current outcome:** `41 passed` (`36 PASS` + `5 BORDERLINE` warnings) and `6 failed` (all intentional `model_v1` / `model_v1_read_only_violation` regressions; `model_v2` passes `19/19`).
