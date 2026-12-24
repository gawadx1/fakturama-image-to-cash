# Future Roadmap

This roadmap defines five concrete engineering priorities to move `fakturama-image-to-cash` from a working Order-extraction and UI-automation prototype to a resilient, repeatable production workflow.

---

## 1. Multi-Document Extraction Evaluation

### Value & Rationale
Current live extraction proof rests on a single synthetic digital order (`fixtures/sample_order.png`, net-priced, single 19% VAT rate). Evaluating a second and third real-world order image is essential to measure genuine extraction accuracy and uncover OCR or prompt-schema blind spots before production use.

### Implementation Direction
- Add at least two additional test fixtures under `fixtures/` covering:
  1. **Gross-priced order layout** (unit prices inclusive of VAT, requiring reverse net derivation or direct gross-mode entry in Fakturama).
  2. **Multi-VAT-rate order** (e.g., mixed `7%` reduced and `19%` standard VAT items on the same order with separate VAT breakdown lines).
  3. **Alternative visual layouts** (different column ordering, German decimal comma formatting `1.250,00 €`, or slightly lower-DPI scans).
- Build an automated evaluation harness (`pytest` or CLI benchmark script) comparing `extract_order()` outputs against ground-truth JSON fixtures and reporting field-level precision/recall and reconciliation pass rates.

### Acceptance Criteria
- At least 3 distinct order documents (including gross-priced and multi-VAT cases) extract cleanly into `OrderDoc` and pass strict `Decimal` reconciliation.
- Automated accuracy report documents exact field match rate and any OCR/LLM corrections across all fixtures.

---

## 2. Resume From a Failed Step (Using `FlowState`)

### Value & Rationale
Desktop UI automation against SWT applications can fail mid-run (as observed at Step `3.13` in Run 1). Today, `FlowState` is written to `report.json` (`src/f2c/flow/state.py`), **but cross-run resume is not yet implemented** — restarting `f2c run` begins at Stage 0 and risks duplicating Payment Methods or VATs.

### Implementation Direction
- Add `--resume <path/to/report.json>` (or `--start-from <stage>`) to `f2c run` in `src/f2c/cli.py`.
- Load persisted `FlowState` (created customer number `CUST000001`, created SKUs, proposed order number `PO000001`, and completed step checkpoints) at startup.
- Before skipping any prior stage, perform **recovery validation** against Fakturama UI or HSQLDB (e.g., confirm `CUST000001` and `PO000001` actually exist before resuming at Stage 3 or Stage 4).
- Make prerequisite checks (Stage 0) and master-data lookups strictly idempotent (cross-checking HSQLDB or settled table rows so existing `Bank Transfer` / `VAT 19%` / `CUST000001` / SKUs are never duplicated).
- Enforce safe retry behavior so non-idempotent actions (`Save`, `Create Invoice`) verify absence of the target document before executing.

### Acceptance Criteria
- A run halted at Stage 3 (e.g., via `--stop-after 3` or simulated failure) can be resumed with `--resume <report.json>` and complete Stages 4 and 5 cleanly.
- HSQLDB verification confirms exactly **1** Payment Method, **1** VAT rate per distinct rate, **1** Customer, **2** Products, **1** Order, and **1** linked Invoice with **zero duplicates**.

---

## 3. Confidence-Weighted OCR Reprocessing

### Value & Rationale
In the live extraction of `sample_order.png`, EasyOCR read 80 words at `0.89` mean confidence, with `4` words falling below `0.55`. On noisier scans or small-font SKUs, single-pass OCR errors in digits or item codes can trigger unnecessary reconciliation failures.

### Implementation Direction
- Inspect per-word bounding boxes and confidence scores returned by `ocr_read()` (`src/f2c/extract/ocr.py`).
- Identify regions whose confidence falls below a configurable threshold (e.g., `F2C_OCR_REPROCESS_THRESHOLD=0.60`).
- Crop and reprocess **only** those uncertain regions with targeted image preprocessing (higher upscale factor, adaptive binarization/deskew, or alternate OCR engine pass).
- Pass explicit low-confidence annotations (character/word alternatives and confidence scores) to the structuring LLM in `llm.py`.
- Strictly preserve the core architectural invariant: **transcribe, never compute** — the LLM may choose among OCR-observed character readings, but must never invent or mathematically compute missing source values.

### Acceptance Criteria
- Low-confidence crops are selectively reprocessed without doubling full-page OCR latency.
- Unit tests confirm that when a source value is genuinely wrong or unreadable, `reconcile()` still raises `ReconciliationError` rather than silently fabricating numbers.

---

## 4. Remove the Remaining OCR Dependency From the Write Path

### Value & Rationale
The write path (`src/f2c/grounding/table.py` and `5` OCR entries in `selectors.yaml`) currently relies on reconstructed canvas geometry and OCR header matching to locate SWT NatTable cells inside Fakturama's Order/Invoice item grid. This is fragile under DPI scaling, window resizing, or column scrolling, and contributes to UIA/SWT latency.

### Implementation Direction
- Replace OCR-based column-header discovery with deterministic native UIA container traversal + keyboard navigation (`Tab` / `Arrow` / `F2` cell activation) anchored to real SWT cell editors (`Edit` / `ComboBox` controls spawned when a NatTable cell enters edit mode).
- Verify each edited cell by reading the native SWT editor `ValuePattern` or post-commit row state instead of screen-region OCR.
- Pair this with bounded UIA timeouts and shallow tree scoping to mitigate the Eclipse SWT main-thread hangs observed in Runs 1–3.

### Acceptance Criteria
- Zero `ocr` strategies remain in `selectors.yaml` for write-path controls (`selectors.yaml` OCR count = `0`).
- `test_no_hardcoded_coords.py` continues to pass, and Order line-item editing (`Qty.`, `U.Price`, `VAT`, `Discount`, `Price`) succeeds across both 100% and 125% Windows DPI scaling without OCR.

---

## 5. Create the Differing Delivery Address

### Value & Rationale
When an order specifies a delivery address different from the billing address (e.g., `Beusselstrasse 44, 10553 Berlin` vs. `Friedrichstrasse 88, 10117 Berlin` in `fixtures/sample_order.png`), Step `2.8` is currently skipped, leaving `FKT_ADDRESS` with only the billing address and `FKT_ADDRESS_CONTACTTYPES` empty.

### Implementation Direction
- Implement Step `2.8` in `src/f2c/flow/stages/debtor.py`:
  1. Compare normalized `order.customer.billing_address` against `order.customer.delivery_address`.
  2. Assign the **Billing address** role to the primary address tab.
  3. When `delivery_address` is present and differs from `billing_address`, open Fakturama's additional address tab (`Add address`), populate street/ZIP/city/country, and assign the **Delivery address** role.
  4. Verify on the Order screen (Step `4.1`) that both Billing and Delivery address fields display their respective distinct addresses.
- Extend `src/f2c/verify/db.py` (`verify_against_database`) to assert that when the source order has a differing delivery address, `FKT_ADDRESS` contains both rows and `FKT_ADDRESS_CONTACTTYPES` links them to the appropriate contact types.

### Acceptance Criteria
- Running `sample_order.png` persists **2** rows in `FKT_ADDRESS` (`Friedrichstrasse 88` and `Beusselstrasse 44`) and matching role links in `FKT_ADDRESS_CONTACTTYPES`.
- Fakturama's Order editor displays `Friedrichstrasse 88` under Billing Address and `Beusselstrasse 44` under Delivery Address.
- `f2c verify --database` asserts and passes delivery-address verification.
