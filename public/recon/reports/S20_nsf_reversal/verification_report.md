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
| OWN-D | PROP-D | 1511.65 | 1511.65 | 0.00 | — |


## 2. No Disbursement Required

None.

## 3. Needs Investigation

None.

## 4. Blocked

| Owner | Property | Buildium proposed | Independent eligible | Variance | Failed controls |
| --- | --- | ---: | ---: | ---: | --- |
| OWN-A | PROP-A | 2575.30 | 2575.30 | 0.00 | C-05B, C-06, C-10 |

- OWN-A / PROP-A:
  - Buildium management fee 336.00 != independent 160.00
  - Buildium fee GST 16.80 != independent 8.00
  - posted ledger fees do not equal independently recalculated fees
  - unbacked cleared receipt RCPT-A1 (NSF_RETURN)
  - receipt RCPT-A1 reversed by NSF_RETURN

## Three-Way Reconciliation Proofs

### TRUST-OP-01

- Cutoff: 2026-11-30
- Leg 1 adjusted bank (BMO closing + deposits in transit − outstanding payments): 15563.20
- Leg 2 reported trust-register balance: 15563.20
- Leg 3 sum of reported principal balances: 15563.20
- Legs agree: yes
- Fourth check recomputed principal sum: 15563.20 (register agrees; recomputation passed)

## Pooled Available Funds Proofs

### TRUST-OP-01

- BMO available balance: 15563.20
- Restricted deposits held in account: 5340.40
- Unidentified suspense held: 0.00
- Outstanding unpaid cheques and EFTs: 0.00
- Approved unpaid vendor bills: 600.00
- Proposed owner draws: 7807.60
- Pooled available surplus: 1815.20

## E-Transfer Triage Queue

| Bank transaction | Amount | Sender | State | Detail |
| --- | ---: | --- | --- | --- |
| BMO-B1 | 2300.00 | Tenant Casey | ALREADY_RECORDED_MATCHED | matched to Buildium |
| BMO-D1 | 2100.00 | Tenant Ellis | ALREADY_RECORDED_MATCHED | matched to Buildium |

## Banking Evidence

- TRUST-OP-01: coverage ok, cutoff ok, freshness ok, closing 15563.20, available 15563.20
