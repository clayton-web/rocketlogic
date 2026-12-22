# Consolidated Owner Disbursement Review

Specification: RFI-03 v1.1 / RFI-04 prototype
Verification cutoff: 2026-11-30
Period: 2026-11-01 to 2026-11-30
As of: 2026-12-02T10:00:00-08:00

Human action only. This package does not initiate payment.

## 1. Eligible for Human Review

| Owner | Property | Buildium proposed | Independent eligible | Variance | Failed controls |
| --- | --- | ---: | ---: | ---: | --- |
| OWN-C | PROP-C | 1918.20 | 1918.20 | 0.00 | — |
| OWN-D | PROP-D | 1511.65 | 1511.65 | 0.00 | — |


## 2. No Disbursement Required

None.

## 3. Needs Investigation

None.

## 4. Blocked

| Owner | Property | Buildium proposed | Independent eligible | Variance | Failed controls |
| --- | --- | ---: | ---: | ---: | --- |
| OWN-A | PROP-A | 4590.50 | 2575.30 | 2015.20 | C-07, C-09A, C-10, C-14, C-15 |
| OWN-B | PROP-B | 1802.45 | 3771.45 | -1969.00 | C-07, C-08B, C-10, C-15 |

- OWN-A / PROP-A:
  - Buildium management fee 336.00 != independent 160.00
  - Buildium fee GST 16.80 != independent 8.00
  - posted ledger fees do not equal independently recalculated fees
  - draw variance 2015.20 exceeds tolerance 0.00
  - post-draw unrestricted cash -1515.20 breaches reserve 500.00 or is negative
  - post-draw principal -1700.00 is negative
  - incorrect allocation on e-transfer BMO-A1
- OWN-B / PROP-B:
  - Buildium management fee 230.00 != independent 450.00
  - Buildium fee GST 36.50 != independent 47.50
  - posted ledger fees do not equal independently recalculated fees
  - draw variance -1969.00 exceeds tolerance 0.00
  - rent receipt RCPT-A1 amount 2200.00 != lease rent 2300.00
  - incorrect allocation on e-transfer BMO-A1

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
- Proposed owner draws: 9822.80
- Pooled available surplus: 2000.00

## E-Transfer Triage Queue

| Bank transaction | Amount | Sender | State | Detail |
| --- | ---: | --- | --- | --- |
| BMO-A1 | 2200.00 | Tenant Avery | INCORRECT_ALLOCATION | BMO sender conflicts with Buildium credited tenant/property |
| BMO-B1 | 2300.00 | Tenant Casey | ALREADY_RECORDED_MATCHED | matched to Buildium |
| BMO-D1 | 2100.00 | Tenant Ellis | ALREADY_RECORDED_MATCHED | matched to Buildium |

## Banking Evidence

- TRUST-OP-01: coverage ok, cutoff ok, freshness ok, closing 17763.20, available 17763.20
