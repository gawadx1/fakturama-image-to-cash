<div align="center">

<h1>Fakturama Image-to-Cash</h1>

<p><b>Automated sales-order extraction, deterministic <code>Decimal</code> financial validation, and Windows UI Automation for Fakturama &mdash; driving the real desktop user interface rather than writing business records directly to the database.</b></p>

<p>
<img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0E2338?style=flat-square" alt="Windows 10 or 11">
<img src="https://img.shields.io/badge/Python-3.9%2B-1B4F8A?style=flat-square" alt="Python 3.9+">
<img src="https://img.shields.io/badge/Fakturama-2.2.0-2E7DD1?style=flat-square" alt="Fakturama 2.2.0">
<img src="https://img.shields.io/badge/OCR-EasyOCR-1D6F8A?style=flat-square" alt="OCR: EasyOCR">
<img src="https://img.shields.io/badge/LLM-Groq%20gpt--oss--120b-1D6F8A?style=flat-square" alt="LLM: Groq openai/gpt-oss-120b">
<img src="https://img.shields.io/badge/Unit%20Tests-155%20passing-17864A?style=flat-square" alt="155 unit tests passing">
</p>

</div>

---

## Contents

| Section | Summary |
|---|---|
| [1. Project Overview](#1-project-overview) | Scope, design boundaries, and demonstrated vs. implemented execution |
| [2. Deliverables](#2-deliverables) | Word reports, supporting markdown docs, diagrams, and evidence |
| [3. Features](#3-features) | Core extraction, validation, UI automation, and verification capabilities |
| [4. Architecture](#4-architecture) | Layered system overview, module map, and Studio frontend |
| [5. Workflow](#5-workflow) | Order-First stage model, error gates, and recovery semantics |
| [6. Installation and Setup](#6-installation-and-setup) | Prerequisites, virtual environment, and `.env` configuration |
| [7. Running the Application (GUI and CLI)](#7-running-the-application-gui-and-cli) | Desktop Studio and verified PowerShell CLI commands |
| [8. Screenshots and Execution Evidence](#8-screenshots-and-execution-evidence) | Genuine local captures from the disposable workspace run |
| [9. Extraction and Validation](#9-extraction-and-validation) | EasyOCR layout grid, Groq tool schema, and `Decimal` gate |
| [10. UI Automation and Control Resolution](#10-ui-automation-and-control-resolution) | 4-tier grounding cascade (`115` controls / `235` strategies) |
| [11. Database Verification](#11-database-verification) | Read-only HSQLDB 2.7.4 oracle and recorded verification output |
| [12. Testing](#12-testing) | Offline `pytest` results (`155 passed`) vs. live desktop runs |
| [13. Production Workspace Safety](#13-production-workspace-safety) | Mandatory `-data` isolation procedure to protect production data |
| [14. Known Limitations](#14-known-limitations) | Observed UI/OCR constraints and execution stop boundaries |
| [15. If I Had 3 More Hours](#15-if-i-had-3-more-hours) | Prioritized next engineering improvements |
| [16. Project Structure](#16-project-structure) | Repository and documentation directory layout |

---

## 1. Project Overview

**Fakturama Image-to-Cash** automates sales-order entry into **Fakturama 2.2.0** on Windows starting from a single sales-order image. The pipeline separates document understanding from desktop automation behind a deterministic validation boundary:

<table>
<tr>
<td width="50%" valign="top">

**Extraction (`src/f2c/extract/`)**
- Upscaled 2&times; **EasyOCR** (or optional Tesseract) renders a column-preserving spatial transcription.
- **Groq** (`openai/gpt-oss-120b`, or optional Anthropic) structures the text into a strict tool schema under the rule *transcribe, never compute*.
- Pydantic `OrderDoc` models store every price, quantity, discount, and tax rate as Python `Decimal`.
- Independent reconciliation verifies every line item, subtotal, VAT total, gross total, and payment rule before any UI action begins.

</td>
<td width="50%" valign="top">

**Automation (`src/f2c/flow/`, `src/f2c/ui/`, `src/f2c/verify/`)**
- Drives Fakturama&rsquo;s native Eclipse/SWT controls via Microsoft UI Automation (UIA) with zero hardcoded screen coordinates.
- Ensures master-data prerequisites (Payment Method and VAT rates) exist before editing documents, reusing exact matches when present.
- Follows an **Order-First** flow: keeps one Order tab open while creating/selecting the Debtor and each Product, entering item lines, and saving the Order.
- Implements follow-up Invoice creation and read-only HSQLDB persistence verification.

</td>
</tr>
</table>

### Execution Scope and Current Evidence

| Layer | Status &amp; Factual Scope |
|---|---|
| **Implemented Pipeline** | Complete modular implementation across `extract/`, `gui/`, `ui/`, `flow/` (Stages 0–5), and `verify/` (`ui_readback.py` + `db.py`). |
| **Offline Unit Tests** | **`155 passed in 0.71s`** (`python -m pytest -q`) covering extraction arithmetic, matching rules, geometry, locale formatting, retry logic, selector registry integrity, and static no-hardcoded-coordinates checks. Unit-test success validates pure logic and does not substitute for live end-to-end desktop execution. |
| **Demonstrated Live Execution** | Verified on Windows 11 against Fakturama 2.2.0 in an isolated disposable workspace (`D:\Fakturama2-Disposable-Test`). Extraction read **80 words** (`~0.89` mean confidence) from `fixtures/sample_order.png` and reconciled `570.00` net / `108.30` VAT / `678.30` gross. In clean run `run-20261224-210120`, **60 of 61 executed steps succeeded** (Step `2.8` logged as a documented deviation): Payment Method (`Bank Transfer`), `VAT 19%`, Order header (`PO000001`), Customer (`Northstar Office GmbH`), both Products (`CHR-ERG-01`, `MAT-DESK-02`), both Order lines, exact totals, and Order persistence (`PO000001` saved) were demonstrated and confirmed in HSQLDB. |
| **Execution Stop Boundary** | An earlier baseline run stopped near Step `3.13` after the Fakturama window disappeared; clean run `run-20261224-210120` halted cleanly with `manual-review` at **Step `4.5`** because Fakturama&rsquo;s `Documents` table visually truncated `WEB-2026-0714-A17` to `WEB-2026-07.`. Automated Stage `4.6` (linked Invoice creation) and Stage `5` (Invoice persistence and `PAID` status) were not reached in the recorded local runs, and `verify_against_database` returned `ok=false` (`no Invoice document persisted (saw ['order'])`). |

---

## 2. Deliverables

All submission reports, documentation files, diagrams, and execution captures reside in `docs/`:

| Deliverable | Description | Link |
|---|---|---|
| **Design Document (`.docx`)** | System architecture, extraction &amp; reconciliation design, 4-tier UI grounding, HSQLDB verification, test analysis, and roadmap | [`Design_Document.docx`](Design_Document.docx) |
| **User Guide (`.docx`)** | Environment setup, `.env` reference, disposable `-data` workspace safety, CLI/GUI usage, troubleshooting, and embedded screenshots | [`User_Guide.docx`](User_Guide.docx) |
| **Submission README** | Consolidated technical overview, verified CLI/GUI commands, evidence, and roadmap | [`README.md`](README.md) |
| **Architecture &amp; Flow Diagrams** | System architecture, end-to-end pipeline, workflow, sequence, and failure-recovery SVG/PNG assets | [`diagrams/`](diagrams/) |
| **Execution Screenshots** | 12 genuine local Windows captures from Fakturama automation and the Studio GUI | [`screenshots/`](screenshots/) |

<details>
<summary><b>Supporting Markdown Documents in <code>docs/</code></b></summary>

- [`ARCHITECTURE.md`](ARCHITECTURE.md) — Module architecture and component boundaries
- [`DESIGN_DOCUMENT.md`](DESIGN_DOCUMENT.md) — Markdown companion to the technical design document
- [`WORKFLOW.md`](WORKFLOW.md) — Stage-by-stage Order-First operational specification
- [`INSTALLATION_AND_SETUP.md`](INSTALLATION_AND_SETUP.md) — Dependencies and environment setup guide
- [`USER_GUIDE.md`](USER_GUIDE.md) — Markdown companion to the operator user guide
- [`TESTING_AND_VERIFICATION.md`](TESTING_AND_VERIFICATION.md) — Unit tests and live verification analysis
- [`LIMITATIONS_AND_KNOWN_ISSUES.md`](LIMITATIONS_AND_KNOWN_ISSUES.md) — Documented deviations and known issues
- [`FUTURE_ROADMAP.md`](FUTURE_ROADMAP.md) — Extended engineering roadmap

</details>

---

## 3. Features

- **Layout-Preserving OCR + Strict LLM Extraction:** Upscales images 2&times; before EasyOCR recognition, preserves tabular column layout, caches extractions by image SHA-256 hash, and restricts the LLM to a strict JSON tool schema.
- **Deterministic `Decimal` Arithmetic Gate:** Recomputes line nets, net total, VAT total, gross total, product gross prices (`unit_net × (1 + vat_pct/100)` excluding line discounts), and payment-date consistency before interacting with Fakturama.
- **Four-Tier UI Grounding (`selectors.yaml`):** Resolves `115` logical controls across `235` strategies (`uia`, `anchor`, `template`, `ocr`, `hotkey`) with zero hardcoded screen coordinates (enforced by unit tests).
- **Safe Reuse &amp; Ambiguity Stopping:** Searches before creating Payment Methods, VAT rates, Debtors, and Products; halts with `ManualReviewRequired` rather than guessing when multiple candidates or ambiguous UI states appear.
- **Real SWT Keystrokes with Mandatory Read-Back:** Drives SWT fields via foreground keyboard events and verifies every write against widget read-back, avoiding silent `ValuePattern.SetValue` persistence drops.
- **Desktop Studio GUI &amp; Headless CLI:** Run interactively through Tkinter (`run_gui.py` / `f2c gui`) with live step inspection or headlessly via Typer (`f2c run`, `f2c extract`, `f2c verify`, `f2c doctor`).
- **Read-Only HSQLDB Persistence Oracle:** Directly parses Fakturama&rsquo;s `Database.script` and uncheckpointed `Database.log` files with zero JDBC dependencies or file-locking conflicts.

---

## 4. Architecture

The system follows a strictly layered pipeline where extraction, desktop control resolution, business workflow stages, and persistence verification are isolated into independent packages under [`../src/f2c/`](../src/f2c/).

<div align="center">
<img src="diagrams/readme_architecture_overview.svg" alt="End-to-End Pipeline and System Architecture" width="100%">
<br><em><b>Figure 1:</b> End-to-end processing pipeline from sales-order image through EasyOCR, Groq structuring, exact <code>Decimal</code> reconciliation, 4-tier Windows UI Automation, Fakturama 2.2.0, and read-only HSQLDB verification.</em>
</div>

### Desktop Studio Frontend Architecture

The Tkinter Studio (`src/f2c/gui/`) wraps the same core extraction and orchestration calls used by the CLI without duplicating business logic:

```mermaid
%%{init: {'theme': 'base', 'themeVariables': { 'primaryColor': '#0E2338', 'primaryTextColor': '#FFFFFF', 'primaryBorderColor': '#2E7DD1', 'lineColor': '#2E7DD1', 'secondaryColor': '#EBF3FB', 'secondaryTextColor': '#0E2338', 'tertiaryColor': '#F4F7FA'}}}%%
flowchart LR
    GUI["Tkinter Studio UI<br/>(src/f2c/gui/app.py)<br/>1 · OCR | 2 · Validation | 3 · Automation"]
    WK["Background Worker Thread<br/>extract_order() &amp; run_flow()"]
    Q["Thread-Safe Event Queue<br/>step-begin · step-end · screenshot · run-end"]
    CORE["Core Pipeline &amp; Orchestrator<br/>extract/ · flow/ · ui/ · verify/"]

    GUI -- "dispatch job" --> WK
    WK --> CORE
    CORE -- "RunArtifacts.emit()" --> Q
    Q -- "App._pump() on main loop" --> GUI
```

<details>
<summary><b>Detailed Layered System Architecture Diagram (<code>diagrams/system_architecture.svg</code>)</b></summary>

<div align="center">
<img src="diagrams/system_architecture.svg" alt="Layered Module Architecture" width="76%">
<br><em><b>Figure 2:</b> Module-level dependencies across CLI/GUI entry points, <code>extract/</code>, <code>flow/</code>, <code>ui/</code>, <code>verify/</code>, and Fakturama&rsquo;s embedded HSQLDB storage.</em>
</div>

</details>

---

## 5. Workflow

The automation uses an **Order-First** state machine (`src/f2c/flow/orchestrator.py`): Stage 0 ensures prerequisite master data (`Bank Transfer` and `VAT 19%`), Stage 1 opens a **New Order** and keeps that tab open throughout Stages 2–4, and each missing Debtor or Product is created in a separate editor tab, saved once, and selected back into the Order.

<div align="center">
<img src="diagrams/readme_workflow_overview.svg" alt="Order-First Workflow Overview" width="60%">
<br><em><b>Figure 3:</b> Implemented Stages 0–5 workflow and conservative stop gates (<code>ManualReviewRequired</code> / <code>LocatorError</code>). Local live runs demonstrated Stages 0 through 4.4 (Order saved) before stopping at Step 4.5.</em>
</div>

### Stage Summary &amp; Observed Live Coverage

| Stage | Module(s) | Implemented Actions | Recorded Live Run (`run-20261224-210120`) |
|---|---|---|---|
| **Stage 0** | `prerequisites.py`, `payment.py`, `vat.py` | Attach to Fakturama; ensure Payment Method &amp; VAT rates exist | Demonstrated — `Bank Transfer` &amp; `VAT 19%` created and saved |
| **Stage 1** | `order_header.py` | Open New Order (`PO000001`), set Date, `Cust.Ref.`, `Net`, `With VAT` | Demonstrated — all header steps succeeded |
| **Stage 2** | `debtor.py`, `dialogs.py` | Search Debtor (5-field match), create if missing, re-select into Order | Demonstrated — `Northstar Office GmbH` created &amp; linked; Step `2.8` logged as deviation |
| **Stage 3** | `product.py`, `items.py`, `dialogs.py` | Per SKU: search or create at gross price (spec 3.9), enter Qty/Discount/VAT, confirm line net | Demonstrated — `CHR-ERG-01` &amp; `MAT-DESK-02` created; both lines &amp; totals verified |
| **Stage 4** | `finalize_order.py` | Confirm Order totals (`570.00 / 108.30 / 678.30`), Save once, verify in `Documents`, click follow-up Invoice | Steps `4.1–4.4` demonstrated (Order saved); halted with `manual-review` at Step `4.5` (`Cust.Ref.` column truncation); Step `4.6` not reached |
| **Stage 5** | `invoice.py`, `verify/db.py` | Confirm linked Invoice, apply `PAID` + payment date, Save, dual UI + HSQLDB verification | Not reached in recorded live runs; HSQLDB check confirmed no Invoice row persisted |

<details>
<summary><b>Execution Sequence &amp; Step Retry / Failure Recovery Diagrams</b></summary>

<div align="center">
<img src="diagrams/execution_sequence.svg" alt="End-to-End Execution Sequence Diagram" width="96%">
<br><em><b>Figure 4:</b> End-to-end sequence across CLI/GUI, Extraction, Orchestrator, UIA Resolver, Fakturama, and HSQLDB.</em>
</div>

<br>

<div align="center">
<img src="diagrams/failure_and_recovery.svg" alt="Failure Handling and Retry State Machine" width="58%">
<br><em><b>Figure 5:</b> Replayable steps (<code>Ctx.retried_step</code>, up to 3 attempts) vs. non-idempotent save actions (<code>Ctx.step</code>, executed once) and diagnostic artifact capture.</em>
</div>

</details>

---

## 6. Installation and Setup

### Prerequisites

- **OS:** Windows 10 or Windows 11 (Microsoft UI Automation is Windows-only).
- **Python:** Python 3.9+ (`python --version`).
- **Fakturama:** Fakturama 2.2.0 installed locally (`Fakturama.exe`).
- **LLM API Key:** A Groq API key ([console.groq.com](https://console.groq.com)) for `openai/gpt-oss-120b` (or an Anthropic API key if using `F2C_PROVIDER=anthropic`).

### Install Dependencies (PowerShell)

Run from the repository root (`fakturama-image-to-cash/`):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .
```

> On the first OCR run, EasyOCR downloads its recognition models (~100 MB) once and caches them locally.

### Configure `.env`

```powershell
Copy-Item .env.example .env
```

Edit `.env` to set your API key, Fakturama executable path, and **isolated disposable workspace**:

```ini
F2C_PROVIDER=groq
GROQ_API_KEY=gsk_your_api_key_here
F2C_MODEL=openai/gpt-oss-120b

F2C_FAKTURAMA_EXE=C:\Program Files\Fakturama2\Fakturama.exe
F2C_WORKSPACE=D:\Fakturama2-Disposable-Test
```

<details>
<summary><b>All Environment Variables Supported by <code>src/f2c/config.py</code></b></summary>

| Variable | Default | Description |
|---|---|---|
| `F2C_PROVIDER` | `groq` | Extraction LLM provider: `groq` or `anthropic` |
| `GROQ_API_KEY` | — | Required when `F2C_PROVIDER=groq` |
| `ANTHROPIC_API_KEY` | — | Required when `F2C_PROVIDER=anthropic` |
| `F2C_MODEL` | `openai/gpt-oss-120b` (`claude-opus-5` for Anthropic) | Model used to structure OCR text |
| `F2C_EXTRACTION_MODE` | `ocr` | `ocr` (EasyOCR/Tesseract + text LLM) or `vision` (multimodal image input) |
| `F2C_OCR_ENGINE` | `auto` | `auto`, `easyocr`, or `tesseract` |
| `F2C_FAKTURAMA_EXE` | — | Path to `Fakturama.exe` |
| `F2C_WORKSPACE` | `~/Fakturama2` | Fakturama workspace folder containing `Database/` and `Templates/` |
| `F2C_H2_JAR` | — | Optional legacy field in `Settings` (Fakturama 2.2.0 uses HSQLDB parsed directly by `verify/db.py`) |

</details>

---

## 7. Running the Application (GUI and CLI)

All commands below were verified directly against [`../src/f2c/cli.py`](../src/f2c/cli.py) and [`../run_gui.py`](../run_gui.py). Before executing live automation, start Fakturama with an isolated `-data` workspace (see [Section 13](#13-production-workspace-safety)).

### Desktop Studio GUI

```powershell
# Launch Studio directly without editable install
python run_gui.py
python run_gui.py fixtures\sample_order.png

# Equivalent via installed `f2c` CLI
f2c gui --image fixtures\sample_order.png

# Inspect a previously recorded run report without re-running Fakturama
f2c gui --report out\run-20261224-210120\report.json
```

### Command-Line Interface (`f2c`)

If you skipped `pip install -e .`, invoke commands via `$env:PYTHONPATH="src"; python -m f2c.cli <command>`.

| Command | Purpose | Touches Fakturama? |
|---|---|:---:|
| `f2c doctor` | Check Python packages, executable, workspace, database, `selectors.yaml`, and icon templates | No |
| `f2c extract` | Run OCR + Groq structuring + `Decimal` reconciliation (`Image -> OrderDoc`) | No |
| `f2c run` | Execute extraction and the Order-First Fakturama automation pipeline | Yes |
| `f2c verify` | Verify an existing run via UI read-back and optional HSQLDB persistence check | Read-only |
| `f2c gui` | Open the Tkinter Desktop Studio (`--image`, `--run`, `--report`) | Optional |
| `f2c inspect` | Dump the live Windows UIA element tree to a text file for selector calibration | Read-only |
| `f2c resolve <name>` | Resolve one logical control from `selectors.yaml` and display which tier matched | Read-only |
| `f2c capture-icon` | Capture a scoped screenshot to crop a host-specific icon template PNG | Read-only |

```powershell
# 1. Check environment readiness, selector counts, and workspace paths
f2c doctor

# 2. Extract and validate an order image without touching Fakturama
f2c extract --image fixtures\sample_order.png --out out\extracted_order.json

# 3. Extract bypassing the SHA-256 cache with OCR cross-checking
f2c extract --image fixtures\sample_order.png --no-cache --ocr-check

# 4. Dry-run control resolution against an already-open disposable Fakturama instance
f2c run --image fixtures\sample_order.png --no-launch --dry-run

# 5. Staged execution (stop after stage 1, 2, 3, 4, or 5)
f2c run --image fixtures\sample_order.png --no-launch --stop-after 3

# 6. Full pipeline run attaching to isolated Fakturama + post-run HSQLDB check
f2c run --image fixtures\sample_order.png --no-launch --verify-db

# 7. Independent post-run UI read-back and HSQLDB verification
f2c verify --image fixtures\sample_order.png --database

# 8. Selector calibration tools
f2c inspect --dump out\tree.txt --depth 10
f2c resolve toolbar.new_order --shoot
f2c capture-icon --name select_contact --scope order_editor
```

---

## 8. Screenshots and Execution Evidence

Every screenshot below is an unedited capture from Windows 11 running against **Fakturama 2.2.0** in the isolated disposable workspace `D:\Fakturama2-Disposable-Test` (`run-20261224-210120`) and the live Desktop Studio GUI. No screenshots of unreached Invoice or `PAID` states exist or are included.

### Desktop Studio — Validation &amp; Automation Inspector

<div align="center">
<img src="screenshots/11-gui-validation-reconciled.png" alt="Studio Order Validation Panel" width="90%">
<br><em><b>1. Studio — OCR Summary &amp; Structured Validation:</b> Displays the EasyOCR result (<code>80 words · 89% conf</code>), typed Groq <code>OrderDoc</code> fields on the left, and exact <code>Decimal</code> reconciliation checks (<code>450.00 + 120.00 = 570.00</code>, VAT <code>108.30</code>, Gross <code>678.30</code>) on the right.</em>
</div>

<br>

<div align="center">
<img src="screenshots/12-gui-automation-inspector.png" alt="Studio Automation Steps and Execution Inspector" width="90%">
<br><em><b>2. Studio — Automation Steps &amp; Execution Inspector:</b> Spec-referenced step timeline, grounding tier hit counts (<code>uia 57, anchor 24</code>), inline error surfacing (Step <code>1.5</code> date mismatch in repeat GUI run <code>run-20261224-212549</code>), and per-step screenshot preview.</em>
</div>

### Live Fakturama Automation — Master Data, Order Creation &amp; Stop Boundary

<table>
<tr>
<td width="50%" align="center" valign="top">
<img src="screenshots/01-fakturama-disposable-workspace.png" alt="Fakturama running in disposable workspace" width="100%">
<br><em><b>3. Disposable Workspace:</b> Fakturama running in <code>D:\Fakturama2-Disposable-Test</code> (shown in title bar), isolated from production data.</em>
</td>
<td width="50%" align="center" valign="top">
<img src="screenshots/02-payment-method-created.png" alt="Payment Method Bank Transfer created" width="100%">
<br><em><b>4. Payment Method (Stage 0 / 2.10):</b> <code>Bank Transfer</code> saved with payment code <code>Credit transfer</code> (30) and zeroed discount/day defaults.</em>
</td>
</tr>
<tr>
<td width="50%" align="center" valign="top">
<img src="screenshots/03-vat-19-configured.png" alt="VAT 19 percent configured" width="100%">
<br><em><b>5. VAT Rate (Stage 0 / 3.6):</b> <code>VAT 19%</code> configured with code <code>S (Standard rate)</code> and value <code>19</code> before Product creation.</em>
</td>
<td width="50%" align="center" valign="top">
<img src="screenshots/04-order-header-net-vat.png" alt="Order Header PO000001 configured" width="100%">
<br><em><b>6. Order Header (Stage 1 / 1.3–1.7):</b> Order <code>PO000001</code> opened with Date <code>Jul 14, 2026</code>, <code>Cust.Ref. WEB-2026-0714-A17</code>, <code>Net</code>, and <code>With VAT</code>.</em>
</td>
</tr>
<tr>
<td width="50%" align="center" valign="top">
<img src="screenshots/05-customer-created.png" alt="Debtor Northstar Office GmbH created" width="100%">
<br><em><b>7. Debtor Created (Stage 2 / 2.5–2.11):</b> <code>Northstar Office GmbH</code> (Marta Klein, <code>CUST000001</code>, alias <code>NORTHSTAR-BERLIN</code>, payment <code>Bank Transfer</code>) saved and selected into the Order.</em>
</td>
<td width="50%" align="center" valign="top">
<img src="screenshots/06-product-1-chair-created.png" alt="Product 1 CHR-ERG-01 created" width="100%">
<br><em><b>8. Product 1 (Stage 3 / 3.7–3.11):</b> <code>CHR-ERG-01</code> (Ergonomic Desk Chair) created at gross price <code>297.50</code> (<code>250.00 &times; 1.19</code>, excluding 10% line discount).</em>
</td>
</tr>
</table>

<br>

<table>
<tr>
<td width="50%" align="center" valign="top">
<img src="screenshots/07-product-2-mat-created.png" alt="Product 2 MAT-DESK-02 created" width="100%">
<br><em><b>9. Product 2 (Stage 3 / 3.7–3.11):</b> <code>MAT-DESK-02</code> (Anti-Fatigue Desk Mat) created at gross price <code>47.60</code> (<code>40.00 &times; 1.19</code>) with <code>VAT 19%</code>.</em>
</td>
<td width="50%" align="center" valign="top">
<img src="screenshots/08-order-lines-and-totals.png" alt="Order item lines and exact totals" width="100%">
<br><em><b>10. Order Lines &amp; Totals (Stage 3.13–4.3):</b> Both lines entered — <code>450.00</code> + <code>120.00</code> = Total Net <code>570.00</code>, VAT <code>108.30</code>, Total <code>678.30</code>.</em>
</td>
</tr>
</table>

<br>

<div align="center">
<img src="screenshots/09-order-saved.png" alt="Order PO000001 saved cleanly" width="88%">
<br><em><b>11. Saved Order (Stage 4.4):</b> Toolbar Save completed — dirty marker (<code>*</code>) cleared on tab <code>PO000001</code>, Save disabled, and follow-up document controls (<code>Confirmation</code>, <code>Invoice</code>, <code>Delivery</code>, <code>Proforma</code>) enabled.</em>
</div>

<br>

<div align="center">
<img src="screenshots/10-documents-table-truncation.png" alt="Documents view showing Cust.Ref truncation at Step 4.5" width="88%">
<br><em><b>12. Documents View &amp; Step 4.5 Stop Boundary:</b> <code>Data &rarr; Documents</code> displays saved Order <code>PO000001</code> (<code>678.30</code>, <code>open</code>), while the narrow <code>Cust.Ref.</code> column clips <code>WEB-2026-0714-A17</code> to <code>WEB-2026-07.</code>, triggering <code>ManualReviewRequired</code> before Stage 4.6 (<code>Create Invoice</code>).</em>
</div>

---

## 9. Extraction and Validation

The extraction pipeline (`src/f2c/extract/`) separates transcription from computation so an LLM can never silently fabricate arithmetic:

1. **Spatial OCR (`extract/ocr.py`):** Upscales the input image 2&times; before EasyOCR recognition (preserving single-digit quantities such as `2` and `3`) and renders words into a column-aligned text grid. On `fixtures/sample_order.png`, EasyOCR extracted **80 words** at **~0.89** mean confidence.
2. **Tool-Schema Structuring (`extract/schema.py`, `extract/llm.py`):** Sends the spatial transcription to Groq `openai/gpt-oss-120b` under a strict JSON tool schema (`Transcribe, never compute`), cached under `out/extraction-cache/` by SHA-256 hash.
3. **Deterministic `Decimal` Reconciliation (`extract/validate.py`, `models.py`):** Independently checks:
   - Line net: `qty × unit_net × (1 - discount_pct / 100) == line_net` (`2 × 250.00 × 0.90 = 450.00`; `3 × 40.00 = 120.00`)
   - Document net: `sum(line_net) == net_total` (`570.00`)
   - Document VAT: `sum(line_net × vat_pct / 100) == vat_total` (`108.30`)
   - Document gross: `net_total + vat_total == gross_total` (`678.30`)
   - Payment rule: `PAID` status requires a valid `payment_date` (`2026-07-18`) and maps `Bank Transfer` to Fakturama payment code `Credit transfer` (`30`).
   - Any discrepancy raises `ReconciliationError` and stops before touching the desktop UI.
4. **Model Corrections Audit:** Any structured value not appearing verbatim in the OCR reading is flagged explicitly in the Studio validation panel so reviewers can inspect potential model repairs.

---

## 10. UI Automation and Control Resolution

Because Fakturama is an Eclipse RCP / SWT application with mixed native widgets and custom-drawn tables, `src/f2c/ui/resolver.py` resolves every logical control from [`../src/f2c/ui/selectors.yaml`](../src/f2c/ui/selectors.yaml) (**115 logical controls**, **235 total strategies**: `153` UIA, `69` anchor, `7` template, `5` OCR, `1` hotkey) through a four-tier cascade:

```mermaid
%%{init: {'theme': 'base', 'themeVariables': { 'primaryColor': '#0E2338', 'primaryTextColor': '#FFFFFF', 'primaryBorderColor': '#2E7DD1', 'lineColor': '#2E7DD1', 'secondaryColor': '#EBF3FB', 'secondaryTextColor': '#0E2338'}}}%%
flowchart TD
    REQ["Flow requests logical control<br/>(from src/f2c/ui/selectors.yaml)"] --> T1["Tier 1 · Semantic UIA (153 strategies)<br/>ControlType + Name / AutomationId"]
    T1 -- "miss" --> T2["Tier 2 · Anchor-Relative Geometry (69 strategies)<br/>Control positioned relative to a UIA-resolved label"]
    T2 -- "miss" --> T3["Tier 3 · Scoped Icon Template (7 strategies)<br/>OpenCV match strictly inside a UIA-bounded rect"]
    T3 -- "miss" --> T4["Tier 4 · Scoped OCR / Hotkey (6 strategies)<br/>OCR inside a UIA-bounded rect (e.g. item grid canvas)"]
    T4 -- "miss" --> ERR["Fail loudly: LocatorError + UIA tree dump"]
```

### Key Reliability Measures (`src/f2c/ui/`)

- **Zero Hardcoded Screen Coordinates:** Every click target is derived dynamically from a live UIA bounding rectangle; `tests/test_no_hardcoded_coords.py` enforces this rule statically.
- **Foreground Keyboard Input + Read-Back:** Direct `ValuePattern.SetValue` on SWT fields can update displayed text without firing SWT modify listeners (causing fields like `Company`, `Alias`, and `Country` to persist as `NULL`). Writes therefore assert foreground focus (`force_foreground()` via `AttachThreadInput`), send real keystrokes, and verify widget read-back.
- **Condition-Based Waits &amp; DPI Awareness:** `ui/waits.py` polls UI conditions (`default_timeout=20s`, `poll_interval=0.25s`) instead of fixed sleeps, and `ui/dpi.py` enables per-monitor DPI awareness so UIA rectangles match physical pixels.
- **Main Shell Disambiguation (`ui/app.py`):** Filters by `SWT_Window*` class, Fakturama PID, and `"Fakturama"` window title so modal child dialogs or Explorer windows are never treated as the main window.

---

## 11. Database Verification

UI read-back proves what an SWT widget displays, not that HSQLDB committed the row. [`../src/f2c/verify/db.py`](../src/f2c/verify/db.py) implements an independent **Layer 2 Persistence Oracle**:

```mermaid
%%{init: {'theme': 'base', 'themeVariables': { 'primaryColor': '#0E2338', 'primaryTextColor': '#FFFFFF', 'primaryBorderColor': '#2E7DD1', 'lineColor': '#2E7DD1', 'secondaryColor': '#EBF3FB', 'secondaryTextColor': '#0E2338'}}}%%
flowchart LR
    ACT["Automation writes &amp; saves<br/>through Fakturama SWT UI"] --> L1["Layer 1 · UI Read-Back<br/>(verify/ui_readback.py)<br/>Reads SWT widget &amp; table text"]
    ACT --> L2["Layer 2 · HSQLDB Oracle<br/>(verify/db.py)<br/>Parses Database.script + Database.log read-only"]
    L1 --> VER["Independent Verification Report<br/>(ok / problems / found rows)"]
    L2 --> VER
```

- **Zero JDBC / Zero Lock Contention:** Fakturama 2.2.0 stores its embedded **HSQLDB 2.7.4** tables as plain-text SQL in `Database/Database.script` plus uncheckpointed commits in `Database/Database.log`. `verify/db.py` parses both files read-only without blocking or locking the live application.
- **Assertions:** Checks non-deleted rows across `FKT_DOCUMENT`, `FKT_CONTACT`, `FKT_PRODUCT`, `FKT_VAT`, `FKT_PAYMENT`, and `FKT_DOCUMENTITEM` for exact counts, `CUSTOMERREF`, gross total within `0.01`, and Invoice `PAID` / `PAIDVALUE` consistency.

<details>
<summary><b>Recorded HSQLDB Verification Output (<code>out/final_e2e_evidence/db_verification_output.json</code>)</b></summary>

```json
{
  "table_counts": {
    "FKT_PAYMENT": 1,
    "FKT_VAT": 1,
    "FKT_CONTACT": 1,
    "FKT_ADDRESS": 2,
    "FKT_PRODUCT": 2,
    "FKT_DOCUMENT": 1,
    "FKT_DOCUMENTITEM": 4
  },
  "verify_against_database": {
    "ok": false,
    "problems": [
      "no Invoice document persisted (saw ['order'])"
    ],
    "found": {
      "documents": [
        {
          "dtype": "Order",
          "name": "PO000001",
          "customerref": "WEB-2026-0714-A17",
          "total": "678.3",
          "paid": false
        }
      ],
      "contacts": [{ "company": "Northstar Office GmbH", "first": "Marta", "name": "Klein" }],
      "products": [
        { "sku": "CHR-ERG-01", "rows": [{ "name": "Ergonomic Desk Chair", "price1": "250.0" }] },
        { "sku": "MAT-DESK-02", "rows": [{ "name": "Anti-Fatigue Desk Mat", "price1": "40.0" }] }
      ],
      "vats": [{ "name": "VAT 19%", "value": "0.19" }],
      "payments": [{ "name": "Bank Transfer", "code": "30" }]
    },
    "summary": "1 problem(s): no Invoice document persisted (saw ['order'])"
  }
}
```

</details>

---

## 12. Testing

Run the offline unit test suite from the repository root:

```powershell
python -m pytest -q
```

**Verified local output:**

```text
........................................................................ [ 46%]
........................................................................ [ 92%]
...........                                                              [100%]
155 passed in 0.71s
```

### Offline Unit Tests vs. Live Desktop Execution

| Test Type | Execution Mode | Scope | Observed Result |
|---|---|---|---|
| **Offline Unit Tests** (`tests/`) | `python -m pytest -q` (no Fakturama required) | Extraction reconciliation, exact-match/VAT decision rules, OCR-confusable matching, anchor geometry, locale formats, retry harness, `selectors.yaml` integrity, no-hardcoded-coordinates guard | **155 / 155 passing (`0.71s`)** |
| **Live Desktop Runs** (`f2c run` / Studio) | Windows 11 + Fakturama 2.2.0 (`D:\Fakturama2-Disposable-Test`) | Real OCR, Groq API call, SWT UI automation, and HSQLDB oracle | Demonstrated through saved Order `PO000001` (`run-20261224-210120`); Stage `4.6` &amp; Stage `5` Invoice persistence not reached |

<details>
<summary><b>Unit Test Modules in <code>tests/</code></b></summary>

- `tests/test_extraction.py` — `OrderDoc` schema, `Decimal` reconciliation, and corrupted-total rejection
- `tests/test_matching.py` — 5-field Debtor matching, VAT reuse, OCR-confusable folding, clipped-column safety
- `tests/test_geometry.py` — Anchor-relative resolution and canvas grid cell addressing
- `tests/test_formats.py` — Locale-tolerant numeric and date formatting
- `tests/test_retry.py` — `Ctx.retried_step` retry budgets and recovery semantics
- `tests/test_selectors.py` — Ensures every control referenced by `flow/` exists in `selectors.yaml` and pixel fallbacks are never primary
- `tests/test_no_hardcoded_coords.py` — Static guard preventing hardcoded screen coordinates in `src/f2c/`

</details>

---

## 13. Production Workspace Safety

> **CRITICAL WARNING — NEVER LAUNCH FAKTURAMA WITHOUT AN ISOLATED `-data` DIRECTORY DURING TESTING**
>
> Launching bare `Fakturama.exe` without `-data` causes Eclipse RCP to load `%USERPROFILE%\.fakturama2` metadata and open the user&rsquo;s default **production accounting workspace**. Because `FakturamaApp.launch()` in [`../src/f2c/ui/app.py`](../src/f2c/ui/app.py) spawns `[str(self.exe)]` without `-data` if no Fakturama window is already running, **all testing and demonstrations must launch Fakturama manually into a dedicated disposable workspace first and pass `--no-launch`**.

### Mandatory Safe Execution Procedure (PowerShell)

```powershell
# 1. Launch Fakturama explicitly against a dedicated disposable workspace
Start-Process "C:\Program Files\Fakturama2\Fakturama.exe" -ArgumentList '-data', 'D:\Fakturama2-Disposable-Test'

# 2. Visually confirm the title bar reads:  Fakturama - D:\Fakturama2-Disposable-Test
# 3. Ensure .env points to the same isolated workspace:  F2C_WORKSPACE=D:\Fakturama2-Disposable-Test

# 4. Run automation with --no-launch so f2c attaches strictly to the isolated window
f2c run --image fixtures\sample_order.png --no-launch --verify-db
```

For clean repeatable runs inside the disposable workspace (never production), use the workspace snapshot/reset scripts:

```powershell
python scripts\snapshot_workspace.py
python scripts\reset_workspace.py
```

---

## 14. Known Limitations

1. **`Documents` Table Column Truncation (Step 4.5):** In `run-20261224-210120`, Fakturama&rsquo;s default `Cust.Ref.` column width clipped `WEB-2026-0714-A17` to `WEB-2026-07.`, triggering a conservative `ManualReviewRequired` halt before Stage `4.6`.
2. **Order-to-Invoice Completion Boundary (Stages 4.6–5.7):** Earlier baseline execution halted near Step `3.13` after the Fakturama window disappeared, and clean run `run-20261224-210120` stopped at Step `4.5`. Linked Invoice persistence and `PAID` payment completion were therefore not demonstrated in live runs (`verify_against_database` returned `ok=false`).
3. **Repeat-Run SWT Date Widget Sensitivity (Step 1.5):** In GUI run `run-20261224-212549`, Step `1.5` (`Set Date`) failed after 3 attempts when Fakturama&rsquo;s date control retained `Dec 24, 2026` instead of `Jul 14, 2026`.
4. **Differing Delivery Address Recorded as Deviation:** On `fixtures/sample_order.png`, billing (`Friedrichstrasse 88`) and delivery (`Beusselstrasse 44`) differ. Only the Main address is created; Step `2.8` logs this transparently as `skipped`.
5. **Address-Role SWT Control Limitation:** When Fakturama&rsquo;s address-type selector cannot be driven programmatically, the Main address keeps Fakturama&rsquo;s defaults and Step `2.8` records `skipped`.
6. **OCR Dot Omission in E-mail Address:** EasyOCR reads `marta.klein@example.test` as `martaklein@example.test`. Because the LLM is forbidden from inventing characters absent from OCR output, the shortened address is transcribed verbatim.
7. **Product Picker SKU Column Fallback:** When the product selector&rsquo;s SKU column cannot be reconstructed from the canvas, a narrow logged fallback accepts the single row returned by an exact-SKU search if its name matches the extracted description.
8. **Intermittent Second Write on `Alias` and `Country`:** Read-back detects and retries occasional dropped SWT keystrokes on these fields, though the underlying focus event timing can be tightened further.
9. **Single Fixture &amp; Host-Specific Icon Templates:** Extraction accuracy has been exercised primarily on `fixtures/sample_order.png`, and optional Tier-3 icon templates must be captured per machine via `f2c capture-icon`.

---

## 15. If I Had 3 More Hours

1. **Stabilize the Order-to-Invoice Transition &amp; Verify Invoice Persistence:** Resolve the Step `4.5` `Documents` column-truncation stop (matching on Document No. + HSQLDB verification or widening the column), harden focus/window-health checks against unexpected window disappearance and SWT date-picker drift, and complete live verification of linked Invoice persistence and `PAID` status across both UI read-back and `verify/db.py`.
2. **Test a Second and Third Order Image:** Evaluate extraction and `Decimal` reconciliation on additional order documents featuring **different layouts**, **gross-priced lines**, and **multiple VAT rates** (e.g., 7% + 19%) to validate generalization beyond `fixtures/sample_order.png`.
3. **Implement Safe Resume-from-Failure Using `FlowState`:** Leverage the `flow_state` already persisted in `report.json` (`payment_method_created`, `vats_created`, `debtor_created`, `products_created`, `order_number`, `order_saved`) to add `--resume <report.json>` with strict idempotency checks so late-stage failures recover without recreating master data or duplicate Orders.
4. **Improve OCR E-mail Extraction for Low-Confidence Spans:** Run a targeted high-contrast second OCR pass over tokens scoring below threshold (such as punctuation inside `marta.klein@example.test`) and pass uncertain spans with local crop context to the LLM while preserving *transcribe, never compute*.
5. **Remove the Remaining OCR Dependency from Item-Grid Cell Location:** Replace reconstructed canvas geometry in `src/f2c/ui/grid.py` with semantic UIA / deterministic keyboard cell traversal (`Tab` / `Arrow` navigation + active cell editor read-back) so the write path no longer depends on pixel geometry.
6. **Implement the Differing Delivery Address Workflow:** Complete secondary delivery-address creation and explicit Invoice/Delivery role assignment in `src/f2c/flow/debtor.py` so orders with separate shipping addresses execute cleanly rather than logging a Step `2.8` deviation.

---

## 16. Project Structure

```text
fakturama-image-to-cash/
├── run_gui.py                          # Zero-install launcher for the Tkinter Studio GUI
├── pyproject.toml                      # Package config & `f2c` CLI entry point
├── requirements.txt                    # Core, UIA, OCR/Vision, LLM, DOCX, and pytest dependencies
├── .env.example                        # Environment configuration template
├── fixtures/
│   ├── sample_order.png                # Synthetic sales-order input image
│   ├── sample_order.extraction.json    # Reference extracted JSON
│   └── workspace_pristine.zip          # Clean disposable workspace archive
├── src/f2c/
│   ├── cli.py                          # Typer CLI: gui · extract · run · verify · inspect · resolve · capture-icon · doctor
│   ├── config.py                       # Environment / .env settings
│   ├── models.py                       # Pydantic OrderDoc & LineItem (Decimal-typed)
│   ├── artifacts.py                    # Run reports, screenshots, UIA dumps, live GUI listener
│   ├── errors.py                       # ReconciliationError · ManualReviewRequired · VerificationError · LocatorError
│   ├── extract/                        # ocr.py · schema.py · llm.py · validate.py · pipeline.py
│   ├── gui/                            # app.py · theme.py · widgets.py
│   ├── ui/                             # selectors.yaml · resolver.py · uia.py · grid.py · vision_locator.py · waits.py · app.py · dpi.py
│   ├── flow/                           # orchestrator.py · context.py · prerequisites.py · order_header.py · debtor.py · payment.py · vat.py · product.py · items.py · finalize_order.py · invoice.py · dialogs.py · formats.py
│   └── verify/                         # ui_readback.py · db.py (read-only HSQLDB 2.7.4 parser)
├── scripts/                            # snapshot_workspace.py · reset_workspace.py · build_*.py · make_*.py
├── tests/                              # 7 offline pytest modules (155 passing tests)
└── docs/
    ├── README.md                       # This submission README
    ├── Design_Document.docx            # Technical design & architecture report
    ├── User_Guide.docx                 # Operator setup, CLI/GUI & troubleshooting guide
    ├── *.md                            # Supporting markdown engineering documentation
    ├── diagrams/                       # System architecture, pipeline, workflow, sequence & recovery SVGs/PNGs
    └── screenshots/                    # 12 genuine local execution & Studio GUI screenshots
```

---

<div align="center">

<sub>Fakturama Image-to-Cash &middot; Windows 10/11 &middot; Python 3.9+ &middot; Fakturama 2.2.0</sub>

</div>
