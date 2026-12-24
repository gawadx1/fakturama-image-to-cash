# System Architecture — Fakturama Image-to-Cash (`f2c`)

This document describes the module structure, runtime data flow, UI grounding architecture, and persistence verification layer implemented in `src/f2c/`.

---

## 1. System Architecture Diagram

![System Architecture Diagram](../assets/diagrams/system_architecture.svg)

*Exported diagrams: [SVG](../assets/diagrams/system_architecture.svg) | [PNG](../assets/diagrams/system_architecture.png)*

```mermaid
flowchart TB
    subgraph Entry["Entry Points"]
        CLI["CLI (src/f2c/cli.py)<br/>Typer: doctor, extract, run, verify, inspect, gui"]
        GUI["Desktop GUI (src/f2c/gui/)<br/>Tkinter App + Worker Thread + Event Queue"]
    end

    subgraph Extract["Extraction & Validation (src/f2c/extract/)"]
        OCR["ocr.py<br/>2x Upscale + EasyOCR / Tesseract<br/>Spatial Layout Reconstruction"]
        LLM["llm.py + schema.py<br/>Groq Tool Call (openai/gpt-oss-120b)<br/>Optional: Anthropic / Vision Mode"]
        NORM["pipeline.py + models.py<br/>SHA-256 Cache + Pydantic OrderDoc (Decimal)"]
        VAL["validate.py<br/>Deterministic Reconciliation Gate"]
    end

    subgraph Flow["Automation Orchestrator (src/f2c/flow/)"]
        ORCH["orchestrator.py<br/>Linear 6-Stage State Machine"]
        CTX["context.py<br/>Ctx Verbs + StepAttempts + FlowState"]
        STAGES["Stage Modules<br/>prerequisites | order_header | debtor<br/>items | finalize_order | invoice"]
        ART["artifacts.py<br/>report.json, report.md, Screenshots, Tracebacks"]
    end

    subgraph UI["Windows UIA Layer (src/f2c/ui/)"]
        APP["app.py + dpi.py<br/>FakturamaApp Launch/Attach + Foreground"]
        RES["resolver.py + selectors.yaml<br/>115 Controls, 235 Multi-Tier Strategies"]
        UIA["uia.py + waits.py<br/>COM UIA Element + Real SendKeys"]
        GRID["grid.py + vision_locator.py<br/>SWT NatTable Geometry + Cell Editor + OCR"]
    end

    subgraph Target["External System Under Automation"]
        FKT["Fakturama 2.2.0<br/>Eclipse RCP / SWT Desktop"]
        HSQL[("HSQLDB 2.7.4<br/>Database.script + Database.log")]
    end

    subgraph Verify["Verification Layer (src/f2c/verify/)"]
        UIV["ui_readback.py<br/>Documents Table UI Check"]
        DBV["db.py<br/>Read-Only HSQLDB SQL Parser"]
    end

    CLI --> OCR
    GUI --> OCR
    OCR --> LLM --> NORM --> VAL
    VAL --> ORCH
    ORCH --> CTX --> STAGES
    ORCH --> ART
    STAGES --> RES
    STAGES --> GRID
    RES --> UIA
    APP --> FKT
    UIA --> FKT
    GRID --> FKT
    FKT --> HSQL
    ORCH --> DBV
    CLI --> UIV
    UIV --> FKT
    DBV --> HSQL
```

---

## 2. Package & Module Responsibilities

