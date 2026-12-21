# Consolidated Owner Disbursement Review

Specification: RFI-03 v1.1 / RFI-04 prototype
Verification cutoff: 2026-11-30
Period: 2026-11-01 to 2026-11-30
As of: 2026-12-02T10:00:00-08:00

Human action only. This package does not initiate payment.

## 1. Eligible for Human Review

None.

## 2. No Disbursement Required

None.

## 3. Needs Investigation

| Owner | Property | Buildium proposed | Independent eligible | Variance | Failed controls |
| --- | --- | ---: | ---: | ---: | --- |
| OWN-A | PROP-A | 4590.50 | 4590.50 | 0.00 | — |
| OWN-B | PROP-B | 1802.45 | 1802.45 | 0.00 | — |
| OWN-C | PROP-C | 1918.20 | 1918.20 | 0.00 | — |
| OWN-D | PROP-D | 1511.65 | 1511.65 | 0.00 | — |

- OWN-A / PROP-A:
  - Investigation: unidentified e-transfer BMO-SUSP recorded in suspense
- OWN-B / PROP-B:
  - Investigation: unidentified e-transfer BMO-SUSP recorded in suspense
- OWN-C / PROP-C:
  - Investigation: unidentified e-transfer BMO-SUSP recorded in suspense
- OWN-D / PROP-D:
  - Investigation: unidentified e-transfer BMO-SUSP recorded in suspense

## 4. Blocked

None.

## Three-Way Reconciliation Proofs

### TRUST-OP-01

- Cutoff: 2026-11-30
- Leg 1 adjusted bank (BMO closing + deposits in transit − outstanding payments): 19563.20
- Leg 2 reported trust-register balance: 19563.20
- Leg 3 sum of reported principal balances: 19563.20
- Legs agree: yes
- Fourth check recomputed principal sum: 19563.20 (register agrees; recomputation passed)

## Pooled Available Funds Proofs

### TRUST-OP-01

- BMO available balance: 19563.20
- Restricted deposits held in account: 5340.40
- Unidentified suspense held: 1800.00
- Outstanding unpaid cheques and EFTs: 0.00
- Approved unpaid vendor bills: 600.00
- Proposed owner draws: 9822.80
- Pooled available surplus: 2000.00

## E-Transfer Triage Queue

| Bank transaction | Amount | Sender | State | Detail |
| --- | ---: | --- | --- | --- |
| BMO-B1 | 2300.00 | Tenant Casey | ALREADY_RECORDED_MATCHED | matched to Buildium |
| BMO-D1 | 2100.00 | Tenant Ellis | ALREADY_RECORDED_MATCHED | matched to Buildium |
| BMO-SUSP | 1800.00 | — | UNIDENTIFIED_PAYMENT | recorded in Buildium suspense |

## Banking Evidence

- TRUST-OP-01: coverage ok, cutoff ok, freshness ok, closing 19563.20, available 19563.20
