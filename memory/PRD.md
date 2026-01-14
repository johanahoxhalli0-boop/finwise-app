# FinWise - Invoice Management Platform

## Original Problem Statement
Build a comprehensive invoice management platform for Albanian businesses with:
- Multi-role support (Business, Accountant, Kontabilist PRO, Staff, Admin)
- Invoice scanning with OCR auto-fill
- Excel export and accountant collaboration
- Subscription/trial management via Stripe

## Core Features Implemented

### Authentication & Roles
- URL-based demo authentication (?user=business|accountant|kontabilist_pro|staff|admin)
- Role-based UI visibility and permissions
- Staff invite flow for Kontabilist PRO firms

### Invoice Management
- ✅ Invoice CRUD operations
- ✅ OCR Auto-Fill (Jan 2026) - Uploads JPG/PNG/PDF, auto-populates form fields
- ✅ Protected touched fields - manual edits not overwritten by OCR
- ✅ Invoice approval/rejection workflow
- ✅ Problem flagging with comments

### Kontabilist PRO Dashboard
- ✅ Staff Management UI ("Stafi Zyrës")
- ✅ Office Activity Hub ("Aktiviteti i Zyrës")
- ✅ Staff Work Drawer for detailed review
- ✅ Staff Invite System (single-use tokens)
- ✅ Work Item Excel Export
- ✅ Rejected Work Item Edit → Re-submit flow

### Invoice Details Modal
- ✅ Tabs: "Detajet" and "Historia"
- ✅ Audit Log Timeline with action badges, actor info, timestamps
- ✅ Filtered undefined/null values from display

### Export & Reporting
- ✅ Excel download for invoices
- ✅ Send to Accountant feature

### Pricing & Subscriptions
- Biznes plan: 19.99€/month
- Kontabilist PRO plan with staff management
- Trial system with expiration

## Completed This Session (Jan 2026)
1. ✅ Historia tab in Invoice Modal - Timeline with audit logs
2. ✅ Fixed undefined values display in audit logs  
3. ✅ OCR Auto-Fill verified working visually
4. ✅ Dual Upload Buttons UX (Jan 2026):
   - Primary: "Bëj foto" - opens camera on mobile (capture="environment")
   - Secondary: "Ngarko nga galeria / PDF" - opens file picker
   - Both use same OCR flow: upload → OCR → auto-fill + country auto-switch
   - Mobile-friendly with proper EXIF rotation handling
5. ✅ **OCR END-TO-END FIX (Jan 2026)**:
   - Installed Tesseract OCR system dependency
   - Fixed frontend auto-fill logic - now ALWAYS fills fields if data present
   - Country auto-switch works: Kosovo (XK), Albania (AL), Macedonia (MK), Montenegro (ME)
   - Touched fields protection verified working
   - Debug logging added for troubleshooting
   - Tested with Kosovo XK and Albanian AL invoices - all fields populate correctly
6. ✅ **STABILITY HARDENING (Jan 2026)**:
   - Rate Limiting: 5 OCR uploads/minute, 100 invoices/day
   - Trial Limits: 50 invoices total, 1 export/month during trial
   - Soft Duplicate Detection: warns if ≥3 fields match existing invoice
   - MongoDB Indexes: created for invoices, audit_logs, notifications, rate_limits
   - Error handling for rate limits with proper 429 responses
   - OCR marked as non-blocking with ocr_applied flag
7. ✅ **SECURITY HARDENING (Jan 2026)**:
   - JWT Authentication: Token-based auth with 7-day expiry
   - Password Hashing: bcrypt for secure password storage
   - Auth Endpoints: /auth/register, /auth/login, /auth/me
   - CORS Restricted: Only allowed origins (not wildcard *)
   - File Upload Security: MIME validation, max 10MB, rejects executables
   - IP Rate Limiting: Login/register rate limited per IP
   - Scope Guards: require_business_scope(), require_firm_scope()
   - Security Tests: Basic tests for data isolation and file upload
8. ✅ **ACCOUNTANT FREE AFTER 10 BUSINESSES (Jan 2026)**:
   - New data model fields: accountant_free_eligible, accountant_free_since, accountant_grace_until
   - recalc_accountant_free_status() function with grace period logic (30 days)
   - Triggers on NIPT verification and subscription changes
   - /accountant/status endpoint with full status info
   - Frontend NIPTManagementModal updated with grace period UI
   - Premium access checking with check_accountant_premium_access()
