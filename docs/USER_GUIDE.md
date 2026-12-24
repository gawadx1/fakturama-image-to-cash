# User Guide — CLI & Desktop GUI

This guide documents the actual CLI commands implemented in `src/f2c/cli.py` and the interactive desktop GUI in `src/f2c/gui/`.

---

## 1. CLI Command Reference

All commands are invoked via `.\.venv\Scripts\f2c.exe <command>` (or `f2c <command>` when `.venv` is activated).

| Command | Actual Options | Purpose |
|---|---|---|
| `f2c doctor` | *(none)* | Checks Python dependencies, Fakturama executable, workspace/database paths, and `selectors.yaml` registry. |
| `f2c extract` | `--image/-i`, `--from-json`, `--no-cache`, `--ocr-check`, `--out/-o`, `--lenient`, `--verbose/-v` | Runs OCR + Groq structuring + `Decimal` reconciliation without touching Fakturama's UI. |
| `f2c run` | `--image/-i`, `--from-json`, `--dry-run`, `--no-launch`, `--stop-after` (`1..5`), `--verify-db`, `--ocr-check`, `--verbose/-v` | Runs extraction and drives Fakturama across Stages `0`–`5`. *(Note: `--start-from` does not exist.)* |
| `f2c verify` | `--image/-i`, `--from-json`, `--database`, `--verbose/-v` | Checks saved Order & Invoice rows in Fakturama's UI and optionally parses HSQLDB (`--database`). |
| `f2c inspect` | `--depth`, `--out` | Attaches to a running Fakturama window and dumps its UIA control tree (default `out/tree.txt`). |
| `f2c resolve` | `<logical_name>` | Tests resolving one logical control from `selectors.yaml` against the running Fakturama window. |
| `f2c capture-icon` | `<name>` | Captures an icon template crop under `assets/icons/` for template-matching fallback. |
| `f2c gui` | `--image/-i`, `--run`, `--report`, `--verbose/-v` | Launches the Tkinter desktop application (or opens a finished `report.json` directly). |

### Common CLI Workflows

```powershell
# 1. Extract and validate an order image without touching Fakturama
.\.venv\Scripts\f2c.exe extract --image fixtures/sample_order.png --no-cache

# 2. Save structured OrderDoc JSON to disk
.\.venv\Scripts\f2c.exe extract --image fixtures/sample_order.png --out out/order.json

# 3. Attach to an already-running disposable Fakturama and run end-to-end with DB verification
.\.venv\Scripts\f2c.exe run --image fixtures/sample_order.png --no-launch --verify-db -v

# 4. Run a non-writing dry run (resolves UI controls without typing/saving)
.\.venv\Scripts\f2c.exe run --image fixtures/sample_order.png --no-launch --dry-run

# 5. Run verification against both UI and HSQLDB
.\.venv\Scripts\f2c.exe verify --image fixtures/sample_order.png --database
```

---

## 2. Desktop GUI Walkthrough

Launch the desktop interface with:

```powershell
.\.venv\Scripts\f2c.exe gui
# Or inspect a previously saved run report:
.\.venv\Scripts\f2c.exe gui --report out/run-20261224-184615/report.json
```

### Providing an Input Image
- On startup, the GUI automatically loads `fixtures/sample_order.png` if present.
- Click **Choose Order Image…** (left sidebar) to pick any `.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, or `.tif` sales order image.
- Selecting a new image automatically resets downstream OCR, Validation, and Automation panels so stale data cannot be reused accidentally.

### Three-Stage Interactive Workspace

1. **Screen 1 — OCR Extraction (`1 · OCR`):**
   - Runs EasyOCR (2× upscaled) on a background worker thread.
   - Displays four KPI metrics (`OCR Engine`, `Words Read`, `Mean Confidence`, `Below 0.55`) and the spatial monospace transcription with a **Copy text** button.
2. **Screen 2 — Order Validation (`2 · Groq`):**
   - Sends the spatial OCR text to Groq (`openai/gpt-oss-120b`), normalizes into `OrderDoc`, and runs exact `Decimal` reconciliation.
   - Displays four Order Summary tiles (`Order Reference`, `Customer`, `Order Total`, `Payment`), the full **Structured Order Fields** tree (flagging LLM-repaired values with `● corrected`), and the **Reconciliation & Corrections** verification log.
   - If reconciliation fails, Stage 3 (`3 · UI`) remains disabled to prevent writing bad financial data.
3. **Screen 3 — Fakturama Automation (`3 · UI`):**
   - Streams live `step-begin` and `step-end` events from `run_flow()`, showing spec references, statuses, retries, and durations.
   - Selecting any completed step displays its captured screenshot and step details; clicking a screenshot opens a full-size lightbox viewer.
   - Use **Load report…** to inspect any historical `out/run-*/report.json` or **Open folder** to open the run artifacts directory in File Explorer.

### Original vs. Redesigned GUI Comparison

| Original GUI (`main` / `a9d8646`) | Redesigned Studio GUI (`feat/modern-gui-redesign`) |
|---|---|
| ![Original GUI](../screenshots/application/application-original-gui.png) | ![Redesigned GUI](../screenshots/application/application-redesigned-gui-start.png) |

---

## 3. Understanding Output Artifacts

Every `f2c run` creates `out/run-<YYYYMMDD-HHMMSS>/` containing:
- `report.json` — Machine-readable step log, `grounding_tier_usage`, extracted `source`, `debtor_search` / `product_search` tables, `flow_state`, and optional `db_verification`.
- `report.md` — Human-readable Markdown summary of the run.
- `screenshots/` — Timestamped PNG captures (`00-before.png`, milestone steps, failure screenshots, `99-after.png`).
- `failed-<spec>-traceback.txt` — Full Python traceback whenever a step fails.
