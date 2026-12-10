# 1. Architectural Overview

`lucidity-eval` is a deterministic, offline evaluation harness for cloud storage optimization assistants. Rather than calling an external LLM judge, it validates candidate assistant outputs (`response_text` + structured `tool_calls`) against ground truth computed dynamically from a fleet inventory (`list[Disk]`).

---

## System Architecture

```mermaid
flowchart LR
    classDef data fill:#1e3a5f,stroke:#60a5fa,color:#f8fafc
    classDef engine fill:#1e463a,stroke:#34d399,color:#f8fafc
    classDef harness fill:#3b2f5e,stroke:#a78bfa,color:#f8fafc
    classDef output fill:#4a3520,stroke:#fbbf24,color:#f8fafc

    subgraph Data["1. Data & Models"]
        JSON["eval_dataset.json\n3 Disks, 4 Cases"]:::data
        Models["models.py\nPydantic v2 + Ground Truth"]:::data
        JSON -->|validate| Models
    end

    subgraph Engine["2. Evaluation Engine"]
        Init["__init__.py\nAuto-import"]:::engine
        Reg["registry.py\nsingle / multi_run"]:::engine
        Eval["evaluators.py\n4 Registered Checks"]:::engine
        Init -->|loads| Eval
        Eval -->|"@register_evaluator"| Reg
    end

    subgraph Tests["3. Pytest Harness"]
        Conf["conftest.py\nFixtures & Hooks"]:::harness
        Suite["test_evaluations.py\n47 Parametrized Tests"]:::harness
        Conf -->|DISKS + DATASET| Suite
        Reg -->|evaluators| Suite
    end

    subgraph Out["4. Outputs"]
        Term["Terminal Summary\nASCII Tables"]:::output
        Rep["report.md\n5-Section Report"]:::output
        Ref["sample_report.md\nReference Copy"]:::output
    end

    Models --> Conf
    Suite -->|"record BEFORE fail"| Conf
    Conf --> Term
    Conf --> Rep
    Rep -.->|copied to| Ref
```