9. ✅ **ACCOUNTANT UI STATUS BANNER (Jan 2026)**:
   - New AccountantStatusBanner.js component
   - Shows "Trial po përfundon" with progress bar when < 10 qualified
   - Shows "FREE aktiv" badge when >= 10 qualified
   - Shows grace period warning when in grace
   - Reads from /accountant/status endpoint (single source of truth)
   - Replaces TrialBanner for accountant role only

## Backlog
- P1: Admin Verification UI
- P1: Code refactoring (server.py, DashboardPage.js)
- P2: Real JWT authentication across all endpoints (currently backwards compatible with demo headers)

## Session Update (Jan 2026) - STAFF Workflow

### Implemented: "Punë të Refuzuara" (STAFF Dashboard)
- ✅ New section showing REJECTED work items for STAFF
- ✅ Red badge "Refuzuar nga Owner" with rejection reason preview
- ✅ Modal with full rejection details (reason, owner, timestamp)
- ✅ "Ruaj & Ridërgo" button for resubmission
- ✅ Status change: REJECTED → SUBMITTED (Për Kontroll)
- ✅ OWNER sees resubmitted items in pending review
- ✅ Full cycle: REJECTED → Edit → SUBMITTED → APPROVED

### Status Rules Enforced
- APROVUAR = read-only for everyone
- REFUZUAR = editable ONLY by STAFF (own items only)
- PËR_KONTROLL = read-only, only OWNER can decide

### API Endpoints Used
- GET /api/work-items?status=REJECTED - STAFF sees rejected items
- POST /api/firm/work-items/{id}/edit - Resubmit rejected item

### Test Coverage
- 8 backend tests passed
- Full workflow cycle verified
- RBAC: STAFF can only edit own items

## Session Update (Jan 2026) - OCR Improvements

### Real OCR Implementation
- ✅ Replaced mock OCR with real Tesseract OCR
- ✅ Image preprocessing: grayscale, contrast, sharpen, denoise, binarization
- ✅ PDF support: extracts embedded text or renders pages for OCR
- ✅ Robust amount parsing: handles "1.003,82" / "1,003.82" / "1250 00"
- ✅ Date normalization: DD/MM/YYYY, DD.MM.YYYY → YYYY-MM-DD

### Country Auto-Detection (AL/XK/MK/ME)
- ✅ Keyword-based detection for Albania, Kosovo, North Macedonia, Montenegro
- ✅ Returns country_code with HIGH/MEDIUM/LOW confidence
- ✅ Frontend auto-sets country dropdown when confidence is HIGH/MEDIUM

### Confidence-Based Auto-Fill
- ✅ Per-field confidence levels (HIGH/MEDIUM/LOW)
- ✅ Only fills fields with HIGH/MEDIUM confidence
- ✅ LOW confidence fields show warning: "Kërkon verifikim"
- ✅ Touched fields are never overwritten by OCR

### UI Warnings
- ✅ Amber borders and "⚠️ Kërkon verifikim" labels for LOW confidence fields
- ✅ Toast notification explains status after OCR

### Tested
- OCR extracts: supplier name, tax ID, invoice number, date, amounts, country
- Country detection works for Albanian invoices (AL)
- Amounts parsed correctly despite OCR spacing issues

## Session Update (Jan 2026) - Mobile OCR & Country Detection

### Implemented
- ✅ Mobile camera capture with `capture="environment"` for iOS/Android
- ✅ Image normalization (EXIF orientation fix, resize, JPEG conversion)  
- ✅ Country auto-detection from phone prefixes (+383=XK, +355=AL, +389=MK, +382=ME)
- ✅ Country keyword detection (Prishtina, Tirane, Kosovo, Albania, etc.)
- ✅ OCR confidence warning banner when score < 0.6
- ✅ Per-field LOW confidence warnings ("Kërkon verifikim")
- ✅ Touched fields protection - manual edits not overwritten

### Country Detection Results
- XK (Kosovo): Detects +383, "kosov", "prishtina", "itx kosovo"
- AL (Albania): Detects +355, "shqiperi", "tirana", "nipt/nuis"
- MK (North Macedonia): Detects +389, "maqedoni", "skopje"
- ME (Montenegro): Detects +382, "crna gora", "podgorica"

### OCR Limitations (Known)
- Tesseract struggles with thermal receipts and low-resolution images
- Works best with clear document photos (invoices, not receipts)
- Country detection is reliable via phone prefixes

### Files Modified
- `/app/backend/server.py` - Real OCR with Tesseract, country detection
- `/app/frontend/src/components/ProInvoiceForm.js` - Mobile capture, confidence UI
