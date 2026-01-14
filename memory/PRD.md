# FinWise - Invoice Management Platform

## Original Problem Statement
Build a comprehensive invoice management platform for Albanian businesses with:
- Multi-role support (Business, Accountant, Kontabilist PRO, Staff, Admin)
- Invoice scanning with OCR auto-fill
- Excel export and accountant collaboration
- Subscription/trial management via Stripe

## Core Features Implemented

### Authentication & Roles
- ✅ **REAL LOGIN FLOW** (Jan 14, 2026) - Demo mode isolated, real auth is default
  - `/login` → Real login form (email + password)
  - `/login?demo=true` or `?user=xxx` → Demo mode only
  - Protected routes redirect to `/login` if not authenticated
  - JWT tokens stored in localStorage
  - AuthContext manages auth state globally
- **JWT Authentication** (Jan 2026) - Real token-based auth with bcrypt
- `is_internal` flag for bypassing demo/trial limits
- Role-based UI visibility and permissions
- Staff invite flow for Kontabilist PRO firms

### Business Invite System (NEW - Jan 14, 2026)
- ✅ **Accountant → Business Invites by Email**
  - `POST /api/accountant/email-invites` - Create invite
  - `GET /api/invites/resolve?token=` - Resolve invite for frontend
  - `POST /api/invites/accept` - Accept invite (with optional registration)
  - `GET /api/accountant/invites` - List accountant's invites
  - `POST /api/accountant/invites/resend` - Resend invite email
  - `POST /api/accountant/invites/cancel` - Cancel invite
- ✅ **Invite Statuses**:
  - `PENDING_SIGNUP` - User doesn't exist yet
  - `PENDING_ACCEPT` - User exists but hasn't accepted
  - `PENDING_VERIFICATION` - Accepted, business awaiting verification
  - `CONNECTED` - Fully linked
  - `CANCELLED` / `EXPIRED`
- ✅ **Frontend Components**:
  - `BusinessInviteManager.js` - Accountant UI for managing invites
  - `InvitePage.js` - Business registration/acceptance page
- ✅ **DB Collections**: `business_invites`, `firm_business_links`

### Invoice Management
- ✅ Invoice CRUD operations
- ✅ OCR Auto-Fill - Uploads JPG/PNG/PDF, auto-populates form fields
- ✅ Protected touched fields - manual edits not overwritten by OCR
- ✅ Invoice approval/rejection workflow
- ✅ Problem flagging with comments
- ✅ Soft Duplicate Detection - warns if ≥3 fields match existing invoice

### Kontabilist PRO Dashboard
- ✅ Staff Management UI ("Stafi Zyrës")
- ✅ Office Activity Hub ("Aktiviteti i Zyrës")
- ✅ Staff Work Drawer for detailed review
- ✅ Staff Invite System (single-use tokens)
- ✅ Work Item Excel Export
- ✅ Rejected Work Item Edit → Re-submit flow

### Export & Reporting
- ✅ **Async Excel Export** (Jan 2026) - Non-blocking with progress polling
  - `POST /api/excel/generate` → returns job_id
  - `GET /api/excel/status/{job_id}` → polling endpoint
  - `GET /api/excel/download/{job_id}` → download when DONE
  - `GET /api/excel/jobs` → list user's export history
  - Auto-cleanup: TTL index deletes jobs after 7 days
  - Frontend: AsyncExportButton component with progress dialog
- ✅ Send to Accountant feature

### Admin Features
- ✅ **Admin Verification UI** (Jan 2026) - Full approve/reject workflow
  - `/admin/verifikime` page with search/filter
  - Approve with optional note
  - Reject with required reason
  - Notifications sent to requesting user

### Security & Stability
- ✅ Rate Limiting: 5 OCR uploads/minute, 100 invoices/day
- ✅ Trial Limits: 50 invoices total, 1 export/month during trial
- ✅ MongoDB Indexes for performance
- ✅ JWT Authentication with bcrypt password hashing
- ✅ CORS Restricted to allowed origins
- ✅ File Upload Validation (MIME, size)

### Accountant Business Logic
- ✅ "Accountant Free After 10 Businesses" rule
- ✅ 30-day grace period when dropping below threshold
- ✅ AccountantStatusBanner component showing progress

## Completed This Session (Jan 14, 2026)

### 1. Async Excel Export (P1) ✅
- Created non-blocking export system
- Backend: 4 new endpoints for async job management
- Frontend: AsyncExportButton.js with progress dialog
- Rate limiting integrated
- TTL index for auto-cleanup
- **Tested**: 16/16 tests passed

### 2. Admin Verification UI (P1) ✅
- Enhanced AdminVerificationsPage.js
- Added reject functionality with reason
- Search/filter capability
- Confirmation dialogs for both approve/reject

### 3. Minimal Refactoring (P0) ✅
- Created `/app/backend/models/` package
- Extracted enums to `models/enums.py`
- Created `/app/frontend/src/hooks/useDashboardData.js`
  - `useUserData()` - user fetching logic
  - `useInvoices()` - invoice management
  - `useBusinesses()` - accountant business management
  - `useFeatureAccess()` - permission checking

## Code Architecture

```
/app
├── backend/
│   ├── models/
│   │   ├── __init__.py
│   │   └── enums.py           # NEW: Centralized enums
│   ├── services/              # NEW: Ready for business logic extraction
│   ├── tests/
│   │   └── test_security.py
│   ├── .env
│   ├── requirements.txt
│   └── server.py              # Main app (12k+ lines - needs further refactoring)
├── frontend/
│   └── src/
│       ├── components/
│       │   ├── AsyncExportButton.js    # NEW
│       │   ├── AccountantStatusBanner.js
│       │   └── ...
│       ├── hooks/
│       │   ├── use-toast.js
│       │   └── useDashboardData.js     # NEW: Extracted hooks
│       └── pages/
│           ├── DashboardPage.js
│           └── AdminVerificationsPage.js  # UPDATED
└── memory/
    └── PRD.md
```

## Key API Endpoints

### Async Excel Export
- `POST /api/excel/generate` - Create async export job
- `GET /api/excel/status/{job_id}` - Check job status
- `GET /api/excel/download/{job_id}` - Download completed export
- `GET /api/excel/jobs` - List user's export jobs

### Admin
- `GET /api/admin/pending-verifications` - List pending verifications
- `POST /api/admin/verify-business` - Approve/reject verification

### Auth
- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET /api/auth/me`

## Backlog (Prioritized)

### P0 - Critical
- [ ] Further server.py refactoring (split into routes/, services/)
- [ ] DashboardPage.js component extraction

### P1 - High Priority
- [ ] Email notifications (SendGrid integration)
- [ ] PDF invoice generation
- [ ] Mobile app considerations

### P2 - Medium Priority
- [ ] Multi-language support
- [ ] Dark mode toggle
- [ ] Advanced analytics dashboard

## Testing Credentials

### Demo Users
- `?user=business` - Business user
- `?user=accountant` - Accountant user
- `?user=kontabilist_pro` - PRO accountant
- `?user=admin` - Admin user

### Real Auth
Use `/api/auth/register` to create account, then `/api/auth/login` for JWT token.

## Known Limitations
- Demo authentication still active (backwards compatible)
- server.py is still large (12k+ lines)
- Some frontend components could be further split

## 3rd Party Integrations
- Stripe (Test Mode) - Payment processing
- Tesseract - OCR processing
- bcrypt - Password hashing
- python-jose - JWT tokens
- openpyxl - Excel generation
