# Test Plan: Strict Role-Based Notification Segregation

## Test Objective
Verify COMPLETE segregation of notifications between roles. Each role should see COMPLETELY DIFFERENT notifications with NO OVERLAP.

## Role-Specific Notification Rules

### BUSINESS (target_role: "BUSINESS")
Shows ONLY:
- TRIAL_ENDING, TRIAL_ENDED
- SUBSCRIPTION_ENDING, SUBSCRIPTION_ENDED
- NIPT_VERIFIED, NIPT_REJECTED
- INVOICE_FLAGGED, ACCOUNTANT_REQUEST

### ACCOUNTANT (target_role: "ACCOUNTANT")
Shows ONLY:
- BUSINESS_VERIFIED
- BUSINESS_TRIAL_ENDING, BUSINESS_SUBSCRIPTION_ENDING
- EXPORT_READY (with CTA containing businessId + export_job_id)
- INVOICE_STATUS_CHANGED

### ACCOUNTANT_PRO (target_role: "ACCOUNTANT_PRO")
Shows ONLY:
- FIRM_SUBSCRIPTION_ENDING, FIRM_SUBSCRIPTION_ENDED
- STAFF_TASK_COMPLETED, STAFF_TASK_FAILED
- AUDIT_SUMMARY

## Test Cases

### 1. Business User Isolation
**User**: demo-user-123 (role: business)
**Expected**: Only BUSINESS target_role notifications
**Must NOT see**: EXPORT_READY, STAFF_TASK_*, FIRM_*

### 2. Accountant User Isolation
**User**: accountant-user-001 (role: accountant)
**Expected**: Only ACCOUNTANT target_role notifications
**EXPORT_READY must have**: cta.export_job_id, cta.business_id, meta.period
**Must NOT see**: TRIAL_ENDING, STAFF_TASK_*, FIRM_*

### 3. Accountant PRO User Isolation
**User**: kontabilist-pro-001 (role: kontabilist_pro)
**Expected**: Only ACCOUNTANT_PRO target_role notifications
**Must NOT see**: EXPORT_READY, TRIAL_ENDING, NIPT_*

### 4. Cross-Role Isolation
- No notification should appear in multiple role queries
- Each notification has exactly one target_role

## Test Status
**Status**: READY FOR TESTING
**Last Updated**: 2026-01-07
