# Test Plan: Role-Based Notification Filtering

## Test Objective
Verify strict role-based notification filtering at MongoDB query level (backend-side, NOT frontend-side).

## Role-Specific Notification Rules

### BUSINESS Role
- ✅ Trial ending/ended
- ✅ Subscription ending/ended  
- ✅ Accountant invite/request
- ✅ NIPT verification status
- ❌ NEVER notifications from other businesses
- ❌ NEVER ACCOUNTANT scope notifications
- ❌ NEVER PRO scope notifications

### ACCOUNTANT Role
- ✅ Business verified (for managed businesses)
- ✅ Trial/Subscription warnings for managed businesses
- ✅ Monthly Excel uploaded by business
- ❌ NOT staff-related (PRO) notifications

### KONTABILIST_PRO Role (Management-level ONLY)
- ✅ Office subscription ending/ended
- ✅ Staff declaration success/failure
- ✅ Staff task pending/failed
- ❌ NOT business Excel uploads
- ❌ NOT trial notifications

### ADMIN Role
- ✅ GLOBAL_ADMIN scope notifications
- ✅ All notifications with ?all=true

## Test Cases

### 1. Business User Filtering
**User**: demo-user-123 (role: business, business_id: demo-business-001)
**Expected notifications**: TRIAL_WARNING, BUSINESS_ID_VERIFIED, INVOICE_FLAG (own business only)
**Must NOT see**: ACCOUNTANT scope, ACCOUNTANT_PRO scope, other businesses

### 2. Accountant User Filtering
**User**: accountant-user-001 (role: accountant, linked: 10 businesses)
**Expected notifications**: EXPORT_READY, BUSINESS_ID_VERIFIED, TRIAL_WARNING (linked businesses)
**Must NOT see**: ACCOUNTANT_PRO scope (staff notifications)

### 3. Kontabilist PRO User Filtering  
**User**: kontabilist-pro-001 (role: kontabilist_pro)
**Expected notifications**: OFFICE_SUBSCRIPTION_WARNING, STAFF_DECLARATION_SUCCESS, STAFF_TASK_PENDING, STAFF_TASK_FAILED
**Must NOT see**: EXPORT_READY, business trial notifications

### 4. Admin User Filtering
**User**: admin-user-001 (role: admin)
**Expected notifications**: VERIFICATION_REQUEST (GLOBAL_ADMIN scope)

### 5. Cross-Role Isolation
- Business must NOT see PRO notifications
- Business must NOT see ACCOUNTANT scope
- PRO must NOT see EXPORT_READY

## Test Execution

### Backend API Tests (curl)
```bash
# Business user
curl "$API_URL/api/notifications?user_id=demo-user-123"

# Accountant user  
curl "$API_URL/api/notifications?user_id=accountant-user-001"

# PRO user
curl "$API_URL/api/notifications?user_id=kontabilist-pro-001"

# Admin user
curl "$API_URL/api/notifications?user_id=admin-user-001"
```

## Test Status
**Status**: READY FOR TESTING
**Last Updated**: 2026-01-07
