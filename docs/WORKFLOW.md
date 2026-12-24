# End-to-End Workflow & Recovery Behavior

This document traces the exact six-stage Order-first execution sequence implemented in `src/f2c/flow/orchestrator.py`, along with its retry mechanics, manual-review gates, and current recovery gaps.

---

## 1. Stage-by-Stage Execution Table

| Stage | Module | Spec Refs | Concrete UI Operations |
|---|---|---|---|
| **Startup** | `orchestrator.py` | `0.1` | Launch or attach to `Fakturama.exe` (`SWT_Window*`), normalize window, capture `00-before.png`. |
| **Stage 0** | `prerequisites.py`, `payment.py`, `vat.py` | `0.2`, `0.3`, `2.10.1–2.10.6`, `3.4–3.6` | Open `Data > terms of payment`, search `payment_method` (`Bank Transfer`); if absent, create with payment code `Credit transfer`, `0%` / `0` / `0`, save once. Open `Data > VATs`, search each distinct VAT rate (`VAT 19%`); if absent, create with code `S (Standard rate)` and value `19`, save once. |
| **Stage 1** | `order_header.py` | `1.3–1.7` | Click toolbar `New Order`, record proposed number (`PO000001`), set `Date` (`2026-07-14`), enter `Cust.Ref.` (`WEB-2026-0714-A17`), switch price mode `Gross` → `Net`, verify `With VAT`. |
| **Stage 2** | `debtor.py` | `2.1–2.12` | Open `Select the address` from Order; search `Northstar Office GmbH`. If 0 exact rows: open `New Contact` while keeping Order open, leave proposed `CUST000001` and salutation `---`, enter Company/First/Last, fill `Main address` (billing), skip address roles & separate delivery address (`2.8` known gap), set `Miscellaneous` (`NORTHSTAR-BERLIN`, `0%`, `Net`), select Payment `Bank Transfer`, save once, return to Order, re-open selector, select `CUST000001`, confirm populated address (`2.4`). |
| **Stage 3** | `items.py`, `product.py` | `3.1–3.16` | For each line item (`CHR-ERG-01`, `MAT-DESK-02`): open `Select a product`, search by exact SKU. If absent: click `New product`, fill SKU/Name/Description, write `Price (gross) = unit_net × (1 + vat_pct/100)` (`297.50` / `47.60`, without line discount), set cost `0.00`, `VAT 19%`, stock `0.00`, save once, return to Order, select product. Edit grid line: set `Qty.`, confirm `U.Price` and `VAT`, set `Discount`, confirm computed `Price` (`450.00` / `120.00`). |
| **Stage 4** | `finalize_order.py` | `4.1–4.7` | Confirm addresses & lines, keep Order discount `0%` and shipping `0.00`, verify `Total Net` (`570.00`), `VAT` (`108.30`), `Total` (`678.30`), save Order once, verify Order row in `Data > Documents`, click `Create a follow-up document > Invoice`, wait for `New Invoice` editor. |
| **Stage 5** | `invoice.py` | `5.1–5.5` | Confirm Invoice populated from Order, confirm/set Payment `Bank Transfer`, apply extracted `PAID` status and payment date (`2026-07-18`), save Invoice once, verify both Order and Invoice rows in `Data > Documents`. |
| **Verify** | `verify/db.py` | `V` | When `--verify-db` is passed and flow ends with `ok` or `stopped-early`, parse HSQLDB `Database.script` + `Database.log` to verify committed rows. |

---

## 2. End-to-End Workflow Diagram

![End-to-End Workflow Diagram](../assets/diagrams/workflow_overview.svg)

*Exported diagrams: [SVG](../assets/diagrams/workflow_overview.svg) | [PNG](../assets/diagrams/workflow_overview.png)*

