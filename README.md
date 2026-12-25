<div align="center">

<h1>Fakturama Image-to-Cash</h1>

<p><b>Extract structured sales orders from images, validate every total in exact <code>Decimal</code> arithmetic, and automate Fakturama through its real Windows desktop UI &mdash; never by inserting business records directly into the database.</b></p>

<p>
<img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0E2338?style=flat-square" alt="Windows 10 or 11">
<img src="https://img.shields.io/badge/Python-3.9%2B-1B4F8A?style=flat-square" alt="Python 3.9+">
<img src="https://img.shields.io/badge/Fakturama-2.2.0-2E7DD1?style=flat-square" alt="Fakturama 2.2.0">
<img src="https://img.shields.io/badge/OCR-EasyOCR-16794B?style=flat-square" alt="OCR: EasyOCR">
<img src="https://img.shields.io/badge/LLM-Groq%20gpt--oss--120b-16794B?style=flat-square" alt="LLM: Groq openai/gpt-oss-120b">
<img src="https://img.shields.io/badge/pytest-155%20passing-17864A?style=flat-square" alt="155 tests passing">
<a href="https://youtu.be/7Hwq5ufugf8"><img src="https://img.shields.io/badge/Demo-Watch%20on%20YouTube-FF0000?style=flat-square&logo=youtube&logoColor=white" alt="Watch Demo on YouTube"></a>
</p>

<p>
<a href="https://youtu.be/7Hwq5ufugf8">Demo</a> &middot;
<a href="#project-overview">Overview</a> &middot;
<a href="#deliverables">Deliverables</a> &middot;
<a href="#system-architecture">Architecture</a> &middot;
<a href="#quick-start">Quick Start</a> &middot;
<a href="#gui-usage">GUI</a> &middot;
<a href="#cli-usage">CLI</a> &middot;
<a href="#ui-automation-and-verification">Evidence</a> &middot;
<a href="#testing">Testing</a> &middot;
<a href="#if-i-had-3-more-hours">Roadmap</a>
</p>

</div>

---

## Project Overview

**Fakturama Image-to-Cash** is a Windows desktop automation pipeline that turns a sales-order image into structured master data and sales documents inside **Fakturama 2.2.0**. The codebase separates **document understanding** from **UI execution** behind a strict arithmetic verification gate:

<table>
<tr>
<td width="50%" valign="top">

**Extraction (`src/f2c/extract/`)**
- **Spatial OCR:** Upscales images 2&times; with EasyOCR (or optional Tesseract) and preserves horizontal column positions.
- **LLM Structuring:** Maps OCR text into a strict tool schema via Groq (`openai/gpt-oss-120b`) or optional Anthropic under the rule *transcribe, never compute*.
- **Exact `Decimal` Gate:** Recomputes line nets, VAT, gross totals, and payment rules in Pydantic `OrderDoc` models before touching the desktop UI.

</td>
<td width="50%" valign="top">

**Automation (`src/f2c/flow/`, `src/f2c/ui/`, `src/f2c/verify/`)**
- **Real SWT UI Control:** Drives Fakturama&rsquo;s Eclipse/SWT controls through Microsoft UI Automation (UIA) with zero hardcoded coordinates.
- **Order-First Orchestration:** Ensures Payment Method and VAT prerequisites exist, opens one Order tab, and creates/reuses Debtors and Products on demand.
- **Dual Verification:** Combines SWT widget read-back with a read-only HSQLDB 2.7.4 parser over `Database.script` and `Database.log`.

</td>
</tr>
</table>

### Execution Scope and Current Evidence

| Layer | Verified Scope |
|---|---|
| **Implemented Capabilities** | Full Python package under [`src/f2c/`](src/f2c/) covering extraction, Tkinter Studio GUI, 4-tier UI grounding (`115` controls / `235` strategies), Order-First workflow (Stages 0–5), retry harness, and read-only HSQLDB verification. |
| **Offline Unit Tests** | **`155 passed in 0.70s`** via `python -m pytest -q`. Validates pure logic (reconciliation, matching, geometry, formats, retries, selector integrity, zero-hardcoded-coordinates); does not substitute for live desktop runs. |
| **Demonstrated Live Execution** | Executed on Windows 11 against Fakturama 2.2.0 in an isolated disposable `-data` workspace. EasyOCR read **80 words** (`~0.89` mean confidence) on `fixtures/sample_order.png` and reconciled `570.00` net / `108.30` VAT / `678.30` gross. In clean run `run-20261224-210120`, **60 of 61 executed steps succeeded** (Step `2.8` logged as a documented deviation): Payment Method (`Bank Transfer`), `VAT 19%`, Order header (`PO000001`), Customer (`Northstar Office GmbH`), Products (`CHR-ERG-01`, `MAT-DESK-02`), both Order lines, totals, and saved Order (`PO000001`) were demonstrated and confirmed in HSQLDB. |
| **Current Execution Boundary** | An earlier baseline run halted near Step `3.13` after the Fakturama window disappeared; clean run `run-20261224-210120` stopped cleanly with `manual-review` at **Step `4.5`** because Fakturama&rsquo;s `Documents` table clipped `WEB-2026-0714-A17` to `WEB-2026-07.`. Automated Stage `4.6` (linked Invoice creation) and Stage `5` (Invoice persistence and `PAID` status) were not reached in recorded live runs, and `verify_against_database` returned `ok=false` (`no Invoice document persisted (saw ['order'])`). |

