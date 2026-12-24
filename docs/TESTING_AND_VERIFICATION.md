# Testing and Verification Report

This document records the exact test suite coverage, live extraction verification, and live end-to-end execution results observed on this Windows 11 workstation against isolated disposable Fakturama `2.2.0` workspaces.

---

## 1. Automated Unit & Static Test Suite

Command executed from `fakturama-image-to-cash/`:

```powershell
.\.venv\Scripts\pytest.exe -q
```

**Observed result:** `155 passed in 0.68s` (exit code `0`).

| Test File | What It Verifies |
|---|---|
| `tests/test_extraction.py` | `OrderDoc` Pydantic model validation, `Decimal` reconciliation (`reconcile()`), line-discount math, gross-price derivation, and rejection of inconsistent totals. |
| `tests/test_formats.py` | Locale-aware German/English decimal and date parsing (`formats.py`). |
| `tests/test_geometry.py` | Spatial geometry calculations and anchor/bounding-box helper logic. |
| `tests/test_matching.py` | Customer and product matching rules (`matching.py`), exact vs. ambiguous resolution, and `ManualReviewRequired` triggers. |
| `tests/test_no_hardcoded_coords.py` | AST/static guardrail ensuring zero hardcoded screen `(x, y)` click coordinates exist in the automation code. |
| `tests/test_retry.py` | `StepAttempts` retry policy, precondition short-circuiting, and non-idempotent single-shot enforcement. |
| `tests/test_selectors.py` | Schema and referential integrity of `selectors.yaml` (`115` logical controls, `235` strategies). |

---

## 2. Live Environment Readiness & Extraction Verification

### Environment Check (`f2c doctor`)
- Python `3.12.10` (`ok`), all 12 runtime libraries `ok`.
- Fakturama executable: `C:\Program Files\Fakturama2\Fakturama.exe` (`ok`).
- Selector registry: `115 logical controls, 235 strategies {'uia': 153, 'anchor': 69, 'template': 7, 'ocr': 5, 'hotkey': 1}`.

### Live Extraction (`f2c extract --image fixtures/sample_order.png --no-cache`)
- **OCR:** EasyOCR (`en`, 2× upscale) read **80 words**, mean confidence **0.89**, **4** words below `0.55`.
- **LLM Structuring:** Groq `openai/gpt-oss-120b` produced a valid `OrderDoc` in 1 call.
- **Reconciliation:** Passed strictly:
  - Line 1 (`CHR-ERG-01`): `2 × 250.00 × (1 − 0.10) = 450.00` (derived gross `297.50`).
  - Line 2 (`MAT-DESK-02`): `3 × 40.00 × (1 − 0.00) = 120.00` (derived gross `47.60`).
  - Totals: Net `570.00`, VAT 19% `108.30`, Gross `678.30`, Status `PAID` on `2026-07-18`.

---

## 3. Live End-to-End Runs on Disposable Workspaces (Unmodified Code)

Three full runs were executed on December 24, 2026 against disposable Fakturama workspaces (`D:\Fakturama2-Disposable-Test` via `-data D:\Fakturama2-Disposable-Meta`), leaving the production workspace (`D:\Fakturama2-Workspace`) completely untouched.

| Run Artifact | Workspace State | Duration | Outcome | Where It Stopped |
|---|---|---|---|---|
| `out/run-20261224-184615` (**Run 1**) | Pristine disposable DB | `642.5s` | `failed` (exit `1`) | **Step `3.13`** (editing `Discount` on Item 2 `MAT-DESK-02`): `LocatorError: the Fakturama main window has disappeared` (`50/53` logged steps `ok`, `2.8` skipped). |
| `out/run-20261224-192122` (**Run 2**) | Fresh pristine disposable DB | `203.0s` | `failed` (exit `1`) | **Step `2.10.5`/`2.10.6`** (Payment Method creation): `LocatorError: the Fakturama main window has disappeared`. |
| `out/run-20261224-192725` (**Run 3**) | Re-run on Run 1's populated DB | `273.6s` | Aborted (app hang) | Created duplicate `Bank Transfer` & `VAT 19%` rows; premature `Select a product` dialog closure at `3.2–3.3` mis-selected `Anti-Fatigue Desk Mat` for `CHR-ERG-01`; Windows Event Log recorded `Application Hang` on `Fakturama.exe` (`12/24/2026 7:31:29 PM`). |

---

## 4. HSQLDB Database Verification (Run 1: `out/run-20261224-184615`)

After Run 1, the disposable HSQLDB database (`D:\Fakturama2-Disposable-Test\Database\Database.script` + `Database.log`) was inspected directly using `f2c.verify.db.load_tables()` and `f2c.verify.db.verify_against_database()`.

### Exact Persisted Table Contents

