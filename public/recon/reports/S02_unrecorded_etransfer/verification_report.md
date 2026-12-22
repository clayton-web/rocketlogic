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

None.

## 4. Blocked

| Owner | Property | Buildium proposed | Independent eligible | Variance | Failed controls |
| --- | --- | ---: | ---: | ---: | --- |
| OWN-A | PROP-A | 4590.50 | 2758.50 | 1832.00 | C-07, C-08A, C-09A, C-10, C-14, C-15 |
| OWN-B | PROP-B | 1802.45 | 1802.45 | 0.00 | C-08A |
| OWN-C | PROP-C | 1918.20 | 1918.20 | 0.00 | C-08A |
| OWN-D | PROP-D | 1511.65 | 1511.65 | 0.00 | C-08A |

- OWN-A / PROP-A:
  - three-way recon failed: leg1 17763.20 leg2 15763.20 leg3 15763.20
  - Buildium management fee 336.00 != independent 176.00
  - Buildium fee GST 16.80 != independent 8.80
  - posted ledger fees do not equal independently recalculated fees
  - draw variance 1832.00 exceeds tolerance 0.00
  - post-draw unrestricted cash -1332.00 breaches reserve 500.00 or is negative
  - post-draw principal -1500.00 is negative
  - unrecorded high-confidence e-transfer BMO-UNREC-A2 excluded from disbursement
- OWN-B / PROP-B:
  - three-way recon failed: leg1 17763.20 leg2 15763.20 leg3 15763.20
- OWN-C / PROP-C:
  - three-way recon failed: leg1 17763.20 leg2 15763.20 leg3 15763.20
- OWN-D / PROP-D:
  - three-way recon failed: leg1 17763.20 leg2 15763.20 leg3 15763.20

## Three-Way Reconciliation Proofs

### TRUST-OP-01

- Cutoff: 2026-11-30
- Leg 1 adjusted bank (BMO closing + deposits in transit − outstanding payments): 17763.20
- Leg 2 reported trust-register balance: 15763.20
- Leg 3 sum of reported principal balances: 15763.20
- Legs agree: no
- Fourth check recomputed principal sum: 15763.20 (register agrees; recomputation passed)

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
| BMO-B1 | 2300.00 | Tenant Casey | ALREADY_RECORDED_MATCHED | matched to Buildium |
| BMO-D1 | 2100.00 | Tenant Ellis | ALREADY_RECORDED_MATCHED | matched to Buildium |
| BMO-UNREC-A2 | 2000.00 | Tenant Blair | UNRECORDED_HIGH_CONFIDENCE | unique active lease match; proposed entry only, never disbursed |

## Banking Evidence

- TRUST-OP-01: coverage ok, cutoff ok, freshness ok, closing 17763.20, available 17763.20