---

## Key Features

- **Layout-Preserving OCR &amp; Caching:** 2&times; upscaling keeps single-digit quantities intact; SHA-256 caching under `out/extraction-cache/` avoids redundant API calls.
- **Deterministic Financial Reconciliation:** Independently validates line nets, net/VAT/gross totals, product master gross prices (`unit_net × (1 + vat_pct/100)` excluding line discounts), and payment-date rules before UI entry.
- **Four-Tier UI Grounding:** Declarative [`src/f2c/ui/selectors.yaml`](src/f2c/ui/selectors.yaml) cascades through UIA, anchor-relative geometry, scoped OpenCV templates, and scoped OCR — zero fixed coordinates.
- **Safe Master-Data Reuse &amp; Ambiguity Stops:** Reuses exact matches for Payment Methods, VAT rates, Debtors, and Products, halting with `ManualReviewRequired` rather than guessing on ambiguous rows.
- **SWT-Safe Keyboard Writes:** Brings Fakturama to the foreground, types via real key events, and reads back every field to prevent silent `ValuePattern.SetValue` persistence drops.
- **Desktop Studio GUI &amp; Typer CLI:** Interactive 3-stage Tkinter workbench (`run_gui.py` / `f2c gui`) and headless CLI (`f2c extract`, `run`, `verify`, `doctor`) sharing one core.
- **Lock-Free HSQLDB Verification:** Parses Fakturama&rsquo;s plain-text `Database.script` and uncheckpointed `Database.log` read-only with zero JDBC drivers or DB locks.

---

## Deliverables