| HSQLDB Table | Row Count | Verified Values | Discrepancy / Note |
|---|---|---|---|
| `FKT_PAYMENT` | **1** | `NAME='Bank Transfer'`, `CODE='30'` (`Credit transfer`), `DISCOUNTVALUE=0.0`, `NETDAYS=0` | Exact match. |
| `FKT_VAT` | **1** | `NAME='VAT 19%'`, `TAXVALUE=0.19`, `TAXCODE='S'` | Exact match. |
| `FKT_CONTACT` | **1** | `CUSTOMERNUMBER='CUST000001'`, `COMPANY='Northstar Office GmbH'`, `FIRSTNAME='Marta'`, `NAME='Klein'`, `CUSTOMERREFERENCE='NORTHSTAR-BERLIN'` | Exact match. |
| `FKT_ADDRESS` | **1** | `STREET='Friedrichstrasse 88'`, `ZIP='10117'`, `CITY='Berlin'`, `COUNTRYCODE='DE'`, `EMAIL=NULL` | **2 deviations:** (1) `EMAIL` is `NULL` because Fakturama rejects `.test` TLD; (2) distinct delivery address (`Beusselstrasse 44`) was not created. |
| `FKT_ADDRESS_CONTACTTYPES` | **0** | *(none)* | Billing/Delivery address roles not assigned (Step `2.8` skipped). |
| `FKT_PRODUCT` | **2** | `CHR-ERG-01` (`PRICE1=250.0`, VAT 19%), `MAT-DESK-02` (`PRICE1=40.0`, VAT 19%) | Exact match. |
| `FKT_DOCUMENT` | **1** | `DTYPE='Order'`, `NAME='PO000001'`, `CUSTOMERREF='WEB-2026-0714-A17'`, `TOTALVALUE=678.3`, `PAID=False` | Saved on window close (Stage 4 save never ran); **0 Invoice rows**. |
| `FKT_DOCUMENTITEM` | **2** | `CHR-ERG-01` (`QTY=2.0`, `PRICE=250.0`, `ITEMREBATE=-0.1`), `MAT-DESK-02` (`QTY=3.0`, `PRICE=40.0`, `ITEMREBATE=0.0`) | Exact line items persisted in Order. |

### `verify_against_database()` Result
```json
{
  "ok": false,
  "problems": ["no Invoice document persisted (saw ['order'])"]
}
```

### Verification Evidence Screenshot

![Order Addresses Persisted Without Separate Delivery Address](../screenshots/verification/verification-order-addresses.png)

---

## 5. Comprehensive Feature Status Table

| Feature / Stage | Status | Evidence | Notes |
|---|---|---|---|
| Unit & Static Guardrail Suite | **Tested successfully** | `pytest -q` (`155 passed in 0.68s`) | Covers extraction math, formats, matching, retries, selectors, and zero-hardcoded-coords check. |
| EasyOCR + Groq Extraction (`sample_order.png`) | **Tested successfully** | `f2c extract`, GUI Screen 1–2 screenshots | 80 words read (0.89 mean conf), exact `Decimal` reconciliation (`570.00 / 108.30 / 678.30`). |
| Multi-Document Extraction (2nd/3rd layouts) | **Not yet verified** | Only `fixtures/sample_order.png` tested | Planned in [Future Roadmap](FUTURE_ROADMAP.md). |
| Stage 0: Payment Method & VAT (Pristine DB) | **Partially tested** | Run 1 `FKT_PAYMENT` & `FKT_VAT` rows; Run 3 duplicate defect | Succeeds on pristine DB; duplicates records on re-run due to table-visibility false-negative. |
| Stage 1: Order Header (`PO000001`, Net mode) | **Tested successfully** | Run 1 `FKT_DOCUMENT` (`CUSTOMERREF='WEB-2026-0714-A17'`) | Date, Cust.Ref., Net pricing, With VAT verified. |
| Stage 2: Customer Creation & Selection | **Partially tested** | Run 1 `FKT_CONTACT` (`CUST000001`), `FKT_ADDRESS` | Core customer created & selected; Step `2.8` delivery address skipped; `.test` email rejected by Fakturama (`EMAIL=NULL`). |
| Stage 3: Product Creation & Order Grid Edits | **Partially tested** | Run 1 `FKT_PRODUCT` (2 rows), `FKT_DOCUMENTITEM` (2 rows) | Both products created and both line items populated (`678.30` total); failed at `3.13` (Item 2 Discount readback) when Fakturama window disappeared. |
| Stage 4: Finalize Order & Convert to Invoice | **Not yet verified** | Blocked at Step `3.13` in Run 1 | Never reached in live execution. |
| Stage 5: Invoice Payment (`PAID` + Date) | **Not yet verified** | 0 Invoice rows in HSQLDB | Never reached in live execution. |
| HSQLDB Verification (`f2c.verify.db`) | **Tested successfully** | Verified against Run 1 HSQLDB (`ok: false`, detected missing Invoice) | Accurately replays `.script` + `.log` and catches missing Invoice. |
| Desktop GUI (`main` & `feat/modern-gui-redesign`) | **Tested successfully** | Captured live screenshots of both UIs | End-to-end OCR, Groq validation, clipboard copy, and saved report inspection verified. |
| Resume From Failed Step (`FlowState`) | **Planned** | `flow_state` written to `report.json`, no `--start-from` CLI option | Documented in [Future Roadmap](FUTURE_ROADMAP.md). |

---

## 6. Safe Reproducibility Guide

To reproduce the test suite and a safe disposable run:

```powershell
# 1. Activate environment
cd "D:\TJM Labs\fakturama-image-to-cash"
.\.venv\Scripts\Activate.ps1

# 2. Run unit & guardrail tests (no Fakturama needed)
pytest -q

# 3. Verify environment & selector registry
f2c doctor

# 4. Run live extraction only (no Fakturama needed)
f2c extract --image fixtures/sample_order.png --no-cache

# 5. Launch isolated disposable Fakturama (NEVER production)
& "C:\Program Files\Fakturama2\Fakturama.exe" -data D:\Fakturama2-Disposable-Meta

# 6. Once window title shows "Fakturama - D:\Fakturama2-Disposable-Test", run:
f2c run --image fixtures/sample_order.png --no-launch --verify-db -v
```
