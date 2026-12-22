# Consolidated Owner Disbursement Review

Specification: RFI-03 v1.1 / RFI-04 prototype
Verification cutoff: 2026-11-30
Period: 2026-11-01 to 2026-11-30
As of: 2026-12-02T10:00:00-08:00

Human action only. This package does not initiate payment.

## 1. Eligible for Human Review

| Owner | Property | Buildium proposed | Independent eligible | Variance | Failed controls |
| --- | --- | ---: | ---: | ---: | --- |
| OWN-A | PROP-A | 29938.95 | 29938.95 | 0.00 | — |
| OWN-B | PROP-B | 1802.45 | 1802.45 | 0.00 | — |
| OWN-C | PROP-C | 1918.20 | 1918.20 | 0.00 | — |


## 2. No Disbursement Required

None.

## 3. Needs Investigation

None.

## 4. Blocked

| Owner | Property | Buildium proposed | Independent eligible | Variance | Failed controls |
| --- | --- | ---: | ---: | ---: | --- |
| OWN-D | PROP-D | 0.00 | 0.00 | 0.00 | C-08B, C-09A, C-14 |

- OWN-D / PROP-D:
  - post-draw unrestricted cash -1100.00 breaches reserve 500.00 or is negative
  - raw distributable surplus -1600.00 is negative
  - pre-draw principal -500.00 is negative
  - OWN-D negative principal balance

## Three-Way Reconciliation Proofs

### TRUST-OP-01

- Cutoff: 2026-11-30
- Leg 1 adjusted bank (BMO closing + deposits in transit − outstanding payments): 40000.00
- Leg 2 reported trust-register balance: 40000.00
- Leg 3 sum of reported principal balances: 40000.00
- Legs agree: yes
- Fourth check recomputed principal sum: 40000.00 (register agrees; recomputation failed)
- Fourth check detail: OWN-D negative principal balance

## Pooled Available Funds Proofs

### TRUST-OP-01

- BMO available balance: 40000.00
- Restricted deposits held in account: 5340.40
- Unidentified suspense held: 0.00
- Outstanding unpaid cheques and EFTs: 0.00
- Approved unpaid vendor bills: 600.00
- Proposed owner draws: 33659.60
- Pooled available surplus: 400.00

## E-Transfer Triage Queue

| Bank transaction | Amount | Sender | State | Detail |
| --- | ---: | --- | --- | --- |
| BMO-B1 | 2300.00 | Tenant Casey | ALREADY_RECORDED_MATCHED | matched to Buildium |
| BMO-D1 | 2100.00 | Tenant Ellis | ALREADY_RECORDED_MATCHED | matched to Buildium |

## Banking Evidence

- TRUST-OP-01: coverage ok, cutoff ok, freshness ok, closing 40000.00, available 40000.00
