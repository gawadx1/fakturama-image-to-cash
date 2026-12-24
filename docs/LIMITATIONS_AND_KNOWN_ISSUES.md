# Limitations and Known Issues

This document candidly catalogs every verified technical limitation, defect, and unproven area observed in the current `fakturama-image-to-cash` implementation.

---

## 1. Critical Stability & Correctness Blockers

### 1.1 Fakturama SWT/Eclipse Window Hang & Disappearance
- **Observed in:** Run 1 (Step `3.13`), Run 2 (Step `2.10.5`/`2.10.6`), and Run 3 (aborted at `12/24/2026 7:31:29 PM` with Windows Application Event Log `Application Hang` on `Fakturama.exe`).
- **Symptom:** `LocatorError: the Fakturama main window has disappeared` or `UIAutomation` queries stalling indefinitely on the SWT main thread.
- **Root cause:** Heavy synchronous UIA tree walks (`Control.GetChildren()` / `TreeWalker`) executed against Eclipse SWT 4's single-threaded UI loop during active modal/dialog transitions or NatTable cell editing can deadlock or cause Windows UIA to mark `SWT_Window*` unresponsive.
- **Impact:** Blocked live completion of Stages 4 and 5 (Order finalization, Invoice conversion, and payment marking).

### 1.2 Duplicate Payment Method & VAT Creation on Non-Pristine Workspaces
- **Observed in:** Run 3 (`out/run-20261224-192725`), visually confirmed in [duplicate payment screenshot](../screenshots/execution/execution-duplicate-payment-defect.png).
- **Root cause:** In `prerequisites.py`, searching `Data > terms of payment` or `Data > VATs` via `table_has_row` can return a false negative when the NatTable search filter has not settled or the row text is clipped/scrolled out of the visible UIA viewport, causing the automation to click **New** and insert a duplicate `Bank Transfer` or `VAT 19%` row.
- **Impact:** Makes re-running `f2c run` on an existing workspace non-idempotent for prerequisite master data.

### 1.3 Premature `Select a product` Dialog Closure on Repeat Runs
- **Observed in:** Run 3 (Steps `3.2–3.3`).
- **Symptom:** When filtering products on a populated catalog, pressing `Enter` or double-clicking before the search filter settled closed the dialog with the wrong row highlighted (`Anti-Fatigue Desk Mat` selected instead of `CHR-ERG-01`).

---

## 2. Functional & Workflow Gaps

### 2.1 Differing Delivery Address Not Created (Step `2.8` Skipped)
- **Observed in:** Run 1 (`FKT_ADDRESS` has 1 row: `Friedrichstrasse 88`; `FKT_ADDRESS_CONTACTTYPES` has 0 rows; `Beusselstrasse 44` was never created).
- **Root cause:** Step `2.8` is explicitly skipped in `src/f2c/flow/stages/debtor.py` because Fakturama's SWT address tab strip and contact-type checkbox table are not yet wired into the debtor creation flow.
- **Impact:** Orders with a delivery address differing from the billing address fall back to the billing address in Fakturama.

### 2.2 Fakturama Rejects `.test` Email TLD (`EMAIL=NULL`)
- **Observed in:** Run 1 (`FKT_ADDRESS.EMAIL = NULL` for `marta.klein@northstar-office.test`).
- **Root cause:** Fakturama's built-in email field validator rejects RFC 2606 reserved `.test` domains and refuses to persist the value, while `f2c` does not detect the validation rejection tooltip.

### 2.3 Remaining OCR Dependency in the SWT Write Path
- **Location:** `src/f2c/grounding/table.py` and `selectors.yaml` (`5` OCR strategies).
- **Detail:** Because Eclipse NatTable does not expose individual cells as native UIA child nodes, the grid editor locates column headers via OCR/anchor reconstruction and maps cell centers geometrically relative to header bands.
- **Risk:** Sensitive to DPI scaling changes, font theme changes, or horizontal column scrolling.

### 2.4 No Cross-Run Resume From Failed Step
- **Location:** `src/f2c/flow/state.py` (`FlowState`) and `src/f2c/cli.py`.
- **Detail:** Although `FlowState` records created entity numbers and booleans in `report.json`, there is no `--start-from` or `--resume <report.json>` command. Re-running always starts at Stage 0.

---

## 3. Verification & Evaluation Gaps

| Unproven Area | Current Status |
|---|---|
| **Stage 4 (Order Save & Convert to Invoice)** | Implemented in `finalize_order.py`, but never reached in live runs due to the Step `3.13` Fakturama window disappearance. |
| **Stage 5 (Invoice Payment & Paid Date)** | Implemented in `invoice.py`, but 0 Invoice rows exist in any recorded HSQLDB verification. |
| **Multi-Document Extraction Generalization** | Only `fixtures/sample_order.png` (net-priced, single 19% VAT rate, clean digital layout) has been evaluated end-to-end. Gross-priced orders, mixed VAT rates (e.g., 7% + 19%), and scanned/skewed documents are untested. |
| **GUI Branch Divergence** | The redesigned Studio GUI exists as uncommitted working-tree changes on branch `feat/modern-gui-redesign`, whereas `main` (`a9d8646`) still contains the original Tkinter GUI. |
