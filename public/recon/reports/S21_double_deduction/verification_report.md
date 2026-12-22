# Consolidated Owner Disbursement Review

Specification: RFI-03 v1.1 / RFI-04 prototype
Verification cutoff: 2026-11-30
Period: 2026-11-01 to 2026-11-30
As of: 2026-12-02T10:00:00-08:00

Human action only. This package does not initiate payment.

## 1. Eligible for Human Review

| Owner | Property | Buildium proposed | Independent eligible | Variance | Failed controls |
| --- | --- | ---: | ---: | ---: | --- |
| OWN-B | PROP-B | 1802.45 | 1802.45 | 0.00 | — |
| OWN-C | PROP-C | 1918.20 | 1918.20 | 0.00 | — |


## 2. No Disbursement Required

None.

## 3. Needs Investigation

None.

## 4. Blocked

| Owner | Property | Buildium proposed | Independent eligible | Variance | Failed controls |
| --- | --- | ---: | ---: | ---: | --- |
| OWN-A | PROP-A | 4237.70 | 4590.50 | -352.80 | C-10, C-15 |
| OWN-D | PROP-D | 1061.65 | 1511.65 | -450.00 | C-12B, C-15 |

- OWN-A / PROP-A:
  - management/placement fees deducted again in the draw proposal
  - draw variance -352.80 exceeds tolerance 0.00
- OWN-D / PROP-D:
  - invoice INV-450 from Harbour Plumbing is a duplicate obligation under bill BILL-D-PLUMB
  - bill BILL-D-PLUMB is both PAID and APPROVED_UNPAID
  - draw variance -450.00 exceeds tolerance 0.00

## Three-Way Reconciliation Proofs

### TRUST-OP-01

- Cutoff: 2026-11-30
- Leg 1 adjusted bank (BMO closing + deposits in transit − outstanding payments): 17763.20
- Leg 2 reported trust-register balance: 17763.20
- Leg 3 sum of reported principal balances: 17763.20
- Legs agree: yes
- Fourth check recomputed principal sum: 17763.20 (register agrees; recomputation passed)

## Pooled Available Funds Proofs

### TRUST-OP-01

- BMO available balance: 17763.20
- Restricted deposits held in account: 5340.40
- Unidentified suspense held: 0.00
- Outstanding unpaid cheques and EFTs: 0.00
- Approved unpaid vendor bills: 600.00
- Proposed owner draws: 9020.00
- Pooled available surplus: 2802.80

## E-Transfer Triage Queue

| Bank transaction | Amount | Sender | State | Detail |
| --- | ---: | --- | --- | --- |
| BMO-B1 | 2300.00 | Tenant Casey | ALREADY_RECORDED_MATCHED | matched to Buildium |
| BMO-D1 | 2100.00 | Tenant Ellis | ALREADY_RECORDED_MATCHED | matched to Buildium |

## Banking Evidence

- TRUST-OP-01: coverage ok, cutoff ok, freshness ok, closing 17763.20, available 17763.20
