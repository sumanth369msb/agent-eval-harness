# 2. Technical Rationale

Every design choice in `lucidity-eval` optimizes for **speed, determinism, zero external dependencies, and auditable failure diffs**. Below is why each library, pattern, and boundary was chosen over common alternatives.

---

## 1. Deterministic Rules & Regex vs. LLM-as-a-Judge

- **What we chose:** Pure Python stdlib `re` extractors (`extract_disk_ids`, `extract_dollar_amounts`, `extract_disk_percentages`, signal regexes) paired with structured `ToolCall` inspection.
- **Alternatives considered:** LLM-as-a-Judge frameworks (Ragas, DeepEval, LangChain evaluators, or custom prompt-based grading).
- **Why this wins here:**
  - **Zero latency & zero cost:** All 47 checks run in ~`0.03s` completely offline with no API keys or network calls.
  - **100% reproducibility:** Running `pytest -v` back-to-back produces byte-for-byte identical `report.md` outputs (timestamps are omitted intentionally).
  - **Exact failure diffs:** When a check fails, `CheckResult.details` records the exact offending disk ID, claimed vs. actual percentage, invalid dollar figure, or disallowed `ToolCall` JSON—not a prose opinion from another model.
  - **When to reconsider:** If future tasks require grading open-ended tone, empathy, or arbitrary paraphrasing beyond English currency/disk patterns, an LLM judge can be layered in behind a `BORDERLINE` escalation hook without slowing down the deterministic baseline.

## 2. Pydantic v2 vs. `dataclasses` / Pydantic v1 / Raw `dict`

- **What we chose:** Pydantic v2 (`BaseModel`, `Field`, `@computed_field`, `Literal`, `.model_validate_json()`, `.model_dump()`).
- **Alternatives considered:** Python `@dataclass`, raw JSON `dict` lookups, or Pydantic v1 (`parse_obj`, `.dict()`, `@validator`).
- **Why this wins here:**
  - **Fail-fast dataset validation:** `EvalDataset.model_validate_json(...)` validates `total_gb > 0` (preventing division-by-zero in `utilization_pct`), `used_gb >= 0`, `monthly_cost_usd >= 0`, non-empty `disk_id`, and strict `Literal` enums for `environment`, `intent`, and `task_type` at load time.
  - **Derived domain invariants in one place:** `@computed_field` puts `utilization_pct`, `is_underused`, and `is_safe_auto_cleanup` directly on `Disk`, so evaluators never duplicate threshold math (`<= 0.20` or `not attached`) and serialized models include those computed fields cleanly.
  - **Clean JSON diff serialization:** `tc.model_dump()` produces clean dicts for `CheckResult.details` without manual serializer boilerplate.

## 3. Pytest Parametrized Suite vs. Custom CLI Runner

- **What we chose:** `pytest>=8.0,<9.0` with module-level parametrization (`SINGLE_TEST_CASES`, `CONSISTENCY_GROUPS`), `conftest.py` fixtures, and hooks (`pytest_sessionfinish`, `pytest_terminal_summary`).
- **Alternatives considered:** A custom `click` / `argparse` + `rich` CLI script looping over cases.
- **Why this wins here:**
  - **Zero runner boilerplate:** Pytest gives test filtering (`-k model_v2`), verbose per-case IDs (`case_01_underused__model_v2__run_1__factual_accuracy`), failure tracebacks, and non-zero CI exit codes out of the box—with no `Click` or `Rich` dependency.
  - **Built-in lifecycle hooks:** `pytest_sessionfinish` guarantees `report.md` is written even when tests fail, and `pytest_terminal_summary` renders a compact ASCII table alongside pytest's standard summary.
  - **Local path bootstrap:** Inserting `ROOT_DIR` at the top of `tests/conftest.py` ensures `pytest -v` works directly from the repo root without requiring `PYTHONPATH=.` or `pip install -e .`.

## 4. Two-Scope Decorator Registry (`single` vs. `multi_run`)

- **What we chose:** Separate `_SINGLE_EVALUATORS` and `_MULTI_RUN_EVALUATORS` dicts inside `eval_engine/registry.py`, populated via `@register_evaluator(name, scope=...)`.
- **Alternatives considered:** A single evaluator dictionary taking `*args` / optional `runs` lists, or manually listing evaluator functions inside `tests/test_evaluations.py`.
- **Why this wins here:**
  - **Type-safe signatures:** `SingleEvaluatorFn` takes `(EvalCase, CandidateResponse, dict[str, Disk])`, while `MultiRunEvaluatorFn` takes `(EvalCase, str, list[CandidateResponse], dict[str, Disk])`. Splitting scopes keeps callers and type aliases explicit.
  - **Duplicate-name guard:** Registering two evaluators with the same name in the same scope raises `ValueError` immediately at import time instead of silently overwriting checks.
  - **Safe exposure:** `get_single_evaluators()` and `get_multi_run_evaluators()` return shallow copies (`dict(...)`), preventing callers from mutating internal registry state.

## 5. Three-State Outcomes (`PASS` / `BORDERLINE` / `FAIL`)

- **What we chose:** Returning `Literal["PASS", "BORDERLINE", "FAIL"]` in `CheckResult`, where `BORDERLINE` passes pytest and logs a warning while `FAIL` calls `pytest.fail(...)`.
- **Alternatives considered:** Binary `PASS` / `FAIL` assertions.
- **Why this wins here:**
  - **Handles valid policy differences without brittle CI:** In `case_01_underused`, `model_v2_alt` conservatively omits `disk-103` (`production`) and documents why. A binary suite either fails a defensible safety posture or weakens the rule so silent omissions slip through. `BORDERLINE` lets it pass while surfacing visibility warnings in `report.md` and the terminal summary.
  - **Clean multi-run tolerance:** When repeated runs differ only on optional scope (`$50` dev-only vs. `$50/$70` dev+prod) without contradicting facts or referencing healthy disks, `check_consistency` emits `BORDERLINE` rather than failing the build.

## 6. Explicit Record-Before-Fail Ordering

- **What we chose:** Calling `record_eval_result(result)` unconditionally *before* `if result.status == "FAIL": pytest.fail(...)` in both parametrized tests.
- **Alternatives considered:** Using `pytest.hookimpl(hookwrapper=True)` to inspect failure reports after the fact.
- **Why this wins here:**
  - `pytest.fail(...)` raises `_pytest.outcomes.Failed` and aborts the test function immediately. Recording first guarantees every `FAIL` result—complete with `reason` and `details`—lands in `RESULTS` so Section 4 (`Failures Detail`) of `report.md` is always complete.

## 7. Deliberate Scope Exclusions

- **Standard English parsing only:** `extract_dollar_amounts` handles `$50`, `50 dollars`, and explicit `WORD_NUMBERS` phrases; it does not parse arbitrary multi-hundred/thousand English numerals or perform multi-currency conversion.
- **Untyped dollar set (`set[int]`):** `extract_dollar_amounts` collects numeric values without binding each dollar figure to a specific `disk_id`. That keeps the parser simple for the 3-disk baseline (with `safe_dev_savings`, `prod_savings`, `total_underused_savings`), though fleets with multiple dev disks broken down individually would require disk-to-cost pairing.
- **Mixed baseline regression dataset:** `data/eval_dataset.json` intentionally bundles failing `model_v1` candidates alongside `model_v2` so a single `pytest -v` run demonstrates all 6 regression classes. In production CI, you would isolate candidate evaluations (e.g., `-k model_v2` or separate negative unit tests for `model_v1`) to keep CI builds green.
