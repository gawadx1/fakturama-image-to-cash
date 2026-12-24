# Design Document — Fakturama Image-to-Cash (`f2c`)

**Project:** `fakturama-image-to-cash` (`f2c 0.1.0`)  
**Target Environment:** Windows 10/11, Python 3.12 (`>=3.9`), Fakturama 2.2.0 (Eclipse RCP / SWT + HSQLDB 2.7.4)  
**Document Purpose:** Concise engineering design specification explaining goals, architecture, key decisions, safety invariants, trade-offs, and verified boundaries.

---

## 1. Problem Definition

Entering incoming sales-order images into Fakturama manually requires navigating multiple editors (Payment Terms, VAT Rates, Contacts/Debtors, Products, Orders, Invoices), matching existing master data without creating duplicates, calculating gross product prices from net order lines, applying discounts, and marking payments. Manual entry is slow and introduces silent accounting errors.

`f2c` automates this **Image-to-Cash** workflow end-to-end by combining deterministic optical extraction and validation with Windows UI Automation (UIA) against the live Fakturama desktop application.

---

## 2. Goals, Scope, and Non-Goals

### Goals
1. **Accurate, inspectable extraction:** Convert a raster sales-order image into a strongly typed `OrderDoc` with exact `Decimal` arithmetic.
2. **Fail-closed financial validation:** Refuse to touch Fakturama if line items, discounts, VAT, totals, or payment dates fail deterministic reconciliation.
3. **Order-first desktop automation:** Drive Fakturama's real UI across six sequential stages (prerequisites → Order header → Debtor → Products/Items → Order save & Invoice conversion → Invoice payment & save).
4. **Independent persistence verification:** Confirm committed rows directly in Fakturama's embedded HSQLDB files (`Database.script` + `Database.log`).
5. **Human-readable audit trail:** Record per-step timings, locator tiers, screenshots, and `FlowState` into `out/run-<timestamp>/report.json`.

### Non-Goals (Current Scope)
- Direct SQL writes into Fakturama's HSQLDB database (explicitly prohibited; all writes must go through Fakturama's UI).
- Headless or cross-platform (Linux/macOS) Fakturama automation (Windows UIA is required).
- Automated recovery across separate process invocations (resume-from-failed-step is tracked as a roadmap item, not yet implemented).

---

## 3. Requirements Summary

| Category | Requirement | Actual Implementation Status |
|---|---|---|
| **Functional** | Extract order header, debtor, addresses, payment, items, and totals from image | Implemented & verified on `fixtures/sample_order.png` |
| **Functional** | Reconcile all monetary values in `Decimal` before UI automation | Implemented (`src/f2c/extract/validate.py`) & verified |
| **Functional** | Reuse exact existing master data; stop on ambiguity (`ManualReviewRequired`) | Implemented; duplicate detection on Payment/VAT NatTables has known gaps on re-runs |
| **Functional** | Create Order, convert to linked Invoice, mark `PAID` with payment date | Implemented in code; local unmodified runs blocked in Stage 3 before Stages 4–5 completed |
| **Safety** | Never silently guess on ambiguous matches or arithmetic errors | Enforced via `ManualReviewRequired` and `ReconciliationError` |
| **Verification** | Confirm persisted records in HSQLDB without locking Fakturama | Implemented (`src/f2c/verify/db.py`) & verified |

---

## 4. High-Level Architecture

The system is structured into five decoupled Python subpackages under `src/f2c/`:

1. **`extract/`** — 2× upscaled EasyOCR (optional Tesseract fallback) → spatial layout rendering → Groq tool-schema LLM structuring (`openai/gpt-oss-120b`) → Pydantic `OrderDoc` normalization → deterministic `Decimal` reconciliation.
2. **`ui/`** — `FakturamaApp` process/window manager, YAML-driven 4-tier `Resolver` (`selectors.yaml`), Win32/UIA element wrapper (`uia.py`), DPI normalization (`dpi.py`), and visual NatTable `Grid` helper (`grid.py`).
3. **`flow/`** — Linear stage orchestrator (`orchestrator.py`), shared execution context and `FlowState` (`context.py`), plus six stage modules (`prerequisites`, `order_header`, `debtor`, `items`, `finalize_order`, `invoice`).
4. **`verify/`** — UI readback (`ui_readback.py`) and read-only HSQLDB SQL log/script parser (`db.py`).
5. **`cli.py` & `gui/`** — Typer CLI and Tkinter desktop studio consuming live `RunArtifacts` events over a thread-safe queue.

---

## 5. Key Design Decisions

