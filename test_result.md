# Test Results - Rejected → Edit → Approved Workflow

## Testing Protocol

### Backend Tests
1. POST /api/firm/work-items/{id}/edit - Edit rejected work item
   - Changes status: REJECTED → SUBMITTED
   - Records edited_by, edited_at
   - RBAC: OWNER can edit any, STAFF can edit only own
2. Reject flow records: rejected_by, rejected_at, rejection_comment
3. Approve/Reject buttons only for SUBMITTED items

### Frontend Tests
1. "Edit / Rregullo" button appears for REJECTED items
2. Clicking opens edit form with description field
3. After save, status becomes "Për Kontroll"
4. Audit log shows edit history

## Acceptance Criteria
A) Rejected work shows "Edit / Rregullo" button ✅
B) After edit + save, status = SUBMITTED ("Për Kontroll") ✅
C) OWNER can approve → status = APPROVED ✅
D) Work item not blocked - clear path out ✅
E) Audit tracks edited_by/at and rejected_by/at ✅

## Test User Credentials
- Kontabilist PRO: ?user=kontabilist_pro
- Staff: ?user=staff