| Module | Responsibility |
|---|---|
| `src/f2c/config.py` | Loads `.env` into `SETTINGS` (`provider`, `model`, `extraction_mode`, `ocr_engine`, `fakturama_exe`, `workspace`, timeouts, retry counts). |
| `src/f2c/models.py` | Pydantic v2 models (`Address`, `Item`, `OrderDoc`, `DebtorMatch`, `ProductMatch`, `VatRow`) with `Decimal` money math and `PAYMENT_CODE_MAP`. |
| `src/f2c/errors.py` | Typed exception hierarchy: `F2CError`, `ExtractionError`, `ReconciliationError`, `LocatorError`, `TimeoutError_`, `VerificationError`, `ManualReviewRequired`. |
| `src/f2c/artifacts.py` | Creates `out/run-<YYYYMMDD-HHMMSS>/`, tracks `StepRecord` entries, captures screenshots, emits live listener events to the GUI, writes `report.json` and `report.md`. |
| `src/f2c/extract/ocr.py` | Runs EasyOCR (default, 2× upscale, `text_threshold=0.5`, `low_text=0.3`, `min_size=5`) or Tesseract fallback; groups bounding boxes into visual lines and column-aligned text. |
| `src/f2c/extract/llm.py` & `schema.py` | Invokes Groq chat-completions (or optional Anthropic) with a strict JSON tool schema (`extract_order`) to structure OCR layout text. |
| `src/f2c/extract/pipeline.py` | Orchestrates cache lookup (`out/extraction-cache/<sha256>.json`), date/number normalization, `OrderDoc` construction, and reconciliation. |
| `src/f2c/extract/validate.py` | Deterministic `reconcile(doc, strict=True)` checking line totals, net/VAT/gross sums, payment-date consistency, and required debtor fields. |
| `src/f2c/flow/orchestrator.py` | Runs `STAGES` (`0` through `5`), catches `ManualReviewRequired` vs general exceptions, persists `FlowState`, and optionally runs DB verification. |
| `src/f2c/flow/context.py` | Defines `FlowState`, `StepAttempts` retry harness (with `precondition` and `recover` callbacks), and high-level UI verbs (`click`, `set_text`, `set_date`, `choose`, `save`, `activate_order`). |
| `src/f2c/flow/*.py` | Stage implementations: `prerequisites.py`, `payment.py`, `vat.py`, `order_header.py`, `debtor.py`, `product.py`, `items.py`, `finalize_order.py`, `invoice.py`, `dialogs.py`, `formats.py`. |
| `src/f2c/ui/resolver.py` & `selectors.yaml` | Resolves 115 logical control names using 235 ordered strategies (`uia`: 153, `anchor`: 69, `template`: 7, `ocr`: 5, `hotkey`: 1) and tracks tier hit statistics. |
| `src/f2c/ui/grid.py` | Measures SWT NatTable column headers and row pitches via OpenCV/OCR, clicks cells to open transient SWT in-cell editors (`Edit`/`ComboBox`), and OCRs read-only cells (`Price`). |
| `src/f2c/verify/db.py` | Parses HSQLDB `CREATE MEMORY TABLE` definitions and `INSERT INTO` statements from `Database.script` + `Database.log` to verify committed records. |
| `src/f2c/gui/` | Tkinter desktop app (`app.py`, `theme.py`, `widgets.py`) running OCR, Groq validation, and Fakturama automation on a daemon thread while pumping UI updates via `queue.Queue`. |

---

## 3. Sequence Diagram — End-to-End Interaction

![End-to-End Sequence Diagram](../assets/diagrams/execution_sequence.svg)

*Exported diagrams: [SVG](../assets/diagrams/execution_sequence.svg) | [PNG](../assets/diagrams/execution_sequence.png)*

```mermaid
sequenceDiagram
    actor User
    participant Front as CLI / Tkinter GUI
    participant Ext as Extract Pipeline (OCR + Groq + Decimal)
    participant Orch as Flow Orchestrator (FlowState)
    participant UIA as UIA Resolver & SWT Grid
    participant Fkt as Fakturama 2.2.0 (SWT)
    participant DB as HSQLDB (.script + .log)

    User->>Front: Provide order image & trigger run
    Front->>Ext: extract_order(image_path)
    Ext->>Ext: EasyOCR (2x upscale) -> layout_text
    Ext->>Ext: Groq tool call -> OrderDoc
    Ext->>Ext: reconcile() in Decimal
    alt Reconciliation fails
        Ext-->>Front: Raise ReconciliationError (UI untouched)
    else Reconciliation passes
        Ext-->>Front: Validated OrderDoc
        Front->>Orch: run_flow(doc, listener)
        Orch->>UIA: Attach/Launch & normalise Fakturama
        UIA->>Fkt: Focus SWT_Window main shell
        loop Stages 0..5 (Prerequisites, Order, Debtor, Items, Finalize, Invoice)
            Orch->>UIA: Resolve logical control (selectors.yaml)
            UIA->>Fkt: Click / SendKeys / In-cell Editor / Save
            Fkt->>DB: Persist committed entities
            Orch-->>Front: Emit step-begin / step-end + screenshot
        end
        opt verify_db enabled and flow status ok
            Orch->>DB: Read-only parse Database.script + Database.log
            DB-->>Orch: Verification result (ok / problems)
        end
        Orch-->>Front: RunArtifacts (report.json, screenshots)
    end
```

---

## 4. `FlowState` Tracking

`src/f2c/flow/context.py` defines `FlowState` as an in-memory dataclass serialized into `report.json` under `"flow_state"` at the end of every run:

- `debtor_created: bool`
- `payment_method_created: bool`
- `vats_created: List[str]`
- `products_created: List[str]`
- `order_number: str`
- `invoice_number: str`
- `order_saved: bool`
- `invoice_saved: bool`
- `lines_entered: int`

> **Important:** While `FlowState`'s docstring notes `"also the resume key"`, the current `orchestrator.py` and `cli.py` do **not** yet accept a persisted `FlowState` or `--start-from` argument to resume an interrupted run. See [FUTURE_ROADMAP.md](FUTURE_ROADMAP.md#2-resume-from-a-failed-step).