```mermaid
flowchart TD
    A[Input: fixtures/sample_order.png] --> B[Stage 1 Extract: EasyOCR 2x Upscale]
    B --> C[Stage 2 Extract: Groq Tool Schema -> OrderDoc]
    C --> D{Decimal Reconciliation}
    D -- Fail --> ERR1[Raise ReconciliationError<br/>Stop Before Touching UI]
    D -- Pass --> S0[Stage 0: Ensure Payment Method & VAT]
    S0 --> S1[Stage 1: Open New Order & Fill Header]
    S1 --> S2{Stage 2: Debtor Exists?}
    S2 -- Exact 1 Row --> S2SEL[Select Existing Debtor]
    S2 -- 0 Rows --> S2NEW[Create & Save New Debtor<br/>Step 2.8 Delivery Address Skipped] --> S2SEL
    S2 -- Ambiguous / Multiple --> MR1[Stop: ManualReviewRequired]
    S2SEL --> S3{Stage 3: For Each Item SKU}
    S3 -- Exists --> S3SEL[Select Product into Order]
    S3 -- 0 Rows --> S3NEW[Create & Save Product at Gross Price] --> S3SEL
    S3SEL --> S3EDIT[Edit Grid: Qty, U.Price, VAT, Discount, Confirm Price]
    S3EDIT -- More Items --> S3
    S3EDIT -- All Lines Done --> S4[Stage 4: Verify Totals, Save Order, Convert to Invoice]
    S4 --> S5[Stage 5: Set Payment, Mark PAID + Date, Save Invoice]
    S5 --> VDB[Optional --verify-db: Parse HSQLDB Script & Log]
```

---

## 3. Failure & Recovery Diagram

This diagram illustrates what recovery **actually exists** in `StepAttempts` (`src/f2c/flow/context.py`) versus what is **not yet implemented** (cross-run resume from `FlowState`).

![Failure and Recovery Diagram](../assets/diagrams/failure_and_recovery.svg)

*Exported diagrams: [SVG](../assets/diagrams/failure_and_recovery.svg) | [PNG](../assets/diagrams/failure_and_recovery.png)*

```mermaid
flowchart TD
    RUN[Execute Step Inside Flow] --> TYPE{Step Type?}

    TYPE -- Replayable<br/>Ctx.retried_step --> ATT[Run Attempt 1..3]
    TYPE -- Non-Idempotent<br/>Ctx.step Save / Create --> ONCE[Run Exactly Once]

    ATT -- Success --> NEXT[Proceed to Next Step]
    ATT -- Exception --> PRE{Retry < 3?}
    PRE -- Yes --> REC[Re-assert Foreground<br/>Drop Cached Containers<br/>Run Caller Recovery]
    REC --> CHK{Optional Precondition<br/>Already Reached Goal?}
    CHK -- True --> NEXT
    CHK -- False --> ATT
    PRE -- No --> FAIL[Abort Run]

    ONCE -- Success --> NEXT
    ONCE -- ManualReviewRequired --> MR[Status: manual-review<br/>Save Screenshot + report.json]
    ONCE -- Exception / Hang --> FAIL

    FAIL --> SAVE[Capture 99-after.png<br/>Write FlowState to report.json<br/>Status: failed]
    SAVE --> GAP["Missing Feature (Planned):<br/>No --start-from / Resume From FlowState.<br/>Restarting f2c run Starts Again at Stage 0."]

    style GAP fill:#fff3cd,stroke:#d97706,color:#111827
```

### Recovery Behavior Notes
- **What works today:** Transient UIA focus/readback failures inside replayable steps (`retried_step`) automatically retry up to 3 times (`SETTINGS.step_attempts = 3`) with foreground restoration and optional precondition checks (e.g., `line_has_product` before retrying product selection).
- **What is missing today:** If Fakturama hangs or a step fails at Stage 3, 4, or 5, `report.json` persists `flow_state`, but there is no CLI flag or orchestrator entry point to reload `flow_state` and resume from the failed step. Re-running `f2c run` restarts from Stage 0, which currently risks duplicating Payment Method and VAT rows on non-pristine workspaces.