### 5.1 OCR-First Extraction + Tool-Schema LLM (*Transcribe, Never Compute*)
Instead of relying solely on a vision LLM, `f2c` separates **pixel transcription** (EasyOCR on a 2× upscaled image with lowered detection thresholds to prevent single-digit quantities like `2` and `3` from disappearing) from **schema structuring** (Groq text model via function/tool calling). This makes raw OCR text inspectable, deterministic, cacheable by image SHA-256, and traceable when the LLM repairs an OCR typo.

### 5.2 Exact `Decimal` Validation Gate
All prices, quantities, discounts, VAT rates, and totals are stored as `Decimal` with commercial half-up rounding (`ROUND_HALF_UP`). `reconcile()` enforces `0.00` line tolerance and `0.01` total tolerance before Fakturama is touched. Any discrepancy raises `ReconciliationError` and halts execution.

### 5.3 Real Keystrokes Over `ValuePattern.SetValue`
Testing against Eclipse SWT revealed that UIA `ValuePattern.SetValue` updates visible widget text without firing SWT `ModifyListener` events—causing dates to revert and contact fields to persist as `NULL`. `Element.set_text()` therefore defaults to real keystrokes (`SendKeys`) with readback verification.

### 5.4 Declarative 4-Tier Locator Registry (`selectors.yaml`)
Rather than hardcoding screen coordinates, `selectors.yaml` defines 115 logical controls with 235 fallback strategies across UIA properties, label-relative anchor geometry, OpenCV template matching, OCR, and hotkeys. All tests enforce `test_no_hardcoded_coords.py`.

### 5.5 Order-First Workflow
The orchestrator creates prerequisites first (Payment Method, VAT), opens a single `New Order`, resolves or creates the Debtor and Products while keeping the Order tab open, completes all line items, saves the Order once, and converts it to a linked Invoice via Fakturama's native follow-up document action. This guarantees native Order↔Invoice transaction linkage (`TRANSACTIONID`).

### 5.6 Read-Only HSQLDB Text Parser (No JDBC)
Fakturama 2.2.0 uses embedded HSQLDB 2.7.4, which writes `MEMORY` table DDL/rows to plain-text `Database.script` and live uncommitted-to-checkpoint transactions to `Database.log`. Parsing both files read-only avoids JDBC/JVM dependencies and HSQLDB exclusive file locks while verifying true disk persistence.

---

## 6. Error Handling, Recovery, and Human Oversight

- **Recoverable transient UI errors** (focus drift, layout settle lag) are wrapped in `Ctx.retried_step` (default 3 attempts) with foreground re-assertion and optional `precondition` checks (e.g., verifying whether a product line already landed before retrying a picker).
- **Non-idempotent actions** (`Save`, record creation) use single-attempt `Ctx.step` so retries never create duplicate records.
- **Ambiguity gates** raise `ManualReviewRequired` (never swallowed), halting the run and saving a screenshot + traceback + `report.json` for human inspection.
- **Current recovery gap:** Although `FlowState` records completed milestones in `report.json`, cross-run resume (`--start-from`) is **not yet implemented**.

---

## 7. Security & Operational Controls

- API keys (`GROQ_API_KEY`, optional `ANTHROPIC_API_KEY`) are loaded strictly from local `.env` (gitignored) and never written into artifacts or logs.
- Automation runs must target a **disposable Fakturama workspace** (`-data <disposable-meta>`, `F2C_WORKSPACE=<disposable-test>`) isolated from production accounting data.
- Human oversight is built into both the CLI (`--dry-run`, `--stop-after`, `extract` preview) and the desktop GUI (separate `1 · OCR`, `2 · Groq`, `3 · UI` triggers and step-level screenshot inspection).

---

## 8. Trade-Offs and Current Limitations

| Design Choice | Benefit | Trade-Off / Observed Limitation |
|---|---|---|
| Driving Eclipse SWT via UIA + visual NatTable grid | Zero modifications to Fakturama; authentic UI execution | Fragile under focus loss; `Select a product` dialog premature closure and Fakturama `Application Hang` observed in local tests |
| OCR-based table reading for NatTable lists | Works when SWT omits UIA table children | Missed existing `Bank Transfer`/`VAT 19%` rows on re-runs (creating duplicates); `$` misread as `5` in `en/US` locale |
| Skipping SWT address-role multi-select (`Step 2.8`) | Avoided blocking Debtor creation | Differing delivery address (`Beusselstrasse 44`) is not created in Fakturama |
| Read-only HSQLDB `.script`/`.log` parser | No JDBC/locking overhead | Relies on HSQLDB checkpointing initial DDL into `Database.script` at least once |

For concrete engineering plans to close each gap, see [FUTURE_ROADMAP.md](FUTURE_ROADMAP.md).