| Deliverable | Description | Link |
|---|---|---|
| **Design Document (`.docx`)** | Architecture, extraction &amp; validation design, 4-tier grounding, HSQLDB verification, test analysis, and roadmap | [`docs/Design_Document.docx`](docs/Design_Document.docx) |
| **User Guide (`.docx`)** | Prerequisites, setup, disposable `-data` workspace safety, CLI/GUI usage, screenshots, and troubleshooting | [`docs/User_Guide.docx`](docs/User_Guide.docx) |
| **Docs Submission README** | Documentation-folder overview and index | [`docs/README.md`](docs/README.md) |
| **Diagrams &amp; Screenshots** | SVG/PNG architecture/workflow diagrams and 12 genuine local Windows captures | [`docs/diagrams/`](docs/diagrams/) &middot; [`docs/screenshots/`](docs/screenshots/) |
| **Demo Video** | Recorded live execution demo (raw captures in [`docs/recording/`](docs/recording/)) | [Watch on YouTube](https://youtu.be/7Hwq5ufugf8) |

<details>
<summary><b>Supporting Markdown Documentation under <code>docs/</code></b></summary>

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Module architecture and component responsibilities
- [`docs/DESIGN_DOCUMENT.md`](docs/DESIGN_DOCUMENT.md) — Markdown companion to the technical design document
- [`docs/WORKFLOW.md`](docs/WORKFLOW.md) — Stage-by-stage Order-First operational flow
- [`docs/INSTALLATION_AND_SETUP.md`](docs/INSTALLATION_AND_SETUP.md) — Installation and environment configuration
- [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md) — Markdown companion to the operator user guide
- [`docs/TESTING_AND_VERIFICATION.md`](docs/TESTING_AND_VERIFICATION.md) — Unit tests and live verification notes
- [`docs/LIMITATIONS_AND_KNOWN_ISSUES.md`](docs/LIMITATIONS_AND_KNOWN_ISSUES.md) — Known UI/OCR limitations and deviations
- [`docs/FUTURE_ROADMAP.md`](docs/FUTURE_ROADMAP.md) — Extended engineering roadmap

</details>

---

## System Architecture

Each subsystem owns a single responsibility: `extract/` produces a reconciled `OrderDoc`, `flow/` executes business stages via `ui/` control resolution, and `verify/` checks both SWT read-back and HSQLDB persistence.

<div align="center">
<img src="docs/diagrams/readme_architecture_overview.svg" alt="End-to-End Pipeline and System Architecture" width="100%">
<br><em><b>Figure 1:</b> Image-to-Cash pipeline from sales-order PNG through EasyOCR, Groq structuring, exact <code>Decimal</code> reconciliation, 4-tier Windows UIA, Fakturama 2.2.0, and read-only HSQLDB verification.</em>
</div>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': { 'primaryColor': '#0E2338', 'primaryTextColor': '#FFFFFF', 'primaryBorderColor': '#2E7DD1', 'lineColor': '#2E7DD1', 'secondaryColor': '#EBF5F0', 'secondaryTextColor': '#0E2338'}}}%%
flowchart LR
    GUI["Tkinter Studio (src/f2c/gui/)<br/>1 · OCR | 2 · Validation | 3 · Automation"]
    CLI["Typer CLI (src/f2c/cli.py)<br/>doctor · extract · run · verify · gui"]
    CORE["Core Pipeline &amp; Orchestrator<br/>extract/ &rarr; flow/ &rarr; ui/ &rarr; verify/"]
    ART["RunArtifacts (out/run-*/)<br/>report.json · report.md · screenshots · UIA dumps"]

    GUI -- "worker thread + event queue" --> CORE
    CLI --> CORE
    CORE --> ART
```

<details>
<summary><b>Layered Module Architecture Diagram (<code>docs/diagrams/system_architecture.svg</code>)</b></summary>

<div align="center">
<img src="docs/diagrams/system_architecture.svg" alt="Layered Module Architecture" width="76%">
<br><em><b>Figure 2:</b> Internal package boundaries across entry points, extraction, orchestration, Windows UIA, verification, and Fakturama&rsquo;s HSQLDB backend.</em>
</div>

</details>

---

## Workflow

The orchestrator ([`src/f2c/flow/orchestrator.py`](src/f2c/flow/orchestrator.py)) keeps one **New Order** tab open from Stage 1 through Stage 4. Missing Debtors or Products are created in separate tabs, saved once, and selected back into the Order so re-selection confirms persistence immediately.

<div align="center">
<img src="docs/diagrams/readme_workflow_overview.svg" alt="Order-First Workflow Overview" width="58%">
<br><em><b>Figure 3:</b> Implemented Order-First workflow (Stages 0–5) with conservative <code>ManualReviewRequired</code> and <code>LocatorError</code> stop gates.</em>
</div>

| Stage | Module(s) | Implemented Scope | Observed Live Run (`run-20261224-210120`) |
|---|---|---|---|
| **0** | `prerequisites.py`, `payment.py`, `vat.py` | Attach Fakturama; ensure Payment Method &amp; VAT rates exist | Demonstrated — `Bank Transfer` &amp; `VAT 19%` created |
| **1** | `order_header.py` | Open New Order (`PO000001`), set Date, `Cust.Ref.`, `Net`, `With VAT` | Demonstrated — header populated and read back |
| **2** | `debtor.py`, `dialogs.py` | 5-field Debtor search; create if absent; re-select into Order | Demonstrated — `Northstar Office GmbH` created; Step `2.8` logged as deviation |
| **3** | `product.py`, `items.py`, `dialogs.py` | Per SKU: reuse or create at gross price (spec 3.9); fill Qty/Discount/VAT | Demonstrated — `CHR-ERG-01`, `MAT-DESK-02`, and both lines confirmed |
| **4** | `finalize_order.py` | Confirm totals (`570.00 / 108.30 / 678.30`), Save, verify in `Documents`, create Invoice | Steps `4.1–4.4` demonstrated (Order saved); halted at Step `4.5` (`Cust.Ref.` truncation); Step `4.6` not reached |
| **5** | `invoice.py`, `verify/db.py` | Confirm linked Invoice, set `PAID` + payment date, Save, verify UI + HSQLDB | Not reached in recorded live runs (`verify_against_database` saw Order only) |

<details>
<summary><b>Execution Sequence &amp; Failure-Recovery Diagrams</b></summary>

<div align="center">
<img src="docs/diagrams/execution_sequence.svg" alt="Execution Sequence Diagram" width="96%">
<br><em><b>Figure 4:</b> Runtime interaction across CLI/GUI, Extraction, Orchestrator, UIA Resolver, Fakturama, and HSQLDB.</em>
</div>

<br>

<div align="center">
<img src="docs/diagrams/failure_and_recovery.svg" alt="Failure Handling and Retry Logic" width="56%">
<br><em><b>Figure 5:</b> Replayable steps (<code>Ctx.retried_step</code>, max 3 attempts) vs. single-shot saves (<code>Ctx.step</code>) and failure artifact emission.</em>
</div>

</details>

---

## Quick Start

### Prerequisites

- **Windows 10 / 11** (required for Microsoft UI Automation)
- **Python 3.9+** (`python --version`)
- **Fakturama 2.2.0** installed locally (`Fakturama.exe`)
- **Groq API Key** from [console.groq.com](https://console.groq.com) (or Anthropic key when `F2C_PROVIDER=anthropic`)

### Setup (Windows PowerShell)

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies and editable CLI package
pip install -r requirements.txt
pip install -e .

# 3. Create .env from template and configure API key + isolated workspace
Copy-Item .env.example .env

# 4. Verify environment, workspace, database path, and selectors.yaml
f2c doctor
```

> EasyOCR downloads its recognition models (~100 MB) once on the first OCR run.

### `.env` Configuration

```ini
F2C_PROVIDER=groq
GROQ_API_KEY=gsk_your_api_key_here
F2C_MODEL=openai/gpt-oss-120b

# Installation executable path (NOT the data workspace)
F2C_FAKTURAMA_EXE=C:\Program Files\Fakturama2\Fakturama.exe

# Isolated disposable data workspace holding Database/ and Templates/
F2C_WORKSPACE=C:\Fakturama2-Disposable-Test
```

<details>
<summary><b>All Supported Environment Variables (<code>src/f2c/config.py</code>)</b></summary>

| Variable | Default | Purpose |
|---|---|---|
| `F2C_PROVIDER` | `groq` | Extraction LLM provider: `groq` or `anthropic` |
| `GROQ_API_KEY` | — | Required when `F2C_PROVIDER=groq` |
| `ANTHROPIC_API_KEY` | — | Required when `F2C_PROVIDER=anthropic` |
| `F2C_MODEL` | `openai/gpt-oss-120b` (`claude-opus-5` for Anthropic) | Text model structuring the OCR output |
| `F2C_EXTRACTION_MODE` | `ocr` | `ocr` (EasyOCR/Tesseract + text model) or `vision` (multimodal) |
| `F2C_OCR_ENGINE` | `auto` | `auto`, `easyocr`, or `tesseract` |
| `F2C_FAKTURAMA_EXE` | — | Path to `Fakturama.exe` inside the installation directory |
| `F2C_WORKSPACE` | `~/Fakturama2` | Data workspace directory containing `Database/` and `Templates/` (shown in Fakturama&rsquo;s title bar) |
| `F2C_H2_JAR` | — | Optional legacy field retained in `Settings` (Fakturama 2.2.0 uses HSQLDB parsed directly by `verify/db.py`) |

</details>

### Production Workspace Safety

> **WARNING — ALWAYS USE A DEDICATED `-data` WORKSPACE FOR TESTING**
>
> **Installation directory vs. data workspace:** `Fakturama.exe` lives in the installation folder (e.g. `C:\Program Files\Fakturama2`), while accounting records live in a separate data workspace containing `Database/` and `Templates/`. Launching bare `Fakturama.exe` without `-data` loads `%USERPROFILE%\.fakturama2` and can open your **production accounting workspace**. Because `FakturamaApp.launch()` in [`src/f2c/ui/app.py`](src/f2c/ui/app.py) spawns `[str(self.exe)]` without `-data` when no instance is running, **always launch Fakturama manually into a disposable workspace first and pass `--no-launch`**:

```powershell
# 1. Start Fakturama explicitly in a dedicated disposable workspace
Start-Process "C:\Program Files\Fakturama2\Fakturama.exe" -ArgumentList '-data', 'C:\Fakturama2-Disposable-Test'

# 2. Confirm the Fakturama window title bar shows your disposable workspace path
# 3. Run automation attaching strictly to that isolated window
f2c run --image fixtures\sample_order.png --no-launch --verify-db

# Optional: snapshot or reset a disposable workspace cleanly between test runs
python scripts\snapshot_workspace.py
python scripts\reset_workspace.py
```

---

## GUI Usage

Launch the Tkinter **Fakturama Image-to-Cash Studio** (`src/f2c/gui/`) to step through OCR, Groq validation, and live automation or inspect a saved run report:

```powershell
python run_gui.py                                         # Zero-install launcher
python run_gui.py fixtures\sample_order.png               # Pre-load an order image
f2c gui --image fixtures\sample_order.png                 # Via installed CLI
f2c gui --report out\run-20261224-210120\report.json      # Inspect a finished run without driving UI
```

<table>
<tr>
<td width="50%" align="center" valign="top">
<img src="docs/screenshots/11-gui-validation-reconciled.png" alt="Studio Stage 2 Order Validation" width="100%">
<br><em><b>Order Validation:</b> Shows OCR summary (<code>80 words · 89% conf</code>), typed Groq <code>OrderDoc</code> fields, and exact <code>Decimal</code> reconciliation checks before unlocking UI automation.</em>
</td>
<td width="50%" align="center" valign="top">
<img src="docs/screenshots/12-gui-automation-inspector.png" alt="Studio Stage 3 Automation Inspector" width="100%">
<br><em><b>Automation &amp; Inspector:</b> Live spec-referenced step table, grounding hit counts (<code>uia 57, anchor 24</code>), inline error surfacing, and per-step screenshot evidence.</em>
</td>
</tr>
</table>

---

## CLI Usage

Every command below is verified against [`src/f2c/cli.py`](src/f2c/cli.py). Without `pip install -e .`, prefix with `$env:PYTHONPATH="src"; python -m f2c.cli`.

| Command | Purpose | Touches Fakturama? |
|---|---|:---:|
| `f2c doctor` | Check dependencies, executable, workspace, DB path, `selectors.yaml`, and icons | No |
| `f2c extract` | Image &rarr; OCR + Groq structuring + `Decimal` reconciliation (`OrderDoc`) | No |
| `f2c run` | Run extraction and the Order-First Fakturama automation pipeline | Yes |
| `f2c verify` | Verify an existing run via UI read-back and optional HSQLDB check | Read-only |
| `f2c gui` | Launch Desktop Studio (`--image`, `--run`, `--report`) | Optional |
| `f2c inspect` | Dump live UIA element tree for selector calibration | Read-only |
| `f2c resolve <name>` | Resolve one logical control from `selectors.yaml` and show the winning tier | Read-only |
| `f2c capture-icon` | Save a scoped screenshot to crop a host-specific icon template PNG | Read-only |

```powershell
# Environment diagnostics
f2c doctor

# Extraction only (writes validated OrderDoc JSON; touches no UI)
f2c extract --image fixtures\sample_order.png --out out\extracted_order.json
f2c extract --image fixtures\sample_order.png --no-cache --ocr-check

# Automation against an already-open isolated disposable Fakturama instance
f2c run --image fixtures\sample_order.png --no-launch --dry-run
f2c run --image fixtures\sample_order.png --no-launch --stop-after 3
f2c run --image fixtures\sample_order.png --no-launch --verify-db

# Post-run UI read-back + HSQLDB persistence verification
f2c verify --image fixtures\sample_order.png --database

# Calibration tools
f2c inspect --dump out\tree.txt --depth 10
f2c resolve toolbar.new_order --shoot
f2c capture-icon --name select_contact --scope order_editor
```

---

## Extraction and Validation

The extraction layer ([`src/f2c/extract/`](src/f2c/extract/)) enforces strict separation between transcription and financial math:

1. **Spatial OCR (`extract/ocr.py`):** Upscales the order image 2&times; before EasyOCR recognition and reconstructs a column-aligned text grid. On `fixtures/sample_order.png`, EasyOCR read **80 words** at **~0.89** mean confidence.
2. **Tool-Schema Structuring (`extract/schema.py`, `extract/llm.py`):** Sends the spatial text to Groq `openai/gpt-oss-120b` under a strict tool schema enforcing exact transcription.
3. **Deterministic `Decimal` Reconciliation (`extract/validate.py`, `models.py`):** Independently validates:
   - Line nets: `2 × 250.00 × (1 - 10/100) = 450.00` and `3 × 40.00 = 120.00`
   - Document totals: Net `570.00`, VAT `108.30`, Gross `678.30`
   - Spec 3.9 master pricing: Product gross price `250.00 × 1.19 = 297.50` excludes the 10% transaction-line discount
   - Payment rules: `PAID` status requires `payment_date` (`2026-07-18`) and maps `Bank Transfer` &rarr; `Credit transfer` (`30`)
   - Any arithmetic mismatch raises `ReconciliationError` and halts before touching Fakturama.

---

## UI Automation and Verification

### Four-Tier Control Resolution (`src/f2c/ui/`)

[`src/f2c/ui/resolver.py`](src/f2c/ui/resolver.py) resolves **115 logical controls** across **235 strategies** in [`src/f2c/ui/selectors.yaml`](src/f2c/ui/selectors.yaml) (`153` UIA, `69` anchor, `7` template, `5` OCR, `1` hotkey) with zero hardcoded coordinates (enforced by unit tests), condition-based polling (`waits.py`), per-monitor DPI awareness (`dpi.py`), and foreground keyboard writes with mandatory read-back:

```mermaid
%%{init: {'theme': 'base', 'themeVariables': { 'primaryColor': '#0E2338', 'primaryTextColor': '#FFFFFF', 'primaryBorderColor': '#2E7DD1', 'lineColor': '#17864A', 'secondaryColor': '#EBF5F0', 'secondaryTextColor': '#0E2338'}}}%%
flowchart LR
    T1["Tier 1 · UIA Semantic<br/>(153 strategies)"] -- "miss" --> T2["Tier 2 · Anchor-Relative<br/>(69 strategies)"]
    T2 -- "miss" --> T3["Tier 3 · Scoped Template<br/>(7 strategies)"]
    T3 -- "miss" --> T4["Tier 4 · Scoped OCR / Hotkey<br/>(6 strategies)"]
    T4 -- "miss" --> ERR["LocatorError +<br/>UIA Tree Dump"]
```

### Layer 2 Read-Only HSQLDB Oracle (`src/f2c/verify/db.py`)

Because SWT widgets can display values that were never committed, [`src/f2c/verify/db.py`](src/f2c/verify/db.py) parses Fakturama&rsquo;s embedded **HSQLDB 2.7.4** files (`Database.script` + uncheckpointed `Database.log`) read-only with zero JDBC drivers or exclusive locks, asserting active non-deleted rows across `FKT_DOCUMENT`, `FKT_CONTACT`, `FKT_PRODUCT`, `FKT_VAT`, `FKT_PAYMENT`, and `FKT_DOCUMENTITEM`.

### Real Windows Execution Evidence (`run-20261224-210120`)

**Demo Video:** [Watch the demo on YouTube](https://youtu.be/7Hwq5ufugf8)

All captures below are unedited screenshots from Windows 11 executing inside an isolated disposable workspace.

<table>
<tr>
<td width="50%" align="center" valign="top">
<img src="docs/screenshots/01-fakturama-disposable-workspace.png" alt="Disposable Fakturama workspace" width="100%">
<br><em><b>1. Isolated Workspace:</b> Fakturama running in the dedicated disposable <code>-data</code> directory (shown in title bar).</em>
</td>
<td width="50%" align="center" valign="top">
<img src="docs/screenshots/02-payment-method-created.png" alt="Payment method Bank Transfer saved" width="100%">
<br><em><b>2. Payment Method (Stage 0):</b> <code>Bank Transfer</code> created with code <code>Credit transfer</code> (30) and zeroed discount defaults.</em>
</td>
</tr>
<tr>
<td width="50%" align="center" valign="top">
<img src="docs/screenshots/03-vat-19-configured.png" alt="VAT 19 percent configured" width="100%">
<br><em><b>3. VAT Rate (Stage 0):</b> <code>VAT 19%</code> configured with code <code>S (Standard rate)</code> and value <code>19</code>.</em>
</td>
<td width="50%" align="center" valign="top">
<img src="docs/screenshots/05-customer-created.png" alt="Customer Northstar Office GmbH created" width="100%">
<br><em><b>4. Debtor (Stage 2):</b> <code>Northstar Office GmbH</code> (Marta Klein, alias <code>NORTHSTAR-BERLIN</code>, payment <code>Bank Transfer</code>) saved.</em>
</td>
</tr>
<tr>
<td width="50%" align="center" valign="top">
<img src="docs/screenshots/06-product-1-chair-created.png" alt="Product CHR-ERG-01 created" width="100%">
<br><em><b>5. Product Master (Stage 3):</b> <code>CHR-ERG-01</code> created at gross price <code>297.50</code> (<code>250.00 &times; 1.19</code>, excluding line discount) with <code>VAT 19%</code>.</em>
</td>
<td width="50%" align="center" valign="top">
<img src="docs/screenshots/08-order-lines-and-totals.png" alt="Order lines and totals" width="100%">
<br><em><b>6. Order Lines &amp; Totals (Stages 3–4):</b> Both items populated (<code>450.00 + 120.00</code>), matching Net <code>570.00</code>, VAT <code>108.30</code>, Total <code>678.30</code>.</em>
</td>
</tr>
<tr>
<td width="50%" align="center" valign="top">
<img src="docs/screenshots/09-order-saved.png" alt="Saved Order PO000001" width="100%">
<br><em><b>7. Saved Order (Stage 4.4):</b> Order <code>PO000001</code> saved cleanly (dirty <code>*</code> cleared; follow-up icons unlocked).</em>
</td>
<td width="50%" align="center" valign="top">
<img src="docs/screenshots/10-documents-table-truncation.png" alt="Documents view truncation at Step 4.5" width="100%">
<br><em><b>8. Stop Boundary (Stage 4.5):</b> <code>Documents</code> lists saved <code>PO000001</code> (<code>678.30</code>), but narrow <code>Cust.Ref.</code> clips <code>WEB-2026-0714-A17</code> to <code>WEB-2026-07.</code>, halting before Stage 4.6.</em>
</td>
</tr>
</table>

<details>
<summary><b>Recorded HSQLDB Verification Output (<code>out/final_e2e_evidence/db_verification_output.json</code>)</b></summary>

```json
{
  "table_counts": {
    "FKT_PAYMENT": 1, "FKT_VAT": 1, "FKT_CONTACT": 1, "FKT_ADDRESS": 2,
    "FKT_PRODUCT": 2, "FKT_DOCUMENT": 1, "FKT_DOCUMENTITEM": 4
  },
  "verify_against_database": {
    "ok": false,
    "problems": ["no Invoice document persisted (saw ['order'])"],
    "found": {
      "documents": [{ "dtype": "Order", "name": "PO000001", "customerref": "WEB-2026-0714-A17", "total": "678.3", "paid": false }],
      "contacts": [{ "company": "Northstar Office GmbH", "first": "Marta", "name": "Klein" }],
      "products": [
        { "sku": "CHR-ERG-01", "rows": [{ "name": "Ergonomic Desk Chair", "price1": "250.0" }] },
        { "sku": "MAT-DESK-02", "rows": [{ "name": "Anti-Fatigue Desk Mat", "price1": "40.0" }] }
      ],
      "vats": [{ "name": "VAT 19%", "value": "0.19" }],
      "payments": [{ "name": "Bank Transfer", "code": "30" }]
    }
  }
}
```

</details>

---

## Testing

```powershell
python -m pytest -q
```

```text
........................................................................ [ 46%]
........................................................................ [ 92%]
...........                                                              [100%]
155 passed in 0.70s
```

| Test Layer | Command / Environment | Scope | Result |
|---|---|---|---|
| **Offline Unit Suite** (`tests/`) | `python -m pytest -q` (no Fakturama needed) | Extraction reconciliation, exact/OCR matching, geometry, locale formatting, retry harness, `selectors.yaml` integrity, no-hardcoded-coordinates guard | **155 / 155 passing** |
| **Live Desktop Runs** (`f2c run`) | Windows 11 + isolated Fakturama 2.2.0 | Live OCR, Groq API, SWT UI driving, HSQLDB verification | Order `PO000001` &amp; master data persisted; Stage `4.6`–`5` Invoice lifecycle not reached |

<details>
<summary><b>Unit Test Modules (<code>tests/</code>)</b></summary>

- `tests/test_extraction.py` — `OrderDoc` schema, `Decimal` reconciliation, corrupted-total rejection
- `tests/test_matching.py` — 5-field Debtor matching, VAT reuse, OCR-confusable folding, clipped-column safety
- `tests/test_geometry.py` — Anchor-relative layout resolution and canvas grid addressing
- `tests/test_formats.py` — Locale-tolerant numeric and date parsing/formatting
- `tests/test_retry.py` — `Ctx.retried_step` attempt budgets and recovery logic
- `tests/test_selectors.py` — Validates every logical control referenced by `flow/` exists in `selectors.yaml`
- `tests/test_no_hardcoded_coords.py` — Static guard forbidding hardcoded coordinates in `src/f2c/`

</details>

---

## Project Structure

```text
fakturama-image-to-cash/
├── README.md                          # Project overview, setup, usage, evidence & roadmap
├── run_gui.py                         # Zero-install launcher for the Tkinter Studio GUI
├── pyproject.toml                     # Package metadata & `f2c` CLI entry point
├── requirements.txt                   # Core, UIA, OCR/Vision, LLM, DOCX & pytest dependencies
├── .env.example                       # Configuration template
├── fixtures/                          # sample_order.png · sample_order.extraction.json · workspace_pristine.zip
├── src/f2c/
│   ├── cli.py                         # Typer CLI: gui · extract · run · verify · inspect · resolve · capture-icon · doctor
│   ├── config.py                      # Environment / .env settings
│   ├── models.py                      # Pydantic OrderDoc & LineItem (Decimal-typed)
│   ├── artifacts.py                   # Run reports, screenshots, UIA tree dumps & live GUI events
│   ├── errors.py                      # Typed errors (ReconciliationError, ManualReviewRequired, VerificationError)
│   ├── extract/                       # ocr.py · schema.py · llm.py · validate.py · pipeline.py
│   ├── gui/                           # app.py · theme.py · widgets.py
│   ├── ui/                            # selectors.yaml · resolver.py · uia.py · grid.py · vision_locator.py · waits.py · app.py · dpi.py
│   ├── flow/                          # orchestrator.py · context.py · prerequisites.py · order_header.py · debtor.py · payment.py · vat.py · product.py · items.py · finalize_order.py · invoice.py · dialogs.py · formats.py
│   └── verify/                        # ui_readback.py · db.py (read-only HSQLDB 2.7.4 oracle)
├── scripts/                           # snapshot_workspace.py · reset_workspace.py · build_*.py · make_*.py
├── tests/                             # 7 offline pytest modules (155 passing tests)
└── docs/                              # Design_Document.docx · User_Guide.docx · *.md · diagrams/ · screenshots/
```

---

## Known Limitations

- **Documents Table Column Truncation (Step 4.5):** Fakturama&rsquo;s default `Cust.Ref.` column width clipped `WEB-2026-0714-A17` to `WEB-2026-07.` in `run-20261224-210120`, halting execution for `manual-review` prior to Stage `4.6` (`Create Invoice`).
- **Unreached Invoice &amp; Payment Stages (Stages 4.6–5.7):** Because earlier baseline execution stopped near Step `3.13` (window disappearance) and clean run `run-20261224-210120` stopped at Step `4.5`, linked Invoice creation and `PAID` status were not demonstrated live (`verify_against_database` returned `ok=false`).
- **Repeat-Run SWT Date Widget Sensitivity (Step 1.5):** In GUI run `run-20261224-212549`, Step `1.5` failed after 3 attempts when Fakturama&rsquo;s date control retained `Dec 24, 2026` instead of `Jul 14, 2026`.
- **Differing Delivery Address &amp; Address Roles (Step 2.8):** Separate delivery addresses are not yet created as a second address record, and when Fakturama&rsquo;s address-role control cannot be driven, Step `2.8` is logged transparently as `skipped`.
- **OCR E-mail Dot Omission:** EasyOCR drops the period in `marta.klein@example.test` (`martaklein@example.test`); because the LLM is forbidden from inventing characters, the shortened string is transcribed verbatim.
- **Product Picker SKU Fallback &amp; Host Templates:** When the product picker&rsquo;s SKU canvas column is unreadable, a logged fallback accepts a single exact-SKU search hit matching the product name; optional Tier-3 icon templates are captured per host via `f2c capture-icon`.
- **Single Fixture Validation:** Extraction accuracy has been exercised primarily against `fixtures/sample_order.png`.

---

## If I Had 3 More Hours

1. **Complete and Verify the Invoice Lifecycle**
   Stabilize document verification when Fakturama truncates the `Cust.Ref.` column, then complete and capture live execution of Invoice creation, `PAID` status, payment date, and final HSQLDB verification for both Order and Invoice.

2. **Improve Automation Resilience**
   Handle unexpected application closure, SWT date-picker focus issues, foreground interruptions, and modal dialogs cleanly. Add pre-step window-health checks and richer failure diagnostics to `report.md`.

3. **Implement Safe Resume Using `FlowState`**
   Introduce `--resume <report.json>` backed by the existing `FlowState` record. Resume failed executions without recreating existing Debtors, Products, VAT rates, Payment Methods, or Orders, guarded by strict duplicate-prevention checks.

4. **Validate Multiple Order Documents**
   Test additional order layouts, including gross-priced documents and multiple VAT rates. This will validate extraction and reconciliation reliability beyond the current sample fixture.

5. **Improve OCR Accuracy**
   Add confidence-weighted OCR refinement over uncertain text regions, including the missing email-address dot. Preserve the fundamental invariant: *Transcribe, never compute*.

6. **Complete Delivery Address Handling**
   Implement secondary delivery-address creation and explicit Invoice/Delivery role assignment in `src/f2c/flow/debtor.py`, eliminating the current deviation for orders whose billing and delivery addresses differ.

---