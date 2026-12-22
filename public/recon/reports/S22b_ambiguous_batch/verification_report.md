# Consolidated Owner Disbursement Review

Specification: RFI-03 v1.1 / RFI-04 prototype
Verification cutoff: 2026-11-30
Period: 2026-11-01 to 2026-11-30
As of: 2026-12-02T10:00:00-08:00

Human action only. This package does not initiate payment.

## 1. Eligible for Human Review

| Owner | Property | Buildium proposed | Independent eligible | Variance | Failed controls |
| --- | --- | ---: | ---: | ---: | --- |
| OWN-A | PROP-A | 4590.50 | 4590.50 | 0.00 | — |
| OWN-B | PROP-B | 1802.45 | 1802.45 | 0.00 | — |


## 2. No Disbursement Required

None.

## 3. Needs Investigation

None.

## 4. Blocked

| Owner | Property | Buildium proposed | Independent eligible | Variance | Failed controls |
| --- | --- | ---: | ---: | ---: | --- |
| OWN-C | PROP-C | 1918.20 | 118.20 | 1800.00 | C-14, C-15 |
| OWN-D | PROP-D | 1511.65 | 0.00 | 1511.65 | C-09A, C-14, C-15 |

- OWN-C / PROP-C:
  - draw variance 1800.00 exceeds tolerance 0.00
  - post-draw unrestricted cash -1300.00 breaches reserve 500.00 or is negative
  - Investigation: uncertain match: identity not established
- OWN-D / PROP-D:
  - draw variance 1511.65 exceeds tolerance 0.00
  - post-draw unrestricted cash -1600.00 breaches reserve 500.00 or is negative
  - raw distributable surplus -588.35 is negative
  - Investigation: uncertain match: identity not established

## Three-Way Reconciliation Proofs

### TRUST-OP-01

- Cutoff: 2026-11-30
- Leg 1 adjusted bank (BMO closing + deposits in transit − outstanding payments): 17463.20
- Leg 2 reported trust-register balance: 17463.20
- Leg 3 sum of reported principal balances: 17463.20
- Legs agree: yes
- Fourth check recomputed principal sum: 17463.20 (register agrees; recomputation passed)

## Pooled Available Funds Proofs

### TRUST-OP-01

- BMO available balance: 17463.20
- Restricted deposits held in account: 5340.40
- Unidentified suspense held: 0.00
- Outstanding unpaid cheques and EFTs: 0.00
- Approved unpaid vendor bills: 600.00
- Proposed owner draws: 9822.80
- Pooled available surplus: 1700.00

## E-Transfer Triage Queue

| Bank transaction | Amount | Sender | State | Detail |
| --- | ---: | --- | --- | --- |
| BMO-B1 | 2300.00 | Tenant Casey | ALREADY_RECORDED_MATCHED | matched to Buildium |

## Banking Evidence

- TRUST-OP-01: coverage ok, cutoff ok, freshness ok, closing 17463.20, available 17463.20