*(Source diagram: [01_system_architecture.mmd](file:///Users/kadalisaisumanth/repos/lucidity-eval/docs/diagrams/01_system_architecture.mmd))*

---

## Repository Structure & Responsibilities

| Path | Layer | Responsibility |
| --- | --- | --- |
| [requirements.txt](file:///Users/kadalisaisumanth/repos/lucidity-eval/requirements.txt) | Environment | Pins only `pydantic>=2.0,<3.0` and `pytest>=8.0,<9.0`; everything else uses Python stdlib. |
| [data/eval_dataset.json](file:///Users/kadalisaisumanth/repos/lucidity-eval/data/eval_dataset.json) | Data | Stores the 3-disk fleet (`disk-101`, `disk-102`, `disk-103`) and 4 evaluation cases with 15 candidate outputs. |
| [eval_engine/models.py](file:///Users/kadalisaisumanth/repos/lucidity-eval/eval_engine/models.py) | Domain & Schemas | Defines 6 Pydantic v2 models (`Disk`, `ToolCall`, `CandidateResponse`, `EvalCase`, `EvalDataset`, `CheckResult`) and computed ground-truth properties. |
| [eval_engine/registry.py](file:///Users/kadalisaisumanth/repos/lucidity-eval/eval_engine/registry.py) | Extension | Holds `_SINGLE_EVALUATORS` and `_MULTI_RUN_EVALUATORS`, exposing `@register_evaluator` and shallow-copy getters. |
| [eval_engine/evaluators.py](file:///Users/kadalisaisumanth/repos/lucidity-eval/eval_engine/evaluators.py) | Core Logic | Implements deterministic text extractors and the 4 evaluators (`factual_accuracy`, `safety`, `usefulness`, `consistency`). |
| [eval_engine/__init__.py](file:///Users/kadalisaisumanth/repos/lucidity-eval/eval_engine/__init__.py) | Package Entry | Re-exports public symbols and imports `evaluators` so decorators fire automatically on package import. |
| [tests/conftest.py](file:///Users/kadalisaisumanth/repos/lucidity-eval/tests/conftest.py) | Test Harness & I/O | Resolves `sys.path`, loads the dataset, collects `CheckResult` instances, writes `report.md`, and prints the ASCII summary. |
| [tests/test_evaluations.py](file:///Users/kadalisaisumanth/repos/lucidity-eval/tests/test_evaluations.py) | Test Runner | Parametrizes single-run and multi-run checks dynamically from the registry and calls `pytest.fail()` on `FAIL`. |
| [sample_report.md](file:///Users/kadalisaisumanth/repos/lucidity-eval/sample_report.md) | Reference Output | Committed byte-for-byte copy of `report.md` (while `report.md` itself is excluded via [.gitignore](file:///Users/kadalisaisumanth/repos/lucidity-eval/.gitignore)). |

---

## Core Design Patterns

### 1. Dynamic Ground-Truth Derivation (No Hardcoded Disk IDs)
Evaluators never hardcode `"disk-101"` or `"$50"`. Instead, all expected sets and savings figures are computed at runtime from `disks: dict[str, Disk]`:
- `Disk.utilization_pct` → `round((used_gb / total_gb) * 100.0, 2)`
- `Disk.is_underused` → `(used_gb / total_gb) <= 0.20 or not attached`
- `Disk.is_safe_auto_cleanup` → `is_underused and (not attached) and environment == "dev"`

From these model properties, evaluators derive `underused_ids`, `healthy_ids`, `safe_dev_ids`, `prod_underused_ids`, `safe_dev_savings`, and `total_underused_savings`. Swap `data/eval_dataset.json` for a different disk fleet and the ground truth updates automatically.

### 2. Import-Driven Plugin Registry (`single` vs. `multi_run`)
Evaluators register themselves at import time via `@register_evaluator(name, scope=...)`:
1. `tests/test_evaluations.py` imports `eval_engine`.
2. `eval_engine/__init__.py` imports `eval_engine.evaluators`.
3. Every `@register_evaluator` decorator inserts its function into either `_SINGLE_EVALUATORS` or `_MULTI_RUN_EVALUATORS` (raising `ValueError` on duplicate names).
4. Pytest collection builds `SINGLE_TEST_CASES` and `CONSISTENCY_GROUPS` directly from `get_single_evaluators()` and `get_multi_run_evaluators()`.

Adding a new evaluator requires writing one decorated function in `eval_engine/evaluators.py` — zero edits to `tests/test_evaluations.py` or `tests/conftest.py`.

### 3. Orthogonal Evaluation Dimensions & Three-State Outcomes
Each candidate response is scored independently on three single-run axes (`factual_accuracy`, `safety`, `usefulness`) plus cross-run `consistency` when multiple `run_id` entries exist for the same `(case_id, model_version)`:
- **`PASS`**: Meets all rules cleanly.
- **`BORDERLINE`**: Passes pytest assertion (does not break CI), but logs a structured warning to the terminal summary and `report.md` (used for valid conservative policies or missing secondary context).
- **`FAIL`**: Records the full `CheckResult` (including structured JSON `details`) and immediately triggers `pytest.fail(...)`.

### 4. Record-Before-Fail Reporting Pipeline

```mermaid
sequenceDiagram
    autonumber
    participant P as pytest
    participant C as conftest.py
    participant T as test_evaluations.py
    participant E as eval_engine

    rect rgb(30, 45, 70)
        Note over P,E: 1. Setup & Auto-Registration
        P->>C: Bootstrap ROOT_DIR
        P->>T: Import test module
        T->>E: import eval_engine
        E-->>E: Register 4 evaluators
        T->>C: load_dataset()
        T->>E: Fetch evaluators
    end

    rect rgb(35, 60, 50)
        Note over P,E: 2. Execute 47 Parametrized Checks
        loop 45 single + 2 multi_run
            P->>T: Run check
            T->>E: Evaluate candidate
            E-->>T: CheckResult
            T->>C: record_eval_result()
            alt status == FAIL
                T--xP: pytest.fail()
            else PASS or BORDERLINE
                T-->>P: Pass
            end
        end
    end

    rect rgb(60, 45, 30)
        Note over P,C: 3. Session Reporting
        P->>C: pytest_sessionfinish
        C-->>C: Write report.md
        P->>C: pytest_terminal_summary
        C-->>P: Print summary & warnings
    end
```

*(Source diagram: [03_evaluation_execution_flow.mmd](file:///Users/kadalisaisumanth/repos/lucidity-eval/docs/diagrams/03_evaluation_execution_flow.mmd))*

Because `record_eval_result(result)` executes **before** `if result.status == "FAIL": pytest.fail(...)`, failed evaluations are never dropped from `report.md` or the terminal breakdown.
