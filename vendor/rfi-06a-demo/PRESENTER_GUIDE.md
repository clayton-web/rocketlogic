# Rocket Financial Integrity — Presenter Guide

This demonstration verifies proposed owner disbursements against bank evidence and the books. It cannot approve, release, or pay a disbursement. Eligibility for human review is not financial approval. All figures are synthetic.

## Before you start

1. Launch the demonstration with the script for your computer, or with the instructions in `PACKAGE_README.md`.
2. Confirm the banner says the data are synthetic and that nothing is paid.
3. Tell the audience that the accounting package proposes an amount, and the software independently recalculates it.

## Suggested sequence

### 1. Successful owner disbursement verification

Select **Successful verification**. Run verification.

Point out that each proposed amount matches the independently calculated amount, the three-way reconciliation agrees, and every owner is ready for human review. Say clearly that ready for review is not approval to pay.

### 2. Insufficient client funds

Select **Insufficient client funds**. Run verification.

Open the blocked owner. Show that the proposal is higher than the cash independently available for that client, and that paying it would breach the required reserve. Other owners can still be ready for review.

### 3. Duplicate or incorrectly deducted expenses

Select **Duplicate expenses**. Run verification.

Show that the same vendor invoice appears twice, and that fees already taken were deducted again in a proposal. The affected owners are blocked.

### 4. Incorrect management fees

Select **Incorrect fees**. Run verification.

Show that the proposed management fee and GST do not match the independently recalculated amounts.

### 5. Restricted tenant deposits

Select **Restricted deposits**. Run verification.

Show that the proposal is higher than the independent calculation by the tenant security deposit and related interest. Those funds are restricted. They are not owner income.

### 6. Missing receipts

Select **Missing receipts**. Run verification.

Show that a vendor expense has no supporting invoice, so the related disbursement is blocked even when the proposed and calculated amounts happen to match.

### 7. Outdated banking evidence

Select **Outdated banking evidence**. Run verification.

Show that the bank export is too old for the verification date, so every draw on the account is blocked.

## Closing

The demonstration reduces repetitive checking by comparing the proposal with an independent calculation and by showing the evidence behind each result. It does not approve or execute payments. A person remains responsible for any later review.
