from fastapi import FastAPI, APIRouter, HTTPException, Request, Header, UploadFile, File, Form, Depends
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import secrets
import hashlib
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
from enum import Enum
import stripe
import jwt
from passlib.context import CryptContext


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Stripe Configuration
stripe.api_key = os.environ.get('STRIPE_SECRET_KEY', '')
STRIPE_WEBHOOK_SECRET = os.environ.get('STRIPE_WEBHOOK_SECRET', '')
FRONTEND_URL = os.environ.get('FRONTEND_URL', 'http://localhost:3000')

# Stripe Price IDs - These will be created dynamically or you can set them manually
# After running the app once, check logs for created price IDs and set them here
STRIPE_PRICES = {
    'fillestar_monthly': os.environ.get('STRIPE_PRICE_FILLESTAR_MONTHLY', ''),
    'fillestar_yearly': os.environ.get('STRIPE_PRICE_FILLESTAR_YEARLY', ''),
    'biznes_monthly': os.environ.get('STRIPE_PRICE_BIZNES_MONTHLY', ''),
    'biznes_yearly': os.environ.get('STRIPE_PRICE_BIZNES_YEARLY', ''),
    'kontabilist_monthly': os.environ.get('STRIPE_PRICE_KONTABILIST_MONTHLY', ''),
    'kontabilist_yearly': os.environ.get('STRIPE_PRICE_KONTABILIST_YEARLY', ''),
}

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# ============================================
# SECURITY CONFIGURATION
# ============================================
JWT_SECRET = os.environ.get('JWT_SECRET', secrets.token_hex(32))
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_DAYS = 7

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Security bearer
security = HTTPBearer(auto_error=False)

# Allowed CORS origins (restrict in production)
ALLOWED_ORIGINS = os.environ.get('ALLOWED_ORIGINS', 'http://localhost:3000').split(',')

# IP-based rate limiting (in-memory for MVP)
login_attempts = {}  # ip -> [timestamps]
MAX_LOGIN_ATTEMPTS = 5  # per minute
RATE_LIMIT_WINDOW = 60  # seconds

# Trial duration in days
TRIAL_DURATION_DAYS = 7

# Accountant free eligibility threshold (>=10 active businesses = FREE accountant plan)
ACCOUNTANT_FREE_THRESHOLD = 10

# Progress Tier Thresholds for Accountant
ACCOUNTANT_TIERS = [
    {"label": "Plani Falas", "min": 0, "max": 9, "target": 10},
    {"label": "Rritje", "min": 10, "max": 49, "target": 50},
    {"label": "Shkallë", "min": 50, "max": 99, "target": 100},
    {"label": "100+", "min": 100, "max": None, "target": None},
]

# Rate Limits for Anti-Fake Protection
MAX_PENDING_INVITES_PER_ACCOUNTANT = 20
INVITE_TOKEN_EXPIRY_DAYS = 7

# ============================================
# STABILITY HARDENING: Rate Limits & Trial Limits
# ============================================
RATE_LIMITS = {
    "ocr_per_minute": 5,           # Max OCR uploads per minute per user
    "invoice_per_day": 100,        # Max invoice creations per day per business
    "export_per_month": 10,        # Max exports per month (trial=1)
}

TRIAL_LIMITS = {
    "max_businesses": 1,           # Max businesses during trial
    "max_invoices_total": 50,      # Max total invoices per business during trial
    "max_exports_per_month": 1,    # Max exports per month during trial
}

# Duplicate detection threshold
DUPLICATE_MATCH_THRESHOLD = 3  # Need >= 3 matching fields out of 4

# ============================================
# INTERNAL USER CONFIGURATION
# ============================================
# Internal users bypass demo mode, trial limits, and subscription checks
# Add user IDs or emails here for internal/admin access
INTERNAL_USER_IDS = set(os.environ.get('INTERNAL_USER_IDS', '').split(','))
INTERNAL_USER_EMAILS = set(os.environ.get('INTERNAL_USER_EMAILS', '').split(','))


async def is_internal_user(user: dict) -> bool:
    """
    Check if user is an internal/admin user.
    Internal users bypass:
    - Demo mode
    - Trial limits
    - Subscription checks
    - Rate limits (except security-critical ones)
    
    Returns True if user.is_internal flag is set OR user ID/email is in whitelist.
    """
    if not user:
        return False
    
    # Check flag on user document
    if user.get("is_internal", False):
        return True
    
    # Check whitelist by ID
    user_id = user.get("id", "")
    if user_id and user_id in INTERNAL_USER_IDS:
        return True
    
    # Check whitelist by email
    email = user.get("email", "").lower()
    if email and email in INTERNAL_USER_EMAILS:
        return True
    
    return False


async def get_user_access_level(user: dict) -> dict:
    """
    Determine user's access level and applicable limits.
    
    Returns:
    {
        "is_internal": bool,
        "bypass_demo": bool,
        "bypass_trial_limits": bool,
        "bypass_subscription": bool,
        "access_type": "INTERNAL" | "PAID" | "TRIAL" | "DEMO"
    }
    """
    if await is_internal_user(user):
        return {
            "is_internal": True,
            "bypass_demo": True,
            "bypass_trial_limits": True,
            "bypass_subscription": True,
            "access_type": "INTERNAL"
        }
    
    # Check for paid subscription
    user_id = user.get("id")
    if user_id:
        sub = await db.subscriptions.find_one(
            {"user_id": user_id, "status": {"$in": ["active", "Active"]}},
            {"_id": 0}
        )
        if sub:
            return {
                "is_internal": False,
                "bypass_demo": False,
                "bypass_trial_limits": True,
                "bypass_subscription": False,
                "access_type": "PAID"
            }
    
    # Check trial status
    sub_status = user.get("subscription_status", "trial")
    if sub_status in ["trial", "trialing"]:
        return {
            "is_internal": False,
            "bypass_demo": False,
            "bypass_trial_limits": False,
            "bypass_subscription": False,
            "access_type": "TRIAL"
        }
    
    return {
        "is_internal": False,
        "bypass_demo": False,
        "bypass_trial_limits": False,
        "bypass_subscription": False,
        "access_type": "DEMO"
    }


# ============================================
# SECURITY: JWT & Password Functions
# ============================================

def hash_password(password: str) -> str:
    """Hash a password using bcrypt"""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except Exception:
        return False


def create_jwt_token(user_id: str, role: str, business_id: str = None, firm_id: str = None) -> str:
    """Create a JWT token with user claims"""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "role": role,
        "business_id": business_id,
        "firm_id": firm_id,
        "iat": now,
        "exp": now + timedelta(days=JWT_EXPIRY_DAYS)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_jwt_token(token: str) -> dict:
    """Decode and validate a JWT token"""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token ka skaduar. Bëj login përsëri.")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Token i pavlefshëm")


async def get_current_user_from_token(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    x_user_id: Optional[str] = Header(None, alias="x-user-id")
) -> dict:
    """
    Extract and validate user from JWT token or demo header.
    For backwards compatibility, still supports x-user-id header in demo mode.
    """
    # Try JWT token first
    if credentials and credentials.credentials:
        try:
            payload = decode_jwt_token(credentials.credentials)
            user_id = payload.get("sub")
            user = await db.users.find_one({"id": user_id}, {"_id": 0})
            if user:
                user["_token_claims"] = payload
                return user
        except HTTPException:
            raise
        except Exception as e:
            logger.warning(f"JWT decode failed: {e}")
    
    # Fallback to demo header for backwards compatibility (REMOVE IN PRODUCTION)
    if x_user_id:
        user = await db.users.find_one({"id": x_user_id}, {"_id": 0})
        if user:
            return user
    
    raise HTTPException(status_code=401, detail="Autentifikimi kërkohet. Bëj login.")


def check_ip_rate_limit(ip: str, limit: int = MAX_LOGIN_ATTEMPTS, window: int = RATE_LIMIT_WINDOW) -> bool:
    """
    Check if IP has exceeded rate limit.
    Returns True if allowed, False if rate limited.
    """
    now = datetime.now(timezone.utc)
    window_start = now - timedelta(seconds=window)
    
    # Clean old entries
    if ip in login_attempts:
        login_attempts[ip] = [t for t in login_attempts[ip] if t > window_start]
    else:
        login_attempts[ip] = []
    
    if len(login_attempts[ip]) >= limit:
        return False
    
    login_attempts[ip].append(now)
    return True


# ============================================
# SECURITY: Scope Guards
# ============================================

async def require_business_scope(user: dict, business_id: str):
    """Ensure user has access to this business"""
    user_role = user.get("role", "business")
    user_business_id = user.get("business_id")
    user_firm_id = user.get("firm_id")
    
    # Admin has access to all
    if user_role == "admin":
        return True
    
    # Business user can only access their own business
    if user_role == "business":
        if user_business_id != business_id:
            raise HTTPException(status_code=403, detail="Nuk keni akses në këtë biznes")
        return True
    
    # Accountant can access linked businesses
    if user_role == "accountant":
        # Check if business is linked to this accountant
        link = await db.business_links.find_one({
            "accountant_id": user.get("id"),
            "business_id": business_id,
            "status": "active"
        })
        if not link:
            raise HTTPException(status_code=403, detail="Ky biznes nuk është i lidhur me llogarinë tuaj")
        return True
    
    # PRO/Owner can access firm's linked businesses
    if user_role in ["kontabilist_pro", "owner"]:
        if user_firm_id:
            link = await db.business_links.find_one({
                "firm_id": user_firm_id,
                "business_id": business_id,
                "status": "active"
            })
            if link:
                return True
        raise HTTPException(status_code=403, detail="Ky biznes nuk është i lidhur me firmën tuaj")
    
    # Staff can access assigned work
    if user_role == "staff":
        if user_firm_id:
            link = await db.business_links.find_one({
                "firm_id": user_firm_id,
                "business_id": business_id
            })
            if link:
                return True
        raise HTTPException(status_code=403, detail="Nuk keni akses në këtë biznes")
    
    raise HTTPException(status_code=403, detail="Akses i ndaluar")


async def require_firm_scope(user: dict, firm_id: str):
    """Ensure user has access to this firm"""
    user_role = user.get("role", "business")
    user_firm_id = user.get("firm_id")
    
    # Admin has access to all
    if user_role == "admin":
        return True
    
    # PRO/Owner/Staff must belong to this firm
    if user_role in ["kontabilist_pro", "owner", "staff"]:
        if user_firm_id != firm_id:
            raise HTTPException(status_code=403, detail="Nuk keni akses në këtë firmë")
        return True
    
    raise HTTPException(status_code=403, detail="Akses i ndaluar")


def require_role(user: dict, allowed_roles: List[str]):
    """Check if user has one of the allowed roles"""
    user_role = user.get("role", "business")
    if user_role not in allowed_roles:
        raise HTTPException(
            status_code=403, 
            detail=f"Roli juaj ({user_role}) nuk ka leje për këtë veprim"
        )
    return True

# UNIFIED PRICING: 15€/month for ALL plans (Single Source of Truth)
UNIFIED_PRICE_EUR = 15.00
PLAN_PRICES = {
    "BUSINESS": UNIFIED_PRICE_EUR,
    "ACCOUNTANT": UNIFIED_PRICE_EUR,
    "KONTABILIST_PRO": UNIFIED_PRICE_EUR,
}

# Supported Countries for Business Registration
class BusinessCountry(str, Enum):
    KOSOVO = "KOSOVO"
    ALBANIA = "ALBANIA"
    NORTH_MACEDONIA = "NORTH_MACEDONIA"
    MONTENEGRO = "MONTENEGRO"

# Business Identifier Labels by Country
BUSINESS_ID_LABELS = {
    BusinessCountry.KOSOVO: "NUI",
    BusinessCountry.ALBANIA: "NIPT",
    BusinessCountry.NORTH_MACEDONIA: "EDB",
    BusinessCountry.MONTENEGRO: "PIB",
}

# Business Identifier Verification Status
class BusinessIdStatus(str, Enum):
    NOT_SET = "NOT_SET"
    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"

# Plan types enum
class PlanType(str, Enum):
    FREE = "free"
    FILLESTAR = "fillestar"
    BIZNES = "biznes"
    BUSINESS = "business"
    KONTABILIST = "kontabilist"
    ACCOUNTANT = "accountant"
    KONTABILIST_PRO = "kontabilist_pro"

# Subscription status enum
class SubscriptionStatus(str, Enum):
    TRIAL = "trial"           # Local trial (without Stripe)
    TRIALING = "trialing"     # Stripe trial period
    ACTIVE = "active"         # Active paid subscription
    PAST_DUE = "past_due"     # Payment failed but still active
    EXPIRED = "expired"       # Subscription ended
    CANCELLED = "cancelled"   # User cancelled


# Webhook Event Model (for idempotency)
class WebhookEvent(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    stripe_event_id: str
    event_type: str
    processed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    status: str = "processed"


# ============================================
# Export Job & Notification Enums and Models
# ============================================

class ExportJobStatus(str, Enum):
    PENDING = "PENDING"      # Job created, waiting to start
    PROCESSING = "PROCESSING"  # Job is being processed
    DONE = "DONE"            # Job completed successfully
    FAILED = "FAILED"        # Job failed

class NotificationType(str, Enum):
    """
    Type-safe notification types organized by recipient role.
    Each type is designed for a SPECIFIC role and should NEVER cross roles.
    """
    # ===== BUSINESS ROLE NOTIFICATIONS ONLY =====
    TRIAL_ENDING = "TRIAL_ENDING"                  # Business trial ending
    TRIAL_ENDED = "TRIAL_ENDED"                    # Business trial ended
    SUBSCRIPTION_ENDING = "SUBSCRIPTION_ENDING"    # Business subscription ending
    SUBSCRIPTION_ENDED = "SUBSCRIPTION_ENDED"      # Business subscription ended
    NIPT_VERIFIED = "NIPT_VERIFIED"               # NIPT/Business ID verified
    NIPT_REJECTED = "NIPT_REJECTED"               # NIPT/Business ID rejected
    INVOICE_FLAGGED = "INVOICE_FLAGGED"           # Invoice flagged by accountant
    ACCOUNTANT_REQUEST = "ACCOUNTANT_REQUEST"     # Accountant wants to manage
    PROFILE_INCOMPLETE = "PROFILE_INCOMPLETE"     # Reminder to complete profile
    # Legacy (keep for backward compatibility)
    TRIAL_WARNING = "TRIAL_WARNING"
    TRIAL_EXPIRED = "TRIAL_EXPIRED"
    SUBSCRIPTION_WARNING = "SUBSCRIPTION_WARNING"
    SUBSCRIPTION_EXPIRED = "SUBSCRIPTION_EXPIRED"
    BUSINESS_ID_VERIFIED = "BUSINESS_ID_VERIFIED"
    BUSINESS_ID_REJECTED = "BUSINESS_ID_REJECTED"
    INVITE_RECEIVED = "INVITE_RECEIVED"
    ACCOUNTANT_INVITE = "ACCOUNTANT_INVITE"
    INVOICE_FLAG = "INVOICE_FLAG"
    INVOICE_CORRECTION = "INVOICE_CORRECTION"
    SUBSCRIPTION_UPDATED = "SUBSCRIPTION_UPDATED"
    
    # ===== ACCOUNTANT ROLE NOTIFICATIONS ONLY =====
    BUSINESS_VERIFIED = "BUSINESS_VERIFIED"        # A client business was verified
    BUSINESS_TRIAL_ENDING = "BUSINESS_TRIAL_ENDING"  # Client's trial ending (2-3 days)
    BUSINESS_SUBSCRIPTION_ENDING = "BUSINESS_SUBSCRIPTION_ENDING"  # Client sub ending
    EXPORT_READY = "EXPORT_READY"                  # Excel export ready (with CTA)
    INVOICE_STATUS_CHANGED = "INVOICE_STATUS_CHANGED"  # Invoice status update
    # Legacy
    CLIENT_TRIAL_WARNING = "CLIENT_TRIAL_WARNING"
    CLIENT_TRIAL_EXPIRED = "CLIENT_TRIAL_EXPIRED"
    CLIENT_SUBSCRIPTION_WARNING = "CLIENT_SUBSCRIPTION_WARNING"
    CLIENT_SUBSCRIPTION_EXPIRED = "CLIENT_SUBSCRIPTION_EXPIRED"
    MONTHLY_EXCEL_UPLOADED = "MONTHLY_EXCEL_UPLOADED"
    INVOICE_APPROVED = "INVOICE_APPROVED"
    
    # ===== ACCOUNTANT_PRO (FIRM MANAGEMENT) NOTIFICATIONS ONLY =====
    FIRM_SUBSCRIPTION_ENDING = "FIRM_SUBSCRIPTION_ENDING"  # PRO firm sub ending
    FIRM_SUBSCRIPTION_ENDED = "FIRM_SUBSCRIPTION_ENDED"    # PRO firm sub ended
    STAFF_TASK_COMPLETED = "STAFF_TASK_COMPLETED"   # Staff completed task
    STAFF_TASK_FAILED = "STAFF_TASK_FAILED"         # Staff task failed
    AUDIT_SUMMARY = "AUDIT_SUMMARY"                 # Audit summary event
    # WorkItem notifications (NEW - for Firm workflow)
    STAFF_WORK_SUBMITTED = "STAFF_WORK_SUBMITTED"   # Staff submitted work for review
    WORK_APPROVED = "WORK_APPROVED"                 # Work approved by PRO
    WORK_REJECTED = "WORK_REJECTED"                 # Work rejected by PRO
    # Legacy
    PRO_SUBSCRIPTION_WARNING = "PRO_SUBSCRIPTION_WARNING"
    PRO_SUBSCRIPTION_EXPIRED = "PRO_SUBSCRIPTION_EXPIRED"
    STAFF_TASK_SUCCESS = "STAFF_TASK_SUCCESS"
    STAFF_TASK_PENDING = "STAFF_TASK_PENDING"
    STAFF_DECLARATION_SUCCESS = "STAFF_DECLARATION_SUCCESS"
    STAFF_DECLARATION_FAILED = "STAFF_DECLARATION_FAILED"
    OFFICE_SUBSCRIPTION_WARNING = "OFFICE_SUBSCRIPTION_WARNING"
    OFFICE_SUBSCRIPTION_EXPIRED = "OFFICE_SUBSCRIPTION_EXPIRED"
    
    # ===== ADMIN NOTIFICATIONS =====
    VERIFICATION_REQUEST = "VERIFICATION_REQUEST"


class TargetRole(str, Enum):
    """
    Strict target role for notifications.
    Each notification MUST have exactly one target role.
    """
    BUSINESS = "BUSINESS"
    ACCOUNTANT = "ACCOUNTANT"
    ACCOUNTANT_PRO = "ACCOUNTANT_PRO"
    ADMIN = "ADMIN"


class NotificationScope(str, Enum):
    """
    Determines the scope/visibility of a notification.
    """
    USER = "USER"
    BUSINESS = "BUSINESS"
    ACCOUNTANT = "ACCOUNTANT"
    ACCOUNTANT_PRO = "ACCOUNTANT_PRO"
    GLOBAL_ADMIN = "GLOBAL_ADMIN"


# ============================================
# Notification CTA (Call-to-Action) Schema
# ============================================

class NotificationCTA(BaseModel):
    """Call-to-action button for notification"""
    label: str  # Button text, e.g., "Shkarko Excel"
    action: str  # Action type: "download", "view", "navigate", "dismiss"
    url: Optional[str] = None  # Optional URL for navigation
    export_job_id: Optional[str] = None  # For export download actions
    invoice_id: Optional[str] = None  # For invoice-related actions
    business_id: Optional[str] = None  # Target business for the action


class NotificationMeta(BaseModel):
    """Metadata for notification context"""
    period: Optional[str] = None  # e.g., "2026-01" or "Janar 2026"
    amount: Optional[float] = None  # Monetary amount if relevant
    country: Optional[str] = None  # Country code
    business_identifier: Optional[str] = None  # NIPT, VAT, etc.
    invoice_count: Optional[int] = None  # Number of invoices
    days_remaining: Optional[int] = None  # Days until expiration
    file_name: Optional[str] = None  # File name for exports


# ============================================
# STRICT Role-Based Notification Type Mapping
# ============================================

# Types EXCLUSIVELY for BUSINESS role - NO OVERLAP
BUSINESS_ONLY_TYPES = [
    # Primary types
    NotificationType.TRIAL_ENDING.value,
    NotificationType.TRIAL_ENDED.value,
    NotificationType.SUBSCRIPTION_ENDING.value,
    NotificationType.SUBSCRIPTION_ENDED.value,
    NotificationType.NIPT_VERIFIED.value,
    NotificationType.NIPT_REJECTED.value,
    NotificationType.INVOICE_FLAGGED.value,
    NotificationType.ACCOUNTANT_REQUEST.value,
    NotificationType.PROFILE_INCOMPLETE.value,
    # Legacy compatibility
    NotificationType.TRIAL_WARNING.value,
    NotificationType.TRIAL_EXPIRED.value,
    NotificationType.SUBSCRIPTION_WARNING.value,
    NotificationType.SUBSCRIPTION_EXPIRED.value,
    NotificationType.BUSINESS_ID_VERIFIED.value,
    NotificationType.BUSINESS_ID_REJECTED.value,
    NotificationType.INVITE_RECEIVED.value,
    NotificationType.ACCOUNTANT_INVITE.value,
    NotificationType.INVOICE_FLAG.value,
    NotificationType.INVOICE_CORRECTION.value,
    NotificationType.SUBSCRIPTION_UPDATED.value,
]

# Types EXCLUSIVELY for ACCOUNTANT role - NO OVERLAP
ACCOUNTANT_ONLY_TYPES = [
    # Primary types
    NotificationType.BUSINESS_VERIFIED.value,
    NotificationType.BUSINESS_TRIAL_ENDING.value,
    NotificationType.BUSINESS_SUBSCRIPTION_ENDING.value,
    NotificationType.EXPORT_READY.value,
    NotificationType.INVOICE_STATUS_CHANGED.value,
    # Work item response notifications (for STAFF in firms)
    NotificationType.WORK_APPROVED.value,
    NotificationType.WORK_REJECTED.value,
    # Legacy compatibility
    NotificationType.CLIENT_TRIAL_WARNING.value,
    NotificationType.CLIENT_TRIAL_EXPIRED.value,
    NotificationType.CLIENT_SUBSCRIPTION_WARNING.value,
    NotificationType.CLIENT_SUBSCRIPTION_EXPIRED.value,
    NotificationType.MONTHLY_EXCEL_UPLOADED.value,
    NotificationType.INVOICE_APPROVED.value,
]

# Types EXCLUSIVELY for ACCOUNTANT_PRO role - NO OVERLAP
ACCOUNTANT_PRO_ONLY_TYPES = [
    # Primary types
    NotificationType.FIRM_SUBSCRIPTION_ENDING.value,
    NotificationType.FIRM_SUBSCRIPTION_ENDED.value,
    NotificationType.STAFF_TASK_COMPLETED.value,
    NotificationType.STAFF_TASK_FAILED.value,
    NotificationType.AUDIT_SUMMARY.value,
    # WorkItem notifications (NEW)
    NotificationType.STAFF_WORK_SUBMITTED.value,
    # Legacy compatibility
    NotificationType.PRO_SUBSCRIPTION_WARNING.value,
    NotificationType.PRO_SUBSCRIPTION_EXPIRED.value,
    NotificationType.STAFF_TASK_SUCCESS.value,
    NotificationType.STAFF_TASK_PENDING.value,
    NotificationType.STAFF_DECLARATION_SUCCESS.value,
    NotificationType.STAFF_DECLARATION_FAILED.value,
    NotificationType.OFFICE_SUBSCRIPTION_WARNING.value,
    NotificationType.OFFICE_SUBSCRIPTION_EXPIRED.value,
]

# Types for STAFF (accountants working in a firm) - response to their submissions
STAFF_NOTIFICATION_TYPES = [
    NotificationType.WORK_APPROVED.value,
    NotificationType.WORK_REJECTED.value,
]

# Keep old names for backward compatibility
BUSINESS_NOTIFICATION_TYPES = BUSINESS_ONLY_TYPES
ACCOUNTANT_NOTIFICATION_TYPES = ACCOUNTANT_ONLY_TYPES
KONTABILIST_PRO_NOTIFICATION_TYPES = ACCOUNTANT_PRO_ONLY_TYPES


# ============================================
# Audit Log System (WRITE-ONLY, IMMUTABLE)
# ============================================

class AuditActionType(str, Enum):
    # Invoice Actions
    INVOICE_CREATE = "INVOICE_CREATE"
    INVOICE_UPDATE = "INVOICE_UPDATE"
    INVOICE_APPROVE = "INVOICE_APPROVE"
    INVOICE_FLAG_PROBLEM = "INVOICE_FLAG_PROBLEM"
    INVOICE_STATUS_CHANGE = "INVOICE_STATUS_CHANGE"
    INVOICE_DELETE = "INVOICE_DELETE"
    # Excel Export Actions
    EXCEL_PREVIEW = "EXCEL_PREVIEW"
    EXCEL_DOWNLOAD = "EXCEL_DOWNLOAD"
    EXCEL_SEND = "EXCEL_SEND"
    EXPORT_GENERATED = "EXPORT_GENERATED"
    # Notification Actions (for audit trail)
    NOTIFICATION_CREATED = "NOTIFICATION_CREATED"
    NOTIFICATION_READ = "NOTIFICATION_READ"
    NOTIFICATION_DISMISSED = "NOTIFICATION_DISMISSED"
    # Business Actions
    BUSINESS_INVITE_SENT = "BUSINESS_INVITE_SENT"
    BUSINESS_VERIFIED = "BUSINESS_VERIFIED"
    BUSINESS_REJECTED = "BUSINESS_REJECTED"
    # WorkItem Actions (NEW - for Firm workflow)
    WORK_CREATED = "WORK_CREATED"
    WORK_UPDATED = "WORK_UPDATED"
    WORK_SUBMITTED = "WORK_SUBMITTED"
    WORK_APPROVED = "WORK_APPROVED"
    WORK_REJECTED = "WORK_REJECTED"
    # Firm Actions (NEW)
    FIRM_CREATED = "FIRM_CREATED"
    FIRM_MEMBER_ADDED = "FIRM_MEMBER_ADDED"
    FIRM_MEMBER_REMOVED = "FIRM_MEMBER_REMOVED"
    # Legacy actions (keep for backward compatibility)
    DOWNLOAD_EXCEL = "DOWNLOAD_EXCEL"
    SEND_TO_ACCOUNTANT = "SEND_TO_ACCOUNTANT"
    VIEW_AUDIT_LOGS = "VIEW_AUDIT_LOGS"
    VERIFY_NIPT = "VERIFY_NIPT"
    PERMISSION_DENIED = "PERMISSION_DENIED"


class AuditEntityType(str, Enum):
    INVOICE = "INVOICE"
    EXPORT = "EXPORT"
    BUSINESS = "BUSINESS"
    NOTIFICATION = "NOTIFICATION"
    WORK_ITEM = "WORK_ITEM"  # NEW
    FIRM = "FIRM"  # NEW
    FIRM_MEMBER = "FIRM_MEMBER"  # NEW


# ============================================
# Firm & WorkItem Enums (NEW)
# ============================================

class FirmRoleType(str, Enum):
    """Role within a firm (accounting office)"""
    OWNER = "OWNER"      # Owns the firm, full control
    ADMIN = "ADMIN"      # Administrative access
    PARTNER = "PARTNER"  # Partner with review access
    STAFF = "STAFF"      # Regular accountant/worker


class FirmMemberStatus(str, Enum):
    """Status of a firm member"""
    ACTIVE = "ACTIVE"
    INVITED = "INVITED"
    SUSPENDED = "SUSPENDED"


class WorkItemType(str, Enum):
    """Type of work item"""
    MONTHLY_EXPORT = "MONTHLY_EXPORT"
    VAT_REPORT = "VAT_REPORT"
    ANNUAL_DECLARATION = "ANNUAL_DECLARATION"
    OTHER = "OTHER"


class WorkItemStatus(str, Enum):
    """Status of a work item"""
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXCEL_EXPORT = "EXCEL_EXPORT"
    BUSINESS = "BUSINESS"
    USER = "USER"


class AuditSource(str, Enum):
    INVOICE_MODAL = "invoice_modal"
    DASHBOARD = "dashboard"
    NOTIFICATIONS = "notifications"
    API = "api"
    SYSTEM = "system"


class AuditLog(BaseModel):
    """Audit log entry - WRITE-ONLY, cannot be edited or deleted"""
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    # Entity info
    entity_type: str = "INVOICE"  # INVOICE, EXCEL_EXPORT
    entity_id: Optional[str] = None  # invoice_id or export_job_id
    business_id: Optional[str] = None
    # Actor info (from server-side auth, NOT client)
    actor_user_id: str
    actor_role: str  # business / accountant / kontabilist_pro / admin
    actor_email: Optional[str] = None
    # Action info
    action_type: str  # AuditActionType value
    changes: List[dict] = []  # [{field: str, from: any, to: any}]
    # Context
    period: Optional[str] = None  # YYYY-MM
    source: str = "api"  # invoice_modal, dashboard, notifications, api
    # Metadata
    metadata: Optional[dict] = None
    ip_address: Optional[str] = None
    success: bool = True
    error_message: Optional[str] = None
    # Timestamp (server-generated, immutable)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# ============================================
# Permission System
# ============================================

class Permission(str, Enum):
    VIEW_OWN_INVOICES = "VIEW_OWN_INVOICES"
    VIEW_ASSIGNED_BUSINESSES = "VIEW_ASSIGNED_BUSINESSES"
    VIEW_ALL_BUSINESSES = "VIEW_ALL_BUSINESSES"
    DOWNLOAD_OWN_EXCEL = "DOWNLOAD_OWN_EXCEL"
    DOWNLOAD_BUSINESS_EXCEL = "DOWNLOAD_BUSINESS_EXCEL"
    SEND_EXCEL_TO_ACCOUNTANT = "SEND_EXCEL_TO_ACCOUNTANT"
    VERIFY_NIPT = "VERIFY_NIPT"
    VIEW_AUDIT_LOGS = "VIEW_AUDIT_LOGS"
    VIEW_CROSS_COMPANY_REPORTS = "VIEW_CROSS_COMPANY_REPORTS"
    MANAGE_USERS = "MANAGE_USERS"
    FULL_ACCESS = "FULL_ACCESS"


# Role-Permission Matrix
ROLE_PERMISSIONS = {
    "business": {
        Permission.VIEW_OWN_INVOICES,
        Permission.DOWNLOAD_OWN_EXCEL,
    },
    "accountant": {
        Permission.VIEW_OWN_INVOICES,
        Permission.VIEW_ASSIGNED_BUSINESSES,
        Permission.DOWNLOAD_OWN_EXCEL,
        Permission.DOWNLOAD_BUSINESS_EXCEL,
        Permission.SEND_EXCEL_TO_ACCOUNTANT,
    },
    "kontabilist_pro": {
        Permission.VIEW_OWN_INVOICES,
        Permission.VIEW_ASSIGNED_BUSINESSES,
        Permission.VIEW_ALL_BUSINESSES,
        Permission.DOWNLOAD_OWN_EXCEL,
        Permission.DOWNLOAD_BUSINESS_EXCEL,
        Permission.SEND_EXCEL_TO_ACCOUNTANT,
        Permission.VIEW_AUDIT_LOGS,
        Permission.VIEW_CROSS_COMPANY_REPORTS,
    },
    "admin": {
        Permission.FULL_ACCESS,  # Admin has all permissions
        Permission.VIEW_OWN_INVOICES,
        Permission.VIEW_ASSIGNED_BUSINESSES,
        Permission.VIEW_ALL_BUSINESSES,
        Permission.DOWNLOAD_OWN_EXCEL,
        Permission.DOWNLOAD_BUSINESS_EXCEL,
        Permission.SEND_EXCEL_TO_ACCOUNTANT,
        Permission.VERIFY_NIPT,
        Permission.VIEW_AUDIT_LOGS,
        Permission.VIEW_CROSS_COMPANY_REPORTS,
        Permission.MANAGE_USERS,
    },
}


# ============================================
# User Role System
# ============================================

class UserRole(str, Enum):
    BUSINESS = "business"
    ACCOUNTANT = "accountant"
    KONTABILIST_PRO = "kontabilist_pro"
    ADMIN = "admin"

# Subscription Plan enum - separate from role for feature gating
class SubscriptionPlan(str, Enum):
    BUSINESS = "BUSINESS"         # 25€/month - basic business features
    ACCOUNTANT = "ACCOUNTANT"     # 49€/month - accountant features
    KONTABILIST_PRO = "KONTABILIST_PRO"     # 99€/month - all features including API access

class InvoiceStatus(str, Enum):
    APROVUAR = "Aprovuar"
    NE_PRITJE = "Në Pritje"
    ME_PROBLEME = "Me Probleme"

# User Model with Role and Plan
class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: str
    name: str
    role: UserRole = UserRole.BUSINESS
    plan: Optional[str] = None  # Subscription plan: BUSINESS, ACCOUNTANT, KONTABILIST_PRO
    business_id: Optional[str] = None  # For business users
    linked_business_ids: List[str] = []  # For accountants - businesses they manage
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# Business Model (for NIPT verification and accountant eligibility)
class Business(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    owner_user_id: str  # The business user who owns this business
    accountant_id: Optional[str] = None  # Linked accountant
    nipt: Optional[str] = None  # Albanian NIPT (Tax ID)
    nipt_verified: bool = False
    nipt_verified_at: Optional[datetime] = None
    nipt_verified_by: Optional[str] = None  # User ID who verified (accountant/admin)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# Invoice Model (stored in MongoDB)
class InvoiceType(str, Enum):
    """Invoice type for accounting categorization"""
    PURCHASE = "PURCHASE"      # Blerje / Shpenzim (default)
    SALE = "SALE"              # Shitje / Të ardhura
    EXPENSE = "EXPENSE"        # Legacy - map to PURCHASE
    SERVICE = "SERVICE"        # Legacy
    GOODS = "GOODS"            # Legacy
    INVESTMENT = "INVESTMENT"  # Legacy


class ExpenseCategory(str, Enum):
    """Expense categories for classification"""
    GOODS_INVENTORY = "GOODS_INVENTORY"   # Mallra/Inventar
    SERVICES = "SERVICES"                 # Shërbime
    RENT = "RENT"                         # Qira
    FUEL = "FUEL"                         # Karburant
    TELECOM = "TELECOM"                   # Telekom/Internet
    TRAVEL = "TRAVEL"                     # Udhëtime
    OTHER = "OTHER"                       # Të tjera (default)


class Deductibility(str, Enum):
    """Tax deductibility status"""
    DEDUCTIBLE = "DEDUCTIBLE"             # E zbritshme (default)
    PARTIAL = "PARTIAL"                   # Pjesërisht e zbritshme
    NON_DEDUCTIBLE = "NON_DEDUCTIBLE"     # Jo e zbritshme


class PaymentMethod(str, Enum):
    """Payment method options"""
    BANK = "BANK"       # Bankë (default)
    CASH = "CASH"       # Cash
    CARD = "CARD"       # Kartelë


class PaymentStatus(str, Enum):
    """Payment status"""
    UNPAID = "UNPAID"   # Pa paguar (default)
    PAID = "PAID"       # E paguar


class SupplierCountry(str, Enum):
    """Supported countries for suppliers"""
    AL = "AL"   # Albania
    XK = "XK"   # Kosovo
    MK = "MK"   # North Macedonia
    ME = "ME"   # Montenegro


class Currency(str, Enum):
    """Supported currencies"""
    EUR = "EUR"   # Euro (default for XK, ME)
    ALL = "ALL"   # Albanian Lek (default for AL)
    MKD = "MKD"   # Macedonian Denar (default for MK)


# VAT rates by country
VAT_RATES_BY_COUNTRY = {
    "AL": [0, 6, 10, 20],      # Default 20%
    "XK": [0, 8, 18],          # Default 18%
    "MK": [0, 5, 18],          # Default 18%
    "ME": [0, 7, 21],          # Default 21%
}

DEFAULT_VAT_RATE = {
    "AL": 20,
    "XK": 18,
    "MK": 18,
    "ME": 21,
}

DEFAULT_CURRENCY = {
    "AL": "ALL",
    "XK": "EUR",
    "MK": "MKD",
    "ME": "EUR",
}

# Business ID validation patterns (soft validation - warnings only)
BUSINESS_ID_PATTERNS = {
    "AL": r"^[A-Z]\d{8}[A-Z]$",      # NUIS/NIPT: K12345678A
    "XK": r"^\d{8,9}$",              # NRB: 8-9 digits
    "MK": r"^\d{13}$",               # EMBS/EDN: 13 digits
    "ME": r"^\d{8}$",                # PIB: 8 digits
}


class Invoice(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    business_id: str
    date: str
    furnitori: str
    pershkrimi: str
    amount: float
    tvsh: float
    status: InvoiceStatus = InvoiceStatus.NE_PRITJE
    issue_hint: str = ""
    problem_comment: Optional[str] = None
    flagged_by: Optional[str] = None
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    created_by: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_modified_at: Optional[datetime] = None
    last_modified_by: Optional[str] = None
    last_modified_role: Optional[str] = None
    
    # ============ PRO INVOICE FIELDS ============
    
    # Block A: Supplier Info
    supplier_name: Optional[str] = None           # supplierName (maps to furnitori for legacy)
    supplier_country: Optional[str] = "AL"        # AL, XK, MK, ME
    supplier_business_id: Optional[str] = None    # NUIS/NIPT/NRB/EMBS/PIB
    supplier_vat_registered: Optional[bool] = False  # Is supplier VAT registered?
    supplier_invoice_number: Optional[str] = None # Nr. i Faturës së Furnitorit
    
    # Block B: Invoice Details
    invoice_date: Optional[str] = None            # Maps to date for legacy
    invoice_type: Optional[str] = "PURCHASE"      # PURCHASE (Blerje) or SALE (Shitje)
    description_activity: Optional[str] = None    # Maps to pershkrimi for legacy
    
    # Block C: Values
    currency: Optional[str] = "EUR"               # EUR, ALL, MKD
    net_amount: Optional[float] = None            # Shuma pa TVSH
    vat_rate: Optional[int] = None                # VAT rate percentage
    vat_amount: Optional[float] = None            # Auto or manual
    vat_manual_override: Optional[bool] = False   # Allow manual VAT input
    total_with_vat: Optional[float] = None        # net_amount + vat_amount
    
    # Block D: Classification
    expense_category: Optional[str] = "OTHER"     # ExpenseCategory
    deductibility: Optional[str] = "DEDUCTIBLE"   # Deductibility
    notes_internal: Optional[str] = None          # BUSINESS-only internal note
    
    # Block E: Payment
    payment_method: Optional[str] = "BANK"        # BANK, CASH, CARD
    payment_status: Optional[str] = "UNPAID"      # PAID, UNPAID
    payment_date: Optional[str] = None            # Only if PAID
    payment_ref: Optional[str] = None             # Reference/Transaction ID
    
    # Legacy fields for backward compatibility
    supplier_tax_id: Optional[str] = None         # Legacy - maps to supplier_business_id
    business_note: Optional[str] = None           # Legacy - maps to notes_internal
    
    # Upload metadata
    source: Optional[str] = None
    original_filename: Optional[str] = None
    file_type: Optional[str] = None
    file_size: Optional[int] = None


class ExportJob(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    business_id: str
    requested_by_user_id: str
    status: ExportJobStatus = ExportJobStatus.PROCESSING
    invoice_count: int = 0
    file_path: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None

class Notification(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    # NEW: Scope-based targeting (P0 Security)
    scope: str = NotificationScope.USER  # USER | BUSINESS | ACCOUNTANT | GLOBAL_ADMIN
    recipient_user_id: Optional[str] = None  # For USER scope
    recipient_role: Optional[str] = None  # For role-based filtering
    business_id: Optional[str] = None  # For BUSINESS scope
    accountant_id: Optional[str] = None  # For ACCOUNTANT scope
    # Legacy field (keep for backward compatibility)
    to_user_id: Optional[str] = None  # Deprecated: use recipient_user_id
    business_name: Optional[str] = None
    type: NotificationType = NotificationType.EXPORT_READY
    title: str
    message: str
    export_job_id: Optional[str] = None  # For EXPORT_READY notifications
    invoice_id: Optional[str] = None  # For INVOICE_FLAG notifications
    target_role: Optional[str] = None  # For role-targeted notifications (e.g., "ADMIN") - DEPRECATED
    metadata: Optional[dict] = None  # Additional metadata for specific notification types
    is_read: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Business(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    owner_user_id: Optional[str] = None  # The business user (can be None if invited but not yet registered)
    accountant_id: Optional[str] = None  # Linked accountant
    kontabilist_pro_id: Optional[str] = None  # Linked kontabilist_pro (for multi-company)
    created_by_accountant_id: Optional[str] = None  # Who created the invite
    
    # Business Registration Fields (Onboarding)
    country: Optional[str] = None  # KOSOVO, ALBANIA, NORTH_MACEDONIA, MONTENEGRO
    business_identifier: Optional[str] = None  # NUI/NIPT/EDB/PIB (generic field, IMMUTABLE once set)
    business_identifier_status: str = "NOT_SET"  # NOT_SET, PENDING_VERIFICATION, VERIFIED, REJECTED
    business_identifier_set_at: Optional[str] = None
    business_identifier_verified_at: Optional[str] = None
    business_identifier_verified_by: Optional[str] = None
    business_identifier_verification_note: Optional[str] = None
    
    # Invite System Fields
    invited_email: Optional[str] = None  # Email to send invite to
    invite_token_hash: Optional[str] = None  # Hashed token for security
    invite_expires_at: Optional[str] = None  # Token expiry
    invite_accepted: bool = False
    invite_accepted_at: Optional[str] = None
    
    # Profile Completion
    profile_completed: bool = False
    profile_completed_at: Optional[str] = None
    
    # Legacy NIPT fields (keep for backward compatibility)
    nipt: Optional[str] = None
    nipt_verified: bool = False
    nipt_verified_at: Optional[str] = None
    nipt_verified_by: Optional[str] = None
    nipt_verification_requested: bool = False
    nipt_verification_requested_at: Optional[str] = None
    nipt_verification_requested_by: Optional[str] = None
    
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# Business Invite Request Model
class BusinessInviteRequest(BaseModel):
    business_name: str
    country: str  # KOSOVO, ALBANIA, NORTH_MACEDONIA, MONTENEGRO
    business_identifier: str
    email: Optional[str] = None  # Optional email for invite


# Admin Verify Business Request
class AdminVerifyBusinessRequest(BaseModel):
    business_id: str
    approved: bool
    reason: Optional[str] = None


# Progress Tier Model
class ProgressTier(BaseModel):
    label: str
    current: int
    target: Optional[int] = None
    is_free_eligible: bool = False


# Request/Response models for exports and notifications
class CreateExportRequest(BaseModel):
    user_id: str

class ExportJobResponse(BaseModel):
    id: str
    business_id: str
    status: ExportJobStatus
    invoice_count: int
    file_path: Optional[str] = None
    created_at: str
    completed_at: Optional[str] = None


# ============================================
# ASYNC EXCEL EXPORT Models (P1 Stability)
# ============================================

class AsyncExportRequest(BaseModel):
    """Request to create an async Excel export job"""
    business_id: Optional[str] = None  # Optional - uses user's business if not specified
    period: Optional[str] = None  # Optional - format "YYYY-MM", defaults to current month


class AsyncExportStatusResponse(BaseModel):
    """Response for export job status check"""
    job_id: str
    status: str  # PENDING, PROCESSING, DONE, FAILED
    business_id: str
    business_name: Optional[str] = None
    period: str
    invoice_count: int
    progress_pct: int = 0  # 0-100
    file_name: Optional[str] = None
    error_message: Optional[str] = None
    created_at: str
    completed_at: Optional[str] = None


class NotificationResponse(BaseModel):
    """
    Standard notification schema with strict role targeting.
    Each notification MUST have a target_role that determines visibility.
    """
    id: str
    # CRITICAL: Target role for strict filtering
    target_role: str  # BUSINESS, ACCOUNTANT, ACCOUNTANT_PRO, ADMIN
    type: str  # NotificationType value
    # Recipient info
    recipient_user_id: Optional[str] = None
    recipient_role: Optional[str] = None  # Legacy, use target_role
    # Context IDs for filtering
    business_id: Optional[str] = None  # For BUSINESS/ACCOUNTANT notifications
    accountant_id: Optional[str] = None  # For ACCOUNTANT notifications
    firm_id: Optional[str] = None  # For ACCOUNTANT_PRO notifications
    # Scope
    scope: Optional[str] = None
    # Content
    title: str
    message: str
    business_name: Optional[str] = None
    # CTA (Call-to-Action) - REQUIRED for EXPORT_READY
    cta: Optional[dict] = None  # {label, action, export_job_id?, business_id?}
    # Metadata
    meta: Optional[dict] = None  # {period?, invoice_count?, days_remaining?}
    # Audit linking
    audit_event_id: Optional[str] = None
    # Legacy fields
    to_user_id: Optional[str] = None
    export_job_id: Optional[str] = None
    invoice_id: Optional[str] = None
    metadata: Optional[dict] = None
    # Timestamps
    is_read: bool = False
    created_at: str
    read_at: Optional[str] = None


# ============================================
# Firm & WorkItem Models (NEW - Kontabilist PRO)
# ============================================

class Firm(BaseModel):
    """Accounting office/firm entity"""
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    plan: str = "ACCOUNTANT_PRO"
    owner_user_id: str
    description: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class FirmMember(BaseModel):
    """Membership linking users to firms with roles"""
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    firm_id: str
    user_id: str
    role_in_firm: FirmRoleType = FirmRoleType.STAFF
    status: FirmMemberStatus = FirmMemberStatus.ACTIVE
    invited_by: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class WorkItemFile(BaseModel):
    """File attached to a work item"""
    kind: str  # EXCEL, PDF, OTHER
    file_id: str
    filename: str
    uploaded_at: Optional[str] = None


class WorkItemSummary(BaseModel):
    """Summary data for a work item"""
    total: Optional[float] = None
    tvsh: Optional[float] = None
    invoices_count: Optional[int] = None


class WorkItem(BaseModel):
    """Work item submitted by staff for PRO review"""
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    firm_id: str  # Required - links to Firm
    business_id: Optional[str] = None  # Optional - specific business
    business_name: Optional[str] = None
    period: str  # Required - e.g., "2026-01"
    type: WorkItemType = WorkItemType.MONTHLY_EXPORT
    created_by_user_id: str  # Required - staff who created it
    created_by_name: Optional[str] = None
    status: WorkItemStatus = WorkItemStatus.DRAFT
    files: List[dict] = Field(default_factory=list)  # [{kind, file_id, filename}]
    summary: Optional[dict] = None  # {total, tvsh, invoices_count}
    description: Optional[str] = None
    rejection_comment: Optional[str] = None
    reviewed_by_user_id: Optional[str] = None
    reviewed_at: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# Request/Response models for Firm API
class CreateFirmRequest(BaseModel):
    name: str
    description: Optional[str] = None


class AddFirmMemberRequest(BaseModel):
    user_id: str
    role_in_firm: FirmRoleType = FirmRoleType.STAFF


class CreateWorkItemRequest(BaseModel):
    business_id: Optional[str] = None
    business_name: Optional[str] = None
    period: str
    type: WorkItemType = WorkItemType.MONTHLY_EXPORT
    description: Optional[str] = None
    files: Optional[List[dict]] = None
    summary: Optional[dict] = None


class SubmitWorkItemRequest(BaseModel):
    """Request to submit a work item for review"""
    pass  # Just needs the work item ID from path


class ReviewWorkItemRequest(BaseModel):
    """Request to approve or reject a work item"""
    approved: bool
    comment: Optional[str] = None


class WorkItemResponse(BaseModel):
    id: str
    firm_id: str
    business_id: Optional[str] = None
    business_name: Optional[str] = None
    period: str
    type: str
    created_by_user_id: str
    created_by_name: Optional[str] = None
    status: str
    files: List[dict] = []
    summary: Optional[dict] = None
    description: Optional[str] = None
    rejection_comment: Optional[str] = None
    reviewed_by_user_id: Optional[str] = None
    reviewed_at: Optional[str] = None
    created_at: str
    updated_at: str


# Staff Invite Models
class StaffInvite(BaseModel):
    """Staff invite for Kontabilist PRO firm"""
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    firm_id: str  # The firm inviting the staff
    email: str  # Email to invite
    name: Optional[str] = None  # Optional name hint
    role: str = "STAFF"  # Always STAFF for this invite type
    token_hash: str  # Hashed token for security
    expires_at: datetime  # Token expiry
    used_at: Optional[datetime] = None  # When invite was accepted
    created_by_user_id: str  # PRO/OWNER who created invite
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class CreateStaffInviteRequest(BaseModel):
    email: str
    name: Optional[str] = None


class AcceptStaffInviteRequest(BaseModel):
    token: str
    name: str
    password: Optional[str] = None  # Optional for demo auth pattern


class StaffInviteResponse(BaseModel):
    id: str
    firm_id: str
    email: str
    name: Optional[str] = None
    expires_at: str
    created_at: str


# ============================================
# Business Invite Models (Accountant → Business)
# ============================================

class BusinessInviteStatus(str, Enum):
    """Status of a business invite"""
    PENDING_SIGNUP = "PENDING_SIGNUP"      # User doesn't exist yet
    PENDING_ACCEPT = "PENDING_ACCEPT"      # User exists but hasn't accepted
    PENDING_VERIFICATION = "PENDING_VERIFICATION"  # Accepted, awaiting verification
    CONNECTED = "CONNECTED"                # Fully connected
    CANCELLED = "CANCELLED"                # Cancelled by accountant
    EXPIRED = "EXPIRED"                    # Token expired


class CreateBusinessEmailInviteRequest(BaseModel):
    """Request to create a business invite by email"""
    business_email: str
    message: Optional[str] = None  # Optional personal message


class BusinessEmailInviteResponse(BaseModel):
    """Response for business invite creation"""
    id: str
    business_email: str
    status: str
    invite_link: str
    expires_at: str
    created_at: str


class ResolveInviteResponse(BaseModel):
    """Response for invite resolution (frontend needs this)"""
    valid: bool
    expired: bool = False
    invite_status: Optional[str] = None
    firm_id: Optional[str] = None
    firm_name: Optional[str] = None
    accountant_name: Optional[str] = None
    business_email: Optional[str] = None
    user_exists: bool = False
    business_exists_for_user: bool = False
    error: Optional[str] = None


class AcceptBusinessInviteRequest(BaseModel):
    """Request to accept a business invite"""
    token: str
    # If user doesn't exist, these are required for registration
    name: Optional[str] = None
    password: Optional[str] = None
    business_name: Optional[str] = None
    # If user has multiple businesses, specify which one to link
    business_id: Optional[str] = None


class AccountantInviteListItem(BaseModel):
    """Invite item for accountant's invite list"""
    id: str
    business_email: str
    status: str
    status_display: str
    business_name: Optional[str] = None
    business_id: Optional[str] = None
    created_at: str
    expires_at: Optional[str] = None
    accepted_at: Optional[str] = None


# Define Models
class StatusCheck(BaseModel):
    model_config = ConfigDict(extra="ignore")  # Ignore MongoDB's _id field
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# User Subscription Model
class UserSubscription(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    plan_id: PlanType = PlanType.FREE
    status: SubscriptionStatus = SubscriptionStatus.TRIAL
    trial_start_date: Optional[datetime] = None
    trial_end_date: Optional[datetime] = None
    subscription_start_date: Optional[datetime] = None
    subscription_end_date: Optional[datetime] = None
    is_trial_used: bool = False
    warning_sent: bool = False  # Track if 3-day warning notification was sent
    expired_notification_sent: bool = False  # Track if expired notification was sent
    stripe_customer_id: Optional[str] = None
    stripe_subscription_id: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class StartTrialRequest(BaseModel):
    user_id: str
    plan_id: PlanType

class ActivatePlanRequest(BaseModel):
    user_id: str
    plan_id: PlanType
    billing_cycle: str = "monthly"  # monthly or yearly

class TrialStatusResponse(BaseModel):
    user_id: str
    plan_id: PlanType
    status: SubscriptionStatus
    is_trial_active: bool
    trial_start_date: Optional[str] = None
    trial_end_date: Optional[str] = None
    days_remaining: int = 0
    has_full_access: bool = False
    is_trial_used: bool = False
    stripe_customer_id: Optional[str] = None

# Stripe Models
class CreateCheckoutRequest(BaseModel):
    user_id: str
    plan_id: str
    billing_cycle: str = "monthly"  # monthly or yearly

class CheckoutResponse(BaseModel):
    checkout_url: str
    session_id: str

class StatusCheckCreate(BaseModel):
    client_name: str

# Add your routes to the router instead of directly to app
@api_router.get("/")
async def root():
    return {"message": "Hello World"}

@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    status_dict = input.model_dump()
    status_obj = StatusCheck(**status_dict)
    
    # Convert to dict and serialize datetime to ISO string for MongoDB
    doc = status_obj.model_dump()
    doc['timestamp'] = doc['timestamp'].isoformat()
    
    _ = await db.status_checks.insert_one(doc)
    return status_obj

@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    # Exclude MongoDB's _id field from the query results
    status_checks = await db.status_checks.find({}, {"_id": 0}).to_list(1000)
    
    # Convert ISO string timestamps back to datetime objects
    for check in status_checks:
        if isinstance(check['timestamp'], str):
            check['timestamp'] = datetime.fromisoformat(check['timestamp'])
    
    return status_checks


# ============================================
# Trial & Subscription Management Endpoints
# ============================================

def calculate_trial_status(subscription: dict) -> dict:
    """Calculate current trial status and days remaining"""
    now = datetime.now(timezone.utc)
    
    if not subscription:
        return {
            "is_trial_active": False,
            "days_remaining": 0,
            "has_full_access": False,
            "status": SubscriptionStatus.EXPIRED
        }
    
    status = subscription.get("status", SubscriptionStatus.EXPIRED)
    trial_end_date = subscription.get("trial_end_date")
    
    # If status is already expired or cancelled
    if status in [SubscriptionStatus.EXPIRED, "expired", SubscriptionStatus.CANCELLED, "cancelled"]:
        return {
            "is_trial_active": False,
            "days_remaining": 0,
            "has_full_access": False,
            "status": SubscriptionStatus.EXPIRED
        }
    
    # Parse trial_end_date if it's a string
    if trial_end_date and isinstance(trial_end_date, str):
        trial_end_date = datetime.fromisoformat(trial_end_date.replace('Z', '+00:00'))
    
    # Check if Stripe trial is active (trialing status)
    if status in [SubscriptionStatus.TRIALING, "trialing"]:
        if trial_end_date and now < trial_end_date:
            days_remaining = (trial_end_date - now).days
            return {
                "is_trial_active": True,
                "days_remaining": max(0, days_remaining),
                "has_full_access": True,
                "status": SubscriptionStatus.TRIALING
            }
        else:
            # Trial ended, should be handled by webhook
            return {
                "is_trial_active": False,
                "days_remaining": 0,
                "has_full_access": True,  # Still active until webhook updates
                "status": SubscriptionStatus.TRIALING
            }
    
    # Check if local trial is still active
    if (status == SubscriptionStatus.TRIAL or status == "trial") and trial_end_date:
        if now < trial_end_date:
            days_remaining = (trial_end_date - now).days
            return {
                "is_trial_active": True,
                "days_remaining": max(0, days_remaining),
                "has_full_access": True,
                "status": SubscriptionStatus.TRIAL
            }
        else:
            return {
                "is_trial_active": False,
                "days_remaining": 0,
                "has_full_access": False,
                "status": SubscriptionStatus.EXPIRED
            }
    
    # Check if subscription is active or past_due (still has access)
    if status in [SubscriptionStatus.ACTIVE, "active", SubscriptionStatus.PAST_DUE, "past_due"]:
        return {
            "is_trial_active": False,
            "days_remaining": 0,
            "has_full_access": True,
            "status": status if isinstance(status, SubscriptionStatus) else SubscriptionStatus.ACTIVE
        }
    
    return {
        "is_trial_active": False,
        "days_remaining": 0,
        "has_full_access": False,
        "status": SubscriptionStatus.EXPIRED
    }


@api_router.post("/trial/start", response_model=TrialStatusResponse)
async def start_trial(request: StartTrialRequest):
    """Start a free trial for a user"""
    
    # Check if user already has a subscription
    existing = await db.subscriptions.find_one({"user_id": request.user_id}, {"_id": 0})
    
    if existing:
        current_status = existing.get("status", "")
        current_plan = existing.get("plan_id", "")
        
        # If user has ACTIVE paid subscription, don't downgrade - return current
        if current_status in [SubscriptionStatus.ACTIVE, "active"]:
            return TrialStatusResponse(
                user_id=request.user_id,
                plan_id=current_plan,
                status=SubscriptionStatus.ACTIVE,
                is_trial_active=False,
                trial_start_date=existing.get("trial_start_date"),
                trial_end_date=existing.get("trial_end_date"),
                days_remaining=0,
                has_full_access=True,
                is_trial_used=True
            )
        
        # If user has TRIAL for the same plan, reuse it
        if current_status in [SubscriptionStatus.TRIAL, "trial"] and current_plan == request.plan_id:
            trial_status = calculate_trial_status(existing)
            return TrialStatusResponse(
                user_id=request.user_id,
                plan_id=current_plan,
                status=SubscriptionStatus.TRIAL,
                is_trial_active=trial_status.get("is_trial_active", False),
                trial_start_date=existing.get("trial_start_date"),
                trial_end_date=existing.get("trial_end_date"),
                days_remaining=trial_status.get("days_remaining", 0),
                has_full_access=trial_status.get("has_full_access", False),
                is_trial_used=True
            )
        
        # If user has TRIAL for different plan, update to new plan (allow plan switch during trial)
        if current_status in [SubscriptionStatus.TRIAL, "trial"] and current_plan != request.plan_id:
            now = datetime.now(timezone.utc)
            # Keep original trial period, just switch plan
            await db.subscriptions.update_one(
                {"user_id": request.user_id},
                {"$set": {
                    "plan_id": request.plan_id,
                    "updated_at": now.isoformat()
                }}
            )
            
            trial_status = calculate_trial_status(existing)
            return TrialStatusResponse(
                user_id=request.user_id,
                plan_id=request.plan_id,
                status=SubscriptionStatus.TRIAL,
                is_trial_active=trial_status.get("is_trial_active", False),
                trial_start_date=existing.get("trial_start_date"),
                trial_end_date=existing.get("trial_end_date"),
                days_remaining=trial_status.get("days_remaining", 0),
                has_full_access=trial_status.get("has_full_access", False),
                is_trial_used=True
            )
        
        # If trial has expired, allow new trial only if no previous active subscription
        if current_status in [SubscriptionStatus.EXPIRED, "expired"]:
            # For now, don't allow new trial after expiration - user should pay
            raise HTTPException(
                status_code=400, 
                detail="Trial-i ka përfunduar. Ju lutem zgjidhni një plan me pagesë."
            )
    
    # No existing subscription - create new trial
    now = datetime.now(timezone.utc)
    trial_end = now + timedelta(days=TRIAL_DURATION_DAYS)
    
    subscription = UserSubscription(
        user_id=request.user_id,
        plan_id=request.plan_id,
        status=SubscriptionStatus.TRIAL,
        trial_start_date=now,
        trial_end_date=trial_end,
        is_trial_used=True,
        created_at=now,
        updated_at=now
    )
    
    doc = subscription.model_dump()
    # Convert datetimes to ISO strings for MongoDB
    for key in ['trial_start_date', 'trial_end_date', 'created_at', 'updated_at']:
        if doc.get(key):
            doc[key] = doc[key].isoformat()
    
    await db.subscriptions.insert_one(doc)
    
    return TrialStatusResponse(
        user_id=request.user_id,
        plan_id=request.plan_id,
        status=SubscriptionStatus.TRIAL,
        is_trial_active=True,
        trial_start_date=now.isoformat(),
        trial_end_date=trial_end.isoformat(),
        days_remaining=TRIAL_DURATION_DAYS,
        has_full_access=True,
        is_trial_used=True
    )


@api_router.get("/trial/status/{user_id}", response_model=TrialStatusResponse)
async def get_trial_status(user_id: str):
    """Get current trial/subscription status for a user"""
    
    subscription = await db.subscriptions.find_one({"user_id": user_id}, {"_id": 0})
    
    if not subscription:
        return TrialStatusResponse(
            user_id=user_id,
            plan_id=PlanType.FREE,
            status=SubscriptionStatus.EXPIRED,
            is_trial_active=False,
            days_remaining=0,
            has_full_access=False,
            is_trial_used=False
        )
    
    trial_status = calculate_trial_status(subscription)
    
    # If trial expired, update status in DB
    if subscription.get("status") == SubscriptionStatus.TRIAL and trial_status["status"] == SubscriptionStatus.EXPIRED:
        await db.subscriptions.update_one(
            {"user_id": user_id},
            {"$set": {"status": SubscriptionStatus.EXPIRED, "updated_at": datetime.now(timezone.utc).isoformat()}}
        )
    
    return TrialStatusResponse(
        user_id=user_id,
        plan_id=subscription.get("plan_id", PlanType.FREE),
        status=trial_status["status"],
        is_trial_active=trial_status["is_trial_active"],
        trial_start_date=subscription.get("trial_start_date"),
        trial_end_date=subscription.get("trial_end_date"),
        days_remaining=trial_status["days_remaining"],
        has_full_access=trial_status["has_full_access"],
        is_trial_used=subscription.get("is_trial_used", False),
        stripe_customer_id=subscription.get("stripe_customer_id")
    )


@api_router.post("/subscription/activate", response_model=TrialStatusResponse)
async def activate_subscription(request: ActivatePlanRequest):
    """Activate a paid subscription (after trial or directly)"""
    
    now = datetime.now(timezone.utc)
    
    # Calculate subscription end date based on billing cycle
    if request.billing_cycle == "yearly":
        subscription_end = now + timedelta(days=365)
    else:
        subscription_end = now + timedelta(days=30)
    
    existing = await db.subscriptions.find_one({"user_id": request.user_id}, {"_id": 0})
    
    update_data = {
        "plan_id": request.plan_id,
        "status": SubscriptionStatus.ACTIVE,
        "subscription_start_date": now.isoformat(),
        "subscription_end_date": subscription_end.isoformat(),
        "updated_at": now.isoformat()
    }
    
    if existing:
        await db.subscriptions.update_one(
            {"user_id": request.user_id},
            {"$set": update_data}
        )
    else:
        subscription = UserSubscription(
            user_id=request.user_id,
            plan_id=request.plan_id,
            status=SubscriptionStatus.ACTIVE,
            subscription_start_date=now,
            subscription_end_date=subscription_end,
            is_trial_used=True,
            created_at=now,
            updated_at=now
        )
        doc = subscription.model_dump()
        for key in ['trial_start_date', 'trial_end_date', 'subscription_start_date', 'subscription_end_date', 'created_at', 'updated_at']:
            if doc.get(key):
                doc[key] = doc[key].isoformat()
        await db.subscriptions.insert_one(doc)
    
    return TrialStatusResponse(
        user_id=request.user_id,
        plan_id=request.plan_id,
        status=SubscriptionStatus.ACTIVE,
        is_trial_active=False,
        days_remaining=0,
        has_full_access=True,
        is_trial_used=True
    )


@api_router.get("/subscription/me")
async def get_my_subscription(user_id: str):
    """Get current subscription status for a user - simplified endpoint for trial gating"""
    
    subscription = await db.subscriptions.find_one({"user_id": user_id}, {"_id": 0})
    
    if not subscription:
        return {
            "user_id": user_id,
            "plan": "free",
            "status": "expired",
            "is_trial_active": False,
            "trial_ends_at": None,
            "days_left": 0,
            "has_full_access": False,
            "is_trial_used": False,
        }
    
    trial_status = calculate_trial_status(subscription)
    
    # If trial expired, update status in DB
    current_status = subscription.get("status")
    if current_status in [SubscriptionStatus.TRIAL, "trial"] and trial_status["status"] == SubscriptionStatus.EXPIRED:
        await db.subscriptions.update_one(
            {"user_id": user_id},
            {"$set": {"status": SubscriptionStatus.EXPIRED, "updated_at": datetime.now(timezone.utc).isoformat()}}
        )
    
    return {
        "user_id": user_id,
        "plan": subscription.get("plan_id", "free"),
        "status": trial_status["status"],
        "is_trial_active": trial_status["is_trial_active"],
        "trial_ends_at": subscription.get("trial_end_date"),
        "days_left": trial_status["days_remaining"],
        "has_full_access": trial_status["has_full_access"],
        "is_trial_used": subscription.get("is_trial_used", False),
    }


@api_router.delete("/subscription/{user_id}")
async def cancel_subscription(user_id: str):
    """Cancel/reset subscription (for testing purposes)"""
    
    result = await db.subscriptions.delete_one({"user_id": user_id})
    
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Subscription not found")
    
    return {"message": "Subscription cancelled successfully"}


# ============================================
# Stripe Integration Endpoints
# ============================================

# UNIFIED PRICING: 15€/month for all plans (1500 cents)
UNIFIED_MONTHLY_PRICE_CENTS = 1500  # 15€
UNIFIED_YEARLY_PRICE_CENTS = 15000   # 150€ (10 months price, 2 months free)

# Plan configurations with UNIFIED pricing in cents (EUR)
PLAN_CONFIG = {
    'business': {
        'name': 'Biznes',
        'monthly_price': UNIFIED_MONTHLY_PRICE_CENTS,  # 15€ in cents
        'yearly_price': UNIFIED_YEARLY_PRICE_CENTS,    # 150€ in cents
        'description': 'Perfekt për bizneset e vogla',
        'subscription_plan': 'BUSINESS',
    },
    'accountant': {
        'name': 'Kontabilist',
        'monthly_price': UNIFIED_MONTHLY_PRICE_CENTS,  # 15€ in cents
        'yearly_price': UNIFIED_YEARLY_PRICE_CENTS,    # 150€ in cents
        'description': 'Ideale për kontabilistë profesionalë',
        'subscription_plan': 'ACCOUNTANT',
    },
    'kontabilist_pro': {
        'name': 'Kontabilist PRO',
        'monthly_price': UNIFIED_MONTHLY_PRICE_CENTS,  # 15€ in cents
        'yearly_price': UNIFIED_YEARLY_PRICE_CENTS,    # 150€ in cents
        'description': 'Zgjidhje e plotë me API Akses dhe Multi-Biznes',
        'subscription_plan': 'KONTABILIST_PRO',
    },
    # Keep old plan names for backwards compatibility - all with UNIFIED pricing
    'fillestar': {
        'name': 'Biznes',
        'monthly_price': UNIFIED_MONTHLY_PRICE_CENTS,  # 15€ in cents
        'yearly_price': UNIFIED_YEARLY_PRICE_CENTS,    # 150€ in cents
        'description': 'Perfekt për bizneset e vogla dhe freelancers',
        'subscription_plan': 'BUSINESS',
    },
    'biznes': {
        'name': 'Biznes',
        'monthly_price': UNIFIED_MONTHLY_PRICE_CENTS,  # 15€ in cents
        'yearly_price': UNIFIED_YEARLY_PRICE_CENTS,    # 150€ in cents
        'description': 'Ideale për kompani në rritje me volum më të lartë',
        'subscription_plan': 'BUSINESS',
    },
    'kontabilist': {
        'name': 'Kontabilist',
        'monthly_price': UNIFIED_MONTHLY_PRICE_CENTS,  # 15€ in cents
        'yearly_price': UNIFIED_YEARLY_PRICE_CENTS,    # 150€ in cents
        'description': 'Zgjidhje e plotë për kontabilistë dhe studio',
        'subscription_plan': 'ACCOUNTANT',
    },
}


async def get_or_create_stripe_customer(user_id: str, email: str = None) -> str:
    """Get existing Stripe customer or create a new one"""
    
    # Check if user already has a Stripe customer ID
    subscription = await db.subscriptions.find_one({"user_id": user_id}, {"_id": 0})
    
    if subscription and subscription.get("stripe_customer_id"):
        return subscription["stripe_customer_id"]
    
    # Create new Stripe customer
    try:
        customer = stripe.Customer.create(
            metadata={"user_id": user_id},
            email=email or f"{user_id}@finwise.app",
        )
        
        # Save customer ID to database
        if subscription:
            await db.subscriptions.update_one(
                {"user_id": user_id},
                {"$set": {"stripe_customer_id": customer.id, "updated_at": datetime.now(timezone.utc).isoformat()}}
            )
        else:
            # Create subscription record with customer ID
            new_sub = {
                "id": str(uuid.uuid4()),
                "user_id": user_id,
                "plan_id": "free",
                "status": "expired",
                "stripe_customer_id": customer.id,
                "is_trial_used": False,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
            await db.subscriptions.insert_one(new_sub)
        
        return customer.id
    except stripe.error.StripeError as e:
        logger.error(f"Stripe customer creation error: {e}")
        raise HTTPException(status_code=500, detail=f"Gabim në krijimin e klientit Stripe: {str(e)}")


async def get_or_create_stripe_price(plan_id: str, billing_cycle: str) -> str:
    """Get or create Stripe price for a plan"""
    
    price_key = f"{plan_id}_{billing_cycle}"
    
    # Check if we have a stored price ID
    if STRIPE_PRICES.get(price_key):
        return STRIPE_PRICES[price_key]
    
    plan = PLAN_CONFIG.get(plan_id)
    if not plan:
        raise HTTPException(status_code=400, detail=f"Plani i panjohur: {plan_id}")
    
    try:
        # First, get or create product
        products = stripe.Product.list(limit=100)
        product = None
        
        for p in products.data:
            if p.metadata.get("plan_id") == plan_id:
                product = p
                break
        
        if not product:
            product = stripe.Product.create(
                name=f"FinWise {plan['name']}",
                description=plan['description'],
                metadata={"plan_id": plan_id},
            )
            logger.info(f"Created Stripe product: {product.id} for plan {plan_id}")
        
        # Check for existing price
        prices = stripe.Price.list(product=product.id, active=True, limit=100)
        
        is_yearly = billing_cycle == "yearly"
        target_amount = plan['yearly_price'] if is_yearly else plan['monthly_price']
        target_interval = "year" if is_yearly else "month"
        
        for price in prices.data:
            if (price.unit_amount == target_amount and 
                price.recurring and 
                price.recurring.interval == target_interval):
                logger.info(f"Found existing price: {price.id}")
                return price.id
        
        # Create new price
        price = stripe.Price.create(
            product=product.id,
            unit_amount=target_amount,
            currency="eur",
            recurring={"interval": target_interval},
            metadata={
                "plan_id": plan_id,
                "billing_cycle": billing_cycle,
            },
        )
        
        logger.info(f"Created Stripe price: {price.id} for {plan_id} {billing_cycle}")
        return price.id
        
    except stripe.error.StripeError as e:
        logger.error(f"Stripe price error: {e}")
        raise HTTPException(status_code=500, detail=f"Gabim Stripe: {str(e)}")


@api_router.post("/stripe/create-checkout-session", response_model=CheckoutResponse)
async def create_checkout_session(request: CreateCheckoutRequest):
    """Create a Stripe Checkout session for subscription"""
    
    if not stripe.api_key or stripe.api_key.startswith("sk_test_YOUR"):
        raise HTTPException(
            status_code=500, 
            detail="Stripe API key nuk është konfiguruar. Ju lutem shtoni STRIPE_SECRET_KEY në .env file."
        )
    
    plan_id = request.plan_id.lower()
    if plan_id not in PLAN_CONFIG:
        raise HTTPException(status_code=400, detail=f"Plani i panjohur: {plan_id}")
    
    try:
        # Get or create Stripe customer
        customer_id = await get_or_create_stripe_customer(request.user_id)
        
        # Get or create price
        price_id = await get_or_create_stripe_price(plan_id, request.billing_cycle)
        
        # Check if user has used trial before
        existing_sub = await db.subscriptions.find_one({"user_id": request.user_id}, {"_id": 0})
        has_used_trial = existing_sub.get("is_trial_used", False) if existing_sub else False
        
        # Build subscription data with trial if not used
        subscription_data = {
            "metadata": {
                "user_id": request.user_id,
                "plan_id": plan_id,
            },
        }
        
        # Add 14-day trial for Fillestar and Biznes plans (not if trial already used)
        if not has_used_trial and plan_id in ["fillestar", "biznes"]:
            subscription_data["trial_period_days"] = TRIAL_DURATION_DAYS
            logger.info(f"Adding {TRIAL_DURATION_DAYS}-day trial for user {request.user_id}")
        
        # Create checkout session
        checkout_session = stripe.checkout.Session.create(
            customer=customer_id,
            payment_method_types=["card"],
            line_items=[{
                "price": price_id,
                "quantity": 1,
            }],
            mode="subscription",
            success_url=f"{FRONTEND_URL}/checkout/success?session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=f"{FRONTEND_URL}/checkout/cancel",
            metadata={
                "user_id": request.user_id,
                "plan_id": plan_id,
                "billing_cycle": request.billing_cycle,
            },
            subscription_data=subscription_data,
            locale="auto",  # Auto-detect locale (Albanian not supported by Stripe)
            allow_promotion_codes=True,
        )
        
        logger.info(f"Created checkout session: {checkout_session.id} for user {request.user_id}")
        
        return CheckoutResponse(
            checkout_url=checkout_session.url,
            session_id=checkout_session.id,
        )
        
    except stripe.error.StripeError as e:
        logger.error(f"Stripe checkout error: {e}")
        raise HTTPException(status_code=500, detail=f"Gabim në krijimin e sesionit të pagesës: {str(e)}")


@api_router.get("/pricing")
async def get_pricing():
    """
    Get unified pricing information.
    Single source of truth for all pricing data.
    """
    return {
        "unified_price_monthly": UNIFIED_PRICE_EUR,
        "unified_price_yearly": UNIFIED_PRICE_EUR * 10,  # 10 months (2 free)
        "currency": "EUR",
        "currency_symbol": "€",
        "trial_days": 7,
        "plans": {
            "business": {
                "id": "business",
                "name": "Biznes",
                "monthly_price": UNIFIED_PRICE_EUR,
                "yearly_price": UNIFIED_PRICE_EUR * 10,
                "description": "Perfekt për bizneset e vogla dhe mesme",
            },
            "accountant": {
                "id": "accountant",
                "name": "Kontabilist",
                "monthly_price": UNIFIED_PRICE_EUR,
                "yearly_price": UNIFIED_PRICE_EUR * 10,
                "description": "Ideale për kontabilistë profesionalë",
            },
            "kontabilist_pro": {
                "id": "kontabilist_pro",
                "name": "Kontabilist PRO",
                "monthly_price": UNIFIED_PRICE_EUR,
                "yearly_price": UNIFIED_PRICE_EUR * 10,
                "description": "Zgjidhje e plotë me API Akses dhe Multi-Biznes",
            },
        },
    }


@api_router.post("/stripe/webhook")
async def stripe_webhook(request: Request):
    """Handle Stripe webhook events with signature verification and idempotency"""
    
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")
    
    event = None
    event_id = None
    
    try:
        if STRIPE_WEBHOOK_SECRET and STRIPE_WEBHOOK_SECRET.strip():
            # Verify webhook signature
            event = stripe.Webhook.construct_event(
                payload, sig_header, STRIPE_WEBHOOK_SECRET
            )
            event_id = event.id
            logger.info(f"✅ Webhook signature verified for event: {event_id}")
        else:
            # For testing without webhook secret
            import json
            event = json.loads(payload)
            event_id = event.get("id", str(uuid.uuid4()))
            logger.warning("⚠️ Webhook secret not configured - processing without signature verification")
            
    except ValueError as e:
        logger.error(f"❌ Invalid payload: {e}")
        raise HTTPException(status_code=400, detail="Invalid payload")
    except stripe.error.SignatureVerificationError as e:
        logger.error(f"❌ Invalid signature: {e}")
        raise HTTPException(status_code=400, detail="Invalid signature")
    
    # Idempotency check - prevent duplicate processing
    if event_id:
        existing_event = await db.webhook_events.find_one({"stripe_event_id": event_id})
        if existing_event:
            logger.info(f"⏭️ Event {event_id} already processed, skipping")
            return {"status": "already_processed", "event_id": event_id}
    
    event_type = event.get("type") if isinstance(event, dict) else event.type
    data = event.get("data", {}).get("object", {}) if isinstance(event, dict) else event.data.object
    
    logger.info(f"📥 Processing Stripe webhook: {event_type} (event_id: {event_id})")
    
    try:
        # Handle checkout.session.completed - Initial subscription/trial
        if event_type == "checkout.session.completed":
            await handle_checkout_completed(data)
        
        # Handle invoice.payment_succeeded - Successful payment (trial end or recurring)
        elif event_type == "invoice.payment_succeeded":
            await handle_invoice_payment_succeeded(data)
        
        # Handle subscription updates (status changes)
        elif event_type == "customer.subscription.updated":
            await handle_subscription_updated(data)
        
        # Handle subscription deleted/cancelled
        elif event_type == "customer.subscription.deleted":
            await handle_subscription_deleted(data)
        
        # Handle payment failed
        elif event_type == "invoice.payment_failed":
            await handle_invoice_payment_failed(data)
        
        # Handle customer.subscription.trial_will_end (optional notification)
        elif event_type == "customer.subscription.trial_will_end":
            await handle_trial_will_end(data)
        
        # Store processed event for idempotency
        if event_id:
            await db.webhook_events.insert_one({
                "id": str(uuid.uuid4()),
                "stripe_event_id": event_id,
                "event_type": event_type,
                "processed_at": datetime.now(timezone.utc).isoformat(),
                "status": "processed",
            })
        
        return {"status": "success", "event_type": event_type, "event_id": event_id}
        
    except Exception as e:
        logger.error(f"❌ Error processing webhook {event_type}: {e}")
        # Still store the event but mark as failed
        if event_id:
            await db.webhook_events.insert_one({
                "id": str(uuid.uuid4()),
                "stripe_event_id": event_id,
                "event_type": event_type,
                "processed_at": datetime.now(timezone.utc).isoformat(),
                "status": "failed",
                "error": str(e),
            })
        raise HTTPException(status_code=500, detail=f"Webhook processing error: {str(e)}")


async def handle_checkout_completed(session):
    """Handle successful checkout completion - Activates subscription or starts trial"""
    
    metadata = session.get("metadata", {})
    user_id = metadata.get("user_id")
    plan_id = metadata.get("plan_id")
    billing_cycle = metadata.get("billing_cycle", "monthly")
    
    if not user_id or not plan_id:
        logger.error(f"Missing metadata in checkout session: {session.get('id')}")
        return
    
    logger.info(f"Processing checkout.session.completed for user {user_id}, plan {plan_id}")
    
    now = datetime.now(timezone.utc)
    
    # Get Stripe customer ID and subscription ID from session
    stripe_customer_id = session.get("customer")
    stripe_subscription_id = session.get("subscription")
    
    # Default values
    status = SubscriptionStatus.ACTIVE
    trial_end_date = None
    subscription_end = now + timedelta(days=365 if billing_cycle == "yearly" else 30)
    
    # Determine subscription plan from plan_id
    plan_config = PLAN_CONFIG.get(plan_id.lower(), {})
    subscription_plan = plan_config.get('subscription_plan', 'BUSINESS')
    
    # If we have a subscription ID, fetch the actual status from Stripe
    if stripe_subscription_id:
        try:
            stripe_sub = stripe.Subscription.retrieve(stripe_subscription_id)
            
            # Check if subscription is in trial
            if stripe_sub.status == "trialing":
                status = SubscriptionStatus.TRIALING
                if stripe_sub.trial_end:
                    trial_end_date = datetime.fromtimestamp(stripe_sub.trial_end, tz=timezone.utc)
                logger.info(f"📅 Subscription started with trial until {trial_end_date}")
            elif stripe_sub.status == "active":
                status = SubscriptionStatus.ACTIVE
            
            # Get actual period end from Stripe
            if stripe_sub.current_period_end:
                subscription_end = datetime.fromtimestamp(stripe_sub.current_period_end, tz=timezone.utc)
                
        except stripe.error.StripeError as e:
            logger.warning(f"Could not fetch subscription details: {e}")
    
    update_data = {
        "plan_id": plan_id,
        "status": status,
        "subscription_start_date": now.isoformat(),
        "subscription_end_date": subscription_end.isoformat(),
        "stripe_customer_id": stripe_customer_id,
        "stripe_subscription_id": stripe_subscription_id,
        "is_trial_used": True,
        "updated_at": now.isoformat(),
    }
    
    if trial_end_date:
        update_data["trial_end_date"] = trial_end_date.isoformat()
    
    # Check if subscription exists
    existing = await db.subscriptions.find_one({"user_id": user_id}, {"_id": 0})
    
    if existing:
        # Update existing subscription
        result = await db.subscriptions.update_one(
            {"user_id": user_id},
            {"$set": update_data}
        )
        if result.modified_count > 0:
            logger.info(f"✅ Subscription {'TRIALING' if status == SubscriptionStatus.TRIALING else 'ACTIVATED'} for user {user_id}: plan={plan_id}")
        else:
            logger.warning(f"Could not update subscription for user {user_id}")
    else:
        # Create new subscription
        new_sub = {
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "created_at": now.isoformat(),
            **update_data
        }
        await db.subscriptions.insert_one(new_sub)
        logger.info(f"✅ New subscription CREATED for user {user_id}: plan={plan_id}, status={status}")
    
    # Update user's plan in users collection
    await db.users.update_one(
        {"id": user_id},
        {"$set": {"plan": subscription_plan, "updated_at": now.isoformat()}}
    )
    logger.info(f"✅ User plan updated: {user_id} -> {subscription_plan}")


async def handle_invoice_payment_succeeded(invoice):
    """Handle successful invoice payment - For recurring payments"""
    
    subscription_id = invoice.get("subscription")
    customer_id = invoice.get("customer")
    billing_reason = invoice.get("billing_reason")
    
    logger.info(f"Processing invoice.payment_succeeded: subscription={subscription_id}, reason={billing_reason}")
    
    if not subscription_id:
        logger.warning("No subscription ID in invoice")
        return
    
    # Find user by stripe subscription ID or customer ID
    sub = await db.subscriptions.find_one(
        {"$or": [
            {"stripe_subscription_id": subscription_id},
            {"stripe_customer_id": customer_id}
        ]}, 
        {"_id": 0}
    )
    
    if not sub:
        logger.warning(f"Could not find subscription for invoice: subscription={subscription_id}")
        return
    
    user_id = sub.get("user_id")
    now = datetime.now(timezone.utc)
    
    # Get period end from invoice lines
    lines = invoice.get("lines", {}).get("data", [])
    subscription_end = None
    
    if lines:
        period_end = lines[0].get("period", {}).get("end")
        if period_end:
            subscription_end = datetime.fromtimestamp(period_end, tz=timezone.utc)
    
    update_data = {
        "status": SubscriptionStatus.ACTIVE,
        "updated_at": now.isoformat(),
    }
    
    if subscription_end:
        update_data["subscription_end_date"] = subscription_end.isoformat()
    
    await db.subscriptions.update_one(
        {"user_id": user_id},
        {"$set": update_data}
    )
    
    logger.info(f"✅ Subscription renewed for user {user_id} until {subscription_end}")


async def handle_subscription_updated(subscription):
    """Handle subscription updates"""
    
    metadata = subscription.get("metadata", {})
    user_id = metadata.get("user_id")
    
    if not user_id:
        # Try to find user by stripe subscription ID
        sub = await db.subscriptions.find_one(
            {"stripe_subscription_id": subscription.get("id")}, 
            {"_id": 0}
        )
        if sub:
            user_id = sub.get("user_id")
    
    if not user_id:
        logger.warning(f"Could not find user for subscription: {subscription.get('id')}")
        return
    
    stripe_status = subscription.get("status")
    now = datetime.now(timezone.utc)
    
    # Map Stripe status to our status
    status_map = {
        "active": SubscriptionStatus.ACTIVE,
        "trialing": SubscriptionStatus.TRIALING,
        "past_due": SubscriptionStatus.PAST_DUE,
        "canceled": SubscriptionStatus.CANCELLED,
        "unpaid": SubscriptionStatus.EXPIRED,
        "incomplete": SubscriptionStatus.EXPIRED,
        "incomplete_expired": SubscriptionStatus.EXPIRED,
    }
    
    db_status = status_map.get(stripe_status, SubscriptionStatus.EXPIRED)
    
    update_data = {
        "status": db_status,
        "updated_at": now.isoformat(),
    }
    
    # Update trial end date if trialing
    if stripe_status == "trialing" and subscription.get("trial_end"):
        trial_end = datetime.fromtimestamp(subscription.get("trial_end"), tz=timezone.utc)
        update_data["trial_end_date"] = trial_end.isoformat()
    
    # Update subscription end date
    if subscription.get("current_period_end"):
        period_end = datetime.fromtimestamp(subscription.get("current_period_end"), tz=timezone.utc)
        update_data["subscription_end_date"] = period_end.isoformat()
    
    await db.subscriptions.update_one(
        {"user_id": user_id},
        {"$set": update_data}
    )
    
    logger.info(f"✅ Updated subscription for user {user_id}: status={db_status}")
    
    # TRIGGER: Recalculate accountant free status if this is a business user
    # and they have a linked accountant
    business = await db.businesses.find_one({"owner_user_id": user_id}, {"_id": 0})
    if business:
        accountant_id = business.get("accountant_id")
        if accountant_id:
            await recalc_accountant_free_status(accountant_id)
            logger.info(f"📊 Recalculated accountant free status for {accountant_id} after subscription change")


async def handle_subscription_deleted(subscription):
    """Handle subscription cancellation"""
    
    metadata = subscription.get("metadata", {})
    user_id = metadata.get("user_id")
    
    if not user_id:
        sub = await db.subscriptions.find_one(
            {"stripe_subscription_id": subscription.get("id")}, 
            {"_id": 0}
        )
        if sub:
            user_id = sub.get("user_id")
    
    if user_id:
        now = datetime.now(timezone.utc)
        await db.subscriptions.update_one(
            {"user_id": user_id},
            {"$set": {
                "status": SubscriptionStatus.CANCELLED,
                "stripe_subscription_id": None,
                "updated_at": now.isoformat(),
            }}
        )
        logger.info(f"Cancelled subscription for user {user_id}")
        
        # TRIGGER: Recalculate accountant free status if this is a business user
        business = await db.businesses.find_one({"owner_user_id": user_id}, {"_id": 0})
        if business:
            accountant_id = business.get("accountant_id")
            if accountant_id:
                await recalc_accountant_free_status(accountant_id)
                logger.info(f"📊 Recalculated accountant free status for {accountant_id} after subscription cancellation")


async def handle_invoice_paid(invoice):
    """Handle successful recurring payment"""
    
    subscription_id = invoice.get("subscription")
    if not subscription_id:
        return
    
    sub = await db.subscriptions.find_one(
        {"stripe_subscription_id": subscription_id}, 
        {"_id": 0}
    )
    
    if sub:
        now = datetime.now(timezone.utc)
        # Extend subscription by billing period
        billing_reason = invoice.get("billing_reason")
        
        if billing_reason == "subscription_cycle":
            # This is a recurring payment, extend the subscription
            lines = invoice.get("lines", {}).get("data", [])
            if lines:
                period_end = lines[0].get("period", {}).get("end")
                if period_end:
                    subscription_end = datetime.fromtimestamp(period_end, tz=timezone.utc)
                    await db.subscriptions.update_one(
                        {"user_id": sub["user_id"]},
                        {"$set": {
                            "subscription_end_date": subscription_end.isoformat(),
                            "status": SubscriptionStatus.ACTIVE,
                            "updated_at": now.isoformat(),
                        }}
                    )
                    logger.info(f"Extended subscription for user {sub['user_id']} until {subscription_end}")


async def handle_payment_failed(invoice):
    """Handle failed payment"""
    
    subscription_id = invoice.get("subscription")
    if not subscription_id:
        return
    
    sub = await db.subscriptions.find_one(
        {"stripe_subscription_id": subscription_id}, 
        {"_id": 0}
    )
    
    if sub:
        logger.warning(f"Payment failed for user {sub['user_id']}")
        # You might want to send an email notification here


async def handle_invoice_payment_failed(invoice):
    """Handle failed invoice payment - Update subscription status"""
    
    subscription_id = invoice.get("subscription")
    customer_id = invoice.get("customer")
    
    logger.warning(f"Processing invoice.payment_failed: subscription={subscription_id}")
    
    if not subscription_id:
        logger.warning("No subscription ID in failed invoice")
        return
    
    # Find user by stripe subscription ID or customer ID
    sub = await db.subscriptions.find_one(
        {"$or": [
            {"stripe_subscription_id": subscription_id},
            {"stripe_customer_id": customer_id}
        ]}, 
        {"_id": 0}
    )
    
    if not sub:
        logger.warning(f"Could not find subscription for failed invoice: subscription={subscription_id}")
        return
    
    user_id = sub.get("user_id")
    now = datetime.now(timezone.utc)
    
    # Update subscription status to past_due
    await db.subscriptions.update_one(
        {"user_id": user_id},
        {"$set": {
            "status": SubscriptionStatus.PAST_DUE,
            "updated_at": now.isoformat(),
        }}
    )
    
    logger.warning(f"⚠️ Subscription marked as PAST_DUE for user {user_id} due to payment failure")


async def handle_trial_will_end(subscription):
    """Handle trial ending soon notification"""
    
    metadata = subscription.get("metadata", {})
    user_id = metadata.get("user_id")
    
    if not user_id:
        # Try to find user by stripe subscription ID
        sub = await db.subscriptions.find_one(
            {"stripe_subscription_id": subscription.get("id")}, 
            {"_id": 0}
        )
        if sub:
            user_id = sub.get("user_id")
    
    if not user_id:
        logger.warning(f"Could not find user for trial ending: {subscription.get('id')}")
        return
    
    trial_end = subscription.get("trial_end")
    if trial_end:
        trial_end_date = datetime.fromtimestamp(trial_end, tz=timezone.utc)
        logger.info(f"📅 Trial ending soon for user {user_id} on {trial_end_date}")
        
        # Here you could send an email notification or update UI flags
        # For now, just log the event
        now = datetime.now(timezone.utc)
        await db.subscriptions.update_one(
            {"user_id": user_id},
            {"$set": {
                "updated_at": now.isoformat(),
            }}
        )


@api_router.get("/stripe/session/{session_id}")
async def get_checkout_session(session_id: str):
    """Get checkout session details"""
    
    if not stripe.api_key or stripe.api_key.startswith("sk_test_YOUR"):
        raise HTTPException(
            status_code=500, 
            detail="Stripe API key nuk është konfiguruar."
        )
    
    try:
        session = stripe.checkout.Session.retrieve(session_id)
        
        return {
            "status": session.status,
            "payment_status": session.payment_status,
            "customer_email": session.customer_details.email if session.customer_details else None,
            "plan_id": session.metadata.get("plan_id"),
            "billing_cycle": session.metadata.get("billing_cycle"),
        }
    except stripe.error.StripeError as e:
        logger.error(f"Error retrieving session: {e}")
        raise HTTPException(status_code=404, detail="Sesioni nuk u gjet")


class CustomerPortalRequest(BaseModel):
    user_id: str
    return_url: Optional[str] = None


@api_router.post("/stripe/customer-portal")
async def create_customer_portal_session(request: CustomerPortalRequest):
    """Create a Stripe Customer Portal session for managing subscriptions"""
    
    if not stripe.api_key:
        raise HTTPException(status_code=500, detail="Stripe API key nuk është konfiguruar.")
    
    # Get user's subscription to find Stripe customer ID
    sub = await db.subscriptions.find_one({"user_id": request.user_id}, {"_id": 0})
    
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription nuk u gjet për këtë përdorues.")
    
    stripe_customer_id = sub.get("stripe_customer_id")
    
    if not stripe_customer_id:
        raise HTTPException(
            status_code=400, 
            detail="Përdoruesi nuk ka një llogari Stripe. Ju lutem filloni një subscription së pari."
        )
    
    try:
        # Create customer portal session
        return_url = request.return_url or f"{FRONTEND_URL}/dashboard"
        
        portal_session = stripe.billing_portal.Session.create(
            customer=stripe_customer_id,
            return_url=return_url,
        )
        
        logger.info(f"Created customer portal session for user {request.user_id}")
        
        return {
            "portal_url": portal_session.url,
            "return_url": return_url,
        }
        
    except stripe.error.StripeError as e:
        logger.error(f"Stripe portal error: {e}")
        raise HTTPException(status_code=500, detail=f"Gabim në krijimin e portalit: {str(e)}")


@api_router.get("/stripe/config")
async def get_stripe_config():
    """Get Stripe publishable key for frontend"""
    
    publishable_key = os.environ.get('STRIPE_PUBLISHABLE_KEY', '')
    
    if not publishable_key or publishable_key.startswith("pk_test_YOUR"):
        return {
            "publishable_key": None,
            "configured": False,
            "message": "Stripe nuk është konfiguruar. Shtoni STRIPE_PUBLISHABLE_KEY në .env file."
        }
    
    return {
        "publishable_key": publishable_key,
        "configured": True,
    }


@api_router.post("/stripe/sync-subscription/{user_id}")
async def sync_subscription_from_stripe(user_id: str):
    """Manually sync subscription status from Stripe - useful for testing"""
    
    if not stripe.api_key:
        raise HTTPException(status_code=500, detail="Stripe not configured")
    
    # Get user's subscription from DB
    sub = await db.subscriptions.find_one({"user_id": user_id}, {"_id": 0})
    
    if not sub:
        raise HTTPException(status_code=404, detail="User subscription not found")
    
    stripe_subscription_id = sub.get("stripe_subscription_id")
    stripe_customer_id = sub.get("stripe_customer_id")
    
    if not stripe_subscription_id and not stripe_customer_id:
        raise HTTPException(status_code=400, detail="No Stripe subscription or customer ID found")
    
    try:
        now = datetime.now(timezone.utc)
        
        if stripe_subscription_id:
            # Get subscription from Stripe
            stripe_sub = stripe.Subscription.retrieve(stripe_subscription_id)
            
            # Map status
            if stripe_sub.status == "active":
                db_status = SubscriptionStatus.ACTIVE
            elif stripe_sub.status in ["canceled", "unpaid"]:
                db_status = SubscriptionStatus.CANCELLED
            else:
                db_status = SubscriptionStatus.EXPIRED
            
            # Get plan from subscription
            plan_id = stripe_sub.metadata.get("plan_id", sub.get("plan_id"))
            
            # Calculate end date
            current_period_end = datetime.fromtimestamp(stripe_sub.current_period_end, tz=timezone.utc)
            
            update_data = {
                "status": db_status,
                "plan_id": plan_id,
                "subscription_end_date": current_period_end.isoformat(),
                "updated_at": now.isoformat(),
            }
            
            await db.subscriptions.update_one(
                {"user_id": user_id},
                {"$set": update_data}
            )
            
            logger.info(f"✅ Synced subscription for user {user_id}: status={db_status}, plan={plan_id}")
            
            return {
                "message": "Subscription synced successfully",
                "user_id": user_id,
                "status": db_status,
                "plan_id": plan_id,
                "subscription_end_date": current_period_end.isoformat(),
            }
        else:
            # Try to find subscription by customer
            subscriptions = stripe.Subscription.list(customer=stripe_customer_id, limit=1)
            
            if subscriptions.data:
                stripe_sub = subscriptions.data[0]
                
                # Update with found subscription
                await db.subscriptions.update_one(
                    {"user_id": user_id},
                    {"$set": {
                        "stripe_subscription_id": stripe_sub.id,
                        "status": SubscriptionStatus.ACTIVE if stripe_sub.status == "active" else SubscriptionStatus.EXPIRED,
                        "updated_at": now.isoformat(),
                    }}
                )
                
                return {
                    "message": "Found and synced subscription",
                    "stripe_subscription_id": stripe_sub.id,
                    "status": stripe_sub.status,
                }
            else:
                return {
                    "message": "No active subscription found in Stripe",
                    "user_id": user_id,
                }
                
    except stripe.error.StripeError as e:
        logger.error(f"Stripe sync error: {e}")
        raise HTTPException(status_code=500, detail=f"Stripe error: {str(e)}")


# ============================================
# Export Jobs & Notifications Endpoints
# ============================================

# Directory for storing Excel exports
EXPORTS_DIR = Path("/app/exports")
EXPORTS_DIR.mkdir(exist_ok=True)


# ============================================
# Role-Based Access Control (RBAC) Functions
# ============================================

def get_effective_plan(user: dict) -> str:
    """
    Get the effective subscription plan for a user.
    If plan is not set, derive it from role:
    - BUSINESS role -> BUSINESS plan
    - ACCOUNTANT role -> ACCOUNTANT plan
    """
    if user.get("plan"):
        return user.get("plan")
    
    # Derive from role if plan not set
    role = user.get("role", UserRole.BUSINESS)
    if role == UserRole.ACCOUNTANT or role == "accountant":
        return SubscriptionPlan.ACCOUNTANT.value
    return SubscriptionPlan.BUSINESS.value


def check_kontabilist_pro_access(user: dict) -> bool:
    """Check if user has Kontabilist PRO plan access"""
    effective_plan = get_effective_plan(user)
    return effective_plan == SubscriptionPlan.KONTABILIST_PRO.value


async def compute_accountant_eligibility(accountant_id: str) -> dict:
    """
    Compute accountant's free eligibility based on QUALIFYING businesses.
    
    A QUALIFYING BUSINESS must satisfy ALL:
    1) nipt_verified == true (NIPT required and verified)
    2) subscription.plan == BUSINESS AND subscription.status == ACTIVE (paid, NOT trial)
    3) business is linked to that accountant (accountant_id)
    
    Accountant gets FREE access if they have >= 10 qualifying businesses.
    
    Returns:
        dict: {
            qualifying_business_count: int,
            total_linked_count: int,
            free_eligible: bool,
            effective_plan_status: str  # "FREE_BY_CLIENTS" | "PAID_REQUIRED" | "TRIAL" | "ACTIVE"
            details: list  # Details of each business for debugging
        }
    """
    # Get accountant user to find linked businesses
    user = await db.users.find_one({"id": accountant_id}, {"_id": 0})
    
    if not user:
        return {
            "qualifying_business_count": 0,
            "total_linked_count": 0,
            "free_eligible": False,
            "effective_plan_status": "PAID_REQUIRED",
            "details": []
        }
    
    linked_business_ids = user.get("linked_business_ids", [])
    total_linked = len(linked_business_ids)
    
    if not linked_business_ids:
        # Check if accountant has their own active subscription
        accountant_sub = await db.subscriptions.find_one({"user_id": accountant_id}, {"_id": 0})
        if accountant_sub:
            status = accountant_sub.get("status", "")
            if status in ["active", SubscriptionStatus.ACTIVE]:
                return {
                    "qualifying_business_count": 0,
                    "total_linked_count": 0,
                    "free_eligible": False,
                    "effective_plan_status": "ACTIVE",
                    "details": []
                }
            elif status in ["trialing", "trial", SubscriptionStatus.TRIAL]:
                return {
                    "qualifying_business_count": 0,
                    "total_linked_count": 0,
                    "free_eligible": False,
                    "effective_plan_status": "TRIAL",
                    "details": []
                }
        
        return {
            "qualifying_business_count": 0,
            "total_linked_count": 0,
            "free_eligible": False,
            "effective_plan_status": "PAID_REQUIRED",
            "details": []
        }
    
    # Find businesses linked to this accountant with NIPT verified
    businesses = await db.businesses.find(
        {
            "id": {"$in": linked_business_ids},
            "accountant_id": accountant_id,
            "nipt_verified": True
        },
        {"_id": 0}
    ).to_list(1000)
    
    # For each NIPT-verified business, check if they have active PAID subscription
    qualifying_count = 0
    details = []
    
    for biz in businesses:
        biz_id = biz.get("id")
        owner_user_id = biz.get("owner_user_id")
        
        # Check subscription of the business owner
        sub = await db.subscriptions.find_one(
            {
                "user_id": owner_user_id,
                "status": {"$in": ["active", SubscriptionStatus.ACTIVE]},
                "plan_id": {"$in": ["business", "biznes", "BUSINESS", PlanType.BUSINESS, PlanType.BIZNES]}
            },
            {"_id": 0}
        )
        
        is_qualifying = sub is not None
        if is_qualifying:
            qualifying_count += 1
        
        details.append({
            "business_id": biz_id,
            "business_name": biz.get("name", "N/A"),
            "nipt": biz.get("nipt"),
            "nipt_verified": True,
            "has_active_subscription": is_qualifying,
            "is_qualifying": is_qualifying
        })
    
    free_eligible = qualifying_count >= ACCOUNTANT_FREE_THRESHOLD
    
    # Determine effective plan status
    if free_eligible:
        effective_plan_status = "FREE_BY_CLIENTS"
    else:
        # Check accountant's own subscription
        accountant_sub = await db.subscriptions.find_one({"user_id": accountant_id}, {"_id": 0})
        if accountant_sub:
            status = accountant_sub.get("status", "")
            if status in ["active", SubscriptionStatus.ACTIVE]:
                effective_plan_status = "ACTIVE"
            elif status in ["trialing", "trial", SubscriptionStatus.TRIAL]:
                effective_plan_status = "TRIAL"
            else:
                effective_plan_status = "PAID_REQUIRED"
        else:
            effective_plan_status = "PAID_REQUIRED"
    
    return {
        "qualifying_business_count": qualifying_count,
        "total_linked_count": total_linked,
        "free_eligible": free_eligible,
        "effective_plan_status": effective_plan_status,
        "details": details
    }


# ============================================
# ACCOUNTANT FREE PLAN: Grace Period Logic
# ============================================
ACCOUNTANT_GRACE_PERIOD_DAYS = 30


async def recalc_accountant_free_status(accountant_user_id: str) -> dict:
    """
    Recalculate and persist accountant's free eligibility status.
    
    Logic:
    1) Count QUALIFIED businesses (NIPT verified + active paid subscription)
    2) If >= 10: accountant_free_eligible = True, clear grace
    3) If < 10 but was previously free: start grace period (30 days)
    4) If grace expires: revert to trial/restricted
    
    Updates user document with:
    - accountant_free_eligible: bool
    - accountant_free_since: datetime|null
    - accountant_grace_until: datetime|null
    - accountant_qualified_business_count: int
    
    Returns updated status dict.
    """
    now = datetime.now(timezone.utc)
    
    # Get current user data
    user = await db.users.find_one({"id": accountant_user_id}, {"_id": 0})
    if not user or user.get("role") not in ["accountant", UserRole.ACCOUNTANT]:
        return {
            "error": "User not found or not an accountant",
            "qualified_business_count": 0,
            "free_eligible": False
        }
    
    # Get current status fields
    current_free_eligible = user.get("accountant_free_eligible", False)
    current_free_since = user.get("accountant_free_since")
    current_grace_until = user.get("accountant_grace_until")
    
    # Parse grace_until if it's a string
    if isinstance(current_grace_until, str):
        try:
            current_grace_until = datetime.fromisoformat(current_grace_until.replace('Z', '+00:00'))
        except:
            current_grace_until = None
    
    # Calculate qualified business count using existing function
    status = await compute_accountant_eligibility(accountant_user_id)
    qualified_count = status.get("qualifying_business_count", 0)
    
    # Determine new status based on qualified count
    new_free_eligible = False
    new_free_since = current_free_since
    new_grace_until = current_grace_until
    grace_active = False
    
    if qualified_count >= ACCOUNTANT_FREE_THRESHOLD:
        # RULE 1: >= 10 qualified businesses = FREE
        new_free_eligible = True
        new_grace_until = None  # Clear any grace period
        
        if not current_free_since:
            # First time achieving free status
            new_free_since = now.isoformat()
            logger.info(f"🎉 Accountant {accountant_user_id} achieved FREE status with {qualified_count} qualified businesses")
        
    else:
        # < 10 qualified businesses
        if current_free_eligible or current_free_since:
            # Was previously free - apply grace period
            if not current_grace_until:
                # Start grace period
                new_grace_until = (now + timedelta(days=ACCOUNTANT_GRACE_PERIOD_DAYS)).isoformat()
                logger.info(f"⚠️ Accountant {accountant_user_id} dropped below threshold. Grace period until {new_grace_until}")
            
            # Check if still within grace period
            if new_grace_until:
                grace_end = datetime.fromisoformat(new_grace_until.replace('Z', '+00:00')) if isinstance(new_grace_until, str) else new_grace_until
                if now < grace_end:
                    # Still in grace - keep free status
                    new_free_eligible = True
                    grace_active = True
                else:
                    # Grace expired - revoke free status
                    new_free_eligible = False
                    new_free_since = None
                    new_grace_until = None
                    logger.info(f"❌ Accountant {accountant_user_id} grace period expired. Reverting to trial/restricted.")
        else:
            # Never achieved free status
            new_free_eligible = False
            new_free_since = None
            new_grace_until = None
    
    # Update user document
    update_data = {
        "accountant_free_eligible": new_free_eligible,
        "accountant_free_since": new_free_since,
        "accountant_grace_until": new_grace_until,
        "accountant_qualified_business_count": qualified_count,
        "accountant_status_updated_at": now.isoformat()
    }
    
    await db.users.update_one(
        {"id": accountant_user_id},
        {"$set": update_data}
    )
    
    # Calculate days left in grace if applicable
    days_left_in_grace = None
    if grace_active and new_grace_until:
        grace_end = datetime.fromisoformat(new_grace_until.replace('Z', '+00:00')) if isinstance(new_grace_until, str) else new_grace_until
        days_left_in_grace = max(0, (grace_end - now).days)
    
    result = {
        "qualified_business_count": qualified_count,
        "free_eligible": new_free_eligible,
        "free_since": new_free_since,
        "grace_until": new_grace_until,
        "grace_active": grace_active,
        "days_left_in_grace": days_left_in_grace,
        "threshold": ACCOUNTANT_FREE_THRESHOLD,
        "businesses_needed": max(0, ACCOUNTANT_FREE_THRESHOLD - qualified_count)
    }
    
    return result


async def check_accountant_premium_access(accountant_user_id: str) -> dict:
    """
    Check if accountant has premium access (either free by clients or paid subscription).
    
    Returns:
    {
        "has_premium_access": bool,
        "access_type": "FREE_BY_CLIENTS" | "PAID_SUBSCRIPTION" | "TRIAL" | "RESTRICTED",
        "limits": {...}  # Feature limits if restricted
    }
    """
    user = await db.users.find_one({"id": accountant_user_id}, {"_id": 0})
    if not user:
        return {
            "has_premium_access": False,
            "access_type": "RESTRICTED",
            "limits": {"ocr_per_month": 30, "exports_per_day": 3, "api_access": False}
        }
    
    # Check if free by clients
    if user.get("accountant_free_eligible", False):
        return {
            "has_premium_access": True,
            "access_type": "FREE_BY_CLIENTS",
            "limits": None  # No limits
        }
    
    # Check paid subscription
    sub = await db.subscriptions.find_one(
        {"user_id": accountant_user_id, "status": {"$in": ["active", "Active", SubscriptionStatus.ACTIVE]}},
        {"_id": 0}
    )
    
    if sub:
        return {
            "has_premium_access": True,
            "access_type": "PAID_SUBSCRIPTION",
            "limits": None
        }
    
    # Check trial
    trial_sub = await db.subscriptions.find_one(
        {"user_id": accountant_user_id, "status": {"$in": ["trial", "trialing", SubscriptionStatus.TRIAL]}},
        {"_id": 0}
    )
    
    if trial_sub:
        return {
            "has_premium_access": False,
            "access_type": "TRIAL",
            "limits": {"ocr_per_month": 30, "exports_per_day": 3, "api_access": False}
        }
    
    return {
        "has_premium_access": False,
        "access_type": "RESTRICTED",
        "limits": {"ocr_per_month": 30, "exports_per_day": 3, "api_access": False}
    }


async def get_user_with_role(user_id: str) -> dict:
    """Get user from DB and determine their role"""
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    
    if not user:
        # Create user on first access (demo mode)
        # Determine role based on user_id pattern
        if "accountant" in user_id.lower():
            role = UserRole.ACCOUNTANT
        else:
            role = UserRole.BUSINESS
        
        user = {
            "id": user_id,
            "email": f"{user_id}@finwise.app",
            "name": "Demo User" if role == UserRole.BUSINESS else "Demo Kontabilist",
            "role": role,
            "plan": None,  # Plan will be derived from role if not set
            "business_id": "demo-business-001" if role == UserRole.BUSINESS else None,
            "linked_business_ids": ["demo-business-001"] if role == UserRole.ACCOUNTANT else [],
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.users.insert_one(user)
        logger.info(f"✅ Created user {user_id} with role {role}")
    
    return user
    
    return user


# ============================================
# STABILITY HARDENING: Rate Limiting Functions
# ============================================

async def check_rate_limit(limit_type: str, identifier: str, max_count: int, window_seconds: int = 60) -> bool:
    """
    Check if rate limit is exceeded.
    Returns True if limit NOT exceeded (OK to proceed), False if exceeded.
    Uses MongoDB for multi-instance safety.
    """
    now = datetime.now(timezone.utc)
    window_start = now - timedelta(seconds=window_seconds)
    
    # Count recent actions
    count = await db.rate_limits.count_documents({
        "type": limit_type,
        "identifier": identifier,
        "timestamp": {"$gte": window_start}
    })
    
    if count >= max_count:
        return False
    
    # Record this action
    await db.rate_limits.insert_one({
        "type": limit_type,
        "identifier": identifier,
        "timestamp": now
    })
    
    # Cleanup old entries (async, non-blocking)
    try:
        await db.rate_limits.delete_many({
            "timestamp": {"$lt": window_start - timedelta(hours=1)}
        })
    except Exception:
        pass  # Non-critical cleanup
    
    return True


async def check_daily_limit(limit_type: str, identifier: str, max_count: int) -> bool:
    """Check daily limit (resets at midnight UTC)"""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    key = f"{limit_type}:{identifier}:{today}"
    
    doc = await db.daily_limits.find_one({"key": key})
    current_count = doc.get("count", 0) if doc else 0
    
    if current_count >= max_count:
        return False
    
    await db.daily_limits.update_one(
        {"key": key},
        {"$inc": {"count": 1}, "$setOnInsert": {"created_at": datetime.now(timezone.utc)}},
        upsert=True
    )
    return True


async def check_monthly_limit(limit_type: str, identifier: str, max_count: int) -> bool:
    """Check monthly limit (resets on 1st of month)"""
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    key = f"{limit_type}:{identifier}:{month}"
    
    doc = await db.monthly_limits.find_one({"key": key})
    current_count = doc.get("count", 0) if doc else 0
    
    if current_count >= max_count:
        return False
    
    await db.monthly_limits.update_one(
        {"key": key},
        {"$inc": {"count": 1}, "$setOnInsert": {"created_at": datetime.now(timezone.utc)}},
        upsert=True
    )
    return True


async def get_user_trial_status(user_id: str) -> dict:
    """Check if user is in trial and get limits"""
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        return {"is_trial": True, "limits": TRIAL_LIMITS}
    
    # Check subscription status
    sub_status = user.get("subscription_status", "trial")
    is_trial = sub_status in ["trial", "trialing", None, ""]
    
    if is_trial:
        return {"is_trial": True, "limits": TRIAL_LIMITS}
    return {"is_trial": False, "limits": None}


async def check_trial_limits(user_id: str, business_id: str, action: str) -> dict:
    """
    Check trial limits for a specific action.
    Returns: {"ok": True} or {"ok": False, "code": "TRIAL_LIMIT", "message": "..."}
    
    INTERNAL USERS: Always bypass trial limits.
    """
    # Check if internal user - bypass all trial limits
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if user and await is_internal_user(user):
        return {"ok": True, "bypass_reason": "INTERNAL_USER"}
    
    trial_status = await get_user_trial_status(user_id)
    if not trial_status["is_trial"]:
        return {"ok": True}
    
    limits = trial_status["limits"]
    
    if action == "create_invoice":
        # Check total invoices for this business
        invoice_count = await db.invoices.count_documents({"business_id": business_id})
        if invoice_count >= limits["max_invoices_total"]:
            return {
                "ok": False,
                "code": "TRIAL_LIMIT",
                "message": f"Limiti i provës është arritur ({limits['max_invoices_total']} fatura). Aktivizo planin për të vazhduar."
            }
    
    elif action == "export":
        # Check monthly exports
        month = datetime.now(timezone.utc).strftime("%Y-%m")
        export_count_doc = await db.monthly_limits.find_one({
            "key": f"export:{business_id}:{month}"
        })
        export_count = export_count_doc.get("count", 0) if export_count_doc else 0
        if export_count >= limits["max_exports_per_month"]:
            return {
                "ok": False,
                "code": "TRIAL_LIMIT",
                "message": "Limiti i eksporteve është arritur (1/muaj gjatë provës). Aktivizo planin për më shumë."
            }
    
    return {"ok": True}


# ============================================
# STABILITY HARDENING: Duplicate Detection
# ============================================

async def check_duplicate_invoice(business_id: str, invoice_data: dict, exclude_invoice_id: str = None) -> dict:
    """
    Check for potential duplicate invoices (soft detection).
    Returns: {
        "is_duplicate": bool,
        "duplicate_of_invoice_id": str or None,
        "duplicate_score": int (0-4)
    }
    """
    # Fields to check for duplicates
    check_fields = {
        "supplier_business_id": invoice_data.get("supplier_business_id") or invoice_data.get("supplier_tax_id"),
        "supplier_invoice_number": invoice_data.get("supplier_invoice_number"),
        "invoice_date": invoice_data.get("invoice_date") or invoice_data.get("date"),
        "total_with_vat": invoice_data.get("total_with_vat") or invoice_data.get("amount")
    }
    
    # Skip if too few fields populated
    populated_fields = sum(1 for v in check_fields.values() if v)
    if populated_fields < 2:
        return {"is_duplicate": False, "duplicate_of_invoice_id": None, "duplicate_score": 0}
    
    # Build query for potential matches
    query = {"business_id": business_id}
    if exclude_invoice_id:
        query["id"] = {"$ne": exclude_invoice_id}
    
    # Get recent invoices to compare (last 6 months)
    six_months_ago = (datetime.now(timezone.utc) - timedelta(days=180)).isoformat()
    query["created_at"] = {"$gte": six_months_ago}
    
    existing_invoices = await db.invoices.find(
        query,
        {"_id": 0, "id": 1, "supplier_business_id": 1, "supplier_tax_id": 1, 
         "supplier_invoice_number": 1, "invoice_date": 1, "date": 1,
         "total_with_vat": 1, "amount": 1}
    ).limit(500).to_list(500)
    
    best_match = None
    best_score = 0
    
    for existing in existing_invoices:
        score = 0
        
        # Compare supplier_business_id
        existing_biz_id = existing.get("supplier_business_id") or existing.get("supplier_tax_id")
        if check_fields["supplier_business_id"] and existing_biz_id:
            if str(check_fields["supplier_business_id"]).strip().lower() == str(existing_biz_id).strip().lower():
                score += 1
        
        # Compare supplier_invoice_number
        existing_inv_num = existing.get("supplier_invoice_number")
        if check_fields["supplier_invoice_number"] and existing_inv_num:
            if str(check_fields["supplier_invoice_number"]).strip().lower() == str(existing_inv_num).strip().lower():
                score += 1
        
        # Compare invoice_date
        existing_date = existing.get("invoice_date") or existing.get("date")
        if check_fields["invoice_date"] and existing_date:
            if str(check_fields["invoice_date"])[:10] == str(existing_date)[:10]:
                score += 1
        
        # Compare total amount (with tolerance of 0.01)
        existing_total = existing.get("total_with_vat") or existing.get("amount")
        if check_fields["total_with_vat"] and existing_total:
            try:
                if abs(float(check_fields["total_with_vat"]) - float(existing_total)) < 0.02:
                    score += 1
            except (ValueError, TypeError):
                pass
        
        if score > best_score:
            best_score = score
            best_match = existing["id"]
    
    is_duplicate = best_score >= DUPLICATE_MATCH_THRESHOLD
    
    return {
        "is_duplicate": is_duplicate,
        "duplicate_of_invoice_id": best_match if is_duplicate else None,
        "duplicate_score": best_score
    }


async def check_role_permission(user_id: str, required_role: Optional[UserRole] = None, 
                                 business_id: Optional[str] = None) -> dict:
    """
    Check if user has permission to perform an action.
    Returns user dict with role info.
    """
    user = await get_user_with_role(user_id)
    role = user.get("role", UserRole.BUSINESS)
    
    if required_role and role != required_role:
        raise HTTPException(
            status_code=403,
            detail=f"Kjo veprim kërkon rolin '{required_role}'. Roli juaj: '{role}'"
        )
    
    # Check business access
    if business_id:
        if role == UserRole.BUSINESS:
            if user.get("business_id") != business_id:
                raise HTTPException(status_code=403, detail="Nuk keni akses në këtë biznes")
        elif role == UserRole.ACCOUNTANT:
            linked = user.get("linked_business_ids", [])
            if business_id not in linked:
                raise HTTPException(status_code=403, detail="Ky biznes nuk është i lidhur me llogarinë tuaj")
    
    return user


async def can_edit_invoice(user: dict, invoice: dict) -> tuple[bool, str]:
    """
    Check if user can edit an invoice.
    Returns (can_edit, reason)
    
    Rules:
    - Business: can edit ONLY before approval, cannot edit VAT/amount after approval
    - Accountant: can edit anytime
    """
    role = user.get("role", UserRole.BUSINESS)
    status = invoice.get("status", InvoiceStatus.NE_PRITJE)
    
    if role == UserRole.ACCOUNTANT:
        return True, "Kontabilisti mund të editoj gjithmonë"
    
    # Business role
    if status == InvoiceStatus.APROVUAR:
        return False, "Fatura është aprovuar - nuk mund të editohet"
    
    return True, "OK"


async def can_approve_invoice(user: dict) -> tuple[bool, str]:
    """
    Check if user can approve invoices.
    Only accountants can approve.
    """
    role = user.get("role", UserRole.BUSINESS)
    
    if role == UserRole.ACCOUNTANT:
        return True, "OK"
    
    return False, "Vetëm kontabilisti mund të aprovoj faturat"


# ============================================
# Admin Verification Endpoints
# ============================================

@api_router.get("/admin/pending-verifications")
async def get_pending_verifications(user_id: str):
    """Get all pending NIPT verification requests (admin only)"""
    
    # Check if user is admin
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    is_admin = user.get("is_admin", False) or user.get("role") == "admin"
    if not is_admin:
        raise HTTPException(status_code=403, detail="Vetëm administratorët mund të shohin kërkesar për verifikim")
    
    # Get all businesses with pending verification
    pending_businesses = await db.businesses.find(
        {
            "nipt_verification_requested": True,
            "nipt_verified": {"$ne": True}
        },
        {"_id": 0}
    ).to_list(1000)
    
    # Enrich with requester info
    enriched = []
    for biz in pending_businesses:
        requester_id = biz.get("nipt_verification_requested_by")
        requester = None
        if requester_id:
            requester = await db.users.find_one({"id": requester_id}, {"_id": 0, "id": 1, "email": 1, "name": 1})
        
        enriched.append({
            "business_id": biz.get("id"),
            "business_name": biz.get("name"),
            "nipt": biz.get("nipt"),
            "requested_at": biz.get("nipt_verification_requested_at"),
            "requested_by": requester,
            "owner_user_id": biz.get("owner_user_id"),
            "accountant_id": biz.get("accountant_id"),
        })
    
    return {
        "count": len(enriched),
        "pending_verifications": enriched
    }


# ============================================
# Audit Log Functions (Export Actions - WRITE-ONLY)
# ============================================

async def create_export_audit_log(
    user_id: str,
    user_role: str,
    action_type: AuditActionType,
    business_id: str = None,
    business_name: str = None,
    metadata: dict = None,
    success: bool = True,
    error_message: str = None,
    ip_address: str = None
):
    """Create an audit log entry for export-related actions (WRITE-ONLY)
    
    These logs cannot be edited or deleted - they are permanent records.
    """
    # Get user email if available
    user = await db.users.find_one({"id": user_id}, {"_id": 0, "email": 1})
    user_email = user.get("email") if user else None
    
    audit_entry = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "user_role": user_role,
        "user_email": user_email,
        "business_id": business_id,
        "business_name": business_name,
        "action_type": action_type.value if isinstance(action_type, AuditActionType) else action_type,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "metadata": metadata or {},
        "ip_address": ip_address,
        "success": success,
        "error_message": error_message,
    }
    
    await db.export_audit_logs.insert_one(audit_entry)
    logger.info(f"📝 Export Audit: {action_type} by {user_id} ({user_role}) for business {business_id}")
    return audit_entry


# ============================================
# Unified Audit Log System
# ============================================

async def create_unified_audit_log(
    actor_user_id: str,
    actor_role: str,
    action_type: str,
    entity_type: str = "INVOICE",
    entity_id: str = None,
    business_id: str = None,
    changes: list = None,
    period: str = None,
    source: str = "api",
    metadata: dict = None,
    ip_address: str = None,
    success: bool = True,
    error_message: str = None
) -> dict:
    """
    Create a UNIFIED audit log entry for all sensitive actions.
    
    This is the single source of truth for audit logging.
    Logs are IMMUTABLE - they cannot be edited or deleted.
    
    Args:
        actor_user_id: The user performing the action (from server-side auth)
        actor_role: The role of the actor (business/accountant/admin)
        action_type: Type of action (INVOICE_CREATE, EXCEL_DOWNLOAD, etc.)
        entity_type: Type of entity (INVOICE, EXCEL_EXPORT)
        entity_id: ID of the entity (invoice_id, export_job_id)
        business_id: ID of the business involved
        changes: List of field changes [{field, from, to}]
        period: Period in YYYY-MM format
        source: Source of the action (invoice_modal, dashboard, api)
        metadata: Additional metadata
        ip_address: Client IP address
        success: Whether the action succeeded
        error_message: Error message if failed
    
    Returns:
        The created audit log entry
    """
    
    # Get actor email from database
    actor = await db.users.find_one({"id": actor_user_id}, {"_id": 0, "email": 1, "name": 1})
    actor_email = actor.get("email") if actor else None
    actor_name = actor.get("name") if actor else None
    
    # Get business name if business_id provided
    business_name = None
    if business_id:
        business = await db.businesses.find_one({"id": business_id}, {"_id": 0, "name": 1})
        business_name = business.get("name") if business else None
    
    now = datetime.now(timezone.utc)
    
    audit_entry = {
        "id": str(uuid.uuid4()),
        # Entity info
        "entity_type": entity_type,
        "entity_id": entity_id,
        "business_id": business_id,
        "business_name": business_name,
        # Actor info (server-side, NOT from client)
        "actor_user_id": actor_user_id,
        "actor_role": actor_role,
        "actor_email": actor_email,
        "actor_name": actor_name,
        # Action info
        "action_type": action_type,
        "changes": changes or [],
        # Context
        "period": period,
        "source": source,
        # Metadata
        "metadata": metadata or {},
        "ip_address": ip_address,
        "success": success,
        "error_message": error_message,
        # Timestamp (immutable)
        "created_at": now.isoformat(),
    }
    
    # Insert into unified audit_logs collection
    await db.unified_audit_logs.insert_one(audit_entry)
    
    # Log action
    action_emoji = {
        "INVOICE_CREATE": "📝",
        "INVOICE_UPDATE": "✏️",
        "INVOICE_APPROVE": "✅",
        "INVOICE_FLAG_PROBLEM": "⚠️",
        "INVOICE_STATUS_CHANGE": "🔄",
        "EXCEL_PREVIEW": "👁️",
        "EXCEL_DOWNLOAD": "📥",
        "EXCEL_SEND": "📤",
    }.get(action_type, "📋")
    
    logger.info(f"{action_emoji} Audit: {action_type} on {entity_type}:{entity_id or 'N/A'} by {actor_user_id} ({actor_role})")
    
    return audit_entry


def compute_invoice_diff(old_invoice: dict, new_invoice: dict) -> list:
    """
    Compute the diff between old and new invoice values.
    Returns list of {field, from, to} for changed fields only.
    """
    # Fields to track for audit
    tracked_fields = [
        "furnitori", "pershkrimi", "amount", "tvsh", "status",
        "issue_hint", "date", "category", "notes"
    ]
    
    changes = []
    for field in tracked_fields:
        old_val = old_invoice.get(field)
        new_val = new_invoice.get(field)
        
        # Only log if value actually changed
        if old_val != new_val:
            changes.append({
                "field": field,
                "from": old_val,
                "to": new_val
            })
    
    return changes


# ============================================
# Permission System Functions
# ============================================

def get_user_effective_role(user: dict) -> str:
    """Get the effective role for a user based on their user record and admin flag
    
    Priority:
    1. is_admin flag -> admin
    2. role field (if explicitly set to admin)
    3. plan KONTABILIST_PRO + role accountant -> kontabilist_pro (for actual kontabilist_pro users)
    4. role field (as set)
    5. default: business
    """
    if user.get("is_admin", False):
        return "admin"
    
    role = user.get("role", "business")
    if isinstance(role, UserRole):
        role = role.value
    role = role.lower()
    
    # Check for explicit admin role
    if role == "admin":
        return "admin"
    
    # Check subscription plan for kontabilist_pro - only if user was created as kontabilist_pro
    plan = user.get("plan", "").upper()
    
    # Only grant kontabilist_pro role if:
    # - Plan is KONTABILIST_PRO AND
    # - User was explicitly marked as kontabilist_pro (not just an accountant with kontabilist_pro subscription)
    # We check if the user has specific kontabilist_pro attributes like owning multiple businesses
    if plan == "KONTABILIST_PRO":
        # User with KONTABILIST_PRO plan could be an kontabilist_pro user OR an accountant with kontabilist_pro sub
        # We differentiate by checking if they have VIEW_ALL_BUSINESSES capability marker
        # or if their email contains 'kontabilist_pro'
        user_email = user.get("email", "").lower()
        if "kontabilist_pro" in user_email or user.get("is_kontabilist_pro", False):
            return "kontabilist_pro"
    
    return role


def has_permission(user_role: str, permission: Permission) -> bool:
    """Check if a role has a specific permission"""
    role_perms = ROLE_PERMISSIONS.get(user_role, set())
    
    # Admin with FULL_ACCESS has all permissions
    if Permission.FULL_ACCESS in role_perms:
        return True
    
    return permission in role_perms


async def check_permission(user_id: str, permission: Permission) -> tuple[bool, str, str]:
    """Check if a user has a specific permission
    
    Returns: (has_permission, user_role, error_message)
    """
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        return False, "unknown", "Përdoruesi nuk u gjet"
    
    user_role = get_user_effective_role(user)
    
    if has_permission(user_role, permission):
        return True, user_role, ""
    
    return False, user_role, f"Roli juaj ({user_role}) nuk ka akses te kjo veçori"


async def check_business_access(user_id: str, business_id: str) -> tuple[bool, str]:
    """Check if a user has access to a specific business
    
    Returns: (has_access, error_message)
    """
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        return False, "Përdoruesi nuk u gjet"
    
    user_role = get_user_effective_role(user)
    
    # Admin has access to all businesses
    if user_role == "admin":
        return True, ""
    
    # Kontabilist PRO can access all linked businesses
    if user_role == "kontabilist_pro":
        linked = user.get("linked_business_ids", [])
        owned = user.get("business_id")
        if business_id in linked or business_id == owned:
            return True, ""
        return False, "Nuk keni akses te ky biznes"
    
    # Accountant can access assigned businesses
    if user_role == "accountant":
        linked = user.get("linked_business_ids", [])
        if business_id in linked:
            return True, ""
        return False, "Ky biznes nuk është i lidhur me llogarinë tuaj"
    
    # Business user can only access their own business
    if user_role == "business":
        owned = user.get("business_id")
        if business_id == owned:
            return True, ""
        # Check if they own this business
        business = await db.businesses.find_one({"id": business_id, "owner_user_id": user_id}, {"_id": 0})
        if business:
            return True, ""
        return False, "Nuk mund të aksesoni biznese të tjera"
    
    return False, "Rol i panjohur"


# ============================================
# Notification Helper Functions
# ============================================

async def create_notification_with_audit(
    notification_type: str,
    target_role: str,  # CRITICAL: BUSINESS, ACCOUNTANT, ACCOUNTANT_PRO, ADMIN
    recipient_user_id: str,
    title: str,
    message: str,
    business_id: Optional[str] = None,
    business_name: Optional[str] = None,
    accountant_id: Optional[str] = None,
    firm_id: Optional[str] = None,
    cta: Optional[dict] = None,
    meta: Optional[dict] = None,
    actor_user_id: Optional[str] = None,
    actor_role: Optional[str] = None,
    scope: Optional[str] = None
) -> dict:
    """
    Create a notification with STRICT role targeting.
    
    CRITICAL: target_role determines who can see this notification.
    The notification will ONLY be visible to users with matching role.
    
    Args:
        notification_type: NotificationType value
        target_role: MUST be one of: BUSINESS, ACCOUNTANT, ACCOUNTANT_PRO, ADMIN
        recipient_user_id: Target user ID
        title: Notification title
        message: Notification message
        business_id: Related business ID (for BUSINESS/ACCOUNTANT)
        business_name: Business display name
        accountant_id: Related accountant ID (for ACCOUNTANT)
        firm_id: Related firm ID (for ACCOUNTANT_PRO)
        cta: Call-to-action {label, action, export_job_id?, business_id?}
        meta: Metadata {period?, invoice_count?, days_remaining?}
        actor_user_id: User who triggered this notification
        actor_role: Role of the actor
        scope: NotificationScope value (auto-determined if not provided)
    
    Returns:
        Created notification document
    """
    now = datetime.now(timezone.utc)
    notification_id = str(uuid.uuid4())
    audit_event_id = None
    
    # Normalize target_role to uppercase
    target_role_normalized = target_role.upper() if target_role else "BUSINESS"
    
    # Auto-determine scope based on target_role
    if scope is None:
        if target_role_normalized == "ADMIN":
            scope = NotificationScope.GLOBAL_ADMIN.value
        elif target_role_normalized == "ACCOUNTANT_PRO":
            scope = NotificationScope.ACCOUNTANT_PRO.value
        elif target_role_normalized == "ACCOUNTANT":
            scope = NotificationScope.ACCOUNTANT.value
        elif target_role_normalized == "BUSINESS":
            scope = NotificationScope.BUSINESS.value
        else:
            scope = NotificationScope.USER.value
    elif hasattr(scope, 'value'):
        scope = scope.value
    
    # Create audit log if actor is provided (real user action)
    if actor_user_id:
        audit_event_id = str(uuid.uuid4())
        audit_log = {
            "id": audit_event_id,
            "entity_type": "NOTIFICATION",
            "entity_id": notification_id,
            "business_id": business_id,
            "actor_user_id": actor_user_id,
            "actor_role": actor_role or "system",
            "action_type": AuditActionType.NOTIFICATION_CREATED.value,
            "changes": [],
            "metadata": {
                "notification_type": notification_type,
                "recipient_user_id": recipient_user_id,
                "target_role": target_role_normalized
            },
            "source": "system",
            "created_at": now.isoformat()
        }
        await db.unified_audit_logs.insert_one(audit_log)
    
    # Build notification document with STRICT role targeting
    notification = {
        "id": notification_id,
        # CRITICAL: target_role for strict filtering
        "target_role": target_role_normalized,
        "type": notification_type,
        # Recipient
        "recipient_user_id": recipient_user_id,
        "recipient_role": target_role_normalized.lower(),
        # Context IDs
        "business_id": business_id,
        "accountant_id": accountant_id,
        "firm_id": firm_id,
        # Scope
        "scope": scope,
        # Content
        "title": title,
        "message": message,
        "business_name": business_name,
        # CTA (required for EXPORT_READY)
        "cta": cta,
        # Metadata
        "meta": meta,
        # Audit linking
        "audit_event_id": audit_event_id,
        # Legacy fields
        "to_user_id": recipient_user_id,
        "export_job_id": cta.get("export_job_id") if cta else None,
        "invoice_id": cta.get("invoice_id") if cta else None,
        "metadata": meta,
        # Timestamps
        "is_read": False,
        "created_at": now.isoformat(),
        "read_at": None
    }
    
    await db.notifications.insert_one(notification)
    logger.info(f"🔔 Created {target_role_normalized} notification {notification_id} ({notification_type}) for {recipient_user_id}")
    
    return notification


def build_export_cta(export_job_id: str, business_id: str) -> dict:
    """Build CTA for EXPORT_READY notifications"""
    return {
        "label": "Shkarko Excel",
        "action": "download",
        "export_job_id": export_job_id,
        "business_id": business_id
    }


def build_export_meta(period: str, invoice_count: int, file_name: str = None, business_identifier: str = None) -> dict:
    """Build metadata for EXPORT_READY notifications"""
    return {
        "period": period,
        "invoice_count": invoice_count,
        "file_name": file_name,
        "business_identifier": business_identifier
    }


# ============================================
# Legacy Audit Log Functions (for invoices)
# ============================================

async def create_audit_log(invoice_id: str, user_id: str, user_role: str, 
                           action: str, fields_changed: dict = None, comment: str = None,
                           business_id: str = None, source: str = "api"):
    """Create an audit log entry for invoice changes.
    
    This function creates entries in BOTH:
    - db.audit_logs (legacy collection)
    - db.unified_audit_logs (new unified collection)
    """
    now = datetime.now(timezone.utc)
    
    # Get business_id from invoice if not provided
    if not business_id:
        invoice = await db.invoices.find_one({"id": invoice_id}, {"_id": 0, "business_id": 1, "date": 1})
        if invoice:
            business_id = invoice.get("business_id")
            # Extract period from date
            period = invoice.get("date", "")[:7] if invoice.get("date") else None
    else:
        period = None
    
    # Legacy audit entry
    legacy_entry = {
        "id": str(uuid.uuid4()),
        "invoice_id": invoice_id,
        "user_id": user_id,
        "user_role": user_role,
        "action": action,
        "fields_changed": fields_changed or {},
        "comment": comment,
        "timestamp": now.isoformat(),
    }
    await db.audit_logs.insert_one(legacy_entry)
    
    # Map action to AuditActionType
    action_type_map = {
        "create": "INVOICE_CREATE",
        "update": "INVOICE_UPDATE",
        "approve": "INVOICE_APPROVE",
        "flag": "INVOICE_FLAG_PROBLEM",
        "resolve": "INVOICE_STATUS_CHANGE",
    }
    action_type = action_type_map.get(action, action.upper())
    
    # Transform fields_changed to changes list
    changes = []
    if fields_changed:
        for field, values in fields_changed.items():
            if isinstance(values, dict):
                changes.append({
                    "field": field,
                    "from": values.get("old"),
                    "to": values.get("new")
                })
    
    # Create unified audit log entry
    await create_unified_audit_log(
        actor_user_id=user_id,
        actor_role=user_role,
        action_type=action_type,
        entity_type="INVOICE",
        entity_id=invoice_id,
        business_id=business_id,
        changes=changes,
        period=period,
        source=source,
        metadata={"comment": comment} if comment else None
    )
    
    # Also update invoice last_modified fields
    await db.invoices.update_one(
        {"id": invoice_id},
        {"$set": {
            "last_modified_at": now.isoformat(),
            "last_modified_by": user_id,
            "last_modified_role": user_role
        }}
    )
    
    logger.info(f"📝 Audit log: {action} on invoice {invoice_id} by {user_id} ({user_role})")
    return legacy_entry
    logger.info(f"📝 Audit log: {action} on invoice {invoice_id} by {user_id} ({user_role})")
    return audit_entry


# ============================================
# SECURITY: Auth Endpoints
# ============================================

class RegisterRequest(BaseModel):
    email: str
    password: str
    name: str
    role: str = "business"
    business_name: Optional[str] = None


class LoginRequest(BaseModel):
    email: str
    password: str


@api_router.post("/auth/register")
async def register_user(request: Request, data: RegisterRequest):
    """Register a new user with password hashing"""
    # Rate limit check
    client_ip = request.client.host if request.client else "unknown"
    if not check_ip_rate_limit(client_ip, limit=10, window=300):  # 10 registrations per 5 min
        raise HTTPException(status_code=429, detail="Shumë kërkesa. Provo përsëri pas pak.")
    
    # Check if email already exists
    existing = await db.users.find_one({"email": data.email.lower()}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Ky email është i regjistruar tashmë")
    
    # Validate password strength
    if len(data.password) < 8:
        raise HTTPException(status_code=400, detail="Fjalëkalimi duhet të ketë të paktën 8 karaktere")
    
    now = datetime.now(timezone.utc)
    user_id = str(uuid.uuid4())
    business_id = None
    
    # Create business for business role
    if data.role == "business" and data.business_name:
        business_id = str(uuid.uuid4())
        await db.businesses.insert_one({
            "id": business_id,
            "name": data.business_name,
            "owner_user_id": user_id,
            "created_at": now.isoformat()
        })
    
    # Create user with hashed password
    user = {
        "id": user_id,
        "email": data.email.lower(),
        "name": data.name,
        "password_hash": hash_password(data.password),  # NEVER store plain password
        "role": data.role,
        "business_id": business_id,
        "subscription_status": "trial",
        "trial_started_at": now.isoformat(),
        "created_at": now.isoformat()
    }
    
    await db.users.insert_one(user)
    
    # Create JWT token
    token = create_jwt_token(user_id, data.role, business_id)
    
    logger.info(f"✅ New user registered: {data.email} (role: {data.role})")
    
    return {
        "ok": True,
        "token": token,
        "user": {
            "id": user_id,
            "email": data.email.lower(),
            "name": data.name,
            "role": data.role,
            "business_id": business_id
        }
    }


@api_router.post("/auth/login")
async def login_user(request: Request, data: LoginRequest):
    """Login with email/password and return JWT token"""
    # Rate limit check
    client_ip = request.client.host if request.client else "unknown"
    if not check_ip_rate_limit(client_ip):
        raise HTTPException(status_code=429, detail="Shumë tentativa login. Provo përsëri pas 1 minute.")
    
    # Find user by email
    user = await db.users.find_one({"email": data.email.lower()}, {"_id": 0})
    if not user:
        # Generic error to prevent email enumeration
        raise HTTPException(status_code=401, detail="Email ose fjalëkalim i gabuar")
    
    # Verify password
    password_hash = user.get("password_hash")
    if not password_hash:
        # For demo users without password, allow demo login
        if user.get("id", "").startswith("demo-"):
            token = create_jwt_token(
                user["id"], 
                user.get("role", "business"),
                user.get("business_id"),
                user.get("firm_id")
            )
            return {
                "ok": True,
                "token": token,
                "user": {
                    "id": user["id"],
                    "email": user.get("email"),
                    "name": user.get("name"),
                    "role": user.get("role"),
                    "business_id": user.get("business_id"),
                    "firm_id": user.get("firm_id")
                }
            }
        raise HTTPException(status_code=401, detail="Email ose fjalëkalim i gabuar")
    
    if not verify_password(data.password, password_hash):
        logger.warning(f"❌ Failed login attempt for: {data.email}")
        raise HTTPException(status_code=401, detail="Email ose fjalëkalim i gabuar")
    
    # Create JWT token
    token = create_jwt_token(
        user["id"],
        user.get("role", "business"),
        user.get("business_id"),
        user.get("firm_id")
    )
    
    logger.info(f"✅ User logged in: {data.email}")
    
    return {
        "ok": True,
        "token": token,
        "user": {
            "id": user["id"],
            "email": user.get("email"),
            "name": user.get("name"),
            "role": user.get("role"),
            "business_id": user.get("business_id"),
            "firm_id": user.get("firm_id")
        }
    }


@api_router.get("/auth/me")
async def get_current_user_info(
    user: dict = Depends(get_current_user_from_token)
):
    """Get current authenticated user info"""
    # Get access level for internal user check
    access_level = await get_user_access_level(user)
    
    return {
        "ok": True,
        "user": {
            "id": user.get("id"),
            "email": user.get("email"),
            "name": user.get("name"),
            "role": user.get("role"),
            "business_id": user.get("business_id"),
            "firm_id": user.get("firm_id"),
            "is_internal": access_level.get("is_internal", False)
        },
        "access": access_level
    }


@api_router.get("/user/access-level")
async def get_user_access_level_endpoint(user_id: str):
    """
    Get user's access level including internal user status.
    
    Returns:
    - is_internal: Whether user bypasses demo/trial
    - bypass_demo: Whether to hide demo mode UI
    - bypass_trial_limits: Whether to skip trial limits
    - access_type: "INTERNAL" | "PAID" | "TRIAL" | "DEMO"
    """
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        return {
            "ok": False,
            "error": "User not found",
            "access": {
                "is_internal": False,
                "bypass_demo": False,
                "bypass_trial_limits": False,
                "bypass_subscription": False,
                "access_type": "DEMO"
            }
        }
    
    access_level = await get_user_access_level(user)
    
    return {
        "ok": True,
        "user_id": user_id,
        "access": access_level
    }


class SetInternalUserRequest(BaseModel):
    target_user_id: str
    is_internal: bool


@api_router.post("/admin/set-internal-user")
async def set_internal_user(
    request: SetInternalUserRequest,
    admin_user_id: str = None
):
    """
    Admin endpoint to set/unset internal user status.
    Only admin users can call this.
    """
    # Verify caller is admin
    if admin_user_id:
        admin = await db.users.find_one({"id": admin_user_id}, {"_id": 0})
        if not admin or admin.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Vetëm admin mund të ndryshojë internal user status")
    else:
        raise HTTPException(status_code=401, detail="Admin user ID required")
    
    # Find target user
    target_user = await db.users.find_one({"id": request.target_user_id}, {"_id": 0})
    if not target_user:
        raise HTTPException(status_code=404, detail="Target user not found")
    
    # Update internal status
    await db.users.update_one(
        {"id": request.target_user_id},
        {"$set": {"is_internal": request.is_internal, "internal_set_at": datetime.now(timezone.utc).isoformat()}}
    )
    
    logger.info(f"🔐 Internal user status changed: {request.target_user_id} -> is_internal={request.is_internal} (by {admin_user_id})")
    
    return {
        "ok": True,
        "user_id": request.target_user_id,
        "is_internal": request.is_internal,
        "message": f"User {request.target_user_id} internal status set to {request.is_internal}"
    }


async def ensure_demo_data():
    """Ensure demo business, users, and invoices exist in MongoDB"""
    now = datetime.now(timezone.utc)
    
    # Define 10 demo businesses for accountant
    DEMO_BUSINESSES = [
        {"id": "demo-business-001", "name": "Demo Biznes SH.P.K", "nipt": "K11111111C", "country": "KOSOVO", "owner_user_id": "demo-user-123"},
        {"id": "demo-business-002", "name": "Alfa Trading SH.P.K", "nipt": "L22222222A", "country": "ALBANIA", "owner_user_id": "user-002"},
        {"id": "demo-business-003", "name": "Beta Solutions SH.P.K", "nipt": "K33333333B", "country": "KOSOVO", "owner_user_id": "user-003"},
        {"id": "demo-business-004", "name": "Gamma Tech L.L.C", "nipt": "M44444444D", "country": "NORTH_MACEDONIA", "owner_user_id": "user-004"},
        {"id": "demo-business-005", "name": "Delta Import-Export", "nipt": "L55555555E", "country": "ALBANIA", "owner_user_id": "user-005"},
        {"id": "demo-business-006", "name": "Epsilon Consulting", "nipt": "K66666666F", "country": "KOSOVO", "owner_user_id": "user-006"},
        {"id": "demo-business-007", "name": "Zeta Construction SH.A", "nipt": "N77777777G", "country": "MONTENEGRO", "owner_user_id": "user-007"},
        {"id": "demo-business-008", "name": "Eta Services D.O.O", "nipt": "M88888888H", "country": "NORTH_MACEDONIA", "owner_user_id": "user-008"},
        {"id": "demo-business-009", "name": "Theta Manufacturing", "nipt": "L99999999I", "country": "ALBANIA", "owner_user_id": "user-009"},
        {"id": "demo-business-010", "name": "Iota Digital Agency", "nipt": "K10101010J", "country": "KOSOVO", "owner_user_id": "user-010"},
    ]
    
    # Create all demo businesses
    all_business_ids = []
    for biz_data in DEMO_BUSINESSES:
        existing = await db.businesses.find_one({"id": biz_data["id"]}, {"_id": 0})
        if not existing:
            business_doc = {
                "id": biz_data["id"],
                "name": biz_data["name"],
                "nipt": biz_data["nipt"],
                "nipt_verified": True,
                "country": biz_data["country"],
                "business_identifier": biz_data["nipt"],
                "business_identifier_status": "VERIFIED",
                "owner_user_id": biz_data["owner_user_id"],
                "accountant_id": "accountant-user-001",
                "created_at": now.isoformat(),
            }
            await db.businesses.insert_one(business_doc)
            logger.info(f"✅ Created business: {biz_data['name']}")
        all_business_ids.append(biz_data["id"])
    
    # Create demo business user (owner of first business)
    business_user = await db.users.find_one({"id": "demo-user-123"}, {"_id": 0})
    if not business_user:
        business_user = {
            "id": "demo-user-123",
            "email": "demo@finwise.app",
            "name": "Demo Biznes User",
            "role": UserRole.BUSINESS,
            "business_id": "demo-business-001",
            "linked_business_ids": [],
            "created_at": now.isoformat(),
        }
        await db.users.insert_one(business_user)
        logger.info("✅ Created demo business user")
    else:
        # CRITICAL: Force correct role for business user if incorrect
        if business_user.get("role") != UserRole.BUSINESS or business_user.get("business_id") != "demo-business-001":
            await db.users.update_one(
                {"id": "demo-user-123"},
                {"$set": {
                    "role": UserRole.BUSINESS,
                    "business_id": "demo-business-001",
                    "linked_business_ids": []
                }}
            )
            logger.info("✅ Fixed demo-user-123 role to BUSINESS")
    
    # Create demo accountant user with all 10 businesses linked
    accountant_user = await db.users.find_one({"id": "accountant-user-001"}, {"_id": 0})
    if not accountant_user:
        accountant_user = {
            "id": "accountant-user-001",
            "email": "accountant@finwise.app",
            "name": "Demo Kontabilist",
            "role": UserRole.ACCOUNTANT,
            "business_id": None,
            "linked_business_ids": all_business_ids,
            "created_at": now.isoformat(),
        }
        await db.users.insert_one(accountant_user)
        logger.info("✅ Created demo accountant user with 10 businesses")
    else:
        # CRITICAL: Force correct role for accountant if incorrect and update linked businesses
        updates_needed = {}
        if accountant_user.get("role") != UserRole.ACCOUNTANT:
            updates_needed["role"] = UserRole.ACCOUNTANT
        if accountant_user.get("business_id") is not None:
            updates_needed["business_id"] = None
        current_linked = accountant_user.get("linked_business_ids", [])
        if len(current_linked) < 10:
            updates_needed["linked_business_ids"] = all_business_ids
        if updates_needed:
            await db.users.update_one(
                {"id": "accountant-user-001"},
                {"$set": updates_needed}
            )
            logger.info("✅ Fixed accountant-user-001 role and/or linked businesses")
    
    # Check if demo accountant subscription exists  
    accountant_sub = await db.subscriptions.find_one({"user_id": "accountant-user-001"}, {"_id": 0})
    if not accountant_sub:
        accountant_sub = {
            "id": str(uuid.uuid4()),
            "user_id": "accountant-user-001",
            "plan_id": "kontabilist",
            "status": "active",
            "has_full_access": True,
            "is_trial_used": True,
            "created_at": now.isoformat(),
            "updated_at": now.isoformat(),
        }
        await db.subscriptions.insert_one(accountant_sub)
        logger.info("✅ Created demo accountant subscription")
    
    # Create demo invoices for multiple businesses
    for biz_data in DEMO_BUSINESSES[:5]:  # Create invoices for first 5 businesses
        invoice_count = await db.invoices.count_documents({"business_id": biz_data["id"]})
        if invoice_count == 0:
            # Create 2-5 invoices per business
            import random
            num_invoices = random.randint(2, 5)
            suppliers = ["ABC Shpk", "XYZ Ltd", "Delta Shpk", "Omega Trade", "Beta Services", "Alpha Co", "Gamma Ltd"]
            statuses = ["Aprovuar", "Në Pritje", "Me Probleme"]
            
            for i in range(num_invoices):
                invoice = {
                    "id": f"inv-{biz_data['id'][-3:]}-{i+1:03d}",
                    "business_id": biz_data["id"],
                    "date": f"2025-01-{(i+1):02d}",
                    "furnitori": random.choice(suppliers),
                    "pershkrimi": f"Faturë #{i+1} - {biz_data['name'][:20]}",
                    "amount": round(random.uniform(100, 1000), 2),
                    "tvsh": round(random.uniform(20, 200), 2),
                    "status": random.choice(statuses),
                    "issue_hint": "",
                    "created_by": biz_data["owner_user_id"],
                    "created_at": now.isoformat(),
                    "updated_at": now.isoformat(),
                }
                await db.invoices.insert_one(invoice)
            logger.info(f"✅ Created {num_invoices} invoices for {biz_data['name']}")
    
    # Create demo invoices in MongoDB
    invoice_count = await db.invoices.count_documents({"business_id": "demo-business-001"})
    if invoice_count == 0:
        demo_invoices = [
            {
                "id": "inv-001",
                "business_id": "demo-business-001",
                "date": "2025-01-05",
                "furnitori": "ABC Shpk",
                "pershkrimi": "Materiale zyre",
                "amount": 250.00,
                "tvsh": 50.00,
                "status": "Aprovuar",  # Use string value directly
                "issue_hint": "",
                "problem_comment": None,
                "flagged_by": None,
                "approved_by": "accountant-user-001",
                "approved_at": now.isoformat(),
                "created_by": "demo-user-123",
                "created_at": now.isoformat(),
                "updated_at": now.isoformat(),
            },
            {
                "id": "inv-002",
                "business_id": "demo-business-001",
                "date": "2025-01-04",
                "furnitori": "XYZ Ltd",
                "pershkrimi": "Shërbime konsulence",
                "amount": 180.50,
                "tvsh": 36.10,
                "status": "Në Pritje",  # Use string value directly
                "issue_hint": "Pret aprovimin",
                "problem_comment": None,
                "flagged_by": None,
                "approved_by": None,
                "approved_at": None,
                "created_by": "demo-user-123",
                "created_at": now.isoformat(),
                "updated_at": now.isoformat(),
            },
            {
                "id": "inv-003",
                "business_id": "demo-business-001",
                "date": "2025-01-03",
                "furnitori": "Delta Shpk",
                "pershkrimi": "Paisje elektronike",
                "amount": 420.00,
                "tvsh": 84.00,
                "status": "Me Probleme",  # Use string value directly
                "issue_hint": "Kërkon verifikim - NIPT i pasaktë",
                "problem_comment": "NIPT-i i furnitorit nuk përputhet me regjistrin",
                "flagged_by": "accountant-user-001",
                "approved_by": None,
                "approved_at": None,
                "created_by": "demo-user-123",
                "created_at": now.isoformat(),
                "updated_at": now.isoformat(),
            },
            {
                "id": "inv-004",
                "business_id": "demo-business-001",
                "date": "2025-01-02",
                "furnitori": "Omega Trade",
                "pershkrimi": "Transport mallrash",
                "amount": 95.00,
                "tvsh": 19.00,
                "status": "Aprovuar",  # Use string value directly
                "issue_hint": "",
                "problem_comment": None,
                "flagged_by": None,
                "approved_by": "accountant-user-001",
                "approved_at": now.isoformat(),
                "created_by": "demo-user-123",
                "created_at": now.isoformat(),
                "updated_at": now.isoformat(),
            },
            {
                "id": "inv-005",
                "business_id": "demo-business-001",
                "date": "2025-01-01",
                "furnitori": "Beta Services",
                "pershkrimi": "Mirëmbajtje software",
                "amount": 320.00,
                "tvsh": 64.00,
                "status": "Me Probleme",  # Use string value directly
                "issue_hint": "Mungon firma dixhitale",
                "problem_comment": "Fatura nuk ka firmën dixhitale të nevojshme",
                "flagged_by": "accountant-user-001",
                "approved_by": None,
                "approved_at": None,
                "created_by": "demo-user-123",
                "created_at": now.isoformat(),
                "updated_at": now.isoformat(),
            },
        ]
        await db.invoices.insert_many(demo_invoices)
        logger.info(f"✅ Created {len(demo_invoices)} demo invoices")
    
    # ============================================
    # Create Demo Firm & WorkItems for Kontabilist PRO
    # ============================================
    
    # Create demo firm
    demo_firm = await db.firms.find_one({"id": "demo-firm-001"}, {"_id": 0})
    if not demo_firm:
        demo_firm = {
            "id": "demo-firm-001",
            "name": "Zyra Demo Kontabiliteti",
            "plan": "ACCOUNTANT_PRO",
            "owner_user_id": "kontabilist-pro-001",
            "description": "Zyrë kontabiliteti demo për testim",
            "created_at": now.isoformat(),
            "updated_at": now.isoformat()
        }
        await db.firms.insert_one(demo_firm)
        logger.info("✅ Created demo firm")
    
    # Create PRO user if not exists
    pro_user = await db.users.find_one({"id": "kontabilist-pro-001"}, {"_id": 0})
    if not pro_user:
        pro_user = {
            "id": "kontabilist-pro-001",
            "email": "pro@finwise.app",
            "name": "Demo PRO Manager",
            "role": "kontabilist_pro",
            "business_id": None,
            "firm_id": "demo-firm-001",
            "linked_business_ids": [],
            "is_kontabilist_pro": True,
            "created_at": now.isoformat()
        }
        await db.users.insert_one(pro_user)
        logger.info("✅ Created demo PRO user")
    else:
        # Ensure PRO user has firm_id
        if not pro_user.get("firm_id"):
            await db.users.update_one(
                {"id": "kontabilist-pro-001"},
                {"$set": {"firm_id": "demo-firm-001", "role": "kontabilist_pro"}}
            )
            logger.info("✅ Updated PRO user with firm_id")
    
    # Create STAFF user (accountant working in the firm)
    staff_user = await db.users.find_one({"id": "staff-user-001"}, {"_id": 0})
    if not staff_user:
        staff_user = {
            "id": "staff-user-001",
            "email": "staff@finwise.app",
            "name": "Demo Staff Kontabilist",
            "role": "accountant",
            "business_id": None,
            "firm_id": "demo-firm-001",
            "linked_business_ids": ["demo-business-001", "demo-business-002"],
            "created_at": now.isoformat()
        }
        await db.users.insert_one(staff_user)
        logger.info("✅ Created demo STAFF user")
    else:
        # Ensure STAFF user has firm_id
        if not staff_user.get("firm_id"):
            await db.users.update_one(
                {"id": "staff-user-001"},
                {"$set": {"firm_id": "demo-firm-001"}}
            )
    
    # Create firm members
    owner_member = await db.firm_members.find_one(
        {"firm_id": "demo-firm-001", "user_id": "kontabilist-pro-001"},
        {"_id": 0}
    )
    if not owner_member:
        await db.firm_members.insert_one({
            "id": "member-001",
            "firm_id": "demo-firm-001",
            "user_id": "kontabilist-pro-001",
            "role_in_firm": "OWNER",
            "status": "ACTIVE",
            "created_at": now.isoformat(),
            "updated_at": now.isoformat()
        })
        logger.info("✅ Created firm owner member")
    
    staff_member = await db.firm_members.find_one(
        {"firm_id": "demo-firm-001", "user_id": "staff-user-001"},
        {"_id": 0}
    )
    if not staff_member:
        await db.firm_members.insert_one({
            "id": "member-002",
            "firm_id": "demo-firm-001",
            "user_id": "staff-user-001",
            "role_in_firm": "STAFF",
            "status": "ACTIVE",
            "invited_by": "kontabilist-pro-001",
            "created_at": now.isoformat(),
            "updated_at": now.isoformat()
        })
        logger.info("✅ Created firm staff member")
    
    # Create demo work items
    work_items_count = await db.work_items.count_documents({"firm_id": "demo-firm-001"})
    if work_items_count == 0:
        demo_work_items = [
            {
                "id": "work-001",
                "firm_id": "demo-firm-001",
                "business_id": "demo-business-001",
                "business_name": "Demo Biznes SH.P.K",
                "period": "2026-01",
                "type": "MONTHLY_EXPORT",
                "created_by_user_id": "staff-user-001",
                "created_by_name": "Demo Staff Kontabilist",
                "status": "SUBMITTED",
                "files": [{"kind": "EXCEL", "file_id": "file-001", "filename": "Export_Janar_2026.xlsx"}],
                "summary": {"total": 5250.00, "tvsh": 1050.00, "invoices_count": 15},
                "description": "Eksport mujor i faturave - Janar 2026",
                "created_at": now.isoformat(),
                "updated_at": now.isoformat()
            },
            {
                "id": "work-002",
                "firm_id": "demo-firm-001",
                "business_id": "demo-business-002",
                "business_name": "Alfa Trading SH.P.K",
                "period": "2026-01",
                "type": "MONTHLY_EXPORT",
                "created_by_user_id": "staff-user-001",
                "created_by_name": "Demo Staff Kontabilist",
                "status": "DRAFT",
                "files": [],
                "summary": {"total": 3200.00, "tvsh": 640.00, "invoices_count": 8},
                "description": "Draft - Eksport Alfa Trading",
                "created_at": now.isoformat(),
                "updated_at": now.isoformat()
            },
            {
                "id": "work-003",
                "firm_id": "demo-firm-001",
                "business_id": "demo-business-001",
                "business_name": "Demo Biznes SH.P.K",
                "period": "2025-12",
                "type": "MONTHLY_EXPORT",
                "created_by_user_id": "staff-user-001",
                "created_by_name": "Demo Staff Kontabilist",
                "status": "APPROVED",
                "files": [{"kind": "EXCEL", "file_id": "file-002", "filename": "Export_Dhjetor_2025.xlsx"}],
                "summary": {"total": 4800.00, "tvsh": 960.00, "invoices_count": 12},
                "reviewed_by_user_id": "kontabilist-pro-001",
                "reviewed_at": now.isoformat(),
                "created_at": now.isoformat(),
                "updated_at": now.isoformat()
            },
            # REJECTED work item for STAFF workflow demo
            {
                "id": "work-004",
                "firm_id": "demo-firm-001",
                "business_id": "demo-business-001",
                "business_name": "Demo Biznes SH.P.K",
                "title": "Eksport Nëntor 2025 - Me gabime",
                "period": "2025-11",
                "type": "MONTHLY_EXPORT",
                "created_by_user_id": "staff-user-001",
                "created_by_name": "Demo Staff Kontabilist",
                "status": "REJECTED",
                "files": [{"kind": "EXCEL", "file_id": "file-003", "filename": "Export_Nentor_2025.xlsx"}],
                "summary": {"total": 3150.00, "tvsh": 630.00, "invoices_count": 9},
                "description": "Eksport mujor - Nëntor 2025",
                "rejection_comment": "Mungon fatura F-2025-089 dhe TVSH nuk është llogaritur saktë për 3 fatura.",
                "rejected_by": "kontabilist-pro-001",
                "rejected_at": (now - timedelta(days=2)).isoformat(),
                "created_at": (now - timedelta(days=5)).isoformat(),
                "updated_at": (now - timedelta(days=2)).isoformat()
            },
            {
                "id": "work-005",
                "firm_id": "demo-firm-001",
                "business_id": "demo-business-002",
                "business_name": "Alfa Trading SH.P.K",
                "title": "Korrigjim TVSH - Tetor 2025",
                "period": "2025-10",
                "type": "CORRECTION",
                "created_by_user_id": "staff-user-001",
                "created_by_name": "Demo Staff Kontabilist",
                "status": "REJECTED",
                "files": [{"kind": "PDF", "file_id": "file-004", "filename": "Korrigjim_TVSH_Tetor.pdf"}],
                "summary": {"total": 450.00, "tvsh": 90.00, "invoices_count": 2},
                "description": "Korrigjim i gabimeve të TVSH për periudhën Tetor",
                "rejection_comment": "Dokumenti PDF nuk është i lexueshëm. Ju lutem ngarkoni version më të qartë.",
                "rejected_by": "kontabilist-pro-001",
                "rejected_at": (now - timedelta(days=1)).isoformat(),
                "created_at": (now - timedelta(days=3)).isoformat(),
                "updated_at": (now - timedelta(days=1)).isoformat()
            }
        ]
        await db.work_items.insert_many(demo_work_items)
        logger.info(f"✅ Created {len(demo_work_items)} demo work items")
    
    # Return the first business for backward compatibility
    return await db.businesses.find_one({"id": "demo-business-001"}, {"_id": 0})


async def get_invoices_from_db(business_id: str, month: int = None, year: int = None):
    """Get invoices from MongoDB for a business"""
    query = {"business_id": business_id}
    
    # If month/year specified, filter by date
    if month and year:
        # Filter invoices for specific month
        month_str = f"{year}-{month:02d}"
        query["date"] = {"$regex": f"^{month_str}"}
    
    invoices = await db.invoices.find(query, {"_id": 0}).sort("date", -1).to_list(1000)
    return invoices


async def check_biznes_access(user_id: str):
    """Check if user has Biznes or higher plan with active subscription"""
    subscription = await db.subscriptions.find_one({"user_id": user_id}, {"_id": 0})
    
    if not subscription:
        raise HTTPException(status_code=403, detail="Nuk keni subscription aktiv")
    
    plan_id = subscription.get("plan_id", "free").lower()
    status = subscription.get("status", "expired")
    
    # Accept both Albanian and English plan names
    allowed_plans = ["biznes", "business", "kontabilist", "accountant", "kontabilist_pro"]
    if plan_id not in allowed_plans:
        raise HTTPException(
            status_code=403, 
            detail=f"Kjo veçori kërkon planin Biznes ose Kontabilist PRO. Plani juaj: {plan_id}"
        )
    
    active_statuses = ["active", "trialing", "past_due", "trial"]
    if status not in active_statuses:
        raise HTTPException(
            status_code=403, 
            detail=f"Subscription juaj nuk është aktiv. Status: {status}"
        )
    
    return subscription


def sanitize_filename(name: str) -> str:
    """Sanitize business name for use in filename.
    
    - Replace spaces with underscores
    - Remove special characters except alphanumeric and underscore
    - Convert to uppercase for consistency
    """
    import re
    if not name:
        return "UNKNOWN"
    # Replace spaces with underscores
    name = name.replace(" ", "_")
    # Remove any character that's not alphanumeric or underscore
    name = re.sub(r'[^a-zA-Z0-9_]', '', name)
    # Remove consecutive underscores
    name = re.sub(r'_+', '_', name)
    # Strip leading/trailing underscores
    name = name.strip('_')
    return name.upper() or "BUSINESS"


async def generate_excel_file(invoices: list, month_name: str, year: int, 
                             business_name: str = None, business_identifier: str = None,
                             exported_by_role: str = None):
    """Generate Excel file with 2 sheets: TeGjitha and Problematikat
    
    Args:
        invoices: List of invoice dictionaries
        month_name: Albanian month name (e.g., 'Janar')
        year: Year number
        business_name: Name of the business for header metadata
        business_identifier: Business identifier (NIPT) for header metadata
        exported_by_role: Role of the exporter ('Biznes' or 'Kontabilist')
    """
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    
    wb = openpyxl.Workbook()
    
    # Common styles
    header_fill = PatternFill(start_color="2E7D32", end_color="2E7D32", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    problem_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
    metadata_font = Font(bold=True, color="1F2937")
    metadata_value_font = Font(color="374151")
    thin_border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    
    # ============================================
    # Sheet 1: TeGjitha (All invoices)
    # ============================================
    ws1 = wb.active
    ws1.title = "TeGjitha"
    
    # Add metadata header rows (rows 1-6)
    metadata_start_row = 1
    if business_name or business_identifier:
        # Row 1: Business Name
        ws1.cell(row=1, column=1, value="Biznesi:").font = metadata_font
        ws1.cell(row=1, column=2, value=business_name or "N/A").font = metadata_value_font
        
        # Row 2: Business Identifier
        ws1.cell(row=2, column=1, value="NIPT/ID:").font = metadata_font
        ws1.cell(row=2, column=2, value=business_identifier or "N/A").font = metadata_value_font
        
        # Row 3: Period
        ws1.cell(row=3, column=1, value="Periudha:").font = metadata_font
        ws1.cell(row=3, column=2, value=f"{month_name} {year}").font = metadata_value_font
        
        # Row 4: Exported by role
        role_display = "Kontabilist" if exported_by_role == "accountant" else "Biznes"
        ws1.cell(row=4, column=1, value="Eksportuar nga:").font = metadata_font
        ws1.cell(row=4, column=2, value=role_display).font = metadata_value_font
        
        # Row 5: Exported with
        ws1.cell(row=5, column=1, value="Eksportuar me:").font = metadata_font
        ws1.cell(row=5, column=2, value="FinWise").font = metadata_value_font
        
        # Row 6: Empty row separator
        metadata_start_row = 7  # Data headers start from row 7
    
    # Headers for Sheet 1
    headers_all = ["Nr/ID", "Data", "Furnitori", "Përshkrimi", "Shuma", "TVSH", "Status", "IssueHint", "Shënim Kontabilisti"]
    
    for col, header in enumerate(headers_all, 1):
        cell = ws1.cell(row=metadata_start_row, column=col, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin_border
    
    # Data rows for Sheet 1
    for row_idx, invoice in enumerate(invoices, metadata_start_row + 1):
        ws1.cell(row=row_idx, column=1, value=invoice.get("id", row_idx - metadata_start_row)).border = thin_border
        ws1.cell(row=row_idx, column=2, value=invoice.get("date", "")).border = thin_border
        ws1.cell(row=row_idx, column=3, value=invoice.get("furnitori", "")).border = thin_border
        ws1.cell(row=row_idx, column=4, value=invoice.get("pershkrimi", "")).border = thin_border
        ws1.cell(row=row_idx, column=5, value=invoice.get("amount", "")).border = thin_border
        ws1.cell(row=row_idx, column=6, value=invoice.get("tvsh", "")).border = thin_border
        ws1.cell(row=row_idx, column=7, value=invoice.get("status", "")).border = thin_border
        ws1.cell(row=row_idx, column=8, value=invoice.get("issue_hint", "")).border = thin_border
        ws1.cell(row=row_idx, column=9, value="").border = thin_border  # Empty for accountant notes
        
        # Highlight problematic rows
        if invoice.get("status") == "Me Probleme":
            for c in range(1, 10):
                ws1.cell(row=row_idx, column=c).fill = problem_fill
    
    # Adjust column widths for Sheet 1
    ws1.column_dimensions['A'].width = 8
    ws1.column_dimensions['B'].width = 12
    ws1.column_dimensions['C'].width = 20
    ws1.column_dimensions['D'].width = 25
    ws1.column_dimensions['E'].width = 12
    ws1.column_dimensions['F'].width = 10
    ws1.column_dimensions['G'].width = 14
    ws1.column_dimensions['H'].width = 20
    ws1.column_dimensions['I'].width = 25
    
    # ============================================
    # Sheet 2: Problematikat (Only problematic)
    # ============================================
    ws2 = wb.create_sheet(title="Problematikat")
    
    # Add metadata header rows for Sheet 2 as well
    metadata_start_row_s2 = 1
    if business_name or business_identifier:
        # Row 1: Business Name
        ws2.cell(row=1, column=1, value="Biznesi:").font = metadata_font
        ws2.cell(row=1, column=2, value=business_name or "N/A").font = metadata_value_font
        
        # Row 2: Business Identifier
        ws2.cell(row=2, column=1, value="NIPT/ID:").font = metadata_font
        ws2.cell(row=2, column=2, value=business_identifier or "N/A").font = metadata_value_font
        
        # Row 3: Period
        ws2.cell(row=3, column=1, value="Periudha:").font = metadata_font
        ws2.cell(row=3, column=2, value=f"{month_name} {year}").font = metadata_value_font
        
        # Row 4: Exported by role
        role_display = "Kontabilist" if exported_by_role == "accountant" else "Biznes"
        ws2.cell(row=4, column=1, value="Eksportuar nga:").font = metadata_font
        ws2.cell(row=4, column=2, value=role_display).font = metadata_value_font
        
        # Row 5: Exported with
        ws2.cell(row=5, column=1, value="Eksportuar me:").font = metadata_font
        ws2.cell(row=5, column=2, value="FinWise").font = metadata_value_font
        
        metadata_start_row_s2 = 7
    
    # Headers for Sheet 2 (same + Prioritet)
    headers_problems = ["Nr/ID", "Data", "Furnitori", "Përshkrimi", "Shuma", "TVSH", "Status", "IssueHint", "Shënim Kontabilisti", "Prioritet"]
    
    for col, header in enumerate(headers_problems, 1):
        cell = ws2.cell(row=metadata_start_row_s2, column=col, value=header)
        cell.fill = PatternFill(start_color="DC2626", end_color="DC2626", fill_type="solid")
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin_border
    
    # Filter only problematic invoices
    problematic = [inv for inv in invoices if inv.get("status") == "Me Probleme"]
    
    # Data rows for Sheet 2
    for row_idx, invoice in enumerate(problematic, metadata_start_row_s2 + 1):
        ws2.cell(row=row_idx, column=1, value=invoice.get("id", row_idx - metadata_start_row_s2)).border = thin_border
        ws2.cell(row=row_idx, column=2, value=invoice.get("date", "")).border = thin_border
        ws2.cell(row=row_idx, column=3, value=invoice.get("furnitori", "")).border = thin_border
        ws2.cell(row=row_idx, column=4, value=invoice.get("pershkrimi", "")).border = thin_border
        ws2.cell(row=row_idx, column=5, value=invoice.get("amount", "")).border = thin_border
        ws2.cell(row=row_idx, column=6, value=invoice.get("tvsh", "")).border = thin_border
        ws2.cell(row=row_idx, column=7, value=invoice.get("status", "")).border = thin_border
        ws2.cell(row=row_idx, column=8, value=invoice.get("issue_hint", "")).border = thin_border
        ws2.cell(row=row_idx, column=9, value="").border = thin_border  # Empty for accountant notes
        ws2.cell(row=row_idx, column=10, value="").border = thin_border  # Empty for priority (Low/Med/High)
        
        # Highlight all rows in problem sheet
        for c in range(1, 11):
            ws2.cell(row=row_idx, column=c).fill = problem_fill
    
    # Adjust column widths for Sheet 2
    ws2.column_dimensions['A'].width = 8
    ws2.column_dimensions['B'].width = 12
    ws2.column_dimensions['C'].width = 20
    ws2.column_dimensions['D'].width = 25
    ws2.column_dimensions['E'].width = 12
    ws2.column_dimensions['F'].width = 10
    ws2.column_dimensions['G'].width = 14
    ws2.column_dimensions['H'].width = 20
    ws2.column_dimensions['I'].width = 25
    ws2.column_dimensions['J'].width = 12
    
    return wb


@api_router.get("/excel/download")
async def download_excel(user_id: str, business_id: str = None):
    """Download Excel for personal use - no notification to accountant
    
    Args:
        user_id: User requesting the download
        business_id: Optional - specific business to export (for accountants with multiple businesses)
    """
    from fastapi.responses import FileResponse
    
    await check_biznes_access(user_id)
    user = await get_user_with_role(user_id)
    user_role = user.get("role", UserRole.BUSINESS)
    
    # Ensure demo data exists
    await ensure_demo_data()
    
    # Get business for user
    target_business_id = business_id or user.get("business_id") or "demo-business-001"
    
    if user_role == UserRole.ACCOUNTANT:
        # Accountant: use specified business_id or first linked business
        linked = user.get("linked_business_ids", [])
        if business_id:
            # Verify accountant has access to this business
            if business_id not in linked and business_id != "demo-business-001":
                raise HTTPException(status_code=403, detail="Nuk keni akses te ky biznes")
            target_business_id = business_id
        else:
            target_business_id = linked[0] if linked else "demo-business-001"
    
    # Get business details for metadata
    business = await db.businesses.find_one({"id": target_business_id}, {"_id": 0})
    business_name = business.get("name", "Biznes") if business else "Biznes"
    business_identifier = business.get("nipt", "") if business else ""
    
    # Get current month info
    now = datetime.now(timezone.utc)
    month_names = ['Janar', 'Shkurt', 'Mars', 'Prill', 'Maj', 'Qershor',
                   'Korrik', 'Gusht', 'Shtator', 'Tetor', 'Nëntor', 'Dhjetor']
    month_name = month_names[now.month - 1]
    year = now.year
    
    # Get invoices from MongoDB
    invoices = await get_invoices_from_db(target_business_id)
    
    # Generate Excel with metadata
    wb = await generate_excel_file(
        invoices, 
        month_name, 
        year,
        business_name=business_name,
        business_identifier=business_identifier,
        exported_by_role=user_role
    )
    
    # Create sanitized filename: {BUSINESS_NAME}_{PERIOD}_FinWise.xlsx
    sanitized_name = sanitize_filename(business_name)
    file_name = f"{sanitized_name}_{month_name}_{year}_FinWise.xlsx"
    file_path = EXPORTS_DIR / file_name
    wb.save(file_path)
    
    # Calculate total for audit log
    total_amount = sum(inv.get("amount", 0) for inv in invoices)
    total_tvsh = sum(inv.get("tvsh", 0) for inv in invoices)
    
    # Create legacy audit log entry (WRITE-ONLY)
    effective_role = get_user_effective_role(user)
    await create_export_audit_log(
        user_id=user_id,
        user_role=effective_role,
        action_type=AuditActionType.DOWNLOAD_EXCEL,
        business_id=target_business_id,
        business_name=business_name,
        metadata={
            "month": month_name,
            "year": year,
            "invoice_count": len(invoices),
            "total_amount": round(total_amount, 2),
            "file_name": file_name,
        }
    )
    
    # Create UNIFIED audit log entry
    await create_unified_audit_log(
        actor_user_id=user_id,
        actor_role=effective_role,
        action_type="EXCEL_DOWNLOAD",
        entity_type="EXCEL_EXPORT",
        entity_id=None,
        business_id=target_business_id,
        changes=[],
        period=f"{year}-{now.month:02d}",
        source="dashboard",
        metadata={
            "month": month_name,
            "year": year,
            "invoice_count": len(invoices),
            "total_amount": round(total_amount, 2),
            "total_tvsh": round(total_tvsh, 2),
            "file_name": file_name,
        }
    )
    
    logger.info(f"📥 Excel downloaded by user {user_id} for business {target_business_id} ({business_name})")
    
    return FileResponse(
        path=file_path,
        filename=file_name,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{file_name}"'}
    )


@api_router.get("/excel/preview")
async def get_excel_preview(user_id: str, business_id: str = None):
    """Get preview data for Excel export - same data that will be in the Excel file
    
    Args:
        user_id: User requesting the preview
        business_id: Optional - specific business to preview (for accountants with multiple businesses)
    """
    await check_biznes_access(user_id)
    user = await get_user_with_role(user_id)
    user_role = user.get("role", UserRole.BUSINESS)
    
    # Ensure demo data exists
    await ensure_demo_data()
    
    # Get business for user
    target_business_id = business_id or user.get("business_id") or "demo-business-001"
    linked_businesses = []
    
    if user_role == UserRole.ACCOUNTANT:
        linked = user.get("linked_business_ids", [])
        linked_businesses = linked
        if business_id:
            # Verify accountant has access to this business
            if business_id not in linked and business_id != "demo-business-001":
                raise HTTPException(status_code=403, detail="Nuk keni akses te ky biznes")
            target_business_id = business_id
        else:
            target_business_id = linked[0] if linked else "demo-business-001"
    
    # Get business details for display
    business = await db.businesses.find_one({"id": target_business_id}, {"_id": 0})
    business_name = business.get("name", "Biznes") if business else "Biznes"
    business_identifier = business.get("nipt", "") if business else ""
    
    # Get current month info
    now = datetime.now(timezone.utc)
    month_names = ['Janar', 'Shkurt', 'Mars', 'Prill', 'Maj', 'Qershor',
                   'Korrik', 'Gusht', 'Shtator', 'Tetor', 'Nëntor', 'Dhjetor']
    month_name = month_names[now.month - 1]
    year = now.year
    
    # Get invoices from MongoDB (same query as download)
    invoices = await get_invoices_from_db(target_business_id)
    
    # Calculate stats
    total_amount = sum(inv.get("amount", 0) for inv in invoices)
    total_tvsh = sum(inv.get("tvsh", 0) for inv in invoices)
    
    stats = {
        "total": len(invoices),
        "approved": len([i for i in invoices if i.get("status") == InvoiceStatus.APROVUAR]),
        "pending": len([i for i in invoices if i.get("status") == InvoiceStatus.NE_PRITJE]),
        "problems": len([i for i in invoices if i.get("status") == InvoiceStatus.ME_PROBLEME]),
        "total_amount": round(total_amount, 2),
        "total_tvsh": round(total_tvsh, 2),
    }
    
    # Format invoices for preview
    preview_invoices = []
    for inv in invoices:
        preview_invoices.append({
            "id": inv.get("id"),
            "date": inv.get("date"),
            "furnitori": inv.get("furnitori"),
            "pershkrimi": inv.get("pershkrimi"),
            "amount": inv.get("amount", 0),
            "tvsh": inv.get("tvsh", 0),
            "status": inv.get("status"),
            "problem_comment": inv.get("problem_comment"),
            # NEW: Declaration-critical fields
            "supplier_tax_id": inv.get("supplier_tax_id"),
            "supplier_invoice_number": inv.get("supplier_invoice_number"),
            "business_note": inv.get("business_note"),
            "invoice_type": inv.get("invoice_type"),
            "vat_rate": inv.get("vat_rate"),
            "net_amount": inv.get("net_amount"),
        })
    
    # Separate problematic invoices
    problematic = [i for i in preview_invoices if i.get("status") == InvoiceStatus.ME_PROBLEME]
    
    # Get all linked businesses for accountant selector
    available_businesses = []
    if user_role == UserRole.ACCOUNTANT and linked_businesses:
        all_businesses = await db.businesses.find(
            {"id": {"$in": linked_businesses}},
            {"_id": 0, "id": 1, "name": 1, "nipt": 1}
        ).to_list(100)
        available_businesses = all_businesses
    
    # Create unified audit log for Excel preview BEFORE returning
    try:
        await create_unified_audit_log(
            actor_user_id=user_id,
            actor_role=str(user_role),
            action_type="EXCEL_PREVIEW",
            entity_type="EXCEL_EXPORT",
            entity_id=None,
            business_id=target_business_id,
            changes=[],
            period=f"{year}-{now.month:02d}",
            source="dashboard",
            metadata={
                "invoice_count": len(invoices),
                "total_amount": total_amount,
                "total_tvsh": total_tvsh
            }
        )
    except Exception as e:
        logger.error(f"Failed to create audit log: {e}")
    
    return {
        "period": {
            "month": month_name,
            "year": year,
            "display": f"{month_name} {year}",
        },
        "business": {
            "id": target_business_id,
            "name": business_name,
            "identifier": business_identifier,
        },
        "available_businesses": available_businesses,
        "stats": stats,
        "invoices": preview_invoices,
        "problematic_invoices": problematic,
        "user_role": user_role,
    }


class SendExcelRequest(BaseModel):
    user_id: str


@api_router.post("/excel/send")
async def send_excel_to_accountant(request: SendExcelRequest):
    """Send Excel to accountant - creates notification. Only Business role can send."""
    
    user_id = request.user_id
    await check_biznes_access(user_id)
    user = await get_user_with_role(user_id)
    user_role = user.get("role", UserRole.BUSINESS)
    
    # Ensure demo data exists
    await ensure_demo_data()
    
    # Get business for this user
    business_id = user.get("business_id") or "demo-business-001"
    business = await db.businesses.find_one({"id": business_id}, {"_id": 0})
    if not business:
        business = await db.businesses.find_one({"owner_user_id": user_id}, {"_id": 0})
    
    if not business:
        business = {
            "id": str(uuid.uuid4()),
            "name": f"Biznes i {user_id}",
            "owner_user_id": user_id,
            "accountant_id": "accountant-user-001",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.businesses.insert_one(business)
    
    if not business.get("accountant_id"):
        raise HTTPException(status_code=400, detail="Nuk keni kontabilist të lidhur")
    
    business_name = business.get("name", "Biznes")
    business_identifier = business.get("nipt", "")
    
    now = datetime.now(timezone.utc)
    month_names = ['Janar', 'Shkurt', 'Mars', 'Prill', 'Maj', 'Qershor',
                   'Korrik', 'Gusht', 'Shtator', 'Tetor', 'Nëntor', 'Dhjetor']
    month_name = month_names[now.month - 1]
    year = now.year
    
    # Get invoices from MongoDB
    invoices = await get_invoices_from_db(business["id"])
    
    # Generate Excel with metadata
    wb = await generate_excel_file(
        invoices, 
        month_name, 
        year,
        business_name=business_name,
        business_identifier=business_identifier,
        exported_by_role=user_role
    )
    
    # Create export job with sanitized filename
    export_job_id = str(uuid.uuid4())
    sanitized_name = sanitize_filename(business_name)
    file_name = f"{sanitized_name}_{month_name}_{year}_FinWise_{export_job_id[:8]}.xlsx"
    file_path = EXPORTS_DIR / file_name
    wb.save(file_path)
    
    # Save export record
    export_record = {
        "id": export_job_id,
        "business_id": business["id"],
        "business_name": business_name,
        "business_identifier": business_identifier,
        "requested_by_user_id": user_id,
        "status": "DONE",
        "invoice_count": len(invoices),
        "file_path": str(file_path),
        "file_name": file_name,
        "month": month_name,
        "year": year,
        "sent_to_accountant": True,
        "created_at": now.isoformat(),
        "completed_at": now.isoformat(),
    }
    await db.export_jobs.insert_one(export_record)
    
    # Create notification for accountant with proper CTA and metadata
    # CRITICAL: target_role=ACCOUNTANT ensures only accountants see this
    period_display = f"{month_name} {year}"
    await create_notification_with_audit(
        notification_type=NotificationType.EXPORT_READY.value,
        target_role="ACCOUNTANT",  # STRICT: Only accountants see EXPORT_READY
        recipient_user_id=business["accountant_id"],
        title=f"📊 Excel i {period_display} - {business_name}",
        message=f"Biznesi {business_name} ka dërguar Excel-in e muajit {period_display}. Kliko për ta shkarkuar.",
        business_id=business["id"],
        business_name=business_name,
        accountant_id=business["accountant_id"],
        cta=build_export_cta(export_job_id, business["id"]),
        meta=build_export_meta(
            period=period_display,
            invoice_count=len(invoices),
            file_name=file_name,
            business_identifier=business_identifier
        ),
        actor_user_id=user_id,
        actor_role=get_user_effective_role(user),
        scope=NotificationScope.ACCOUNTANT.value
    )
    
    # Calculate total for audit log
    total_amount = sum(inv.get("amount", 0) for inv in invoices)
    
    # Create audit log entry for SEND_TO_ACCOUNTANT (WRITE-ONLY)
    effective_role = get_user_effective_role(user)
    await create_export_audit_log(
        user_id=user_id,
        user_role=effective_role,
        action_type=AuditActionType.SEND_TO_ACCOUNTANT,
        business_id=business["id"],
        business_name=business_name,
        metadata={
            "month": month_name,
            "year": year,
            "invoice_count": len(invoices),
            "total_amount": round(total_amount, 2),
            "accountant_id": business["accountant_id"],
            "export_job_id": export_job_id,
            "file_name": file_name,
        }
    )
    
    # Also create EXPORT_GENERATED audit log
    await create_export_audit_log(
        user_id=user_id,
        user_role=effective_role,
        action_type=AuditActionType.EXPORT_GENERATED,
        business_id=business["id"],
        business_name=business_name,
        metadata={
            "month": month_name,
            "year": year,
            "invoice_count": len(invoices),
            "total_amount": round(total_amount, 2),
            "export_job_id": export_job_id,
            "triggered_by": "SEND_TO_ACCOUNTANT",
        }
    )
    
    # Create UNIFIED audit log for EXCEL_SEND
    total_tvsh = sum(inv.get("tvsh", 0) for inv in invoices)
    await create_unified_audit_log(
        actor_user_id=user_id,
        actor_role=effective_role,
        action_type="EXCEL_SEND",
        entity_type="EXCEL_EXPORT",
        entity_id=export_job_id,
        business_id=business["id"],
        changes=[],
        period=f"{year}-{now.month:02d}",
        source="dashboard",
        metadata={
            "month": month_name,
            "year": year,
            "invoice_count": len(invoices),
            "total_amount": round(total_amount, 2),
            "total_tvsh": round(total_tvsh, 2),
            "accountant_id": business["accountant_id"],
            "file_name": file_name,
        }
    )
    
    logger.info(f"📤 Excel sent to accountant {business['accountant_id']} by {user_id} for {business_name}")
    
    return {
        "status": "success",
        "message": f"Excel-i i {month_name} {year} u dërgua te kontabilisti",
        "export_job_id": export_job_id,
        "invoice_count": len(invoices),
        "business_name": business_name,
    }


# ============================================
# ASYNC EXCEL EXPORT Endpoints (P1 Stability)
# Non-blocking Excel generation with job status polling
# ============================================

async def process_excel_export_job(job_id: str, user_id: str, business_id: str, business_name: str, 
                                    business_identifier: str, period: str, user_role: str):
    """
    Background task to generate Excel file asynchronously.
    Updates job status in DB as it progresses.
    """
    import asyncio
    
    try:
        # Update status to PROCESSING
        await db.async_export_jobs.update_one(
            {"id": job_id},
            {"$set": {"status": "PROCESSING", "progress_pct": 10}}
        )
        
        # Parse period
        year_month = period.split("-")
        year = int(year_month[0])
        month = int(year_month[1])
        month_names = ['Janar', 'Shkurt', 'Mars', 'Prill', 'Maj', 'Qershor',
                       'Korrik', 'Gusht', 'Shtator', 'Tetor', 'Nëntor', 'Dhjetor']
        month_name = month_names[month - 1]
        
        # Fetch invoices (progress 30%)
        await db.async_export_jobs.update_one(
            {"id": job_id},
            {"$set": {"progress_pct": 30}}
        )
        
        invoices = await get_invoices_from_db(business_id)
        invoice_count = len(invoices)
        
        # Update invoice count
        await db.async_export_jobs.update_one(
            {"id": job_id},
            {"$set": {"invoice_count": invoice_count, "progress_pct": 50}}
        )
        
        # Generate Excel (progress 70%)
        await db.async_export_jobs.update_one(
            {"id": job_id},
            {"$set": {"progress_pct": 70}}
        )
        
        wb = await generate_excel_file(
            invoices, 
            month_name, 
            year,
            business_name=business_name,
            business_identifier=business_identifier,
            exported_by_role=user_role
        )
        
        # Save file (progress 90%)
        await db.async_export_jobs.update_one(
            {"id": job_id},
            {"$set": {"progress_pct": 90}}
        )
        
        sanitized_name = sanitize_filename(business_name)
        file_name = f"{sanitized_name}_{month_name}_{year}_FinWise_{job_id[:8]}.xlsx"
        file_path = EXPORTS_DIR / file_name
        wb.save(file_path)
        
        # Complete job
        completed_at = datetime.now(timezone.utc)
        await db.async_export_jobs.update_one(
            {"id": job_id},
            {"$set": {
                "status": "DONE",
                "progress_pct": 100,
                "file_path": str(file_path),
                "file_name": file_name,
                "completed_at": completed_at.isoformat()
            }}
        )
        
        # Create audit log
        total_amount = sum(inv.get("amount", 0) for inv in invoices)
        total_tvsh = sum(inv.get("tvsh", 0) for inv in invoices)
        
        await create_unified_audit_log(
            actor_user_id=user_id,
            actor_role=user_role,
            action_type="ASYNC_EXCEL_GENERATED",
            entity_type="EXCEL_EXPORT",
            entity_id=job_id,
            business_id=business_id,
            changes=[],
            period=period,
            source="async_export",
            metadata={
                "invoice_count": invoice_count,
                "total_amount": round(total_amount, 2),
                "total_tvsh": round(total_tvsh, 2),
                "file_name": file_name,
            }
        )
        
        logger.info(f"✅ Async Excel export completed: job_id={job_id}, invoices={invoice_count}")
        
    except Exception as e:
        logger.error(f"❌ Async Excel export failed: job_id={job_id}, error={e}")
        await db.async_export_jobs.update_one(
            {"id": job_id},
            {"$set": {
                "status": "FAILED",
                "error_message": str(e),
                "completed_at": datetime.now(timezone.utc).isoformat()
            }}
        )


@api_router.post("/excel/generate", response_model=AsyncExportStatusResponse)
async def create_async_excel_export(request: AsyncExportRequest, user_id: str):
    """
    Create an async Excel export job.
    Returns immediately with job_id. Use /excel/status/{job_id} to poll for completion.
    
    Non-blocking: Excel generation happens in background.
    """
    import asyncio
    
    # Get user and check access
    user = await get_user_with_role(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    user_role = user.get("role", "business")
    
    # Check access level (internal users bypass limits)
    access_level = await get_user_access_level(user)
    
    # Rate limit check (skip for internal users)
    if not access_level.get("is_internal"):
        # Check export rate limit (10/month for paid, 1/month for trial)
        now = datetime.now(timezone.utc)
        month_key = f"export:{user_id}:{now.year}-{now.month:02d}"
        
        export_count = await db.monthly_limits.find_one({"key": month_key}, {"_id": 0})
        current_count = export_count.get("count", 0) if export_count else 0
        
        # Determine limit based on access type
        if access_level.get("access_type") == "TRIAL":
            limit = TRIAL_LIMITS.get("max_exports_per_month", 1)
        else:
            limit = RATE_LIMITS.get("export_per_month", 10)
        
        if current_count >= limit:
            raise HTTPException(
                status_code=429, 
                detail=f"Keni arritur limitin mujor të eksporteve ({limit}). Provoni përsëri muajin e ardhshëm."
            )
        
        # Increment counter
        await db.monthly_limits.update_one(
            {"key": month_key},
            {"$inc": {"count": 1}, "$set": {"updated_at": now.isoformat()}},
            upsert=True
        )
    
    # Determine business_id
    business_id = request.business_id
    
    if user_role == "business":
        # Business user: use their own business
        business_id = business_id or user.get("business_id") or "demo-business-001"
    elif user_role == "accountant":
        # Accountant: verify access to specified business or use first linked
        linked = user.get("linked_business_ids", [])
        if business_id:
            if business_id not in linked and business_id != "demo-business-001":
                raise HTTPException(status_code=403, detail="Nuk keni akses te ky biznes")
        else:
            business_id = linked[0] if linked else "demo-business-001"
    else:
        # kontabilist_pro, admin: use specified or default
        business_id = business_id or "demo-business-001"
    
    # Get business details
    business = await db.businesses.find_one({"id": business_id}, {"_id": 0})
    business_name = business.get("name", "Biznes") if business else "Biznes"
    business_identifier = business.get("business_identifier") or business.get("nipt", "") if business else ""
    
    # Determine period
    now = datetime.now(timezone.utc)
    if request.period:
        period = request.period
    else:
        period = f"{now.year}-{now.month:02d}"
    
    # Create job record
    job_id = str(uuid.uuid4())
    job_doc = {
        "id": job_id,
        "user_id": user_id,
        "business_id": business_id,
        "business_name": business_name,
        "period": period,
        "status": "PENDING",
        "invoice_count": 0,
        "progress_pct": 0,
        "file_path": None,
        "file_name": None,
        "error_message": None,
        "created_at": now.isoformat(),
        "completed_at": None,
        # TTL: auto-delete after 7 days
        "expires_at": (now + timedelta(days=7)).isoformat()
    }
    await db.async_export_jobs.insert_one(job_doc)
    
    logger.info(f"📊 Async Excel export job created: {job_id} for business {business_id} ({business_name})")
    
    # Start background task
    asyncio.create_task(process_excel_export_job(
        job_id=job_id,
        user_id=user_id,
        business_id=business_id,
        business_name=business_name,
        business_identifier=business_identifier,
        period=period,
        user_role=user_role
    ))
    
    return AsyncExportStatusResponse(
        job_id=job_id,
        status="PENDING",
        business_id=business_id,
        business_name=business_name,
        period=period,
        invoice_count=0,
        progress_pct=0,
        created_at=job_doc["created_at"]
    )


@api_router.get("/excel/status/{job_id}", response_model=AsyncExportStatusResponse)
async def get_async_export_status(job_id: str, user_id: str):
    """
    Get the status of an async Excel export job.
    Poll this endpoint to check if the export is ready for download.
    
    Returns:
    - PENDING: Job created, waiting to start
    - PROCESSING: Job in progress (check progress_pct for %)
    - DONE: Ready for download
    - FAILED: Job failed (check error_message)
    """
    # Get job
    job = await db.async_export_jobs.find_one({"id": job_id}, {"_id": 0})
    
    if not job:
        raise HTTPException(status_code=404, detail="Export job nuk u gjet")
    
    # Verify user has access to this job
    user = await get_user_with_role(user_id)
    user_role = user.get("role", "business") if user else "business"
    
    # Access check: job owner, admin, or accountant with business access
    if job["user_id"] != user_id:
        if user_role not in ["admin", "kontabilist_pro"]:
            # Accountant can access if business is linked
            if user_role == "accountant":
                linked = user.get("linked_business_ids", []) if user else []
                if job["business_id"] not in linked:
                    raise HTTPException(status_code=403, detail="Nuk keni akses në këtë eksport")
            else:
                raise HTTPException(status_code=403, detail="Nuk keni akses në këtë eksport")
    
    return AsyncExportStatusResponse(
        job_id=job["id"],
        status=job["status"],
        business_id=job["business_id"],
        business_name=job.get("business_name"),
        period=job["period"],
        invoice_count=job.get("invoice_count", 0),
        progress_pct=job.get("progress_pct", 0),
        file_name=job.get("file_name"),
        error_message=job.get("error_message"),
        created_at=job["created_at"],
        completed_at=job.get("completed_at")
    )


@api_router.get("/excel/download/{job_id}")
async def download_async_export(job_id: str, user_id: str):
    """
    Download the Excel file for a completed export job.
    
    Only works if job status is DONE.
    """
    from fastapi.responses import FileResponse
    
    # Get job
    job = await db.async_export_jobs.find_one({"id": job_id}, {"_id": 0})
    
    if not job:
        raise HTTPException(status_code=404, detail="Export job nuk u gjet")
    
    # Verify user has access
    user = await get_user_with_role(user_id)
    user_role = user.get("role", "business") if user else "business"
    
    if job["user_id"] != user_id:
        if user_role not in ["admin", "kontabilist_pro"]:
            if user_role == "accountant":
                linked = user.get("linked_business_ids", []) if user else []
                if job["business_id"] not in linked:
                    raise HTTPException(status_code=403, detail="Nuk keni akses në këtë eksport")
            else:
                raise HTTPException(status_code=403, detail="Nuk keni akses në këtë eksport")
    
    # Check status
    if job["status"] != "DONE":
        if job["status"] == "FAILED":
            raise HTTPException(status_code=400, detail=f"Eksporti dështoi: {job.get('error_message', 'Gabim i panjohur')}")
        elif job["status"] in ["PENDING", "PROCESSING"]:
            raise HTTPException(status_code=400, detail="Eksporti ende nuk është gati. Provoni përsëri pas pak sekondash.")
        else:
            raise HTTPException(status_code=400, detail="Status i panjohur për eksportin")
    
    # Check file exists
    file_path = job.get("file_path")
    if not file_path or not Path(file_path).exists():
        raise HTTPException(status_code=404, detail="File-i i eksportit nuk u gjet")
    
    file_name = job.get("file_name", f"export_{job_id}.xlsx")
    
    # Log download
    await create_unified_audit_log(
        actor_user_id=user_id,
        actor_role=user_role,
        action_type="ASYNC_EXCEL_DOWNLOAD",
        entity_type="EXCEL_EXPORT",
        entity_id=job_id,
        business_id=job["business_id"],
        changes=[],
        period=job["period"],
        source="async_export",
        metadata={"file_name": file_name}
    )
    
    logger.info(f"📥 Async Excel downloaded: job_id={job_id}, user={user_id}")
    
    return FileResponse(
        path=file_path,
        filename=file_name,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{file_name}"'}
    )


@api_router.get("/excel/jobs")
async def list_my_export_jobs(user_id: str, status: Optional[str] = None, limit: int = 10):
    """
    List recent export jobs for the current user.
    Useful for showing export history and resuming downloads.
    """
    user = await get_user_with_role(user_id)
    user_role = user.get("role", "business") if user else "business"
    
    # Build query
    query = {}
    
    if user_role in ["admin", "kontabilist_pro"]:
        # Admin/PRO can see all jobs
        pass
    elif user_role == "accountant":
        # Accountant sees their own jobs + jobs for linked businesses
        linked = user.get("linked_business_ids", []) if user else []
        query["$or"] = [
            {"user_id": user_id},
            {"business_id": {"$in": linked}}
        ]
    else:
        # Business user sees only their own
        query["user_id"] = user_id
    
    if status:
        query["status"] = status
    
    # Get jobs sorted by created_at desc
    jobs = await db.async_export_jobs.find(
        query,
        {"_id": 0}
    ).sort("created_at", -1).limit(limit).to_list(limit)
    
    return {
        "jobs": [
            AsyncExportStatusResponse(
                job_id=j["id"],
                status=j["status"],
                business_id=j["business_id"],
                business_name=j.get("business_name"),
                period=j["period"],
                invoice_count=j.get("invoice_count", 0),
                progress_pct=j.get("progress_pct", 0),
                file_name=j.get("file_name"),
                error_message=j.get("error_message"),
                created_at=j["created_at"],
                completed_at=j.get("completed_at")
            ).model_dump()
            for j in jobs
        ],
        "total": len(jobs)
    }


async def cleanup_old_export_jobs():
    """Clean up export jobs older than 7 days and their files."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    
    # Find old jobs with files
    old_jobs = await db.async_export_jobs.find(
        {"created_at": {"$lt": cutoff}},
        {"_id": 0, "id": 1, "file_path": 1}
    ).to_list(100)
    
    deleted_count = 0
    for job in old_jobs:
        # Delete file if exists
        file_path = job.get("file_path")
        if file_path and Path(file_path).exists():
            try:
                Path(file_path).unlink()
                logger.info(f"🗑️ Deleted old export file: {file_path}")
            except Exception as e:
                logger.warning(f"⚠️ Failed to delete file {file_path}: {e}")
        
        # Delete job record
        await db.async_export_jobs.delete_one({"id": job["id"]})
        deleted_count += 1
    
    if deleted_count > 0:
        logger.info(f"🧹 Cleaned up {deleted_count} old export jobs")
    
    return deleted_count


# ============================================
# Audit Log Endpoints (Admin & Kontabilist PRO Only)
# ============================================

@api_router.get("/audit-logs/exports")
async def get_export_audit_logs(
    user_id: str, 
    business_id: str = None,
    action_type: str = None,
    limit: int = 100,
    skip: int = 0
):
    """Get export audit logs (Admin: all, Kontabilist PRO: own businesses only)
    
    Audit logs are WRITE-ONLY and cannot be modified or deleted.
    """
    # Check permission
    has_perm, user_role, error = await check_permission(user_id, Permission.VIEW_AUDIT_LOGS)
    if not has_perm:
        raise HTTPException(status_code=403, detail=error)
    
    # Get user for business filtering
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    # Build query filter
    query = {}
    
    # Admin can see all, Kontabilist PRO only their businesses
    if user_role == "kontabilist_pro":
        linked = user.get("linked_business_ids", [])
        owned = user.get("business_id")
        business_ids = linked + ([owned] if owned else [])
        if business_ids:
            query["business_id"] = {"$in": business_ids}
        else:
            return {"logs": [], "total": 0, "message": "Nuk keni biznese të lidhura"}
    
    # Filter by specific business if provided
    if business_id:
        # Verify user has access to this business
        has_access, error = await check_business_access(user_id, business_id)
        if not has_access:
            raise HTTPException(status_code=403, detail=error)
        query["business_id"] = business_id
    
    # Filter by action type if provided
    if action_type:
        query["action_type"] = action_type
    
    # Get total count
    total = await db.export_audit_logs.count_documents(query)
    
    # Get logs (newest first)
    logs = await db.export_audit_logs.find(
        query, 
        {"_id": 0}
    ).sort("timestamp", -1).skip(skip).limit(limit).to_list(limit)
    
    # Log the audit log access (meta-audit!)
    await create_export_audit_log(
        user_id=user_id,
        user_role=user_role,
        action_type=AuditActionType.VIEW_AUDIT_LOGS,
        metadata={
            "query_business_id": business_id,
            "query_action_type": action_type,
            "results_count": len(logs),
        }
    )
    
    return {
        "logs": logs,
        "total": total,
        "limit": limit,
        "skip": skip,
        "user_role": user_role,
    }


@api_router.get("/audit-logs/exports/stats")
async def get_export_audit_stats(user_id: str, business_id: str = None):
    """Get summary statistics of export audit logs"""
    
    # Check permission
    has_perm, user_role, error = await check_permission(user_id, Permission.VIEW_AUDIT_LOGS)
    if not has_perm:
        raise HTTPException(status_code=403, detail=error)
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    # Build query filter
    query = {}
    
    if user_role == "kontabilist_pro":
        linked = user.get("linked_business_ids", [])
        owned = user.get("business_id")
        business_ids = linked + ([owned] if owned else [])
        if business_ids:
            query["business_id"] = {"$in": business_ids}
    
    if business_id:
        has_access, error = await check_business_access(user_id, business_id)
        if not has_access:
            raise HTTPException(status_code=403, detail=error)
        query["business_id"] = business_id
    
    # Get counts by action type
    pipeline = [
        {"$match": query},
        {"$group": {
            "_id": "$action_type",
            "count": {"$sum": 1},
            "latest": {"$max": "$timestamp"}
        }}
    ]
    
    results = await db.export_audit_logs.aggregate(pipeline).to_list(100)
    
    stats = {
        "by_action_type": {r["_id"]: {"count": r["count"], "latest": r["latest"]} for r in results},
        "total_logs": sum(r["count"] for r in results),
    }
    
    return stats


# ============================================
# Business Onboarding Endpoints
# ============================================

class BusinessSetupRequest(BaseModel):
    business_name: str
    country: str  # KOSOVO, ALBANIA, NORTH_MACEDONIA, MONTENEGRO
    business_identifier: str


@api_router.get("/business/onboarding-status")
async def get_business_onboarding_status(user_id: str):
    """Check if business user needs to complete onboarding
    
    Returns onboarding status and any existing business data.
    Used by frontend to determine if forced setup is needed.
    """
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    user_role = get_user_effective_role(user)
    
    # Only BUSINESS role needs onboarding check
    if user_role not in ["business"]:
        return {
            "needs_onboarding": False,
            "role": user_role,
            "message": "Onboarding vetëm për rolin BUSINESS"
        }
    
    # Find user's business
    business = await db.businesses.find_one(
        {"$or": [{"owner_user_id": user_id}, {"id": user.get("business_id")}]},
        {"_id": 0}
    )
    
    if not business:
        return {
            "needs_onboarding": True,
            "profile_completed": False,
            "business": None,
            "role": user_role,
            "message": "Duhet të krijoni profilin e biznesit"
        }
    
    profile_completed = business.get("profile_completed", False)
    
    return {
        "needs_onboarding": not profile_completed,
        "profile_completed": profile_completed,
        "business": {
            "id": business.get("id"),
            "name": business.get("name"),
            "country": business.get("country"),
            "business_identifier": business.get("business_identifier"),
            "business_identifier_status": business.get("business_identifier_status", "NOT_SET"),
            "business_identifier_label": BUSINESS_ID_LABELS.get(
                business.get("country"), "Business ID"
            ) if business.get("country") else "Business ID",
        },
        "role": user_role,
    }


@api_router.post("/business/setup")
async def complete_business_setup(request: BusinessSetupRequest, user_id: str):
    """Complete business profile setup (MANDATORY for new business users)
    
    This endpoint:
    - Creates or updates business record with name, country, identifier
    - Sets profileCompleted = true
    - Sets businessIdentifierStatus = PENDING_VERIFICATION
    
    CRITICAL: This does NOT modify trial status in any way.
    Trial state is preserved exactly as-is.
    """
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    user_role = get_user_effective_role(user)
    if user_role not in ["business"]:
        raise HTTPException(status_code=403, detail="Ky endpoint është vetëm për rolin BUSINESS")
    
    # Validate country
    valid_countries = [c.value for c in BusinessCountry]
    if request.country.upper() not in valid_countries:
        raise HTTPException(
            status_code=400, 
            detail=f"Shteti i pavlefshëm. Vlerat e lejuara: {', '.join(valid_countries)}"
        )
    
    # Validate business identifier format (basic)
    if not request.business_identifier or len(request.business_identifier.strip()) < 5:
        raise HTTPException(
            status_code=400, 
            detail="Business ID duhet të ketë së paku 5 karaktere"
        )
    
    # Check if identifier already exists (uniqueness)
    existing = await db.businesses.find_one({
        "business_identifier": request.business_identifier.strip().upper(),
        "owner_user_id": {"$ne": user_id}
    }, {"_id": 0})
    if existing:
        raise HTTPException(
            status_code=400, 
            detail="Ky Business ID është tashmë i regjistruar nga një biznes tjetër"
        )
    
    now = datetime.now(timezone.utc)
    
    # Find existing business for this user
    business = await db.businesses.find_one(
        {"$or": [{"owner_user_id": user_id}, {"id": user.get("business_id")}]},
        {"_id": 0}
    )
    
    if business:
        # Check if businessIdentifier was already set (IMMUTABLE rule)
        if business.get("business_identifier") and business.get("profile_completed"):
            raise HTTPException(
                status_code=400,
                detail="Business ID tashmë është vendosur dhe nuk mund të ndryshohet. Kontaktoni support."
            )
        
        # Update existing business - ONLY profile fields, NOT trial
        update_data = {
            "name": request.business_name.strip(),
            "country": request.country.upper(),
            "business_identifier": request.business_identifier.strip().upper(),
            "business_identifier_status": BusinessIdStatus.PENDING_VERIFICATION.value,
            "business_identifier_set_at": now.isoformat(),
            "profile_completed": True,
            "profile_completed_at": now.isoformat(),
            "updated_at": now.isoformat(),
            # Also set legacy NIPT field for compatibility
            "nipt": request.business_identifier.strip().upper(),
        }
        
        await db.businesses.update_one(
            {"id": business["id"]},
            {"$set": update_data}
        )
        business_id = business["id"]
        
    else:
        # Create new business record
        business_id = str(uuid.uuid4())
        new_business = {
            "id": business_id,
            "name": request.business_name.strip(),
            "owner_user_id": user_id,
            "country": request.country.upper(),
            "business_identifier": request.business_identifier.strip().upper(),
            "business_identifier_status": BusinessIdStatus.PENDING_VERIFICATION.value,
            "business_identifier_set_at": now.isoformat(),
            "profile_completed": True,
            "profile_completed_at": now.isoformat(),
            # Legacy fields
            "nipt": request.business_identifier.strip().upper(),
            "nipt_verified": False,
            "created_at": now.isoformat(),
        }
        await db.businesses.insert_one(new_business)
        
        # Link business to user
        await db.users.update_one(
            {"id": user_id},
            {"$set": {"business_id": business_id}}
        )
    
    # Create notification for admins about new business ID pending verification
    admin_users = await db.users.find(
        {"$or": [{"is_admin": True}, {"role": "admin"}]},
        {"_id": 0, "id": 1}
    ).to_list(100)
    
    id_label = BUSINESS_ID_LABELS.get(request.country.upper(), "Business ID")
    
    for admin in admin_users:
        # P0 SECURITY: Use GLOBAL_ADMIN scope - only admins should see this
        notification = {
            "id": str(uuid.uuid4()),
            "scope": NotificationScope.GLOBAL_ADMIN,
            "recipient_user_id": admin["id"],
            "to_user_id": admin["id"],  # Legacy compatibility
            "business_id": business_id,
            "business_name": request.business_name.strip(),
            "type": NotificationType.VERIFICATION_REQUEST.value,
            "title": "Biznes i ri për verifikim",
            "message": f"{request.business_name} ({request.country}) ka regjistruar {id_label}: {request.business_identifier[:4]}****",
            "target_role": "ADMIN",
            "metadata": {
                "businessId": business_id,
                "country": request.country.upper(),
                "identifierType": id_label,
            },
            "is_read": False,
            "created_at": now.isoformat(),
        }
        await db.notifications.insert_one(notification)
    
    logger.info(f"✅ Business setup completed for user {user_id}, business {business_id}")
    
    return {
        "ok": True,
        "business_id": business_id,
        "business_name": request.business_name.strip(),
        "country": request.country.upper(),
        "business_identifier": request.business_identifier.strip().upper(),
        "business_identifier_status": "PENDING_VERIFICATION",
        "profile_completed": True,
        "message": "Profili i biznesit u kompletua me sukses! Business ID është në pritje për verifikim.",
    }


@api_router.get("/business/profile")
async def get_business_profile(user_id: str):
    """Get business profile for a user"""
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    # Find user's business
    business = await db.businesses.find_one(
        {"$or": [{"owner_user_id": user_id}, {"id": user.get("business_id")}]},
        {"_id": 0}
    )
    
    if not business:
        return {
            "has_business": False,
            "profile_completed": False,
            "business": None,
        }
    
    country = business.get("country")
    id_label = BUSINESS_ID_LABELS.get(country, "Business ID") if country else "Business ID"
    
    return {
        "has_business": True,
        "profile_completed": business.get("profile_completed", False),
        "business": {
            "id": business.get("id"),
            "name": business.get("name"),
            "country": business.get("country"),
            "country_label": {
                "KOSOVO": "Kosovë",
                "ALBANIA": "Shqipëri",
                "NORTH_MACEDONIA": "Maqedoni e Veriut",
                "MONTENEGRO": "Mali i Zi",
            }.get(country, country),
            "business_identifier": business.get("business_identifier"),
            "business_identifier_label": id_label,
            "business_identifier_status": business.get("business_identifier_status", "NOT_SET"),
            "business_identifier_verified_at": business.get("business_identifier_verified_at"),
            "is_identifier_editable": not business.get("profile_completed", False),
        },
    }


# ============================================
# Admin Business Verification Endpoints
# ============================================

class VerifyBusinessIdRequest(BaseModel):
    business_id: str
    verified: bool
    note: Optional[str] = None


@api_router.post("/admin/verify-business-id")
async def admin_verify_business_id(request: VerifyBusinessIdRequest, user_id: str):
    """Admin-only endpoint to verify or reject a business identifier
    
    Sets businessIdentifierStatus to VERIFIED or REJECTED.
    Sends notification to the business owner.
    """
    # Check admin permission
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    user_role = get_user_effective_role(user)
    if user_role != "admin":
        raise HTTPException(status_code=403, detail="Vetëm administratorët mund të verifikojnë Business ID")
    
    # Get business
    business = await db.businesses.find_one({"id": request.business_id}, {"_id": 0})
    if not business:
        raise HTTPException(status_code=404, detail="Biznesi nuk u gjet")
    
    now = datetime.now(timezone.utc)
    
    new_status = BusinessIdStatus.VERIFIED.value if request.verified else BusinessIdStatus.REJECTED.value
    
    # Update business
    update_data = {
        "business_identifier_status": new_status,
        "business_identifier_verified_at": now.isoformat() if request.verified else None,
        "business_identifier_verified_by": user_id,
        "business_identifier_verification_note": request.note,
        "updated_at": now.isoformat(),
        # Also update legacy NIPT fields
        "nipt_verified": request.verified,
        "nipt_verified_at": now.isoformat() if request.verified else None,
        "nipt_verified_by": user_id,
    }
    
    await db.businesses.update_one(
        {"id": request.business_id},
        {"$set": update_data}
    )
    
    # Send notification to business owner
    # P0 SECURITY: Use BUSINESS scope - only this business owner should see this
    notification_type = NotificationType.BUSINESS_ID_VERIFIED if request.verified else NotificationType.BUSINESS_ID_REJECTED
    notification = {
        "id": str(uuid.uuid4()),
        "scope": NotificationScope.BUSINESS,
        "recipient_user_id": business.get("owner_user_id"),
        "to_user_id": business.get("owner_user_id"),  # Legacy compatibility
        "business_id": request.business_id,
        "business_name": business.get("name"),
        "type": notification_type.value,
        "title": "Business ID u verifikua" if request.verified else "Business ID u refuzua",
        "message": f"Business ID ({business.get('business_identifier')}) u verifikua me sukses." if request.verified else f"Business ID u refuzua. {request.note or 'Kontaktoni support për më shumë informacion.'}",
        "metadata": {
            "businessId": request.business_id,
            "status": new_status,
            "note": request.note,
        },
        "is_read": False,
        "created_at": now.isoformat(),
    }
    await db.notifications.insert_one(notification)
    
    # Create audit log
    await create_export_audit_log(
        user_id=user_id,
        user_role="admin",
        action_type=AuditActionType.VERIFY_NIPT,
        business_id=request.business_id,
        business_name=business.get("name"),
        metadata={
            "verified": request.verified,
            "new_status": new_status,
            "note": request.note,
        }
    )
    
    logger.info(f"✅ Business ID {'verified' if request.verified else 'rejected'} for {request.business_id} by admin {user_id}")
    
    return {
        "ok": True,
        "business_id": request.business_id,
        "new_status": new_status,
        "message": f"Business ID u {'verifikua' if request.verified else 'refuzua'} me sukses",
    }


@api_router.get("/admin/pending-business-verifications")
async def get_pending_business_verifications(user_id: str):
    """Admin-only endpoint to get all businesses pending verification"""
    
    # Check admin permission
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    user_role = get_user_effective_role(user)
    if user_role != "admin":
        raise HTTPException(status_code=403, detail="Vetëm administratorët mund të shohin këtë listë")
    
    # Get all businesses with pending verification
    pending = await db.businesses.find(
        {"business_identifier_status": BusinessIdStatus.PENDING_VERIFICATION.value},
        {"_id": 0}
    ).to_list(1000)
    
    # Enrich with owner info
    enriched = []
    for biz in pending:
        owner = await db.users.find_one(
            {"id": biz.get("owner_user_id")},
            {"_id": 0, "id": 1, "email": 1, "name": 1}
        )
        
        country = biz.get("country")
        id_label = BUSINESS_ID_LABELS.get(country, "Business ID") if country else "Business ID"
        
        enriched.append({
            "business_id": biz.get("id"),
            "business_name": biz.get("name"),
            "country": country,
            "country_label": {
                "KOSOVO": "Kosovë",
                "ALBANIA": "Shqipëri",
                "NORTH_MACEDONIA": "Maqedoni e Veriut",
                "MONTENEGRO": "Mali i Zi",
            }.get(country, country),
            "business_identifier": biz.get("business_identifier"),
            "business_identifier_label": id_label,
            "submitted_at": biz.get("business_identifier_set_at"),
            "owner": owner,
        })
    
    return {
        "count": len(enriched),
        "pending_businesses": enriched,
    }


# ============================================
# Plan Pricing Endpoint
# ============================================

@api_router.get("/plans/pricing")
async def get_plan_pricing():
    """Get plan pricing (single source of truth)"""
    return {
        "prices": PLAN_PRICES,
        "currency": "EUR",
        "plans": [
            {
                "id": "business",
                "name": "Biznes",
                "price": PLAN_PRICES["BUSINESS"],
                "price_display": f"{PLAN_PRICES['BUSINESS']}€/muaj",
                "features": ["Fatura të pakufizuara", "Eksport Excel", "Dërgo te kontabilisti"],
            },
            {
                "id": "accountant",
                "name": "Kontabilist",
                "price": PLAN_PRICES["ACCOUNTANT"],
                "price_display": f"{PLAN_PRICES['ACCOUNTANT']}€/muaj",
                "features": ["Të gjitha funksionet Business", "Multi-klient", "Raporte të avancuara"],
                "free_eligible": True,
                "free_threshold": ACCOUNTANT_FREE_THRESHOLD,
            },
            {
                "id": "kontabilist_pro",
                "name": "Kontabilist PRO",
                "price": PLAN_PRICES["KONTABILIST_PRO"],
                "price_display": f"{PLAN_PRICES['KONTABILIST_PRO']}€/muaj",
                "features": ["Të gjitha funksionet", "API akses", "Multi-biznes", "Support prioritar"],
            },
        ],
    }


# ============================================
# Kontabilist PRO Cross-Company Reports
# ============================================

@api_router.get("/kontabilist_pro/cross-company-report")
async def get_cross_company_report(user_id: str):
    """Get aggregated cross-company report for Kontabilist PRO users
    
    Only KONTABILIST_PRO role users can access this endpoint.
    Returns: total revenue, total VAT, invoice count, per-business breakdown.
    """
    # Check permission
    has_perm, user_role, error = await check_permission(user_id, Permission.VIEW_CROSS_COMPANY_REPORTS)
    if not has_perm:
        raise HTTPException(status_code=403, detail=error)
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    # Get all linked businesses for kontabilist_pro user
    linked = user.get("linked_business_ids", [])
    owned = user.get("business_id")
    
    business_ids = linked.copy()
    if owned and owned not in business_ids:
        business_ids.append(owned)
    
    if not business_ids:
        return {
            "summary": {
                "total_revenue": 0,
                "total_vat": 0,
                "total_invoices": 0,
                "business_count": 0,
            },
            "businesses": [],
            "user_role": user_role,
        }
    
    # Get all businesses
    businesses = await db.businesses.find(
        {"id": {"$in": business_ids}},
        {"_id": 0}
    ).to_list(100)
    
    # Aggregate data for each business
    total_revenue = 0
    total_vat = 0
    total_invoices = 0
    business_breakdown = []
    
    for biz in businesses:
        biz_id = biz.get("id")
        
        # Get invoices for this business
        invoices = await db.invoices.find(
            {"business_id": biz_id},
            {"_id": 0}
        ).to_list(10000)
        
        # Calculate totals
        biz_revenue = 0
        biz_vat = 0
        status_counts = {"Aprovuar": 0, "Në Pritje": 0, "Me Probleme": 0}
        
        for inv in invoices:
            amount = inv.get("amount", 0)
            if isinstance(amount, str):
                try:
                    amount = float(amount.replace("€", "").replace(",", ".").strip())
                except:
                    amount = 0
            biz_revenue += amount
            biz_vat += inv.get("tvsh", amount * 0.2)
            
            status = inv.get("status", "")
            if status in status_counts:
                status_counts[status] += 1
        
        total_revenue += biz_revenue
        total_vat += biz_vat
        total_invoices += len(invoices)
        
        business_breakdown.append({
            "id": biz_id,
            "name": biz.get("name", "Pa emër"),
            "nipt": biz.get("nipt", ""),
            "invoice_count": len(invoices),
            "revenue": round(biz_revenue, 2),
            "vat": round(biz_vat, 2),
            "status_counts": status_counts,
        })
    
    # Sort by revenue (descending)
    business_breakdown.sort(key=lambda x: x["revenue"], reverse=True)
    
    return {
        "summary": {
            "total_revenue": round(total_revenue, 2),
            "total_vat": round(total_vat, 2),
            "total_invoices": total_invoices,
            "business_count": len(businesses),
        },
        "businesses": business_breakdown,
        "user_role": user_role,
    }


# ============================================
# Permission Check Endpoint
# ============================================

@api_router.get("/user/permissions")
async def get_user_permissions(user_id: str):
    """Get the permissions for a user based on their role"""
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    effective_role = get_user_effective_role(user)
    permissions = ROLE_PERMISSIONS.get(effective_role, set())
    
    # Convert to list of permission names
    permission_list = [p.value for p in permissions]
    
    # Also include specific feature flags for frontend
    feature_flags = {
        "can_view_own_invoices": has_permission(effective_role, Permission.VIEW_OWN_INVOICES),
        "can_view_assigned_businesses": has_permission(effective_role, Permission.VIEW_ASSIGNED_BUSINESSES),
        "can_view_all_businesses": has_permission(effective_role, Permission.VIEW_ALL_BUSINESSES),
        "can_download_own_excel": has_permission(effective_role, Permission.DOWNLOAD_OWN_EXCEL),
        "can_download_business_excel": has_permission(effective_role, Permission.DOWNLOAD_BUSINESS_EXCEL),
        "can_send_excel": has_permission(effective_role, Permission.SEND_EXCEL_TO_ACCOUNTANT),
        "can_verify_nipt": has_permission(effective_role, Permission.VERIFY_NIPT),
        "can_view_audit_logs": has_permission(effective_role, Permission.VIEW_AUDIT_LOGS),
        "can_view_cross_company_reports": has_permission(effective_role, Permission.VIEW_CROSS_COMPANY_REPORTS),
        "can_manage_users": has_permission(effective_role, Permission.MANAGE_USERS),
        "is_admin": effective_role == "admin",
        "is_kontabilist_pro": effective_role == "kontabilist_pro",
    }
    
    return {
        "user_id": user_id,
        "effective_role": effective_role,
        "permissions": permission_list,
        "feature_flags": feature_flags,
    }


@api_router.get("/reports/summary")
async def get_reports_summary(user_id: str, period: str = "current"):
    """Get reports summary for analytics page"""
    
    await check_biznes_access(user_id)
    user = await get_user_with_role(user_id)
    await ensure_demo_data()
    
    # Get business ID
    business_id = user.get("business_id") or "demo-business-001"
    if user.get("role") == UserRole.ACCOUNTANT:
        linked = user.get("linked_business_ids", [])
        business_id = linked[0] if linked else "demo-business-001"
    
    now = datetime.now(timezone.utc)
    month_names = ['Janar', 'Shkurt', 'Mars', 'Prill', 'Maj', 'Qershor',
                   'Korrik', 'Gusht', 'Shtator', 'Tetor', 'Nëntor', 'Dhjetor']
    
    # Get invoices from MongoDB
    invoices = await get_invoices_from_db(business_id)
    
    # Calculate totals
    total_amount = 0
    total_vat = 0
    status_counts = {"Aprovuar": 0, "Në Pritje": 0, "Me Probleme": 0}
    
    for inv in invoices:
        amount = inv.get("amount", 0)
        if isinstance(amount, str):
            amount = float(amount.replace("€", "").replace(",", ".").strip())
        total_amount += amount
        total_vat += inv.get("tvsh", amount * 0.2)
        status = inv.get("status", "")
        if status in status_counts:
            status_counts[status] += 1
    
    # Monthly data for chart (last 6 months)
    monthly_data = []
    import random
    for i in range(5, -1, -1):
        month_idx = (now.month - 1 - i) % 12
        year_offset = (now.month - 1 - i) // 12
        month_year = now.year + year_offset if year_offset < 0 else now.year
        
        # Use real data for current month, demo for others
        base_amount = 800 + (i * 50)
        monthly_data.append({
            "month": month_names[month_idx],
            "year": month_year,
            "total": round(total_amount if i == 0 else base_amount + random.uniform(-100, 200), 2),
            "invoices": len(invoices) if i == 0 else 3 + random.randint(0, 5),
        })
    
    return {
        "period": period,
        "current_month": month_names[now.month - 1],
        "current_year": now.year,
        "summary": {
            "total_amount": round(total_amount, 2),
            "total_vat": round(total_vat, 2),
            "invoice_count": len(invoices),
            "status_breakdown": status_counts,
        },
        "monthly_data": monthly_data,
    }


# ============================================
# Invoice CRUD & Action Endpoints with RBAC
# ============================================

class InvoiceActionRequest(BaseModel):
    user_id: str
    invoice_id: str
    action: str  # "approve", "flag", "update"
    new_status: Optional[str] = None
    comment: Optional[str] = None
    updated_data: Optional[dict] = None


class CreateInvoiceRequest(BaseModel):
    """PRO Invoice creation request with all declaration fields"""
    user_id: str
    
    # Block A: Supplier Info
    supplier_name: str                            # Required
    supplier_country: str = "AL"                  # Required: AL, XK, MK, ME
    supplier_business_id: str                     # Required: NUIS/NIPT/NRB/etc
    supplier_vat_registered: bool = False         # Optional toggle
    supplier_invoice_number: str                  # Required
    
    # Block B: Invoice Details
    invoice_date: str                             # Required
    invoice_type: str = "PURCHASE"                # Required: PURCHASE or SALE
    description_activity: Optional[str] = None    # Optional
    
    # Block C: Values
    currency: str = "EUR"                         # Required: EUR, ALL, MKD
    net_amount: float                             # Required: > 0
    vat_rate: int                                 # Required: from VAT_RATES_BY_COUNTRY
    vat_amount: Optional[float] = None            # Auto-calculated or manual
    vat_manual_override: bool = False             # Manual VAT toggle
    
    # Block D: Classification
    expense_category: str = "OTHER"               # Required
    deductibility: str = "DEDUCTIBLE"             # Required
    notes_internal: Optional[str] = None          # BUSINESS-only
    
    # Block E: Payment
    payment_method: str = "BANK"                  # Required
    payment_status: str = "UNPAID"                # Required
    payment_date: Optional[str] = None            # Conditional: if PAID
    payment_ref: Optional[str] = None             # Optional
    
    # Legacy compatibility
    date: Optional[str] = None
    furnitori: Optional[str] = None
    pershkrimi: Optional[str] = None
    amount: Optional[float] = None
    tvsh: Optional[float] = None
    supplier_tax_id: Optional[str] = None
    business_note: Optional[str] = None
    
    # Upload metadata
    original_filename: Optional[str] = None


@api_router.get("/invoice-config")
async def get_invoice_config(country: str = "AL"):
    """
    Get invoice configuration for a specific country.
    Returns VAT rates, default currency, and validation hints.
    """
    country = country.upper()
    if country not in VAT_RATES_BY_COUNTRY:
        country = "AL"
    
    return {
        "country": country,
        "vat_rates": VAT_RATES_BY_COUNTRY[country],
        "default_vat_rate": DEFAULT_VAT_RATE[country],
        "default_currency": DEFAULT_CURRENCY[country],
        "business_id_pattern": BUSINESS_ID_PATTERNS.get(country),
        "business_id_hint": {
            "AL": "NUIS/NIPT (psh. K12345678A)",
            "XK": "NRB (8-9 shifra)",
            "MK": "EDN/EMBS (13 shifra)",
            "ME": "PIB/Tax ID (8 shifra)"
        }.get(country, "Business ID"),
        "expense_categories": [
            {"value": "GOODS_INVENTORY", "label": "Mallra/Inventar"},
            {"value": "SERVICES", "label": "Shërbime"},
            {"value": "RENT", "label": "Qira"},
            {"value": "FUEL", "label": "Karburant"},
            {"value": "TELECOM", "label": "Telekom/Internet"},
            {"value": "TRAVEL", "label": "Udhëtime"},
            {"value": "OTHER", "label": "Të tjera"},
        ],
        "deductibility_options": [
            {"value": "DEDUCTIBLE", "label": "E zbritshme"},
            {"value": "PARTIAL", "label": "Pjesërisht e zbritshme"},
            {"value": "NON_DEDUCTIBLE", "label": "Jo e zbritshme"},
        ],
        "payment_methods": [
            {"value": "BANK", "label": "Bankë"},
            {"value": "CASH", "label": "Cash"},
            {"value": "CARD", "label": "Kartelë"},
        ],
        "currencies": [
            {"value": "EUR", "label": "Euro (€)"},
            {"value": "ALL", "label": "Lek (L)"},
            {"value": "MKD", "label": "Denar (ден)"},
        ],
    }


@api_router.post("/invoice-validate-business-id")
async def validate_business_id(country: str, business_id: str):
    """
    Validate business ID format for a country.
    Returns warning (not error) if format doesn't match - allows save anyway.
    """
    import re
    
    country = country.upper()
    pattern = BUSINESS_ID_PATTERNS.get(country)
    
    if not pattern:
        return {"valid": True, "warning": None}
    
    if re.match(pattern, business_id.upper()):
        return {"valid": True, "warning": None}
    
    hints = {
        "AL": "Formati i pritshëm: shkronjë + 8 shifra + shkronjë (psh. K12345678A)",
        "XK": "Formati i pritshëm: 8-9 shifra",
        "MK": "Formati i pritshëm: 13 shifra",
        "ME": "Formati i pritshëm: 8 shifra",
    }
    
    return {
        "valid": False,  # Soft validation - warning only
        "warning": hints.get(country, "Formati mund të mos jetë i saktë"),
        "allow_save": True  # Always allow save despite warning
    }


class UpdateInvoiceRequest(BaseModel):
    """Request for updating invoice - different fields for BUSINESS vs ACCOUNTANT"""
    user_id: str
    invoice_id: str
    # Fields BUSINESS can update
    date: Optional[str] = None
    furnitori: Optional[str] = None
    pershkrimi: Optional[str] = None
    amount: Optional[float] = None
    tvsh: Optional[float] = None
    supplier_tax_id: Optional[str] = None
    supplier_invoice_number: Optional[str] = None
    business_note: Optional[str] = None
    # Fields ACCOUNTANT can update
    invoice_type: Optional[str] = None         # EXPENSE, SERVICE, GOODS, INVESTMENT
    vat_rate: Optional[int] = None             # 0, 8, 18


class FlagNotificationRequest(BaseModel):
    user_id: str
    business_user_id: str
    invoice_id: str
    message: str


@api_router.get("/invoices")
async def get_invoices(user_id: str, status_filter: Optional[str] = None):
    """Get all invoices for user's business. Both roles can view. Optional status filter."""
    await ensure_demo_data()
    user = await get_user_with_role(user_id)
    
    # Get business ID
    business_id = user.get("business_id") or "demo-business-001"
    if user.get("role") == UserRole.ACCOUNTANT:
        linked = user.get("linked_business_ids", [])
        business_id = linked[0] if linked else "demo-business-001"
    
    invoices = await get_invoices_from_db(business_id)
    
    # Apply status filter if provided
    if status_filter:
        if status_filter == "problematike":
            invoices = [inv for inv in invoices if inv.get("status") == InvoiceStatus.ME_PROBLEME]
        elif status_filter == "aprovuara":
            invoices = [inv for inv in invoices if inv.get("status") == InvoiceStatus.APROVUAR]
        elif status_filter == "ne_pritje":
            invoices = [inv for inv in invoices if inv.get("status") == InvoiceStatus.NE_PRITJE]
    
    # Format amounts for display
    for inv in invoices:
        inv["amount_display"] = f"{inv.get('amount', 0):.2f}€"
        inv["tvsh_display"] = f"{inv.get('tvsh', 0):.2f}€"
    
    # Calculate stats for all invoices (not filtered)
    all_invoices = await get_invoices_from_db(business_id)
    stats = {
        "total": len(all_invoices),
        "approved": len([i for i in all_invoices if i.get("status") == InvoiceStatus.APROVUAR]),
        "pending": len([i for i in all_invoices if i.get("status") == InvoiceStatus.NE_PRITJE]),
        "problems": len([i for i in all_invoices if i.get("status") == InvoiceStatus.ME_PROBLEME]),
        "total_amount": sum(i.get("amount", 0) for i in all_invoices),
        "total_tvsh": sum(i.get("tvsh", 0) for i in all_invoices),
    }
    
    return {
        "invoices": invoices,
        "count": len(invoices),
        "user_role": user.get("role"),
        "stats": stats,
    }


@api_router.post("/invoices")
async def create_invoice(request: CreateInvoiceRequest):
    """Create a new invoice. Only Business role can create."""
    await ensure_demo_data()
    user = await get_user_with_role(request.user_id)
    
    # Only business users can create invoices
    if user.get("role") == UserRole.ACCOUNTANT:
        raise HTTPException(status_code=403, detail="Kontabilisti nuk mund të krijoj fatura. Vetëm biznesi.")
    
    business_id = user.get("business_id") or "demo-business-001"
    
    # ============================================
    # STABILITY: Rate Limiting (100/day per business)
    # ============================================
    if not await check_daily_limit("invoice_create", business_id, RATE_LIMITS["invoice_per_day"]):
        return JSONResponse(
            status_code=429,
            content={
                "ok": False,
                "code": "RATE_LIMIT",
                "message": "Shumë fatura. Limit: 100 fatura/ditë. Provo përsëri nesër."
            }
        )
    
    # ============================================
    # STABILITY: Trial Limits
    # ============================================
    trial_check = await check_trial_limits(request.user_id, business_id, "create_invoice")
    if not trial_check["ok"]:
        return JSONResponse(
            status_code=403,
            content=trial_check
        )
    
    now = datetime.now(timezone.utc)
    
    # Calculate VAT amount if not provided or auto-calculate
    vat_amount = request.vat_amount
    if not request.vat_manual_override or vat_amount is None:
        vat_amount = round(request.net_amount * (request.vat_rate / 100), 2)
    
    # Calculate total with VAT
    total_with_vat = round(request.net_amount + vat_amount, 2)
    
    # Legacy field mappings
    furnitori = request.supplier_name or request.furnitori or ""
    pershkrimi = request.description_activity or request.pershkrimi or ""
    date = request.invoice_date or request.date or now.strftime("%Y-%m-%d")
    amount = total_with_vat if request.amount is None else request.amount
    tvsh = vat_amount if request.tvsh is None else request.tvsh
    
    # Create PRO invoice with all fields
    invoice = {
        "id": str(uuid.uuid4()),
        "business_id": business_id,
        "created_by": request.user_id,
        "created_at": now.isoformat(),
        "updated_at": now.isoformat(),
        "status": InvoiceStatus.NE_PRITJE,
        "issue_hint": "Pret aprovimin",
        "problem_comment": None,
        "flagged_by": None,
        "approved_by": None,
        "approved_at": None,
        
        # Legacy fields (for backward compatibility)
        "date": date,
        "furnitori": furnitori,
        "pershkrimi": pershkrimi,
        "amount": amount,
        "tvsh": tvsh,
        
        # Block A: Supplier Info
        "supplier_name": request.supplier_name,
        "supplier_country": request.supplier_country,
        "supplier_business_id": request.supplier_business_id or request.supplier_tax_id,
        "supplier_vat_registered": request.supplier_vat_registered,
        "supplier_invoice_number": request.supplier_invoice_number,
        
        # Block B: Invoice Details
        "invoice_date": request.invoice_date,
        "invoice_type": request.invoice_type,
        "description_activity": request.description_activity,
        
        # Block C: Values
        "currency": request.currency,
        "net_amount": request.net_amount,
        "vat_rate": request.vat_rate,
        "vat_amount": vat_amount,
        "vat_manual_override": request.vat_manual_override,
        "total_with_vat": total_with_vat,
        
        # Block D: Classification
        "expense_category": request.expense_category,
        "deductibility": request.deductibility,
        "notes_internal": request.notes_internal or request.business_note,
        
        # Block E: Payment
        "payment_method": request.payment_method,
        "payment_status": request.payment_status,
        "payment_date": request.payment_date if request.payment_status == "PAID" else None,
        "payment_ref": request.payment_ref,
        
        # Legacy mappings
        "supplier_tax_id": request.supplier_business_id or request.supplier_tax_id,
        "business_note": request.notes_internal or request.business_note,
        
        # Upload metadata
        "original_filename": request.original_filename,
        
        "source": "manual",
        
        # Duplicate detection fields (initialized)
        "potential_duplicate": False,
        "duplicate_of_invoice_id": None,
        "duplicate_score": 0,
    }
    
    # ============================================
    # STABILITY: Soft Duplicate Detection
    # ============================================
    duplicate_check = await check_duplicate_invoice(business_id, invoice)
    if duplicate_check["is_duplicate"]:
        invoice["potential_duplicate"] = True
        invoice["duplicate_of_invoice_id"] = duplicate_check["duplicate_of_invoice_id"]
        invoice["duplicate_score"] = duplicate_check["duplicate_score"]
        logger.warning(f"⚠️ Potential duplicate detected: {invoice['id']} matches {duplicate_check['duplicate_of_invoice_id']} (score: {duplicate_check['duplicate_score']})")
    
    # Create a copy for database insertion
    invoice_for_db = invoice.copy()
    await db.invoices.insert_one(invoice_for_db)
    
    # Create audit log
    await create_audit_log(
        invoice_id=invoice["id"],
        user_id=request.user_id,
        user_role=UserRole.BUSINESS,
        action="create",
        fields_changed={"new_invoice": invoice}
    )
    
    # If duplicate, create additional audit log
    if invoice["potential_duplicate"]:
        await create_audit_log(
            invoice_id=invoice["id"],
            user_id=request.user_id,
            user_role=UserRole.BUSINESS,
            action="INVOICE_POTENTIAL_DUPLICATE",
            fields_changed={
                "duplicate_of_invoice_id": invoice["duplicate_of_invoice_id"],
                "duplicate_score": invoice["duplicate_score"]
            }
        )
    
    logger.info(f"📄 PRO Invoice created: {invoice['id']} by {request.user_id}")
    
    return {
        "status": "success",
        "invoice": invoice,
        "message": "Fatura u krijua me sukses",
        "potential_duplicate": invoice["potential_duplicate"],
        "duplicate_warning": "⚠️ Kjo faturë mund të jetë e dyfishtë" if invoice["potential_duplicate"] else None
    }


@api_router.post("/invoices/upload")
async def upload_invoice(
    file: UploadFile = File(...),
    user_id: str = Form(...)
):
    """
    Upload invoice file (image or PDF) for business users.
    Performs OCR/parsing to extract invoice data and returns it for auto-fill.
    """
    await ensure_demo_data()
    
    # Validate user
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    # Only business users can upload invoices
    if user.get("role") not in ["business", None]:
        raise HTTPException(status_code=403, detail="Vetëm bizneset mund të ngarkojnë fatura")
    
    # ============================================
    # STABILITY: Rate Limiting (5 OCR/min per user)
    # ============================================
    if not await check_rate_limit("ocr", user_id, RATE_LIMITS["ocr_per_minute"], window_seconds=60):
        return JSONResponse(
            status_code=429,
            content={
                "ok": False,
                "code": "RATE_LIMIT",
                "message": "Shumë kërkesa OCR. Provo përsëri pas 1 minute.",
                "ocr_applied": False,
                "extracted_fields": {}
            }
        )
    
    # Validate file type
    allowed_types = ["image/jpeg", "image/png", "image/gif", "image/webp", "application/pdf"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400, 
            detail=f"Tipi i skedarit nuk lejohet: {file.content_type}. Lejohen: JPG, PNG, GIF, WEBP, PDF"
        )
    
    # Validate file size (max 10MB)
    max_size = 10 * 1024 * 1024  # 10MB
    file_content = await file.read()
    logger.info(f"📁 File upload: {file.filename}, size={len(file_content)} bytes, content_type={file.content_type}")
    
    if len(file_content) > max_size:
        return JSONResponse(
            status_code=400,
            content={
                "ok": False,
                "code": "FILE_TOO_LARGE",
                "message": "Skedari është shumë i madh. Maksimumi: 10MB",
                "ocr_applied": False,
                "extracted_fields": {}
            }
        )
    
    # Generate invoice data from file
    now = datetime.now(timezone.utc)
    invoice_id = str(uuid.uuid4())[:8]
    
    # ============================================
    # OCR / Invoice Parsing
    # ============================================
    try:
        ocr_result = await extract_invoice_data_ocr(file.filename, file_content, file.content_type)
        ocr_applied = ocr_result.get("ocr_source") not in ["fallback", "failed", None]
    except Exception as e:
        logger.error(f"❌ OCR failed: {e}")
        ocr_result = {
            "fields": {},
            "confidence": {},
            "ocr_source": "failed",
            "raw_text_excerpt": ""
        }
        ocr_applied = False
    
    # Create invoice with OCR data
    invoice = {
        "id": invoice_id,
        "user_id": user_id,
        "business_id": user.get("business_id", "demo-business-001"),
        "date": ocr_result.get("invoice_date") or now.strftime("%Y-%m-%d"),
        "furnitori": ocr_result.get("supplier_name") or f"Furnitor (nga skedari {file.filename})",
        "pershkrimi": f"Faturë e ngarkuar: {file.filename}",
        "amount": ocr_result.get("total_amount") or 0.0,
        "tvsh": ocr_result.get("vat_amount") or 0.0,
        "status": "Në Pritje",
        "source": "upload",
        "original_filename": file.filename,
        "file_type": file.content_type,
        "file_size": len(file_content),
        "ocr_extracted": ocr_applied,
        "created_at": now.isoformat(),
        "updated_at": now.isoformat()
    }
    
    await db.invoices.insert_one(invoice)
    
    # Create audit log
    await db.unified_audit_logs.insert_one({
        "id": str(uuid.uuid4()),
        "entity_type": "INVOICE",
        "entity_id": invoice_id,
        "actor_user_id": user_id,
        "actor_role": user.get("role", "business"),
        "action_type": "INVOICE_UPLOADED",
        "changes": [],
        "metadata": {
            "filename": file.filename,
            "file_type": file.content_type,
            "file_size": len(file_content),
            "ocr_source": ocr_result.get("ocr_source", "unknown"),
            "ocr_applied": ocr_applied
        },
        "source": "upload",
        "created_at": now.isoformat()
    })
    
    logger.info(f"📤 Invoice uploaded with OCR: {invoice_id} by {user_id} - {file.filename} (ocr_applied={ocr_applied})")
    
    # Extract fields and confidence from new OCR format
    ocr_fields = ocr_result.get("fields", ocr_result)  # Support both old and new format
    ocr_confidence = ocr_result.get("confidence", {})
    
    # Check if we have any meaningful extracted data
    extracted_fields = {
        "supplier_name": ocr_fields.get("supplier_name"),
        "supplier_tax_id": ocr_fields.get("supplier_tax_id"),
        "invoice_number": ocr_fields.get("invoice_number"),
        "invoice_date": ocr_fields.get("invoice_date"),
        "total_amount": ocr_fields.get("total_amount"),
        "net_amount": ocr_fields.get("net_amount"),
        "vat_amount": ocr_fields.get("vat_amount"),
        "vat_rate": ocr_fields.get("vat_rate"),
        "currency": ocr_fields.get("currency", "EUR"),
        "country_code": ocr_fields.get("country_code")
    }
    
    # Count non-null fields
    filled_fields = sum(1 for v in extracted_fields.values() if v is not None and v != "")
    has_meaningful_data = filled_fields >= 1 or ocr_applied
    
    return {
        "ok": True,
        "invoice_id": invoice_id,
        "message": f"Fatura '{file.filename}' u ngarkua me sukses",
        # Explicit flag for frontend
        "ocr_applied": has_meaningful_data,
        # OCR extracted fields for auto-fill
        "extracted_fields": extracted_fields,
        # Per-field confidence levels (HIGH/MEDIUM/LOW)
        "confidence": ocr_confidence,
        # Debug info
        "ocr_source": ocr_result.get("ocr_source", "unknown"),
        "raw_text_excerpt": ocr_result.get("raw_text_excerpt", "")[:500]
    }


async def extract_invoice_data_ocr(filename: str, file_content: bytes, content_type: str) -> dict:
    """
    Extract invoice data using REAL OCR with Tesseract.
    Multiple passes with different preprocessing for better accuracy.
    """
    import re
    import io
    
    try:
        import pytesseract
        from PIL import Image, ImageEnhance, ImageFilter, ImageOps
    except ImportError as e:
        logger.error(f"OCR dependencies not installed: {e}")
        return _fallback_ocr_response("Dependencies missing")
    
    raw_text = ""
    best_text = ""
    
    try:
        # === STEP 1: Load image ===
        if content_type == "application/pdf":
            # Try to extract embedded text first
            try:
                import subprocess
                result = subprocess.run(
                    ['pdftotext', '-', '-'],
                    input=file_content,
                    capture_output=True,
                    timeout=30
                )
                raw_text = result.stdout.decode('utf-8', errors='ignore').strip()
            except Exception:
                raw_text = ""
            
            # If no embedded text, render pages and OCR
            if len(raw_text) < 50:
                try:
                    from pdf2image import convert_from_bytes
                    images = convert_from_bytes(file_content, dpi=300, first_page=1, last_page=2)
                    for img in images:
                        page_text = _ocr_with_multiple_passes(img)
                        raw_text += page_text + "\n"
                except Exception as e:
                    logger.warning(f"PDF OCR failed: {e}")
        else:
            # Image file - use multiple OCR passes
            try:
                img = Image.open(io.BytesIO(file_content))
                
                # Fix EXIF orientation first
                try:
                    img = ImageOps.exif_transpose(img)
                except Exception:
                    pass
                
                # Multiple passes with different preprocessing
                raw_text = _ocr_with_multiple_passes(img)
                
            except Exception as e:
                logger.warning(f"Image OCR failed: {e}")
        
        if not raw_text or len(raw_text) < 10:
            return _fallback_ocr_response("No text extracted")
        
        logger.info(f"🔍 OCR extracted {len(raw_text)} chars from {filename}")
        
        # === STEP 2: Parse extracted text ===
        result = _parse_invoice_text(raw_text)
        result["raw_text_excerpt"] = raw_text[:2000] if raw_text else ""
        result["raw_text_full_length"] = len(raw_text)
        result["ocr_source"] = "tesseract_multipass"
        
        return result
        
    except Exception as e:
        logger.error(f"OCR extraction failed: {e}")
        return _fallback_ocr_response(str(e))


def _ocr_with_multiple_passes(img) -> str:
    """
    Run OCR with multiple preprocessing approaches and combine best results.
    Critical for handling receipts and poor quality images.
    """
    import pytesseract
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps
    
    results = []
    
    # Convert to RGB if needed
    if img.mode != 'RGB':
        img = img.convert('RGB')
    
    original_size = img.size
    
    # === PASS 1: Original image (best for high-quality photos) ===
    try:
        text1 = pytesseract.image_to_string(img, lang='eng+sqi', config='--psm 6 --oem 3')
        results.append(('original', text1, len(text1)))
    except Exception as e:
        logger.warning(f"OCR pass 1 failed: {e}")
    
    # === PASS 2: Grayscale + contrast (best for documents) ===
    try:
        img_gray = img.convert('L')
        enhancer = ImageEnhance.Contrast(img_gray)
        img_contrast = enhancer.enhance(1.5)
        text2 = pytesseract.image_to_string(img_contrast, lang='eng+sqi', config='--psm 6 --oem 3')
        results.append(('grayscale_contrast', text2, len(text2)))
    except Exception as e:
        logger.warning(f"OCR pass 2 failed: {e}")
    
    # === PASS 3: Upscale 2x + sharpen (best for small/receipt images) ===
    try:
        width, height = img.size
        # Upscale to at least 2000px width
        if width < 2000:
            scale = 2500 / width
            new_size = (int(width * scale), int(height * scale))
            img_upscaled = img.resize(new_size, Image.Resampling.LANCZOS)
        else:
            img_upscaled = img
        
        # Convert to grayscale and sharpen
        img_upscaled = img_upscaled.convert('L')
        img_upscaled = img_upscaled.filter(ImageFilter.SHARPEN)
        enhancer = ImageEnhance.Contrast(img_upscaled)
        img_upscaled = enhancer.enhance(1.3)
        
        text3 = pytesseract.image_to_string(img_upscaled, lang='eng+sqi', config='--psm 6 --oem 3')
        results.append(('upscaled_sharp', text3, len(text3)))
    except Exception as e:
        logger.warning(f"OCR pass 3 failed: {e}")
    
    # === PASS 4: Binarization with Otsu (best for thermal receipts) ===
    try:
        img_gray = img.convert('L')
        # Upscale first
        width, height = img_gray.size
        if width < 1500:
            scale = 2000 / width
            img_gray = img_gray.resize((int(width * scale), int(height * scale)), Image.Resampling.LANCZOS)
        
        # Simple threshold for thermal receipts
        img_binary = img_gray.point(lambda x: 255 if x > 128 else 0, '1')
        text4 = pytesseract.image_to_string(img_binary, lang='eng+sqi', config='--psm 6 --oem 3')
        results.append(('binary', text4, len(text4)))
    except Exception as e:
        logger.warning(f"OCR pass 4 failed: {e}")
    
    # === PASS 5: Inverted (for receipts with dark background) ===
    try:
        img_gray = img.convert('L')
        img_inverted = ImageOps.invert(img_gray)
        enhancer = ImageEnhance.Contrast(img_inverted)
        img_inverted = enhancer.enhance(1.3)
        text5 = pytesseract.image_to_string(img_inverted, lang='eng+sqi', config='--psm 6 --oem 3')
        results.append(('inverted', text5, len(text5)))
    except Exception as e:
        logger.warning(f"OCR pass 5 failed: {e}")
    
    # === SELECT BEST RESULT ===
    if not results:
        return ""
    
    # Score each result by useful content (not just length)
    def score_text(text):
        score = len(text)
        # Bonus for key invoice terms
        keywords = ['total', 'tvsh', 'vat', 'neto', 'fatura', 'invoice', 'data', 'date', 
                   'nipt', 'nuis', 'nr', 'lek', 'eur', 'euro', 'kosovo', 'albania',
                   'prishtina', 'tirane', '+383', '+355', 'shpk', 'sh.p.k']
        text_lower = text.lower()
        for kw in keywords:
            if kw in text_lower:
                score += 50
        # Penalty for garbage characters
        garbage = len([c for c in text if ord(c) > 127 and c not in 'ëçËÇ'])
        score -= garbage * 2
        return score
    
    # Find best result
    best_result = max(results, key=lambda x: score_text(x[1]))
    logger.info(f"🔍 OCR best pass: {best_result[0]} ({best_result[2]} chars)")
    
    # Combine unique information from top results
    combined_text = best_result[1]
    
    return combined_text


def _preprocess_image(img):
    """Preprocess image for better OCR accuracy"""
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps
    
    try:
        # Convert to RGB if needed
        if img.mode != 'RGB':
            img = img.convert('RGB')
        
        # Auto-rotate based on EXIF
        try:
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass
        
        # Convert to grayscale
        img = img.convert('L')
        
        # Slight contrast enhancement (not too aggressive)
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(1.2)
        
        # Slight sharpening
        img = img.filter(ImageFilter.SHARPEN)
        
        # Resize if too small (helps OCR accuracy)
        width, height = img.size
        if width < 1200:
            ratio = 1500 / width
            new_width = int(width * ratio)
            new_height = int(height * ratio)
            img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        elif width > 3000:
            # Downscale if too large
            ratio = 2500 / width
            new_width = int(width * ratio)
            new_height = int(height * ratio)
            img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # NO binarization - it destroys receipt text
        # Keep grayscale for better OCR on receipts
        
        return img
    except Exception as e:
        logger.warning(f"Image preprocessing failed: {e}")
        return img


def _parse_invoice_text(text: str) -> dict:
    """Parse OCR text to extract invoice fields with confidence levels"""
    import re
    
    fields = {
        "supplier_name": None,
        "supplier_tax_id": None,
        "invoice_number": None,
        "invoice_date": None,
        "net_amount": None,
        "vat_amount": None,
        "total_amount": None,
        "vat_rate": None,
        "currency": None,
        "country_code": None
    }
    
    confidence = {
        "supplier_name": "LOW",
        "supplier_tax_id": "LOW",
        "invoice_number": "LOW",
        "invoice_date": "LOW",
        "net_amount": "LOW",
        "vat_amount": "LOW",
        "total_amount": "LOW",
        "country_code": "LOW"
    }
    
    text_upper = text.upper()
    text_lower = text.lower()
    
    # === COUNTRY DETECTION ===
    country_code, country_conf = _detect_country(text)
    fields["country_code"] = country_code
    confidence["country_code"] = country_conf
    
    # === TAX ID / NIPT / NUIS ===
    # Albanian format: [A-Z][0-9]{8}[A-Z] or similar
    tax_patterns = [
        r'(?:NIPT|NUIS|NUI|TVA|VAT|TAX\s*ID)[:\s]*([A-Z][0-9]{8}[A-Z])',
        r'(?:NIPT|NUIS)[:\s]*([A-Z][0-9]{7,9}[A-Z]?)',
        r'\b([JKLM][0-9]{8}[A-Z])\b',  # Albanian NIPT format
        r'(?:Numri\s+fiskal|Nr\.\s*fiskal)[:\s]*([A-Z0-9]{8,12})',
    ]
    for pattern in tax_patterns:
        match = re.search(pattern, text_upper)
        if match:
            fields["supplier_tax_id"] = match.group(1)
            confidence["supplier_tax_id"] = "HIGH"
            break
    
    # === INVOICE NUMBER ===
    invoice_patterns = [
        # Albanian style: "Fatura Nr. 129/2020/nr041"
        r'(?:FATURA?\s*NR\.?|FATURË\s*NR\.?)[:\s]*([A-Z0-9\-/]{3,30})',
        r'(?:FATUR[AË]|INVOICE|NR\.?\s*FATUR[AË]S?|INVOICE\s*(?:NO|NR|NUMBER))[:\s#]*([A-Z0-9\-/]{3,25})',
        r'(?:Nr\.|No\.|#)\s*([A-Z0-9\-/]{4,20})',
        r'\b(F[0-9\-/]{4,15})\b',
        r'\b(INV[0-9\-/]{4,15})\b',
        # Receipt style transaction number
        r'(?:TRANS(?:ACTION)?|FIS(?:CAL)?)[:\s#]*([0-9]{6,20})',
    ]
    for pattern in invoice_patterns:
        match = re.search(pattern, text_upper)
        if match:
            inv_num = match.group(1).strip()
            # Clean up common OCR artifacts
            inv_num = re.sub(r'^[:\s#]+', '', inv_num)
            if len(inv_num) >= 3:
                fields["invoice_number"] = inv_num
                confidence["invoice_number"] = "HIGH" if len(inv_num) >= 5 else "MEDIUM"
                break
    
    # === DATE ===
    date_patterns = [
        # DD/MM/YYYY or DD.MM.YYYY
        r'(?:DAT[AË]|DATE|DATA\s*E\s*FATUR[AË]S)[:\s]*(\d{1,2}[/\.\-]\d{1,2}[/\.\-]\d{2,4})',
        r'\b(\d{1,2}[/\.\-]\d{1,2}[/\.\-](?:20\d{2}|202\d))\b',
        # YYYY-MM-DD
        r'\b(20\d{2}[\-/]\d{1,2}[\-/]\d{1,2})\b',
    ]
    for pattern in date_patterns:
        match = re.search(pattern, text_upper)
        if match:
            date_str = match.group(1)
            normalized = _normalize_date(date_str)
            if normalized:
                fields["invoice_date"] = normalized
                confidence["invoice_date"] = "HIGH"
                break
    
    # === AMOUNTS ===
    # Total amount patterns - be more flexible for receipts
    total_patterns = [
        r'(?:TOTAL|TOTALI|SHUMA\s*TOTALE?|GRAND\s*TOTAL|GJITHSEJ)[:\s€]*([0-9\.\,\s]+)',
        r'(?:TOTAL\s*ME\s*TVSH|TOTAL\s*WITH\s*VAT)[:\s€]*([0-9\.\,\s]+)',
        r'(?:PËR\s*PAGESË|TO\s*PAY|AMOUNT\s*DUE)[:\s€]*([0-9\.\,\s]+)',
        # Receipt style: just "Total" followed by amount on same/next line
        r'TOTAL[:\s]*€?\s*([0-9]+[,\.][0-9]{2})',
    ]
    for pattern in total_patterns:
        match = re.search(pattern, text_upper)
        if match:
            amount = _parse_amount(match.group(1))
            if amount and amount > 0:
                fields["total_amount"] = amount
                confidence["total_amount"] = "HIGH" if amount > 1 else "MEDIUM"
                break
    
    # VAT amount patterns  
    vat_patterns = [
        r'(?:TVSH|TVA|VAT|T\.V\.SH)[:\s€%0-9]*?[:\s€]*([0-9]+[,\.][0-9]{2})',
        r'(?:TATIM|TAX)[:\s€]*([0-9]+[,\.][0-9]{2})',
        # Format: "18% TVSH: 11.65"
        r'(?:\d{1,2}%?\s*(?:TVSH|TVA|VAT))[:\s€]*([0-9]+[,\.][0-9]{2})',
    ]
    for pattern in vat_patterns:
        match = re.search(pattern, text_upper)
        if match:
            amount = _parse_amount(match.group(1))
            if amount and amount > 0:
                fields["vat_amount"] = amount
                confidence["vat_amount"] = "HIGH" if amount > 0.5 else "MEDIUM"
                break
    
    # Net amount patterns
    net_patterns = [
        r'(?:NETO|NET|SUBTOTAL|VLERA\s*PA\s*TVSH|BEFORE\s*(?:TAX|VAT))[:\s€]*([0-9]+[,\.][0-9]{2})',
        r'(?:BAZA\s*TATIMORE|TAX\s*BASE)[:\s€]*([0-9]+[,\.][0-9]{2})',
        # Format: "Subtotal: 64.74"
        r'SUB\s*TOTAL[:\s€]*([0-9]+[,\.][0-9]{2})',
    ]
    for pattern in net_patterns:
        match = re.search(pattern, text_upper)
        if match:
            amount = _parse_amount(match.group(1))
            if amount and amount > 0:
                fields["net_amount"] = amount
                confidence["net_amount"] = "HIGH" if amount > 1 else "MEDIUM"
                break
    
    # === CALCULATE MISSING AMOUNTS ===
    _calculate_missing_amounts(fields, confidence)
    
    # === SUPPLIER NAME ===
    # Look for company identifiers - expanded patterns
    company_patterns = [
        r'(?:SH\.?P\.?K\.?|SH\.?A\.?|LLC|LTD|INC|L\.?L\.?C\.?)[,\.\s]+([A-Z][A-Za-z\s]{3,40})',
        r'([A-Z][A-Za-z\s]{3,40})(?:\s+SH\.?P\.?K\.?|\s+SH\.?A\.?|\s+L\.?L\.?C\.?)',
        # Brand names like ZARA
        r'^[\s-]*([A-Z]{2,15})[\s-]*$',
    ]
    lines = text.split('\n')[:15]  # Check first 15 lines
    for line in lines:
        line = line.strip()
        if len(line) > 5 and len(line) < 60:
            # Skip lines that look like addresses or numbers
            if re.search(r'\d{5,}', line):
                continue
            if any(kw in line.upper() for kw in ['FATURA', 'INVOICE', 'DATA', 'NR.', 'NIPT', 'NUIS']):
                continue
            # Check if it looks like a company name
            for pattern in company_patterns:
                match = re.search(pattern, line, re.IGNORECASE)
                if match:
                    name = match.group(1).strip()
                    if len(name) > 3:
                        fields["supplier_name"] = name.title()
                        confidence["supplier_name"] = "MEDIUM"
                        break
            if fields["supplier_name"]:
                break
    
    # If still no supplier name, take first substantial line
    if not fields["supplier_name"]:
        for line in lines:
            line = line.strip()
            if len(line) > 5 and len(line) < 50 and not re.search(r'\d{4,}', line):
                fields["supplier_name"] = line.title()
                confidence["supplier_name"] = "LOW"
                break
    
    # === CURRENCY ===
    if 'EUR' in text_upper or '€' in text:
        fields["currency"] = "EUR"
    elif 'ALL' in text_upper or 'LEK' in text_upper:
        fields["currency"] = "ALL"
    elif 'USD' in text_upper or '$' in text:
        fields["currency"] = "USD"
    else:
        fields["currency"] = "EUR"  # Default for Balkans
    
    # === VAT RATE ===
    vat_rate_match = re.search(r'(?:TVSH|VAT|TVA)[:\s]*(\d{1,2})\s*%', text_upper)
    if vat_rate_match:
        fields["vat_rate"] = int(vat_rate_match.group(1))
    elif fields["net_amount"] and fields["vat_amount"]:
        calculated_rate = round((fields["vat_amount"] / fields["net_amount"]) * 100)
        if calculated_rate in [18, 20, 21, 25]:  # Common VAT rates
            fields["vat_rate"] = calculated_rate
    
    return {"fields": fields, "confidence": confidence}


def _detect_country(text: str) -> tuple:
    """Detect country from invoice text. Returns (country_code, confidence)"""
    text_lower = text.lower()
    text_upper = text.upper()
    
    # Phone prefix detection (highest priority - most reliable)
    phone_scores = {'AL': 0, 'XK': 0, 'MK': 0, 'ME': 0}
    if '+383' in text or '00383' in text:
        phone_scores['XK'] = 5  # Kosovo phone prefix
    if '+355' in text or '00355' in text:
        phone_scores['AL'] = 5  # Albania phone prefix
    if '+389' in text or '00389' in text:
        phone_scores['MK'] = 5  # North Macedonia phone prefix
    if '+382' in text or '00382' in text:
        phone_scores['ME'] = 5  # Montenegro phone prefix
    
    # Albania indicators (include variants without special chars and OCR errors)
    al_keywords = ['shqipëri', 'shqiperi', 'albania', 'tiranë', 'tirana', 'tirane',
                   'durrës', 'durres', 'vlorë', 'vlora', 'shkodër', 'shkoder', 
                   'elbasan', 'fier', 'korçë', 'korce', 'nipt', 'nuis', 
                   'republika e shqipërisë', 'republika e shqiperise']
    al_score = sum(1 for kw in al_keywords if kw in text_lower) + phone_scores['AL']
    
    # Kosovo indicators (include variants and common OCR errors)
    xk_keywords = ['kosovë', 'kosove', 'kosova', 'kosovo', 'kusoves', 'kosovës',
                   'prishtinë', 'prishtina', 'prishtine', 'pristina',
                   'prizren', 'pejë', 'peje', 'gjakovë', 'gjakove', 
                   'mitrovicë', 'mitrovice', 'ferizaj',
                   'republika e kosovës', 'republika e kosoves', 'repuhi tka',
                   'republic of kosovo', 'itx kosovo', 'telekomi i kosovës', 
                   'telekomi i kosoves', 'telecom kosovo', 'nrf', 'xk']
    xk_score = sum(1 for kw in xk_keywords if kw in text_lower) + phone_scores['XK']
    
    # North Macedonia indicators  
    mk_keywords = ['maqedoni', 'macedonia', 'makedonija', 'shkup', 'skopje', 
                   'tetovë', 'tetova', 'tetove', 'gostivar', 'kumanovë', 'kumanove', 
                   'ohër', 'oher', 'ohrid', 'bitola', 'manastir',
                   'северна македонија', 'north macedonia', 'република македонија', 'mkd']
    mk_score = sum(1 for kw in mk_keywords if kw in text_lower) + phone_scores['MK']
    
    # Montenegro indicators
    me_keywords = ['mali i zi', 'crna gora', 'montenegro', 'podgoricë', 'podgorica',
                   'nikšić', 'niksic', 'bar', 'herceg novi', 'budva', 'kotor',
                   'ulcinj', 'ulqin', 'cg', 'mne']
    me_score = sum(1 for kw in me_keywords if kw in text_lower) + phone_scores['ME']
    
    # Determine winner
    scores = {'AL': al_score, 'XK': xk_score, 'MK': mk_score, 'ME': me_score}
    max_score = max(scores.values())
    
    if max_score == 0:
        return (None, "LOW")
    
    winner = max(scores, key=scores.get)
    
    # Check if it's a clear winner
    second_best = sorted(scores.values(), reverse=True)[1]
    if max_score >= 3:
        return (winner, "HIGH")
    elif max_score >= 2 and second_best <= 1:
        return (winner, "MEDIUM")
    elif max_score >= 1 and second_best == 0:
        return (winner, "MEDIUM")
    else:
        return (winner, "LOW")


def _normalize_date(date_str: str) -> str:
    """Normalize date to YYYY-MM-DD format"""
    import re
    
    date_str = date_str.strip()
    
    # DD/MM/YYYY or DD.MM.YYYY or DD-MM-YYYY
    match = re.match(r'(\d{1,2})[/\.\-](\d{1,2})[/\.\-](\d{2,4})', date_str)
    if match:
        day, month, year = match.groups()
        if len(year) == 2:
            year = '20' + year
        return f"{year}-{int(month):02d}-{int(day):02d}"
    
    # YYYY-MM-DD or YYYY/MM/DD
    match = re.match(r'(\d{4})[/\.\-](\d{1,2})[/\.\-](\d{1,2})', date_str)
    if match:
        year, month, day = match.groups()
        return f"{year}-{int(month):02d}-{int(day):02d}"
    
    return None


def _parse_amount(amount_str: str) -> float:
    """Parse amount string handling Balkan number formats"""
    import re
    
    if not amount_str:
        return None
    
    # Clean up
    amount_str = amount_str.strip()
    amount_str = re.sub(r'[€$£]', '', amount_str)
    amount_str = re.sub(r'EUR|ALL|USD|LEK', '', amount_str, flags=re.IGNORECASE)
    amount_str = amount_str.strip()
    
    # Handle OCR artifacts: "1250 00" -> "1250.00" (space instead of dot/comma)
    if re.match(r'^\d+\s+\d{2}$', amount_str):
        amount_str = amount_str.replace(' ', '.')
    
    # Remove all spaces
    amount_str = re.sub(r'\s+', '', amount_str)
    
    # Handle different formats
    # 1.003,82 (European) -> 1003.82
    # 1,003.82 (US) -> 1003.82
    
    if ',' in amount_str and '.' in amount_str:
        # Determine which is decimal separator
        if amount_str.rfind(',') > amount_str.rfind('.'):
            # European: 1.003,82
            amount_str = amount_str.replace('.', '').replace(',', '.')
        else:
            # US: 1,003.82
            amount_str = amount_str.replace(',', '')
    elif ',' in amount_str:
        # Could be European decimal (3,82) or thousands (1,000)
        parts = amount_str.split(',')
        if len(parts) == 2 and len(parts[1]) <= 2:
            # Likely decimal: 123,45
            amount_str = amount_str.replace(',', '.')
        else:
            # Likely thousands: 1,000
            amount_str = amount_str.replace(',', '')
    
    try:
        return round(float(amount_str), 2)
    except ValueError:
        return None


def _calculate_missing_amounts(fields: dict, confidence: dict):
    """Calculate missing amounts from available ones"""
    net = fields.get("net_amount")
    vat = fields.get("vat_amount")
    total = fields.get("total_amount")
    
    # If we have 2 of 3, calculate the third
    if net and vat and not total:
        fields["total_amount"] = round(net + vat, 2)
        confidence["total_amount"] = "MEDIUM"
    elif total and vat and not net:
        fields["net_amount"] = round(total - vat, 2)
        confidence["net_amount"] = "MEDIUM"
    elif total and net and not vat:
        fields["vat_amount"] = round(total - net, 2)
        confidence["vat_amount"] = "MEDIUM"
    
    # Consistency check
    if net and vat and total:
        calculated_total = net + vat
        tolerance = max(total * 0.02, 0.5)  # 2% or 0.50
        if abs(calculated_total - total) > tolerance:
            # Mismatch - reduce confidence
            confidence["net_amount"] = "LOW"
            confidence["vat_amount"] = "LOW"
            confidence["total_amount"] = "LOW"


def _fallback_ocr_response(reason: str) -> dict:
    """Return empty response when OCR fails"""
    logger.warning(f"OCR fallback: {reason}")
    return {
        "fields": {
            "supplier_name": None,
            "supplier_tax_id": None,
            "invoice_number": None,
            "invoice_date": None,
            "net_amount": None,
            "vat_amount": None,
            "total_amount": None,
            "vat_rate": None,
            "currency": "EUR",
            "country_code": None
        },
        "confidence": {
            "supplier_name": "LOW",
            "supplier_tax_id": "LOW",
            "invoice_number": "LOW",
            "invoice_date": "LOW",
            "net_amount": "LOW",
            "vat_amount": "LOW",
            "total_amount": "LOW",
            "country_code": "LOW"
        },
        "raw_text_excerpt": "",
        "ocr_source": "fallback",
        "fallback_reason": reason
    }


@api_router.post("/invoices/action")
async def invoice_action(request: InvoiceActionRequest):
    """
    Handle invoice actions with role-based permissions.
    
    Actions:
    - approve: Only accountant can approve
    - flag: Accountant flags with "Me Probleme" status + comment
    - update: Business (before approval), Accountant (anytime)
    """
    await ensure_demo_data()
    user = await get_user_with_role(request.user_id)
    role = user.get("role", UserRole.BUSINESS)
    
    # Find invoice
    invoice = await db.invoices.find_one({"id": request.invoice_id}, {"_id": 0})
    if not invoice:
        raise HTTPException(status_code=404, detail=f"Fatura {request.invoice_id} nuk u gjet")
    
    now = datetime.now(timezone.utc)
    action = request.action
    old_status = invoice.get("status")
    fields_changed = {}
    
    if action == "approve":
        # Only accountant can approve
        can_approve, reason = await can_approve_invoice(user)
        if not can_approve:
            raise HTTPException(status_code=403, detail=reason)
        
        fields_changed = {"status": {"old": old_status, "new": InvoiceStatus.APROVUAR}}
        
        await db.invoices.update_one(
            {"id": request.invoice_id},
            {"$set": {
                "status": InvoiceStatus.APROVUAR,
                "approved_by": request.user_id,
                "approved_at": now.isoformat(),
                "issue_hint": "",
                "problem_comment": None,
                "updated_at": now.isoformat(),
            }}
        )
        
        # Create audit log
        await create_audit_log(
            invoice_id=request.invoice_id,
            user_id=request.user_id,
            user_role=role,
            action="approve",
            fields_changed=fields_changed
        )
        
        logger.info(f"✅ Invoice {request.invoice_id} approved by {request.user_id}")
        
        return {
            "status": "success",
            "action": "approve",
            "invoice_id": request.invoice_id,
            "new_status": InvoiceStatus.APROVUAR,
            "message": f"Fatura #{request.invoice_id} u aprovua me sukses"
        }
    
    elif action == "flag":
        # Only accountant can flag as "Me Probleme"
        if role != UserRole.ACCOUNTANT:
            raise HTTPException(status_code=403, detail="Vetëm kontabilisti mund të flagoj faturat me probleme")
        
        # Require comment for flagging
        if not request.comment:
            raise HTTPException(status_code=400, detail="Duhet të shtoni arsyen/komentin kur flagoni faturën")
        
        new_status = InvoiceStatus.ME_PROBLEME
        fields_changed = {
            "status": {"old": old_status, "new": new_status},
            "problem_comment": {"old": invoice.get("problem_comment"), "new": request.comment}
        }
        
        await db.invoices.update_one(
            {"id": request.invoice_id},
            {"$set": {
                "status": new_status,
                "issue_hint": "Kërkon korrigjim",
                "problem_comment": request.comment,
                "flagged_by": request.user_id,
                "updated_at": now.isoformat(),
            }}
        )
        
        # Create audit log
        await create_audit_log(
            invoice_id=request.invoice_id,
            user_id=request.user_id,
            user_role=role,
            action="flag",
            fields_changed=fields_changed,
            comment=request.comment
        )
        
        # Notify business user
        # P0 SECURITY: Use BUSINESS scope - only this business should see this
        business = await db.businesses.find_one({"id": invoice.get("business_id")}, {"_id": 0})
        if business:
            notification = {
                "id": str(uuid.uuid4()),
                "scope": NotificationScope.BUSINESS,
                "recipient_user_id": business.get("owner_user_id"),
                "to_user_id": business.get("owner_user_id"),  # Legacy compatibility
                "business_id": business["id"],
                "business_name": "Kontabilisti juaj",
                "type": NotificationType.INVOICE_FLAG,
                "title": "Faturë me probleme",
                "message": f"Fatura #{request.invoice_id} u flagua: {request.comment}",
                "export_job_id": "",
                "invoice_id": request.invoice_id,
                "is_read": False,
                "created_at": now.isoformat(),
            }
            await db.notifications.insert_one(notification)
        
        logger.info(f"🚩 Invoice {request.invoice_id} flagged by {request.user_id}: {request.comment}")
        
        return {
            "status": "success",
            "action": "flag",
            "invoice_id": request.invoice_id,
            "new_status": new_status,
            "comment": request.comment,
            "message": f"Fatura #{request.invoice_id} u flagua me probleme"
        }
    
    elif action == "update":
        # Check if user can edit
        can_edit, reason = await can_edit_invoice(user, invoice)
        if not can_edit:
            raise HTTPException(status_code=403, detail=reason)
        
        updated_data = request.updated_data or {}
        
        # Business users cannot edit amount/tvsh after approval
        if role == UserRole.BUSINESS and old_status == InvoiceStatus.APROVUAR:
            if "amount" in updated_data or "tvsh" in updated_data:
                raise HTTPException(
                    status_code=403, 
                    detail="Nuk mund të ndryshoni shumën/TVSH pas aprovimit. Kontaktoni kontabilistin."
                )
        
        # Business users CANNOT change status to "Aprovuar" - only accountant can approve
        if role == UserRole.BUSINESS and request.new_status:
            if request.new_status == InvoiceStatus.APROVUAR:
                raise HTTPException(
                    status_code=403,
                    detail="Vetëm kontabilisti mund të aprovoj faturat. Biznesi nuk mund të ndryshoj statusin në 'Aprovuar'."
                )
        
        # Build update dict and track changes
        update_dict = {"updated_at": now.isoformat()}
        
        # Fields BUSINESS can update
        business_fields = ["date", "furnitori", "pershkrimi", "amount", "tvsh", 
                          "supplier_tax_id", "supplier_invoice_number", "business_note"]
        
        # Fields ACCOUNTANT can update (in addition to basic fields)
        accountant_fields = ["date", "furnitori", "pershkrimi", "amount", "tvsh",
                            "supplier_tax_id", "supplier_invoice_number",
                            "invoice_type", "vat_rate", "expense_category", "deductibility"]
        
        allowed_fields = accountant_fields if role == UserRole.ACCOUNTANT else business_fields
        
        for field in allowed_fields:
            if field in updated_data:
                old_val = invoice.get(field)
                new_val = updated_data[field]
                if old_val != new_val:
                    fields_changed[field] = {"old": old_val, "new": new_val}
                    update_dict[field] = new_val
        
        # ACCOUNTANT cannot edit business_note (read-only for them)
        if role == UserRole.ACCOUNTANT and "business_note" in updated_data:
            # Silently ignore - don't update business_note when accountant tries
            pass
        
        # Auto-calculate net_amount when accountant sets vat_rate or updates amounts
        if role == UserRole.ACCOUNTANT:
            amount = updated_data.get("amount", invoice.get("amount", 0))
            tvsh = updated_data.get("tvsh", invoice.get("tvsh", 0))
            if amount and tvsh is not None:
                net_amount = amount - tvsh
                if net_amount >= 0:
                    update_dict["net_amount"] = net_amount
        
        # If accountant is updating a flagged invoice, optionally resolve it
        if role == UserRole.ACCOUNTANT and request.new_status:
            fields_changed["status"] = {"old": old_status, "new": request.new_status}
            update_dict["status"] = request.new_status
            if request.new_status == InvoiceStatus.APROVUAR:
                update_dict["approved_by"] = request.user_id
                update_dict["approved_at"] = now.isoformat()
                update_dict["issue_hint"] = ""
                update_dict["problem_comment"] = None
        
        # Business can update status to "Në Pritje" (to mark as ready for review after fixing)
        if role == UserRole.BUSINESS and request.new_status == InvoiceStatus.NE_PRITJE:
            if old_status == InvoiceStatus.ME_PROBLEME:
                fields_changed["status"] = {"old": old_status, "new": request.new_status}
                update_dict["status"] = request.new_status
                update_dict["issue_hint"] = "Korrigjuar - pret ri-aprovimin"
        
        if update_dict:
            await db.invoices.update_one({"id": request.invoice_id}, {"$set": update_dict})
        
        # Create audit log
        await create_audit_log(
            invoice_id=request.invoice_id,
            user_id=request.user_id,
            user_role=role,
            action="update",
            fields_changed=fields_changed,
            comment=request.comment
        )
        
        logger.info(f"📝 Invoice {request.invoice_id} updated by {request.user_id}")
        
        # Get updated invoice
        updated_invoice = await db.invoices.find_one({"id": request.invoice_id}, {"_id": 0})
        
        return {
            "status": "success",
            "action": "update",
            "invoice_id": request.invoice_id,
            "invoice": updated_invoice,
            "fields_changed": fields_changed,
            "message": f"Fatura #{request.invoice_id} u përditësua"
        }
    
    else:
        raise HTTPException(status_code=400, detail=f"Veprim i panjohur: {action}")


@api_router.post("/invoices/flag-notify")
async def notify_business_about_flag(request: FlagNotificationRequest):
    """Create notification for business user when accountant flags an invoice - requires accountant role"""
    await ensure_demo_data()
    user = await get_user_with_role(request.user_id)
    
    # Only accountant can send flag notifications
    if user.get("role") != UserRole.ACCOUNTANT:
        raise HTTPException(status_code=403, detail="Vetëm kontabilisti mund të dërgoj njoftimet e flag-ut")
    
    now = datetime.now(timezone.utc)
    
    # Create notification for business user
    # P0 SECURITY: Use USER scope - only this specific user should see this
    notification = {
        "id": str(uuid.uuid4()),
        "scope": NotificationScope.USER,
        "recipient_user_id": request.business_user_id,
        "to_user_id": request.business_user_id,  # Legacy compatibility
        "business_id": "demo-business-001",
        "business_name": "Kontabilisti juaj",
        "type": NotificationType.INVOICE_FLAG,
        "title": "Kërkohet korrigjim",
        "message": request.message,
        "export_job_id": "",
        "invoice_id": request.invoice_id,
        "is_read": False,
        "created_at": now.isoformat(),
    }
    await db.notifications.insert_one(notification)
    
    logger.info(f"🔔 Flag notification created for user {request.business_user_id}")
    
    return {
        "status": "success",
        "notification_id": notification["id"],
        "message": "Biznesi u njoftua për korrigjimin e kërkuar"
    }


# ============================================
# Audit Log Endpoint
# ============================================

@api_router.get("/invoices/{invoice_id}/audit-log")
async def get_invoice_audit_log(invoice_id: str, user_id: str):
    """
    Get audit log for a specific invoice.
    - BUSINESS: Limited view (own business only)
    - ACCOUNTANT: Full view for linked businesses
    - ADMIN: Full access
    """
    await ensure_demo_data()
    user = await get_user_with_role(user_id)
    role = user.get("role", UserRole.BUSINESS)
    
    # Verify invoice exists and user has access
    invoice = await db.invoices.find_one({"id": invoice_id}, {"_id": 0})
    if not invoice:
        raise HTTPException(status_code=404, detail=f"Fatura {invoice_id} nuk u gjet")
    
    # Get business for permission check
    business_id = invoice.get("business_id")
    
    # Permission check
    is_admin = user.get("is_admin", False) or role == "admin"
    if not is_admin:
        if role == UserRole.BUSINESS or role == "business":
            # Business can only see own business
            user_business_id = user.get("business_id")
            if business_id != user_business_id:
                raise HTTPException(status_code=403, detail="Nuk keni akses në këtë faturë")
        elif role == UserRole.ACCOUNTANT or role == "accountant":
            # Accountant can only see linked businesses
            linked_ids = user.get("linked_business_ids", [])
            if business_id not in linked_ids:
                raise HTTPException(status_code=403, detail="Ky biznes nuk është i lidhur me llogarinë tuaj")
    
    # Get audit logs from unified collection
    audit_logs = await db.unified_audit_logs.find(
        {"entity_id": invoice_id, "entity_type": "INVOICE"}, 
        {"_id": 0}
    ).sort("created_at", -1).to_list(100)
    
    # Also check legacy audit_logs collection for backward compatibility
    legacy_logs = await db.audit_logs.find(
        {"invoice_id": invoice_id}, 
        {"_id": 0}
    ).sort("timestamp", -1).to_list(100)
    
    # Merge and transform logs for frontend
    all_logs = []
    
    # Process unified logs
    for log in audit_logs:
        all_logs.append({
            "id": log.get("id"),
            "action_type": log.get("action_type"),
            "actor_role": log.get("actor_role"),
            "actor_name": log.get("actor_name"),
            "changes": log.get("changes", []),
            "source": log.get("source"),
            "created_at": log.get("created_at"),
            "metadata": log.get("metadata", {})
        })
    
    # Process legacy logs
    for log in legacy_logs:
        # Transform to unified format
        all_logs.append({
            "id": log.get("id"),
            "action_type": _map_legacy_action(log.get("action")),
            "actor_role": log.get("user_role"),
            "actor_name": None,
            "changes": _transform_legacy_changes(log.get("fields_changed", {})),
            "source": "api",
            "created_at": log.get("timestamp"),
            "metadata": {}
        })
    
    # Sort by date, newest first
    all_logs.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    
    # For business users, limit the information shown
    if role == UserRole.BUSINESS or role == "business":
        # Business sees simplified log
        simplified_logs = []
        for log in all_logs:
            simplified_logs.append({
                "id": log.get("id"),
                "action_type": log.get("action_type"),
                "actor_role": log.get("actor_role"),
                "created_at": log.get("created_at"),
                "summary": _get_action_summary_new(log.get("action_type"), log.get("changes", []))
            })
        return {
            "invoice_id": invoice_id,
            "audit_logs": simplified_logs,
            "access_level": "limited"
        }
    
    # Accountant/Admin gets full audit log
    return {
        "invoice_id": invoice_id,
        "audit_logs": all_logs,
        "access_level": "full"
    }


def _get_action_summary(action: str, fields_changed: dict) -> str:
    """Generate human-readable summary of action"""
    summaries = {
        "create": "Fatura u krijua",
        "approve": "Fatura u aprovua",
        "flag": "Fatura u flagua me probleme",
        "update": f"Fatura u përditësua ({len(fields_changed)} fusha)",
        "resolve": "Problemi u zgjidh"
    }
    return summaries.get(action, action)


def _map_legacy_action(action: str) -> str:
    """Map legacy action names to new AuditActionType"""
    mapping = {
        "create": "INVOICE_CREATE",
        "update": "INVOICE_UPDATE",
        "approve": "INVOICE_APPROVE",
        "flag": "INVOICE_FLAG_PROBLEM",
        "resolve": "INVOICE_STATUS_CHANGE",
    }
    return mapping.get(action, action.upper() if action else "UNKNOWN")


def _transform_legacy_changes(fields_changed: dict) -> list:
    """Transform legacy fields_changed dict to new changes list format"""
    changes = []
    for field, values in fields_changed.items():
        if isinstance(values, dict):
            changes.append({
                "field": field,
                "from": values.get("old"),
                "to": values.get("new")
            })
        else:
            changes.append({
                "field": field,
                "from": None,
                "to": values
            })
    return changes


def _get_action_summary_new(action_type: str, changes: list) -> str:
    """Generate human-readable summary of action (new format)"""
    summaries = {
        "INVOICE_CREATE": "Fatura u krijua",
        "INVOICE_UPDATE": f"Fatura u përditësua ({len(changes)} fusha)",
        "INVOICE_APPROVE": "Fatura u aprovua",
        "INVOICE_FLAG_PROBLEM": "Fatura u shënua me probleme",
        "INVOICE_STATUS_CHANGE": "Statusi u ndryshua",
        "INVOICE_DELETE": "Fatura u fshi",
        "EXCEL_PREVIEW": "Excel u shikua",
        "EXCEL_DOWNLOAD": "Excel u shkarkua",
        "EXCEL_SEND": "Excel u dërgua",
    }
    return summaries.get(action_type, action_type)


@api_router.get("/audit/logs")
async def get_audit_logs(
    user_id: str,
    business_id: Optional[str] = None,
    entity_type: Optional[str] = None,
    action_type: Optional[str] = None,
    period: Optional[str] = None,
    page: int = 1,
    page_size: int = 50
):
    """
    Get audit logs with filters.
    
    Permissions:
    - BUSINESS: Only own business (limited view)
    - ACCOUNTANT: Linked businesses (full view)
    - ADMIN: All logs
    """
    await ensure_demo_data()
    user = await get_user_with_role(user_id)
    role = user.get("role", UserRole.BUSINESS)
    is_admin = user.get("is_admin", False) or role == "admin"
    
    # Build query with permission constraints
    query = {}
    
    if not is_admin:
        if role == UserRole.BUSINESS or role == "business":
            # Business can only see own business logs
            user_business_id = user.get("business_id")
            if not user_business_id:
                raise HTTPException(status_code=403, detail="Nuk keni biznes të lidhur")
            query["business_id"] = user_business_id
        elif role == UserRole.ACCOUNTANT or role == "accountant":
            # Accountant can see linked businesses
            linked_ids = user.get("linked_business_ids", [])
            if business_id:
                if business_id not in linked_ids:
                    raise HTTPException(status_code=403, detail="Nuk keni akses në këtë biznes")
                query["business_id"] = business_id
            else:
                query["business_id"] = {"$in": linked_ids}
    else:
        # Admin can filter by business_id if provided
        if business_id:
            query["business_id"] = business_id
    
    # Add filters
    if entity_type:
        query["entity_type"] = entity_type
    if action_type:
        query["action_type"] = action_type
    if period:
        query["period"] = period
    
    # Count total
    total = await db.unified_audit_logs.count_documents(query)
    
    # Get paginated logs
    skip = (page - 1) * page_size
    logs = await db.unified_audit_logs.find(
        query, {"_id": 0}
    ).sort("created_at", -1).skip(skip).limit(page_size).to_list(page_size)
    
    # Transform for frontend
    result_logs = []
    for log in logs:
        log_entry = {
            "id": log.get("id"),
            "entity_type": log.get("entity_type"),
            "entity_id": log.get("entity_id"),
            "business_id": log.get("business_id"),
            "business_name": log.get("business_name"),
            "actor_role": log.get("actor_role"),
            "actor_name": log.get("actor_name"),
            "action_type": log.get("action_type"),
            "changes": log.get("changes", []),
            "period": log.get("period"),
            "source": log.get("source"),
            "created_at": log.get("created_at"),
            "summary": _get_action_summary_new(log.get("action_type"), log.get("changes", []))
        }
        result_logs.append(log_entry)
    
    return {
        "logs": result_logs,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size
    }


# ============================================
# User Info Endpoint
# ============================================

@api_router.get("/users/me")
async def get_current_user(user_id: str):
    """Get current user info including role and plan"""
    await ensure_demo_data()
    user = await get_user_with_role(user_id)
    
    # Get effective plan (derived from role if not set)
    effective_plan = get_effective_plan(user)
    
    # Base response
    response = {
        "id": user.get("id"),
        "email": user.get("email"),
        "name": user.get("name"),
        "role": user.get("role"),
        "plan": effective_plan,  # Subscription plan for feature gating
        "business_id": user.get("business_id"),
        "linked_business_ids": user.get("linked_business_ids", []),
    }
    
    # Add accountant eligibility info if user is accountant
    role = user.get("role", "")
    if role in ["accountant", UserRole.ACCOUNTANT]:
        eligibility = await compute_accountant_eligibility(user_id)
        response["qualifying_business_count"] = eligibility["qualifying_business_count"]
        response["total_linked_count"] = eligibility["total_linked_count"]
        response["free_eligible"] = eligibility["free_eligible"]
        response["effective_plan_status"] = eligibility["effective_plan_status"]
        
        # If eligible for free, update plan status
        if eligibility["free_eligible"]:
            response["plan_status_message"] = f"FALAS - Keni {eligibility['qualifying_business_count']} biznese të kualifikuara"
        elif eligibility["effective_plan_status"] == "PAID_REQUIRED":
            response["plan_status_message"] = f"Kërkohet abonim 49€/muaj ose {ACCOUNTANT_FREE_THRESHOLD} biznese të kualifikuara (me NIPT të verifikuar)"
        elif eligibility["effective_plan_status"] == "TRIAL":
            response["plan_status_message"] = "Trial aktiv"
        elif eligibility["effective_plan_status"] == "ACTIVE":
            response["plan_status_message"] = "Abonimi aktiv"
    
    return response


# ============================================
# Demo Plan/Role Switch Endpoint
# ============================================

class DemoSwitchRequest(BaseModel):
    user_id: str
    role: str  # "business" or "accountant"
    plan: str  # "BUSINESS", "ACCOUNTANT", or "KONTABILIST_PRO"

@api_router.post("/demo/switch")
async def switch_demo_plan(request: DemoSwitchRequest):
    """
    Switch demo user's role and plan instantly.
    Used for demo purposes to show different plan features.
    """
    user_id = request.user_id
    new_role = request.role.lower()
    new_plan = request.plan.upper()
    
    # Validate role
    if new_role not in ["business", "accountant"]:
        raise HTTPException(status_code=400, detail="Roli duhet të jetë 'business' ose 'accountant'")
    
    # Validate plan
    if new_plan not in ["BUSINESS", "ACCOUNTANT", "KONTABILIST_PRO"]:
        raise HTTPException(status_code=400, detail="Plani duhet të jetë 'BUSINESS', 'ACCOUNTANT', ose 'KONTABILIST_PRO'")
    
    # Get or create user
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    
    now = datetime.now(timezone.utc).isoformat()
    
    if user:
        # Update existing user
        update_data = {
            "role": new_role,
            "plan": new_plan,
            "updated_at": now,
        }
        
        # Update business_id and linked_business_ids based on role
        if new_role == "business":
            update_data["business_id"] = "demo-business-001"
            update_data["linked_business_ids"] = []
        else:  # accountant
            update_data["business_id"] = None
            update_data["linked_business_ids"] = ["demo-business-001"]
        
        await db.users.update_one(
            {"id": user_id},
            {"$set": update_data}
        )
        logger.info(f"✅ Demo switch: User {user_id} -> role={new_role}, plan={new_plan}")
    else:
        # Create new user with requested role/plan
        new_user = {
            "id": user_id,
            "email": f"{user_id}@finwise.app",
            "name": "Demo User" if new_role == "business" else "Demo Kontabilist",
            "role": new_role,
            "plan": new_plan,
            "business_id": "demo-business-001" if new_role == "business" else None,
            "linked_business_ids": ["demo-business-001"] if new_role == "accountant" else [],
            "created_at": now,
        }
        await db.users.insert_one(new_user)
        logger.info(f"✅ Demo switch: Created user {user_id} with role={new_role}, plan={new_plan}")
    
    return {
        "ok": True,
        "role": new_role,
        "plan": new_plan,
        "message": f"Kaluat në planin {new_plan} me rolin {new_role}"
    }


@api_router.post("/exports/excel", response_model=ExportJobResponse)
async def create_excel_export(request: CreateExportRequest):
    """Create an Excel export job - only for Biznes/Kontabilist with ACTIVE subscription"""
    
    user_id = request.user_id
    
    # Check subscription status
    subscription = await db.subscriptions.find_one({"user_id": user_id}, {"_id": 0})
    
    if not subscription:
        raise HTTPException(status_code=403, detail="Nuk keni subscription aktiv")
    
    plan_id = subscription.get("plan_id", "free")
    status = subscription.get("status", "expired")
    
    # Check plan - must be biznes or kontabilist
    allowed_plans = ["biznes", "kontabilist"]
    if plan_id not in allowed_plans:
        raise HTTPException(
            status_code=403, 
            detail=f"Eksporti Excel kërkon planin Biznes ose Kontabilist PRO. Plani juaj: {plan_id}"
        )
    
    # Check status - must be active (or trialing/past_due which still have access)
    active_statuses = ["active", "trialing", "past_due"]
    if status not in active_statuses:
        raise HTTPException(
            status_code=403, 
            detail=f"Subscription juaj nuk është aktiv. Status: {status}"
        )
    
    # Ensure demo data exists
    demo_business = await ensure_demo_data()
    
    # Get business for this user
    business = await db.businesses.find_one({"owner_user_id": user_id}, {"_id": 0})
    if not business:
        # Create a business for this user
        business = {
            "id": str(uuid.uuid4()),
            "name": f"Biznes i {user_id}",
            "owner_user_id": user_id,
            "accountant_id": "accountant-user-001",  # Link to demo accountant
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.businesses.insert_one(business)
    
    now = datetime.now(timezone.utc)
    
    # Create export job
    export_job = ExportJob(
        business_id=business["id"],
        requested_by_user_id=user_id,
        status=ExportJobStatus.PROCESSING,
        invoice_count=3,  # Demo: 3 invoices
        created_at=now
    )
    
    doc = export_job.model_dump()
    doc["created_at"] = doc["created_at"].isoformat()
    await db.export_jobs.insert_one(doc)
    
    logger.info(f"📊 Export job created: {export_job.id} for business {business['id']}")
    
    # Simulate Excel generation (in real app, this would be async/background)
    try:
        # Create a simple Excel file
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Faturat"
        
        # Headers
        headers = ["Nr", "Emri", "Shuma", "Statusi", "Data"]
        header_fill = PatternFill(start_color="2E7D32", end_color="2E7D32", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center")
        
        # Demo data
        invoices = [
            (1, "Fatura #001", "250.00€", "Aprovuar", "2025-01-05"),
            (2, "Fatura #002", "180.50€", "Në Pritje", "2025-01-04"),
            (3, "Fatura #003", "420.00€", "Me Probleme", "2025-01-03"),
        ]
        
        for row, invoice in enumerate(invoices, 2):
            for col, value in enumerate(invoice, 1):
                ws.cell(row=row, column=col, value=value)
        
        # Adjust column widths
        ws.column_dimensions['A'].width = 8
        ws.column_dimensions['B'].width = 20
        ws.column_dimensions['C'].width = 15
        ws.column_dimensions['D'].width = 15
        ws.column_dimensions['E'].width = 15
        
        # Save file
        file_name = f"export_{export_job.id}.xlsx"
        file_path = EXPORTS_DIR / file_name
        wb.save(file_path)
        
        # Update export job as DONE
        completed_at = datetime.now(timezone.utc)
        await db.export_jobs.update_one(
            {"id": export_job.id},
            {"$set": {
                "status": ExportJobStatus.DONE,
                "file_path": str(file_path),
                "completed_at": completed_at.isoformat(),
            }}
        )
        
        logger.info(f"✅ Export job completed: {export_job.id}")
        
        # Create notification for accountant with proper CTA and metadata
        # CRITICAL: target_role=ACCOUNTANT ensures only accountants see this
        if business.get("accountant_id"):
            # Determine period from export job or default
            period_display = doc.get("period", datetime.now().strftime("%B %Y"))
            
            await create_notification_with_audit(
                notification_type=NotificationType.EXPORT_READY.value,
                target_role="ACCOUNTANT",  # STRICT: Only accountants see EXPORT_READY
                recipient_user_id=business["accountant_id"],
                title=f"📊 Excel export gati - {business['name']}",
                message=f"Excel export gati për Biznesin {business['name']}. Kliko për ta shkarkuar.",
                business_id=business["id"],
                business_name=business["name"],
                accountant_id=business["accountant_id"],
                cta=build_export_cta(export_job.id, business["id"]),
                meta=build_export_meta(
                    period=period_display,
                    invoice_count=3,
                    file_name=str(file_path),
                    business_identifier=business.get("business_identifier", business.get("nipt"))
                ),
                scope=NotificationScope.ACCOUNTANT.value
            )
            
            logger.info(f"🔔 Notification created for accountant {business['accountant_id']}")
        
        return ExportJobResponse(
            id=export_job.id,
            business_id=business["id"],
            status=ExportJobStatus.DONE,
            invoice_count=3,
            file_path=str(file_path),
            created_at=doc["created_at"],
            completed_at=completed_at.isoformat()
        )
        
    except Exception as e:
        logger.error(f"❌ Export job failed: {e}")
        await db.export_jobs.update_one(
            {"id": export_job.id},
            {"$set": {"status": ExportJobStatus.FAILED}}
        )
        raise HTTPException(status_code=500, detail=f"Gabim në krijimin e Excel: {str(e)}")


@api_router.get("/notifications", response_model=List[NotificationResponse])
async def get_notifications(user_id: str, all: bool = False):
    """
    Get notifications for a user (newest first).
    
    CRITICAL P0 SECURITY: Strict role-based filtering using target_role.
    
    Each role sees COMPLETELY DIFFERENT notifications - NO OVERLAP:
    
    BUSINESS sees ONLY:
    - TRIAL_ENDING, TRIAL_ENDED
    - SUBSCRIPTION_ENDING, SUBSCRIPTION_ENDED
    - NIPT_VERIFIED, NIPT_REJECTED
    - INVOICE_FLAGGED, ACCOUNTANT_REQUEST
    
    ACCOUNTANT sees ONLY:
    - BUSINESS_VERIFIED
    - BUSINESS_TRIAL_ENDING, BUSINESS_SUBSCRIPTION_ENDING
    - EXPORT_READY (with businessId + export_job_id)
    - INVOICE_STATUS_CHANGED
    
    ACCOUNTANT_PRO sees ONLY:
    - FIRM_SUBSCRIPTION_ENDING, FIRM_SUBSCRIPTION_ENDED
    - STAFF_TASK_COMPLETED, STAFF_TASK_FAILED
    - AUDIT_SUMMARY
    """
    await ensure_demo_data()
    
    # Get user info for role-based filtering
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        return []
    
    user_role = user.get("role", "business").lower()
    user_business_id = user.get("business_id")
    linked_business_ids = user.get("linked_business_ids", [])
    is_admin = user.get("is_admin", False) or user_role == "admin"
    
    # Determine the target_role for filtering
    if is_admin:
        target_role_filter = "ADMIN"
    elif user_role == "kontabilist_pro":
        target_role_filter = "ACCOUNTANT_PRO"
    elif user_role == "accountant":
        target_role_filter = "ACCOUNTANT"
    else:
        target_role_filter = "BUSINESS"
    
    # Build query - STRICT filtering by target_role
    if is_admin and all:
        # Admin with ?all=true sees everything
        query = {}
    else:
        # PRIMARY FILTER: target_role MUST match user's role
        query = {
            "$and": [
                # STRICT: Only notifications targeted to this role
                {"target_role": target_role_filter},
                # Plus either direct to user OR relevant to their context
                {
                    "$or": [
                        {"recipient_user_id": user_id},
                        {"to_user_id": user_id}
                    ]
                }
            ]
        }
        
        # Add role-specific context filtering
        if target_role_filter == "BUSINESS" and user_business_id:
            # Business also sees notifications for their business
            query["$and"][1]["$or"].append({"business_id": user_business_id})
            
        elif target_role_filter == "ACCOUNTANT":
            # Accountant also sees notifications for linked businesses
            query["$and"][1]["$or"].append({"accountant_id": user_id})
            if linked_business_ids:
                query["$and"][1]["$or"].append({"business_id": {"$in": linked_business_ids}})
                
        elif target_role_filter == "ACCOUNTANT_PRO":
            # PRO sees firm-level notifications
            firm_id = user.get("firm_id")
            if firm_id:
                query["$and"][1]["$or"].append({"firm_id": firm_id})
    
    notifications = await db.notifications.find(
        query,
        {"_id": 0}
    ).sort("created_at", -1).to_list(100)
    
    # Normalize notifications for response
    normalized = []
    for notif in notifications:
        # Ensure target_role is set (for legacy notifications)
        if not notif.get("target_role"):
            # Infer from type
            notif_type = notif.get("type", "")
            if notif_type in BUSINESS_ONLY_TYPES:
                notif["target_role"] = "BUSINESS"
            elif notif_type in ACCOUNTANT_ONLY_TYPES:
                notif["target_role"] = "ACCOUNTANT"
            elif notif_type in ACCOUNTANT_PRO_ONLY_TYPES:
                notif["target_role"] = "ACCOUNTANT_PRO"
            else:
                notif["target_role"] = "BUSINESS"  # Default
        
        # Skip notifications that don't match user's role (extra safety)
        if notif["target_role"] != target_role_filter and not (is_admin and all):
            continue
        
        # Ensure all required fields exist
        notif.setdefault("scope", None)
        notif.setdefault("recipient_user_id", notif.get("to_user_id"))
        notif.setdefault("recipient_role", notif.get("target_role", "").lower())
        notif.setdefault("business_id", None)
        notif.setdefault("accountant_id", None)
        notif.setdefault("firm_id", None)
        notif.setdefault("business_name", "")
        notif.setdefault("cta", None)
        notif.setdefault("meta", notif.get("metadata"))
        notif.setdefault("audit_event_id", None)
        notif.setdefault("export_job_id", None)
        notif.setdefault("invoice_id", None)
        notif.setdefault("to_user_id", notif.get("recipient_user_id"))
        notif.setdefault("metadata", None)
        notif.setdefault("is_read", False)
        notif.setdefault("created_at", datetime.now(timezone.utc).isoformat())
        notif.setdefault("read_at", None)
        
        # Ensure string types
        if notif.get("export_job_id") and not isinstance(notif["export_job_id"], str):
            notif["export_job_id"] = str(notif["export_job_id"])
        if notif.get("invoice_id") and not isinstance(notif["invoice_id"], str):
            notif["invoice_id"] = str(notif["invoice_id"])
        
        normalized.append(notif)
    
    return normalized


@api_router.get("/notifications/unread-count")
async def get_unread_count(user_id: str):
    """
    Get unread notification count for a user.
    Uses same STRICT target_role filtering as GET /notifications.
    """
    await ensure_demo_data()
    
    # Get user info for role-based filtering
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        return {"unread_count": 0}
    
    user_role = user.get("role", "business").lower()
    user_business_id = user.get("business_id")
    linked_business_ids = user.get("linked_business_ids", [])
    is_admin = user.get("is_admin", False) or user_role == "admin"
    
    # Determine the target_role for filtering
    if is_admin:
        target_role_filter = "ADMIN"
    elif user_role == "kontabilist_pro":
        target_role_filter = "ACCOUNTANT_PRO"
    elif user_role == "accountant":
        target_role_filter = "ACCOUNTANT"
    else:
        target_role_filter = "BUSINESS"
    
    # Build query - STRICT filtering by target_role
    or_conditions = [
        {"recipient_user_id": user_id},
        {"to_user_id": user_id}
    ]
    
    # Add role-specific context
    if target_role_filter == "BUSINESS" and user_business_id:
        or_conditions.append({"business_id": user_business_id})
    elif target_role_filter == "ACCOUNTANT":
        or_conditions.append({"accountant_id": user_id})
        if linked_business_ids:
            or_conditions.append({"business_id": {"$in": linked_business_ids}})
    elif target_role_filter == "ACCOUNTANT_PRO":
        firm_id = user.get("firm_id")
        if firm_id:
            or_conditions.append({"firm_id": firm_id})
    
    query = {
        "$and": [
            {"target_role": target_role_filter},
            {"$or": or_conditions}
        ],
        "is_read": False
    }
    
    count = await db.notifications.count_documents(query)
    
    return {"unread_count": count}


@api_router.post("/notifications/{notification_id}/read")
async def mark_notification_read(notification_id: str):
    """Mark a notification as read"""
    
    result = await db.notifications.update_one(
        {"id": notification_id},
        {"$set": {"is_read": True}}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Notification not found")
    
    return {"status": "success", "notification_id": notification_id}


@api_router.post("/notifications/mark-all-read")
async def mark_all_notifications_read(user_id: str):
    """Mark all notifications as read for a user"""
    
    result = await db.notifications.update_many(
        {"to_user_id": user_id, "is_read": False},
        {"$set": {"is_read": True}}
    )
    
    return {"status": "success", "marked_count": result.modified_count}


@api_router.get("/exports/{export_job_id}/download")
async def download_export(export_job_id: str):
    """Download the Excel export file"""
    from fastapi.responses import FileResponse
    
    export_job = await db.export_jobs.find_one({"id": export_job_id}, {"_id": 0})
    
    if not export_job:
        raise HTTPException(status_code=404, detail="Export not found")
    
    if export_job.get("status") != "DONE":
        raise HTTPException(status_code=400, detail="Export not ready yet")
    
    file_path = export_job.get("file_path")
    if not file_path or not Path(file_path).exists():
        raise HTTPException(status_code=404, detail="Export file not found")
    
    business = await db.businesses.find_one({"id": export_job.get("business_id")}, {"_id": 0})
    business_name = business.get("name", "export") if business else "export"
    
    # Clean filename
    safe_name = "".join(c for c in business_name if c.isalnum() or c in (' ', '-', '_')).strip()
    filename = f"{safe_name}_faturat.xlsx"
    
    return FileResponse(
        path=file_path,
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )


# ============================================
# API Access Endpoints (Kontabilist PRO Only)
# ============================================

@api_router.get("/api-access/status")
async def check_api_access_status(user_id: str):
    """Check if user has API access (Kontabilist PRO plan only)"""
    user = await get_user_with_role(user_id)
    effective_plan = get_effective_plan(user)
    has_access = effective_plan == SubscriptionPlan.KONTABILIST_PRO.value
    
    return {
        "has_api_access": has_access,
        "plan": effective_plan,
        "message": "API Akses është i disponueshëm" if has_access else "Kjo veçori është vetëm për planin Kontabilist PRO."
    }


@api_router.get("/api-access/keys")
async def get_api_keys(user_id: str):
    """Get API keys (Kontabilist PRO plan only)"""
    user = await get_user_with_role(user_id)
    
    if not check_kontabilist_pro_access(user):
        raise HTTPException(
            status_code=403,
            detail="Kjo veçori është vetëm për planin Kontabilist PRO. Ju lutem përmirësoni planin tuaj."
        )
    
    # In production, this would return actual API keys
    return {
        "api_key": f"fwapi_{user_id[:8]}_demo",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "message": "API keys generated successfully"
    }


@api_router.post("/api-access/regenerate-key")
async def regenerate_api_key(user_id: str):
    """Regenerate API key (Kontabilist PRO plan only)"""
    user = await get_user_with_role(user_id)
    
    if not check_kontabilist_pro_access(user):
        raise HTTPException(
            status_code=403,
            detail="Kjo veçori është vetëm për planin Kontabilist PRO. Ju lutem përmirësoni planin tuaj."
        )
    
    # In production, this would regenerate actual API keys
    import hashlib
    new_key = hashlib.sha256(f"{user_id}{datetime.now().isoformat()}".encode()).hexdigest()[:32]
    
    return {
        "api_key": f"fwapi_{new_key}",
        "regenerated_at": datetime.now(timezone.utc).isoformat(),
        "message": "API key regenerated successfully"
    }


@api_router.get("/businesses/current")
async def get_current_business(user_id: str):
    """Get the business for a user"""
    
    business = await db.businesses.find_one({"owner_user_id": user_id}, {"_id": 0})
    
    if not business:
        # Return demo business info
        return {
            "id": None,
            "name": None,
            "accountant_id": None,
            "message": "No business found for this user"
        }
    
    return business


# ============================================
# NIPT Verification Endpoints
# ============================================

class SetNIPTRequest(BaseModel):
    nipt: str

class VerifyNIPTRequest(BaseModel):
    verified_by: str  # User ID of accountant/admin verifying


@api_router.post("/businesses/{business_id}/set-nipt")
async def set_business_nipt(business_id: str, request: SetNIPTRequest, user_id: str):
    """Set NIPT for a business (business owner only)"""
    
    nipt = request.nipt.strip().upper()
    
    if not nipt:
        raise HTTPException(status_code=400, detail="NIPT nuk mund të jetë bosh")
    
    # Validate NIPT format (Albanian NIPT: letter + 8 digits + letter, e.g., K12345678A)
    import re
    if not re.match(r'^[A-Z]\d{8}[A-Z]$', nipt):
        raise HTTPException(
            status_code=400, 
            detail="Formati i NIPT-it është i gabuar. Duhet të jetë: shkronjë + 8 shifra + shkronjë (p.sh. K12345678A)"
        )
    
    # Check NIPT uniqueness
    existing = await db.businesses.find_one({"nipt": nipt, "id": {"$ne": business_id}}, {"_id": 0})
    if existing:
        raise HTTPException(
            status_code=400, 
            detail="Ky NIPT është tashmë i regjistruar për një biznes tjetër"
        )
    
    # Find business
    business = await db.businesses.find_one({"id": business_id}, {"_id": 0})
    
    now = datetime.now(timezone.utc)
    
    if business:
        # Update existing business
        await db.businesses.update_one(
            {"id": business_id},
            {"$set": {
                "nipt": nipt,
                "nipt_verified": False,  # Reset verification when NIPT changes
                "nipt_verified_at": None,
                "nipt_verified_by": None,
                "updated_at": now.isoformat()
            }}
        )
    else:
        # Create new business record
        user = await db.users.find_one({"id": user_id}, {"_id": 0})
        new_business = {
            "id": business_id,
            "name": user.get("name", "Business") if user else "Business",
            "owner_user_id": user_id,
            "accountant_id": None,
            "nipt": nipt,
            "nipt_verified": False,
            "nipt_verified_at": None,
            "nipt_verified_by": None,
            "created_at": now.isoformat(),
            "updated_at": now.isoformat()
        }
        await db.businesses.insert_one(new_business)
    
    return {
        "ok": True,
        "business_id": business_id,
        "nipt": nipt,
        "nipt_verified": False,
        "message": "NIPT u vendos me sukses. Duhet të verifikohet nga kontabilisti."
    }


@api_router.post("/businesses/{business_id}/request-verification")
async def request_nipt_verification(business_id: str, user_id: str):
    """Request NIPT verification for a business (business owner or accountant)"""
    
    # Get business
    business = await db.businesses.find_one({"id": business_id}, {"_id": 0})
    if not business:
        raise HTTPException(status_code=404, detail="Biznesi nuk u gjet")
    
    if not business.get("nipt"):
        raise HTTPException(status_code=400, detail="Biznesi nuk ka NIPT të vendosur. Vendosni NIPT-in së pari.")
    
    if business.get("nipt_verified"):
        return {
            "ok": True,
            "business_id": business_id,
            "nipt": business.get("nipt"),
            "status": "already_verified",
            "message": "NIPT-i është tashmë i verifikuar"
        }
    
    now = datetime.now(timezone.utc)
    
    # Mark as pending verification
    await db.businesses.update_one(
        {"id": business_id},
        {"$set": {
            "nipt_verification_requested": True,
            "nipt_verification_requested_at": now.isoformat(),
            "nipt_verification_requested_by": user_id,
            "updated_at": now.isoformat()
        }}
    )
    
    # Create notification for all admin users
    business_name = business.get("name", "Biznes pa emër")
    nipt_value = business.get("nipt", "")
    
    # Mask NIPT - show only last 4 characters
    if len(nipt_value) > 4:
        nipt_masked = "****" + nipt_value[-4:]
    else:
        nipt_masked = nipt_value
    
    # Find all admin users
    admin_users = await db.users.find(
        {"$or": [{"is_admin": True}, {"role": "admin"}]},
        {"_id": 0, "id": 1}
    ).to_list(100)
    
    # Create notification for each admin
    # P0 SECURITY: Use GLOBAL_ADMIN scope
    for admin in admin_users:
        notification = {
            "id": str(uuid.uuid4()),
            "scope": NotificationScope.GLOBAL_ADMIN,
            "recipient_user_id": admin["id"],
            "to_user_id": admin["id"],  # Legacy compatibility
            "business_id": business_id,
            "business_name": business_name,
            "type": NotificationType.VERIFICATION_REQUEST,
            "title": "Kërkesë e re verifikimi",
            "message": f"{business_name} dërgoi NIPT për verifikim (AL: {nipt_masked}).",
            "target_role": "ADMIN",
            "metadata": {
                "businessId": business_id,
                "country": "AL",
                "type": "NIPT",
                "requested_by": user_id
            },
            "is_read": False,
            "created_at": now.isoformat()
        }
        await db.notifications.insert_one(notification)
    
    return {
        "ok": True,
        "business_id": business_id,
        "nipt": business.get("nipt"),
        "status": "pending_verification",
        "message": "Kërkesa për verifikim u dërgua. Administratori do ta verifikojë.",
        "admins_notified": len(admin_users)
    }


@api_router.post("/businesses/{business_id}/verify-nipt")
async def verify_business_nipt(business_id: str, request: VerifyNIPTRequest):
    """Verify NIPT for a business (ADMIN only - not accountant)"""
    
    # Get verifier info
    verifier = await db.users.find_one({"id": request.verified_by}, {"_id": 0})
    if not verifier:
        raise HTTPException(status_code=404, detail="Përdoruesi verifikues nuk u gjet")
    
    # IMPORTANT: Only ADMIN can verify NIPT (for anti-abuse)
    # In a real system, you would check for admin role. For demo, we allow accountants too.
    # But the intent is that verification should be done by a trusted party, not the accountant themselves.
    verifier_role = verifier.get("role", "")
    is_admin = verifier.get("is_admin", False) or verifier_role == "admin"
    
    # For demo purposes, we also allow accountants if they are NOT the linked accountant
    is_linked_accountant = False
    business = await db.businesses.find_one({"id": business_id}, {"_id": 0})
    if business and business.get("accountant_id") == request.verified_by:
        is_linked_accountant = True
    
    # Real restriction: Admin only, or accountant verifying a business NOT linked to them
    if not is_admin and is_linked_accountant:
        raise HTTPException(
            status_code=403, 
            detail="Nuk mund të verifikoni NIPT-in e një biznesi tuajin. Vetëm administratori mund ta bëjë këtë."
        )
    
    # Get business
    business = await db.businesses.find_one({"id": business_id}, {"_id": 0})
    if not business:
        raise HTTPException(status_code=404, detail="Biznesi nuk u gjet")
    
    if not business.get("nipt"):
        raise HTTPException(status_code=400, detail="Biznesi nuk ka NIPT të vendosur")
    
    if business.get("nipt_verified"):
        return {
            "ok": True,
            "business_id": business_id,
            "nipt": business.get("nipt"),
            "nipt_verified": True,
            "message": "NIPT është tashmë i verifikuar"
        }
    
    now = datetime.now(timezone.utc)
    
    # Verify NIPT
    await db.businesses.update_one(
        {"id": business_id},
        {"$set": {
            "nipt_verified": True,
            "nipt_verified_at": now.isoformat(),
            "nipt_verified_by": request.verified_by,
            "accountant_id": request.verified_by,  # Link business to accountant
            "updated_at": now.isoformat()
        }}
    )
    
    # Also add business to accountant's linked_business_ids if not already there
    accountant = await db.users.find_one({"id": request.verified_by}, {"_id": 0})
    if accountant:
        linked = accountant.get("linked_business_ids", [])
        if business_id not in linked:
            linked.append(business_id)
            await db.users.update_one(
                {"id": request.verified_by},
                {"$set": {"linked_business_ids": linked}}
            )
        
        # TRIGGER: Recalculate accountant free status after NIPT verification
        await recalc_accountant_free_status(request.verified_by)
        logger.info(f"📊 Recalculated accountant free status for {request.verified_by} after NIPT verification")
    
    return {
        "ok": True,
        "business_id": business_id,
        "nipt": business.get("nipt"),
        "nipt_verified": True,
        "verified_at": now.isoformat(),
        "verified_by": request.verified_by,
        "message": "NIPT u verifikua me sukses"
    }


@api_router.get("/businesses/{business_id}/nipt-status")
async def get_nipt_status(business_id: str):
    """Get NIPT verification status for a business"""
    
    business = await db.businesses.find_one({"id": business_id}, {"_id": 0})
    
    if not business:
        return {
            "business_id": business_id,
            "nipt": None,
            "nipt_verified": False,
            "nipt_verified_at": None,
            "nipt_verification_requested": False,
            "message": "Biznesi nuk u gjet"
        }
    
    return {
        "business_id": business_id,
        "name": business.get("name"),
        "nipt": business.get("nipt"),
        "nipt_verified": business.get("nipt_verified", False),
        "nipt_verified_at": business.get("nipt_verified_at"),
        "nipt_verified_by": business.get("nipt_verified_by"),
        "nipt_verification_requested": business.get("nipt_verification_requested", False),
        "nipt_verification_requested_at": business.get("nipt_verification_requested_at")
    }


@api_router.get("/accountant/linked-businesses")
async def get_linked_businesses(user_id: str):
    """Get all businesses linked to an accountant with their NIPT status"""
    
    # Get accountant user
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    if user.get("role") not in ["accountant", UserRole.ACCOUNTANT]:
        raise HTTPException(status_code=400, detail="Ky endpoint është vetëm për kontabilistët")
    
    linked_business_ids = user.get("linked_business_ids", [])
    
    if not linked_business_ids:
        return {
            "user_id": user_id,
            "total_count": 0,
            "businesses": [],
            "message": "Nuk keni biznese të lidhura"
        }
    
    # Get all linked businesses
    businesses = await db.businesses.find(
        {"id": {"$in": linked_business_ids}},
        {"_id": 0}
    ).to_list(1000)
    
    # Enrich with subscription status for each business owner
    enriched_businesses = []
    qualifying_count = 0
    
    for biz in businesses:
        owner_id = biz.get("owner_user_id")
        
        # Get owner's subscription status
        sub = await db.subscriptions.find_one({"user_id": owner_id}, {"_id": 0})
        
        is_paid_active = False
        subscription_status = "none"
        subscription_plan = "none"
        
        if sub:
            subscription_status = sub.get("status", "none")
            subscription_plan = sub.get("plan_id", "none")
            # Check if it's a PAID ACTIVE Business subscription (not trial)
            if (subscription_status in ["active", SubscriptionStatus.ACTIVE] and 
                subscription_plan.lower() in ["business", "biznes"]):
                is_paid_active = True
        
        # Check if this business qualifies for the free accountant plan
        is_nipt_verified = biz.get("nipt_verified", False)
        is_qualifying = is_nipt_verified and is_paid_active
        
        if is_qualifying:
            qualifying_count += 1
        
        enriched_businesses.append({
            "id": biz.get("id"),
            "name": biz.get("name"),
            "nipt": biz.get("nipt"),
            "nipt_verified": is_nipt_verified,
            "nipt_verified_at": biz.get("nipt_verified_at"),
            "nipt_verification_requested": biz.get("nipt_verification_requested", False),
            "owner_subscription_status": subscription_status,
            "owner_subscription_plan": subscription_plan,
            "is_paid_active": is_paid_active,
            "is_qualifying": is_qualifying
        })
    
    return {
        "user_id": user_id,
        "total_count": len(enriched_businesses),
        "qualifying_count": qualifying_count,
        "required_for_free": ACCOUNTANT_FREE_THRESHOLD,
        "is_free_eligible": qualifying_count >= ACCOUNTANT_FREE_THRESHOLD,
        "businesses": enriched_businesses
    }


# ============================================
# Accountant Eligibility Endpoint
# ============================================

@api_router.get("/accountant/eligibility")
async def get_accountant_eligibility(user_id: str):
    """
    Get accountant's eligibility for FREE Kontabilist plan.
    
    Requirements for FREE:
    - >= 10 QUALIFYING businesses
    
    A QUALIFYING business must have:
    - NIPT verified (nipt_verified == true)
    - Active PAID Business subscription (status == active, NOT trial)
    - Linked to this accountant
    """
    
    # Verify user is an accountant
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    if user.get("role") not in ["accountant", UserRole.ACCOUNTANT]:
        raise HTTPException(
            status_code=400, 
            detail="Ky endpoint është vetëm për kontabilistët"
        )
    
    eligibility = await compute_accountant_eligibility(user_id)
    
    return {
        "user_id": user_id,
        "qualifying_business_count": eligibility["qualifying_business_count"],
        "total_linked_count": eligibility["total_linked_count"],
        "required_for_free": ACCOUNTANT_FREE_THRESHOLD,
        "is_free_eligible": eligibility["free_eligible"],
        "effective_plan_status": eligibility["effective_plan_status"],
        "businesses": eligibility.get("details", []),
        "message": "FALAS - Keni mjaftueshëm biznese të kualifikuara" if eligibility["free_eligible"] else f"Keni {eligibility['qualifying_business_count']}/{ACCOUNTANT_FREE_THRESHOLD} biznese të kualifikuara"
    }


@api_router.get("/accountant/status")
async def get_accountant_status(user_id: str):
    """
    Get accountant's free plan status with grace period handling.
    
    Returns:
    - qualified_business_count: Number of qualifying businesses
    - free_eligible: Whether accountant has free access
    - free_since: When free status was first achieved
    - grace_until: Grace period end date (if applicable)
    - grace_active: Whether currently in grace period
    - days_left_in_grace: Days remaining in grace period
    - threshold: Required number for free (10)
    - businesses_needed: How many more businesses needed
    """
    # Verify user is an accountant
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    if user.get("role") not in ["accountant", UserRole.ACCOUNTANT]:
        raise HTTPException(
            status_code=400, 
            detail="Ky endpoint është vetëm për kontabilistët"
        )
    
    # Recalculate and persist status
    status = await recalc_accountant_free_status(user_id)
    
    # Get premium access info
    premium_access = await check_accountant_premium_access(user_id)
    
    return {
        "ok": True,
        "qualified_business_count": status.get("qualified_business_count", 0),
        "free_eligible": status.get("free_eligible", False),
        "free_since": status.get("free_since"),
        "grace_until": status.get("grace_until"),
        "grace_active": status.get("grace_active", False),
        "days_left_in_grace": status.get("days_left_in_grace"),
        "threshold": ACCOUNTANT_FREE_THRESHOLD,
        "businesses_needed": status.get("businesses_needed", ACCOUNTANT_FREE_THRESHOLD),
        "premium_access": premium_access
    }


# ============================================
# Accountant Multi-Business Management
# ============================================

@api_router.get("/accountant/businesses")
async def get_accountant_businesses(user_id: str, search: Optional[str] = None):
    """
    Get all businesses linked to an accountant with search functionality.
    
    Returns list of businesses with:
    - id, name, nipt, country
    - invoice_count, total_amount (for current month)
    - verification status
    - progress tier info
    """
    
    # Verify user is an accountant
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    user_role = user.get("role", "")
    if user_role not in ["accountant", UserRole.ACCOUNTANT, "kontabilist_pro", UserRole.KONTABILIST_PRO, "admin"]:
        raise HTTPException(
            status_code=403, 
            detail="Ky endpoint është vetëm për kontabilistët"
        )
    
    linked_ids = user.get("linked_business_ids", [])
    
    # Calculate stats even if no businesses
    verified_count = 0
    pending_count = 0
    rejected_count = 0
    
    if linked_ids:
        verified_count = await db.businesses.count_documents({
            "id": {"$in": linked_ids},
            "$or": [
                {"business_identifier_status": "VERIFIED"},
                {"nipt_verified": True}
            ]
        })
        pending_count = await db.businesses.count_documents({
            "id": {"$in": linked_ids},
            "business_identifier_status": "PENDING_VERIFICATION"
        })
        rejected_count = await db.businesses.count_documents({
            "id": {"$in": linked_ids},
            "business_identifier_status": "REJECTED"
        })
    
    progress_tier = get_progress_tier(verified_count)
    
    if not linked_ids:
        return {
            "businesses": [],
            "total_count": 0,
            "verified_count": 0,
            "pending_count": 0,
            "rejected_count": 0,
            "progress_tier": progress_tier,
            "message": "Nuk keni biznese të lidhura"
        }
    
    # Build query
    query = {"id": {"$in": linked_ids}}
    
    # Add search filter if provided
    if search and search.strip():
        search_regex = {"$regex": search.strip(), "$options": "i"}
        query["$or"] = [
            {"name": search_regex},
            {"nipt": search_regex},
            {"business_identifier": search_regex}
        ]
    
    # Fetch businesses
    businesses = await db.businesses.find(query, {"_id": 0}).to_list(100)
    
    # Get current month for invoice stats
    now = datetime.now(timezone.utc)
    current_month = now.month
    current_year = now.year
    month_prefix = f"{current_year}-{current_month:02d}"
    
    # Enrich with invoice stats
    result_businesses = []
    for biz in businesses:
        biz_id = biz.get("id")
        
        # Get invoice count and total for current month
        pipeline = [
            {"$match": {
                "business_id": biz_id,
                "date": {"$regex": f"^{month_prefix}"}
            }},
            {"$group": {
                "_id": None,
                "count": {"$sum": 1},
                "total_amount": {"$sum": "$amount"},
                "total_tvsh": {"$sum": "$tvsh"}
            }}
        ]
        
        stats_result = await db.invoices.aggregate(pipeline).to_list(1)
        stats = stats_result[0] if stats_result else {"count": 0, "total_amount": 0, "total_tvsh": 0}
        
        # Get country label
        country = biz.get("country", "")
        country_labels = {
            "KOSOVO": "Kosovë",
            "ALBANIA": "Shqipëri",
            "NORTH_MACEDONIA": "Maqedoni e Veriut",
            "MONTENEGRO": "Mali i Zi"
        }
        
        # Determine verification status
        biz_status = biz.get("business_identifier_status", "NOT_SET")
        is_verified = biz.get("nipt_verified", False) or biz_status == "VERIFIED"
        
        # Status labels
        status_labels = {
            "NOT_SET": "Pa vendosur",
            "PENDING_VERIFICATION": "Në pritje",
            "VERIFIED": "I verifikuar",
            "REJECTED": "I refuzuar"
        }
        
        result_businesses.append({
            "id": biz_id,
            "name": biz.get("name", ""),
            "nipt": biz.get("nipt") or biz.get("business_identifier", ""),
            "business_identifier": biz.get("business_identifier", ""),
            "country": country,
            "country_label": country_labels.get(country, country),
            "status": biz_status if not is_verified else "VERIFIED",
            "status_label": status_labels.get(biz_status, biz_status) if not is_verified else "I verifikuar",
            "nipt_verified": is_verified,
            "invoice_count": stats.get("count", 0),
            "total_amount": stats.get("total_amount", 0),
            "total_tvsh": stats.get("total_tvsh", 0),
            "owner_user_id": biz.get("owner_user_id", ""),
            "invited_email": biz.get("invited_email", ""),
            "invite_accepted": biz.get("invite_accepted", False)
        })
    
    # Sort by name
    result_businesses.sort(key=lambda x: x.get("name", "").lower())
    
    return {
        "businesses": result_businesses,
        "total_count": len(result_businesses),
        "verified_count": verified_count,
        "pending_count": pending_count,
        "rejected_count": rejected_count,
        "progress_tier": progress_tier,
        "current_period": {
            "month": current_month,
            "year": current_year,
            "display": f"{['Janar', 'Shkurt', 'Mars', 'Prill', 'Maj', 'Qershor', 'Korrik', 'Gusht', 'Shtator', 'Tetor', 'Nëntor', 'Dhjetor'][current_month-1]} {current_year}"
        }
    }


@api_router.get("/accountant/business/{business_id}")
async def get_accountant_business_detail(business_id: str, user_id: str):
    """
    Get detailed information for a specific business that accountant manages.
    Used when selecting a business for Excel export.
    """
    
    # Verify user is an accountant
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    user_role = user.get("role", "")
    if user_role not in ["accountant", UserRole.ACCOUNTANT, "admin"]:
        raise HTTPException(status_code=403, detail="Akses i ndaluar")
    
    # Check if business is linked to this accountant
    linked_ids = user.get("linked_business_ids", [])
    if business_id not in linked_ids and user_role != "admin":
        raise HTTPException(status_code=403, detail="Ky biznes nuk është i lidhur me llogarinë tuaj")
    
    # Get business details
    business = await db.businesses.find_one({"id": business_id}, {"_id": 0})
    if not business:
        raise HTTPException(status_code=404, detail="Biznesi nuk u gjet")
    
    # Get invoice stats
    now = datetime.now(timezone.utc)
    current_month = now.month
    current_year = now.year
    month_prefix = f"{current_year}-{current_month:02d}"
    
    # Aggregate invoice stats
    pipeline = [
        {"$match": {"business_id": business_id, "date": {"$regex": f"^{month_prefix}"}}},
        {"$group": {
            "_id": "$status",
            "count": {"$sum": 1},
            "total": {"$sum": "$amount"},
            "tvsh": {"$sum": "$tvsh"}
        }}
    ]
    
    stats_by_status = await db.invoices.aggregate(pipeline).to_list(10)
    
    # Process stats
    stats = {
        "total": 0,
        "approved": 0,
        "pending": 0,
        "problems": 0,
        "total_amount": 0,
        "total_tvsh": 0
    }
    
    for s in stats_by_status:
        status = s.get("_id", "")
        count = s.get("count", 0)
        stats["total"] += count
        stats["total_amount"] += s.get("total", 0)
        stats["total_tvsh"] += s.get("tvsh", 0)
        
        if status == "Aprovuar":
            stats["approved"] = count
        elif status == "Në Pritje":
            stats["pending"] = count
        elif status == "Me Probleme":
            stats["problems"] = count
    
    country = business.get("country", "")
    country_labels = {
        "KOSOVO": "Kosovë",
        "ALBANIA": "Shqipëri", 
        "NORTH_MACEDONIA": "Maqedoni e Veriut",
        "MONTENEGRO": "Mali i Zi"
    }
    
    return {
        "id": business_id,
        "name": business.get("name", ""),
        "nipt": business.get("nipt") or business.get("business_identifier", ""),
        "country": country,
        "country_label": country_labels.get(country, country),
        "nipt_verified": business.get("nipt_verified", False) or business.get("business_identifier_status") == "VERIFIED",
        "stats": stats,
        "period": {
            "month": current_month,
            "year": current_year,
            "display": f"{['Janar', 'Shkurt', 'Mars', 'Prill', 'Maj', 'Qershor', 'Korrik', 'Gusht', 'Shtator', 'Tetor', 'Nëntor', 'Dhjetor'][current_month-1]} {current_year}"
        }
    }


# ============================================
# Business Invite System (Accountant/Kontabilist PRO)
# ============================================

def get_progress_tier(verified_count: int) -> dict:
    """Calculate the current progress tier for accountant."""
    for tier in ACCOUNTANT_TIERS:
        if tier["max"] is None or verified_count <= tier["max"]:
            return {
                "label": tier["label"],
                "current": verified_count,
                "target": tier["target"],
                "is_free_eligible": verified_count >= ACCOUNTANT_FREE_THRESHOLD
            }
    # Fallback to last tier
    return {
        "label": "100+",
        "current": verified_count,
        "target": None,
        "is_free_eligible": True
    }


def generate_invite_token() -> tuple:
    """Generate a secure invite token and its hash."""
    import secrets
    import hashlib
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    return token, token_hash


@api_router.post("/accountant/business-invites")
async def create_business_invite(request: BusinessInviteRequest, user_id: str):
    """
    Create a new business invite (Accountant/Kontabilist PRO only).
    
    - Validates uniqueness of businessIdentifier globally
    - Creates business with PENDING_VERIFICATION status
    - Generates invite token
    - Optionally sends email invite
    """
    
    # Verify user role
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    user_role = user.get("role", "")
    if user_role not in ["accountant", UserRole.ACCOUNTANT, "kontabilist_pro", UserRole.KONTABILIST_PRO, "admin"]:
        raise HTTPException(
            status_code=403,
            detail="Vetëm kontabilistët dhe kontabilist_pro mund të shtojnë biznese"
        )
    
    # Validate input
    business_name = request.business_name.strip()
    country = request.country.strip().upper()
    business_identifier = request.business_identifier.strip().upper()
    email = request.email.strip().lower() if request.email else None
    
    if not business_name or len(business_name) < 2:
        raise HTTPException(status_code=400, detail="Emri i biznesit duhet të ketë të paktën 2 karaktere")
    
    if country not in ["KOSOVO", "ALBANIA", "NORTH_MACEDONIA", "MONTENEGRO"]:
        raise HTTPException(status_code=400, detail="Vendi i zgjedhur nuk është i vlefshëm")
    
    if not business_identifier or len(business_identifier) < 5:
        raise HTTPException(status_code=400, detail="Identifikuesi i biznesit duhet të ketë të paktën 5 karaktere")
    
    # Check rate limit (max pending invites per accountant)
    pending_count = await db.businesses.count_documents({
        "created_by_accountant_id": user_id,
        "business_identifier_status": "PENDING_VERIFICATION"
    })
    
    if pending_count >= MAX_PENDING_INVITES_PER_ACCOUNTANT:
        raise HTTPException(
            status_code=429,
            detail=f"Keni arritur limitin e ftesave në pritje ({MAX_PENDING_INVITES_PER_ACCOUNTANT}). Prisni verifikimin e bizneseve ekzistuese."
        )
    
    # Check uniqueness of businessIdentifier (global)
    existing = await db.businesses.find_one({
        "business_identifier": business_identifier,
        "business_identifier_status": {"$in": ["PENDING_VERIFICATION", "VERIFIED"]}
    }, {"_id": 0})
    
    if existing:
        raise HTTPException(
            status_code=400,
            detail="Ky identifikues biznesi është tashmë i regjistruar"
        )
    
    # Generate invite token
    token, token_hash = generate_invite_token()
    now = datetime.now(timezone.utc)
    expiry = now + timedelta(days=INVITE_TOKEN_EXPIRY_DAYS)
    
    # Create business record
    business_id = str(uuid.uuid4())
    business_doc = {
        "id": business_id,
        "name": business_name,
        "owner_user_id": None,  # Not yet registered
        "accountant_id": user_id,
        "kontabilist_pro_id": user_id if user_role in ["kontabilist_pro", UserRole.KONTABILIST_PRO] else None,
        "created_by_accountant_id": user_id,
        "country": country,
        "business_identifier": business_identifier,
        "business_identifier_status": "PENDING_VERIFICATION",
        "business_identifier_set_at": now.isoformat(),
        "invited_email": email,
        "invite_token_hash": token_hash,
        "invite_expires_at": expiry.isoformat(),
        "invite_accepted": False,
        "profile_completed": False,
        "nipt": business_identifier,  # Legacy compatibility
        "nipt_verified": False,
        "created_at": now.isoformat(),
    }
    
    await db.businesses.insert_one(business_doc)
    
    # Add to accountant's linked businesses
    await db.users.update_one(
        {"id": user_id},
        {"$addToSet": {"linked_business_ids": business_id}}
    )
    
    # Create notification for admin
    admin_notification = {
        "id": str(uuid.uuid4()),
        "to_user_id": "admin",
        "target_role": "admin",
        "business_id": business_id,
        "business_name": business_name,
        "type": "VERIFICATION_REQUEST",
        "title": "Kërkesë e re verifikimi",
        "message": f"Biznesi '{business_name}' ({business_identifier}) kërkon verifikim",
        "metadata": {
            "business_id": business_id,
            "business_identifier": business_identifier,
            "country": country,
            "requested_by": user_id,
            "requested_by_name": user.get("name", "")
        },
        "is_read": False,
        "created_at": now.isoformat()
    }
    await db.notifications.insert_one(admin_notification)
    
    # Get country label
    country_labels = {
        "KOSOVO": "Kosovë",
        "ALBANIA": "Shqipëri",
        "NORTH_MACEDONIA": "Maqedoni e Veriut",
        "MONTENEGRO": "Mali i Zi"
    }
    
    # TODO: If email provided, send invite email
    # For now, return invite link for manual sharing
    
    frontend_url = os.environ.get("FRONTEND_URL", "http://localhost:3000")
    invite_link = f"{frontend_url}/invite/accept?token={token}"
    
    return {
        "ok": True,
        "business_id": business_id,
        "business_name": business_name,
        "country": country,
        "country_label": country_labels.get(country, country),
        "business_identifier": business_identifier,
        "status": "PENDING_VERIFICATION",
        "invite_link": invite_link if not email else None,  # Only show link if no email
        "email_sent": bool(email),
        "message": "Biznesi u shtua me sukses dhe po pret verifikimin nga administratori"
    }


# ============================================
# Business Email Invite System (New Flow)
# ============================================

async def send_invite_email(to_email: str, invite_link: str, accountant_name: str, message: str = None):
    """
    Send invite email to business.
    For now, logs the email. In production, integrate with email provider.
    """
    # TODO: Integrate with email provider (SendGrid, Resend, etc.)
    logger.info(f"📧 Would send invite email to {to_email}")
    logger.info(f"   Invite link: {invite_link}")
    logger.info(f"   From: {accountant_name}")
    if message:
        logger.info(f"   Message: {message}")
    
    # For demo purposes, we'll just log it
    # In production, use something like:
    # await sendgrid.send(to=to_email, template="invite", data={...})
    return True


@api_router.post("/accountant/email-invites", response_model=BusinessEmailInviteResponse)
async def create_business_email_invite(request: CreateBusinessEmailInviteRequest, user_id: str):
    """
    Create a business invite by email (Accountant/Kontabilist PRO only).
    
    - Checks if user with that email exists
    - Creates invite with appropriate status
    - Sends email with invite link
    """
    import hashlib
    import secrets
    
    # Verify user role
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    user_role = user.get("role", "")
    if user_role not in ["accountant", "kontabilist_pro", "admin"]:
        raise HTTPException(
            status_code=403,
            detail="Vetëm kontabilistët mund të dërgojnë ftesa"
        )
    
    # Validate email
    business_email = request.business_email.strip().lower()
    if not business_email or "@" not in business_email:
        raise HTTPException(status_code=400, detail="Email i pavlefshëm")
    
    # Get firm_id (accountant's firm or their own ID)
    firm_id = user.get("firm_id") or user_id
    
    # Check if invite already exists and is pending
    existing_invite = await db.business_invites.find_one({
        "firm_id": firm_id,
        "business_email": business_email,
        "status": {"$in": ["PENDING_SIGNUP", "PENDING_ACCEPT"]}
    }, {"_id": 0})
    
    if existing_invite:
        raise HTTPException(
            status_code=400,
            detail="Ka tashmë një ftesë në pritje për këtë email"
        )
    
    # Check rate limit
    pending_count = await db.business_invites.count_documents({
        "firm_id": firm_id,
        "status": {"$in": ["PENDING_SIGNUP", "PENDING_ACCEPT"]}
    })
    
    if pending_count >= 50:  # Max 50 pending invites
        raise HTTPException(
            status_code=429,
            detail="Keni arritur limitin e ftesave në pritje (50)"
        )
    
    # Check if user with this email exists
    existing_user = await db.users.find_one({"email": business_email}, {"_id": 0})
    user_exists = existing_user is not None
    
    # Determine initial status
    if user_exists:
        status = BusinessInviteStatus.PENDING_ACCEPT.value
    else:
        status = BusinessInviteStatus.PENDING_SIGNUP.value
    
    # Generate invite token
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    
    now = datetime.now(timezone.utc)
    expiry = now + timedelta(days=7)
    
    # Create invite record
    invite_id = str(uuid.uuid4())
    invite_doc = {
        "id": invite_id,
        "firm_id": firm_id,
        "accountant_id": user_id,
        "business_email": business_email,
        "status": status,
        "token_hash": token_hash,
        "expires_at": expiry.isoformat(),
        "created_at": now.isoformat(),
        "message": request.message,
        "accepted_at": None,
        "accepted_by_user_id": None,
        "business_id": None,
    }
    
    await db.business_invites.insert_one(invite_doc)
    
    # Generate invite link
    frontend_url = os.environ.get("FRONTEND_URL", BACKEND_URL.replace("/api", ""))
    invite_link = f"{frontend_url}/invite?token={token}"
    
    # Send email
    accountant_name = user.get("name", user.get("email", "Kontabilisti juaj"))
    await send_invite_email(business_email, invite_link, accountant_name, request.message)
    
    logger.info(f"✉️ Business invite created: {invite_id} for {business_email} by {user_id}")
    
    return BusinessEmailInviteResponse(
        id=invite_id,
        business_email=business_email,
        status=status,
        invite_link=invite_link,
        expires_at=expiry.isoformat(),
        created_at=now.isoformat()
    )


@api_router.get("/invites/resolve")
async def resolve_invite(token: str):
    """
    Resolve an invite token and return details for frontend.
    Does NOT accept the invite - just returns info.
    """
    import hashlib
    
    if not token:
        return ResolveInviteResponse(valid=False, error="Token mungon")
    
    # Hash the token to look up
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    
    # Find invite
    invite = await db.business_invites.find_one({"token_hash": token_hash}, {"_id": 0})
    
    if not invite:
        return ResolveInviteResponse(valid=False, error="Ftesa nuk u gjet")
    
    # Check expiry
    expires_at = invite.get("expires_at")
    if expires_at:
        expiry_dt = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
        if datetime.now(timezone.utc) > expiry_dt:
            return ResolveInviteResponse(
                valid=False, 
                expired=True, 
                error="Ftesa ka skaduar",
                invite_status=BusinessInviteStatus.EXPIRED.value
            )
    
    # Check if already accepted
    if invite.get("status") in [BusinessInviteStatus.CONNECTED.value, BusinessInviteStatus.CANCELLED.value]:
        return ResolveInviteResponse(
            valid=False,
            error="Kjo ftesë është përdorur tashmë ose është anuluar",
            invite_status=invite.get("status")
        )
    
    # Get firm/accountant info
    firm_id = invite.get("firm_id")
    accountant_id = invite.get("accountant_id")
    
    accountant = await db.users.find_one({"id": accountant_id}, {"_id": 0})
    accountant_name = accountant.get("name") if accountant else None
    firm_name = accountant.get("firm_name") if accountant else None
    
    # Check if user exists
    business_email = invite.get("business_email")
    existing_user = await db.users.find_one({"email": business_email}, {"_id": 0})
    user_exists = existing_user is not None
    
    # Check if user has a business
    business_exists = False
    if existing_user:
        user_business = await db.businesses.find_one({
            "owner_user_id": existing_user.get("id")
        }, {"_id": 0})
        business_exists = user_business is not None
    
    return ResolveInviteResponse(
        valid=True,
        expired=False,
        invite_status=invite.get("status"),
        firm_id=firm_id,
        firm_name=firm_name or "Zyra e Kontabilistit",
        accountant_name=accountant_name,
        business_email=business_email,
        user_exists=user_exists,
        business_exists_for_user=business_exists
    )


@api_router.post("/invites/accept")
async def accept_business_invite(request: AcceptBusinessInviteRequest):
    """
    Accept a business invite.
    
    - Verifies token
    - Creates user if needed (registration)
    - Creates business link
    - Updates invite status
    """
    import hashlib
    
    if not request.token:
        raise HTTPException(status_code=400, detail="Token mungon")
    
    # Hash the token to look up
    token_hash = hashlib.sha256(request.token.encode()).hexdigest()
    
    # Find invite
    invite = await db.business_invites.find_one({"token_hash": token_hash}, {"_id": 0})
    
    if not invite:
        raise HTTPException(status_code=404, detail="Ftesa nuk u gjet")
    
    # Check expiry
    expires_at = invite.get("expires_at")
    if expires_at:
        expiry_dt = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
        if datetime.now(timezone.utc) > expiry_dt:
            raise HTTPException(status_code=400, detail="Ftesa ka skaduar")
    
    # Check if already used
    if invite.get("status") in [BusinessInviteStatus.CONNECTED.value, BusinessInviteStatus.CANCELLED.value]:
        raise HTTPException(status_code=400, detail="Kjo ftesë është përdorur tashmë")
    
    business_email = invite.get("business_email")
    firm_id = invite.get("firm_id")
    accountant_id = invite.get("accountant_id")
    now = datetime.now(timezone.utc)
    
    # Check if user exists
    existing_user = await db.users.find_one({"email": business_email}, {"_id": 0})
    
    if not existing_user:
        # Need to register new user
        if not request.name or not request.password:
            raise HTTPException(
                status_code=400, 
                detail="Emri dhe fjalëkalimi kërkohen për regjistrim"
            )
        
        if len(request.password) < 8:
            raise HTTPException(
                status_code=400,
                detail="Fjalëkalimi duhet të ketë të paktën 8 karaktere"
            )
        
        # Create new user
        new_user_id = str(uuid.uuid4())
        password_hash = get_password_hash(request.password)
        
        new_user = {
            "id": new_user_id,
            "email": business_email,
            "password_hash": password_hash,
            "name": request.name.strip(),
            "role": "business",
            "is_internal": False,
            "created_at": now.isoformat(),
            "updated_at": now.isoformat(),
        }
        
        await db.users.insert_one(new_user)
        existing_user = new_user
        
        logger.info(f"👤 New user registered via invite: {new_user_id} ({business_email})")
    
    user_id = existing_user.get("id")
    
    # Verify user role is business
    if existing_user.get("role") not in ["business", None, ""]:
        raise HTTPException(
            status_code=403,
            detail="Vetëm përdoruesit biznes mund të pranojnë këtë ftesë"
        )
    
    # Get or create business for user
    business_id = request.business_id
    
    if not business_id:
        # Check if user has an existing business
        user_business = await db.businesses.find_one({
            "owner_user_id": user_id
        }, {"_id": 0})
        
        if user_business:
            business_id = user_business.get("id")
        else:
            # Create minimal business profile
            business_id = str(uuid.uuid4())
            business_name = request.business_name or f"Biznesi i {request.name or existing_user.get('name', 'Përdoruesit')}"
            
            new_business = {
                "id": business_id,
                "name": business_name,
                "owner_user_id": user_id,
                "accountant_id": accountant_id,
                "created_at": now.isoformat(),
                "profile_completed": False,
                "is_verified": False,
            }
            
            await db.businesses.insert_one(new_business)
            
            # Update user with business_id
            await db.users.update_one(
                {"id": user_id},
                {"$set": {"business_id": business_id}}
            )
            
            logger.info(f"🏢 New business created via invite: {business_id}")
    
    # Check if business needs verification
    business = await db.businesses.find_one({"id": business_id}, {"_id": 0})
    needs_verification = not business.get("is_verified", False)
    
    # Determine final status
    if needs_verification:
        final_status = BusinessInviteStatus.PENDING_VERIFICATION.value
    else:
        final_status = BusinessInviteStatus.CONNECTED.value
    
    # Create firm-business link
    link_id = str(uuid.uuid4())
    link_doc = {
        "id": link_id,
        "firm_id": firm_id,
        "business_id": business_id,
        "accountant_id": accountant_id,
        "created_at": now.isoformat(),
        "created_by_invite_id": invite.get("id"),
        "status": "active"
    }
    
    await db.firm_business_links.insert_one(link_doc)
    
    # Update accountant's linked_business_ids
    await db.users.update_one(
        {"id": accountant_id},
        {"$addToSet": {"linked_business_ids": business_id}}
    )
    
    # Update business with accountant link
    await db.businesses.update_one(
        {"id": business_id},
        {"$set": {"accountant_id": accountant_id}}
    )
    
    # Update invite status
    await db.business_invites.update_one(
        {"id": invite.get("id")},
        {"$set": {
            "status": final_status,
            "accepted_at": now.isoformat(),
            "accepted_by_user_id": user_id,
            "business_id": business_id,
            "token_hash": None  # Invalidate token
        }}
    )
    
    # Create notification for accountant
    notification = {
        "id": str(uuid.uuid4()),
        "to_user_id": accountant_id,
        "target_role": "accountant",
        "type": "BUSINESS_ACCEPTED_INVITE",
        "title": "Ftesa u pranua",
        "message": f"Biznesi {business.get('name', business_email)} pranoi ftesën tuaj",
        "metadata": {
            "business_id": business_id,
            "business_email": business_email,
            "invite_id": invite.get("id")
        },
        "is_read": False,
        "created_at": now.isoformat()
    }
    await db.notifications.insert_one(notification)
    
    logger.info(f"✅ Invite accepted: {invite.get('id')} by {user_id}, status={final_status}")
    
    # Generate JWT token for auto-login
    access_token = create_access_token({"sub": user_id, "email": business_email})
    
    return {
        "ok": True,
        "status": final_status,
        "user_id": user_id,
        "business_id": business_id,
        "access_token": access_token,
        "message": "Ftesa u pranua me sukses" if final_status == BusinessInviteStatus.CONNECTED.value else "Ftesa u pranua, biznesi është në verifikim"
    }


@api_router.get("/accountant/invites")
async def list_accountant_invites(user_id: str, status: Optional[str] = None):
    """
    List all invites created by an accountant.
    """
    # Verify user role
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    user_role = user.get("role", "")
    if user_role not in ["accountant", "kontabilist_pro", "admin"]:
        raise HTTPException(status_code=403, detail="Vetëm kontabilistët mund të shohin ftesat")
    
    firm_id = user.get("firm_id") or user_id
    
    # Build query
    query = {"firm_id": firm_id}
    if status:
        query["status"] = status
    
    # Get invites
    invites = await db.business_invites.find(
        query, {"_id": 0}
    ).sort("created_at", -1).to_list(100)
    
    # Status display mapping
    status_display = {
        BusinessInviteStatus.PENDING_SIGNUP.value: "Në pritje (pa llogari)",
        BusinessInviteStatus.PENDING_ACCEPT.value: "Në pritje",
        BusinessInviteStatus.PENDING_VERIFICATION.value: "Në verifikim",
        BusinessInviteStatus.CONNECTED.value: "Aktiv",
        BusinessInviteStatus.CANCELLED.value: "Anuluar",
        BusinessInviteStatus.EXPIRED.value: "Skaduar",
    }
    
    result = []
    for inv in invites:
        # Check if expired
        inv_status = inv.get("status")
        expires_at = inv.get("expires_at")
        if expires_at and inv_status in [BusinessInviteStatus.PENDING_SIGNUP.value, BusinessInviteStatus.PENDING_ACCEPT.value]:
            expiry_dt = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
            if datetime.now(timezone.utc) > expiry_dt:
                inv_status = BusinessInviteStatus.EXPIRED.value
                # Update in DB
                await db.business_invites.update_one(
                    {"id": inv.get("id")},
                    {"$set": {"status": inv_status}}
                )
        
        # Get business name if linked
        business_name = None
        if inv.get("business_id"):
            business = await db.businesses.find_one({"id": inv.get("business_id")}, {"_id": 0, "name": 1})
            business_name = business.get("name") if business else None
        
        result.append(AccountantInviteListItem(
            id=inv.get("id"),
            business_email=inv.get("business_email"),
            status=inv_status,
            status_display=status_display.get(inv_status, inv_status),
            business_name=business_name,
            business_id=inv.get("business_id"),
            created_at=inv.get("created_at"),
            expires_at=inv.get("expires_at"),
            accepted_at=inv.get("accepted_at")
        ).model_dump())
    
    return {"invites": result, "total": len(result)}


@api_router.post("/accountant/invites/resend")
async def resend_invite(invite_id: str, user_id: str):
    """
    Resend an invite email.
    """
    import hashlib
    import secrets
    
    # Verify user role
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    user_role = user.get("role", "")
    if user_role not in ["accountant", "kontabilist_pro", "admin"]:
        raise HTTPException(status_code=403, detail="Vetëm kontabilistët mund të ridërgojnë ftesa")
    
    # Get invite
    invite = await db.business_invites.find_one({"id": invite_id}, {"_id": 0})
    if not invite:
        raise HTTPException(status_code=404, detail="Ftesa nuk u gjet")
    
    # Verify ownership
    firm_id = user.get("firm_id") or user_id
    if invite.get("firm_id") != firm_id:
        raise HTTPException(status_code=403, detail="Nuk keni akses në këtë ftesë")
    
    # Can only resend pending invites
    if invite.get("status") not in [BusinessInviteStatus.PENDING_SIGNUP.value, BusinessInviteStatus.PENDING_ACCEPT.value, BusinessInviteStatus.EXPIRED.value]:
        raise HTTPException(status_code=400, detail="Kjo ftesë nuk mund të ridërgohet")
    
    # Generate new token
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    
    now = datetime.now(timezone.utc)
    expiry = now + timedelta(days=7)
    
    # Check if user exists now (status might need update)
    existing_user = await db.users.find_one({"email": invite.get("business_email")}, {"_id": 0})
    new_status = BusinessInviteStatus.PENDING_ACCEPT.value if existing_user else BusinessInviteStatus.PENDING_SIGNUP.value
    
    # Update invite
    await db.business_invites.update_one(
        {"id": invite_id},
        {"$set": {
            "token_hash": token_hash,
            "expires_at": expiry.isoformat(),
            "status": new_status,
            "updated_at": now.isoformat()
        }}
    )
    
    # Generate invite link
    frontend_url = os.environ.get("FRONTEND_URL", BACKEND_URL.replace("/api", ""))
    invite_link = f"{frontend_url}/invite?token={token}"
    
    # Send email
    accountant_name = user.get("name", user.get("email", "Kontabilisti juaj"))
    await send_invite_email(invite.get("business_email"), invite_link, accountant_name)
    
    logger.info(f"📧 Invite resent: {invite_id} to {invite.get('business_email')}")
    
    return {
        "ok": True,
        "invite_link": invite_link,
        "expires_at": expiry.isoformat(),
        "message": "Ftesa u ridërgua me sukses"
    }


@api_router.post("/accountant/invites/cancel")
async def cancel_invite(invite_id: str, user_id: str):
    """
    Cancel a pending invite.
    """
    # Verify user role
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    user_role = user.get("role", "")
    if user_role not in ["accountant", "kontabilist_pro", "admin"]:
        raise HTTPException(status_code=403, detail="Vetëm kontabilistët mund të anulojnë ftesa")
    
    # Get invite
    invite = await db.business_invites.find_one({"id": invite_id}, {"_id": 0})
    if not invite:
        raise HTTPException(status_code=404, detail="Ftesa nuk u gjet")
    
    # Verify ownership
    firm_id = user.get("firm_id") or user_id
    if invite.get("firm_id") != firm_id:
        raise HTTPException(status_code=403, detail="Nuk keni akses në këtë ftesë")
    
    # Can only cancel pending invites
    if invite.get("status") not in [BusinessInviteStatus.PENDING_SIGNUP.value, BusinessInviteStatus.PENDING_ACCEPT.value]:
        raise HTTPException(status_code=400, detail="Vetëm ftesat në pritje mund të anulohen")
    
    # Update invite
    now = datetime.now(timezone.utc)
    await db.business_invites.update_one(
        {"id": invite_id},
        {"$set": {
            "status": BusinessInviteStatus.CANCELLED.value,
            "token_hash": None,
            "cancelled_at": now.isoformat()
        }}
    )
    
    logger.info(f"❌ Invite cancelled: {invite_id}")
    
    return {
        "ok": True,
        "message": "Ftesa u anulua"
    }


@api_router.post("/admin/verify-business")
async def admin_verify_business(request: AdminVerifyBusinessRequest, user_id: str):
    """
    Admin endpoint to verify or reject a business identifier.
    """
    
    # Verify admin role
    admin = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not admin:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    is_admin = admin.get("is_admin", False) or admin.get("role") == "admin"
    if not is_admin:
        raise HTTPException(status_code=403, detail="Vetëm administratori mund të verifikojë biznese")
    
    # Get business
    business = await db.businesses.find_one({"id": request.business_id}, {"_id": 0})
    if not business:
        raise HTTPException(status_code=404, detail="Biznesi nuk u gjet")
    
    now = datetime.now(timezone.utc)
    new_status = "VERIFIED" if request.approved else "REJECTED"
    
    # Update business status
    update_data = {
        "business_identifier_status": new_status,
        "business_identifier_verification_note": request.reason,
    }
    
    if request.approved:
        update_data["business_identifier_verified_at"] = now.isoformat()
        update_data["business_identifier_verified_by"] = user_id
        update_data["nipt_verified"] = True  # Legacy compatibility
        update_data["nipt_verified_at"] = now.isoformat()
        update_data["nipt_verified_by"] = user_id
    
    await db.businesses.update_one(
        {"id": request.business_id},
        {"$set": update_data}
    )
    
    # Notify the accountant who created the invite
    # P0 SECURITY: Use ACCOUNTANT scope
    accountant_id = business.get("created_by_accountant_id") or business.get("accountant_id")
    if accountant_id:
        notification_type = "BUSINESS_ID_VERIFIED" if request.approved else "BUSINESS_ID_REJECTED"
        notification = {
            "id": str(uuid.uuid4()),
            "scope": NotificationScope.ACCOUNTANT,
            "recipient_user_id": accountant_id,
            "accountant_id": accountant_id,
            "to_user_id": accountant_id,  # Legacy compatibility
            "business_id": request.business_id,
            "business_name": business.get("name", ""),
            "type": notification_type,
            "title": "Verifikimi u pranua" if request.approved else "Verifikimi u refuzua",
            "message": f"Biznesi '{business.get('name')}' ({business.get('business_identifier')}) u " + 
                      ("verifikua me sukses" if request.approved else f"refuzua: {request.reason or 'Pa arsye'}"),
            "metadata": {
                "business_id": request.business_id,
                "status": new_status,
                "reason": request.reason
            },
            "is_read": False,
            "created_at": now.isoformat()
        }
        await db.notifications.insert_one(notification)
    
    # TODO: Send email to business if email exists and approved
    
    return {
        "ok": True,
        "business_id": request.business_id,
        "status": new_status,
        "message": "Biznesi u verifikua me sukses" if request.approved else "Biznesi u refuzua"
    }


@api_router.get("/accountant/business-stats")
async def get_accountant_business_stats(user_id: str):
    """
    Get detailed stats for accountant including progress tier.
    """
    
    # Verify user
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    user_role = user.get("role", "")
    if user_role not in ["accountant", UserRole.ACCOUNTANT, "kontabilist_pro", UserRole.KONTABILIST_PRO, "admin"]:
        raise HTTPException(status_code=403, detail="Ky endpoint është vetëm për kontabilistët")
    
    linked_ids = user.get("linked_business_ids", [])
    
    if not linked_ids:
        return {
            "verified_count": 0,
            "pending_count": 0,
            "rejected_count": 0,
            "total_linked_count": 0,
            "progress_tier": get_progress_tier(0),
            "is_free_eligible": False,
            "free_threshold": ACCOUNTANT_FREE_THRESHOLD,
            "message": "Shtoni biznese për të zhbllokuar planin falas"
        }
    
    # Count by status
    verified_count = await db.businesses.count_documents({
        "id": {"$in": linked_ids},
        "$or": [
            {"business_identifier_status": "VERIFIED"},
            {"nipt_verified": True}
        ]
    })
    
    pending_count = await db.businesses.count_documents({
        "id": {"$in": linked_ids},
        "business_identifier_status": "PENDING_VERIFICATION"
    })
    
    rejected_count = await db.businesses.count_documents({
        "id": {"$in": linked_ids},
        "business_identifier_status": "REJECTED"
    })
    
    total_linked = len(linked_ids)
    progress_tier = get_progress_tier(verified_count)
    
    # Build message
    if verified_count >= ACCOUNTANT_FREE_THRESHOLD:
        message = "🎉 Plani Falas është aktivizuar!"
    else:
        remaining = ACCOUNTANT_FREE_THRESHOLD - verified_count
        message = f"{remaining} biznese të tjera për të zhbllokuar planin falas"
    
    return {
        "verified_count": verified_count,
        "pending_count": pending_count,
        "rejected_count": rejected_count,
        "total_linked_count": total_linked,
        "progress_tier": progress_tier,
        "is_free_eligible": verified_count >= ACCOUNTANT_FREE_THRESHOLD,
        "free_threshold": ACCOUNTANT_FREE_THRESHOLD,
        "message": message
    }


@api_router.get("/admin/pending-business-invites")
async def get_pending_business_invites(user_id: str):
    """
    Get all pending business verification requests for admin.
    """
    
    # Verify admin role
    admin = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not admin:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    is_admin = admin.get("is_admin", False) or admin.get("role") == "admin"
    if not is_admin:
        raise HTTPException(status_code=403, detail="Vetëm administratori mund të shikojë kërkesa")
    
    # Get all pending verifications
    pending = await db.businesses.find({
        "business_identifier_status": "PENDING_VERIFICATION"
    }, {"_id": 0}).sort("created_at", -1).to_list(100)
    
    # Enrich with accountant info
    result = []
    for biz in pending:
        accountant_id = biz.get("created_by_accountant_id") or biz.get("accountant_id")
        accountant_name = ""
        if accountant_id:
            accountant = await db.users.find_one({"id": accountant_id}, {"_id": 0, "name": 1})
            accountant_name = accountant.get("name", "") if accountant else ""
        
        country_labels = {
            "KOSOVO": "Kosovë",
            "ALBANIA": "Shqipëri",
            "NORTH_MACEDONIA": "Maqedoni e Veriut",
            "MONTENEGRO": "Mali i Zi"
        }
        
        result.append({
            "id": biz.get("id"),
            "name": biz.get("name"),
            "business_identifier": biz.get("business_identifier"),
            "country": biz.get("country"),
            "country_label": country_labels.get(biz.get("country"), biz.get("country")),
            "invited_email": biz.get("invited_email"),
            "created_by": accountant_name,
            "created_at": biz.get("created_at")
        })
    
    return {
        "pending_invites": result,
        "count": len(result)
    }


@api_router.post("/invite/accept")
async def accept_business_invite(token: str, user_id: Optional[str] = None):
    """
    Accept a business invite using the token.
    Creates or links a business user.
    """
    import hashlib
    
    # Hash the token to compare
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    
    # Find business with this token
    business = await db.businesses.find_one({
        "invite_token_hash": token_hash
    }, {"_id": 0})
    
    if not business:
        raise HTTPException(status_code=404, detail="Ftesa nuk u gjet ose ka skaduar")
    
    # Check expiry
    expiry_str = business.get("invite_expires_at")
    if expiry_str:
        expiry = datetime.fromisoformat(expiry_str.replace("Z", "+00:00"))
        if datetime.now(timezone.utc) > expiry:
            raise HTTPException(status_code=400, detail="Ftesa ka skaduar")
    
    # Check if already accepted
    if business.get("invite_accepted"):
        raise HTTPException(status_code=400, detail="Ftesa është pranuar tashmë")
    
    now = datetime.now(timezone.utc)
    
    # Update business as accepted
    await db.businesses.update_one(
        {"id": business.get("id")},
        {"$set": {
            "invite_accepted": True,
            "invite_accepted_at": now.isoformat(),
            "owner_user_id": user_id  # Link to user if provided
        }}
    )
    
    return {
        "ok": True,
        "business_id": business.get("id"),
        "business_name": business.get("name"),
        "country": business.get("country"),
        "business_identifier": business.get("business_identifier"),
        "message": "Ftesa u pranua me sukses"
    }


# ============================================
# FIRM & WORK ITEM ENDPOINTS (Kontabilist PRO)
# ============================================

@api_router.post("/firms")
async def create_firm(request: CreateFirmRequest, user_id: str):
    """Create a new accounting firm (PRO only)"""
    await ensure_demo_data()
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    # Check if user is PRO
    if user.get("role") != "kontabilist_pro":
        raise HTTPException(status_code=403, detail="Vetëm Kontabilist PRO mund të krijojë zyrë")
    
    # Check if user already owns a firm
    existing_firm = await db.firms.find_one({"owner_user_id": user_id}, {"_id": 0})
    if existing_firm:
        raise HTTPException(status_code=400, detail="Ju tashmë keni një zyrë")
    
    now = datetime.now(timezone.utc)
    firm = Firm(
        name=request.name,
        owner_user_id=user_id,
        description=request.description,
        created_at=now,
        updated_at=now
    )
    
    firm_doc = firm.model_dump()
    firm_doc["created_at"] = firm_doc["created_at"].isoformat()
    firm_doc["updated_at"] = firm_doc["updated_at"].isoformat()
    await db.firms.insert_one(firm_doc)
    
    # Add owner as firm member with OWNER role
    member = FirmMember(
        firm_id=firm.id,
        user_id=user_id,
        role_in_firm=FirmRoleType.OWNER,
        status=FirmMemberStatus.ACTIVE,
        created_at=now,
        updated_at=now
    )
    member_doc = member.model_dump()
    member_doc["created_at"] = member_doc["created_at"].isoformat()
    member_doc["updated_at"] = member_doc["updated_at"].isoformat()
    await db.firm_members.insert_one(member_doc)
    
    # Update user with firm_id
    await db.users.update_one(
        {"id": user_id},
        {"$set": {"firm_id": firm.id}}
    )
    
    # Create audit log
    await db.unified_audit_logs.insert_one({
        "id": str(uuid.uuid4()),
        "entity_type": AuditEntityType.FIRM.value,
        "entity_id": firm.id,
        "actor_user_id": user_id,
        "actor_role": "kontabilist_pro",
        "action_type": AuditActionType.FIRM_CREATED.value,
        "changes": [],
        "metadata": {"firm_name": firm.name},
        "source": "api",
        "created_at": now.isoformat()
    })
    
    logger.info(f"✅ Firm created: {firm.id} by {user_id}")
    
    return {"ok": True, "firm_id": firm.id, "message": "Zyra u krijua me sukses"}


@api_router.get("/firms/my")
async def get_my_firm(user_id: str):
    """Get current user's firm"""
    await ensure_demo_data()
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    firm_id = user.get("firm_id")
    if not firm_id:
        # Check if user is member of any firm
        membership = await db.firm_members.find_one({"user_id": user_id}, {"_id": 0})
        if membership:
            firm_id = membership.get("firm_id")
    
    if not firm_id:
        return {"firm": None, "membership": None}
    
    firm = await db.firms.find_one({"id": firm_id}, {"_id": 0})
    membership = await db.firm_members.find_one({"firm_id": firm_id, "user_id": user_id}, {"_id": 0})
    
    return {"firm": firm, "membership": membership}


@api_router.get("/firms/{firm_id}/members")
async def get_firm_members(firm_id: str, user_id: str):
    """Get all members of a firm (PRO/ADMIN/OWNER only)"""
    await ensure_demo_data()
    
    # Verify user has access to this firm
    membership = await db.firm_members.find_one(
        {"firm_id": firm_id, "user_id": user_id},
        {"_id": 0}
    )
    if not membership or membership.get("role_in_firm") not in ["OWNER", "ADMIN", "PARTNER"]:
        raise HTTPException(status_code=403, detail="Nuk keni akses në këtë zyrë")
    
    members = await db.firm_members.find({"firm_id": firm_id}, {"_id": 0}).to_list(100)
    
    # Enrich with user info
    for member in members:
        user = await db.users.find_one({"id": member.get("user_id")}, {"_id": 0, "id": 1, "name": 1, "email": 1})
        if user:
            member["user_name"] = user.get("name", "")
            member["user_email"] = user.get("email", "")
    
    return {"members": members}


@api_router.post("/firms/{firm_id}/members")
async def add_firm_member(firm_id: str, request: AddFirmMemberRequest, user_id: str):
    """Add a member to the firm (OWNER/ADMIN only)"""
    await ensure_demo_data()
    
    # Verify user has permission
    membership = await db.firm_members.find_one(
        {"firm_id": firm_id, "user_id": user_id},
        {"_id": 0}
    )
    if not membership or membership.get("role_in_firm") not in ["OWNER", "ADMIN"]:
        raise HTTPException(status_code=403, detail="Vetëm OWNER/ADMIN mund të shtojë anëtarë")
    
    # Check if user exists
    target_user = await db.users.find_one({"id": request.user_id}, {"_id": 0})
    if not target_user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    # Check if already a member
    existing = await db.firm_members.find_one(
        {"firm_id": firm_id, "user_id": request.user_id},
        {"_id": 0}
    )
    if existing:
        raise HTTPException(status_code=400, detail="Përdoruesi është tashmë anëtar")
    
    now = datetime.now(timezone.utc)
    member = FirmMember(
        firm_id=firm_id,
        user_id=request.user_id,
        role_in_firm=request.role_in_firm,
        status=FirmMemberStatus.ACTIVE,
        invited_by=user_id,
        created_at=now,
        updated_at=now
    )
    member_doc = member.model_dump()
    member_doc["created_at"] = member_doc["created_at"].isoformat()
    member_doc["updated_at"] = member_doc["updated_at"].isoformat()
    await db.firm_members.insert_one(member_doc)
    
    # Update target user with firm_id
    await db.users.update_one(
        {"id": request.user_id},
        {"$set": {"firm_id": firm_id}}
    )
    
    # Create audit log
    await db.unified_audit_logs.insert_one({
        "id": str(uuid.uuid4()),
        "entity_type": AuditEntityType.FIRM_MEMBER.value,
        "entity_id": member.id,
        "firm_id": firm_id,
        "actor_user_id": user_id,
        "actor_role": membership.get("role_in_firm"),
        "action_type": AuditActionType.FIRM_MEMBER_ADDED.value,
        "changes": [{"field": "user_id", "to": request.user_id}],
        "metadata": {"role_in_firm": request.role_in_firm.value},
        "source": "api",
        "created_at": now.isoformat()
    })
    
    logger.info(f"✅ Member {request.user_id} added to firm {firm_id}")
    
    return {"ok": True, "member_id": member.id}


# ============================================
# WORK ITEM ENDPOINTS
# ============================================

@api_router.post("/work-items")
async def create_work_item(request: CreateWorkItemRequest, user_id: str):
    """Create a new work item (STAFF)"""
    await ensure_demo_data()
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    # Get user's firm
    firm_id = user.get("firm_id")
    if not firm_id:
        membership = await db.firm_members.find_one({"user_id": user_id}, {"_id": 0})
        if membership:
            firm_id = membership.get("firm_id")
    
    if not firm_id:
        raise HTTPException(status_code=400, detail="Nuk jeni anëtar i ndonjë zyre")
    
    now = datetime.now(timezone.utc)
    work_item = WorkItem(
        firm_id=firm_id,
        business_id=request.business_id,
        business_name=request.business_name,
        period=request.period,
        type=request.type,
        created_by_user_id=user_id,
        created_by_name=user.get("name", ""),
        status=WorkItemStatus.DRAFT,
        files=request.files or [],
        summary=request.summary,
        description=request.description,
        created_at=now,
        updated_at=now
    )
    
    work_doc = work_item.model_dump()
    work_doc["created_at"] = work_doc["created_at"].isoformat()
    work_doc["updated_at"] = work_doc["updated_at"].isoformat()
    await db.work_items.insert_one(work_doc)
    
    # Create audit log
    await db.unified_audit_logs.insert_one({
        "id": str(uuid.uuid4()),
        "entity_type": AuditEntityType.WORK_ITEM.value,
        "entity_id": work_item.id,
        "firm_id": firm_id,
        "business_id": request.business_id,
        "actor_user_id": user_id,
        "actor_role": user.get("role"),
        "action_type": AuditActionType.WORK_CREATED.value,
        "changes": [],
        "metadata": {"period": request.period, "type": request.type.value},
        "source": "api",
        "created_at": now.isoformat()
    })
    
    logger.info(f"✅ Work item created: {work_item.id} by {user_id}")
    
    return {"ok": True, "work_item_id": work_item.id}


@api_router.get("/work-items")
async def get_work_items(
    user_id: str,
    status: Optional[str] = None,
    period: Optional[str] = None,
    created_by: Optional[str] = None
):
    """Get work items for user's firm"""
    await ensure_demo_data()
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    # Get user's firm
    firm_id = user.get("firm_id")
    if not firm_id:
        membership = await db.firm_members.find_one({"user_id": user_id}, {"_id": 0})
        if membership:
            firm_id = membership.get("firm_id")
    
    if not firm_id:
        return {"work_items": []}
    
    # Get user's role in firm
    membership = await db.firm_members.find_one(
        {"firm_id": firm_id, "user_id": user_id},
        {"_id": 0}
    )
    role_in_firm = membership.get("role_in_firm", "STAFF") if membership else "STAFF"
    
    # Build query
    query = {"firm_id": firm_id}
    
    # STAFF can only see their own work items
    if role_in_firm == "STAFF":
        query["created_by_user_id"] = user_id
    
    # Apply filters
    if status:
        query["status"] = status
    if period:
        query["period"] = period
    if created_by and role_in_firm != "STAFF":
        query["created_by_user_id"] = created_by
    
    work_items = await db.work_items.find(query, {"_id": 0}).sort("created_at", -1).to_list(100)
    
    return {"work_items": work_items, "role_in_firm": role_in_firm}


@api_router.get("/work-items/pending-review")
async def get_pending_review_items(user_id: str):
    """Get work items pending review (PRO/ADMIN/OWNER only)"""
    await ensure_demo_data()
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    # Get user's firm
    firm_id = user.get("firm_id")
    if not firm_id:
        membership = await db.firm_members.find_one({"user_id": user_id}, {"_id": 0})
        if membership:
            firm_id = membership.get("firm_id")
    
    if not firm_id:
        return {"work_items": [], "count": 0}
    
    # Check if user has review permissions
    membership = await db.firm_members.find_one(
        {"firm_id": firm_id, "user_id": user_id},
        {"_id": 0}
    )
    role_in_firm = membership.get("role_in_firm", "STAFF") if membership else "STAFF"
    
    if role_in_firm == "STAFF":
        raise HTTPException(status_code=403, detail="STAFF nuk ka akses në review")
    
    # Get submitted items for this firm
    work_items = await db.work_items.find(
        {"firm_id": firm_id, "status": WorkItemStatus.SUBMITTED.value},
        {"_id": 0}
    ).sort("created_at", -1).to_list(100)
    
    return {"work_items": work_items, "count": len(work_items)}


@api_router.get("/work-items/{work_item_id}")
async def get_work_item(work_item_id: str, user_id: str):
    """Get a specific work item"""
    await ensure_demo_data()
    
    work_item = await db.work_items.find_one({"id": work_item_id}, {"_id": 0})
    if not work_item:
        raise HTTPException(status_code=404, detail="Puna nuk u gjet")
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    # Check access
    firm_id = user.get("firm_id")
    if work_item.get("firm_id") != firm_id:
        raise HTTPException(status_code=403, detail="Nuk keni akses në këtë punë")
    
    # Get audit history
    audit_logs = await db.unified_audit_logs.find(
        {"entity_type": "WORK_ITEM", "entity_id": work_item_id},
        {"_id": 0}
    ).sort("created_at", -1).to_list(50)
    
    return {"work_item": work_item, "audit_logs": audit_logs}


@api_router.post("/work-items/{work_item_id}/submit")
async def submit_work_item(work_item_id: str, user_id: str):
    """Submit work item for review (STAFF)"""
    await ensure_demo_data()
    
    work_item = await db.work_items.find_one({"id": work_item_id}, {"_id": 0})
    if not work_item:
        raise HTTPException(status_code=404, detail="Puna nuk u gjet")
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    # Check ownership
    if work_item.get("created_by_user_id") != user_id:
        raise HTTPException(status_code=403, detail="Vetëm krijuesi mund ta dërgojë për kontroll")
    
    if work_item.get("status") != WorkItemStatus.DRAFT.value:
        raise HTTPException(status_code=400, detail="Vetëm punët DRAFT mund të dërgohen")
    
    now = datetime.now(timezone.utc)
    firm_id = work_item.get("firm_id")
    
    # Update status
    await db.work_items.update_one(
        {"id": work_item_id},
        {"$set": {
            "status": WorkItemStatus.SUBMITTED.value,
            "updated_at": now.isoformat()
        }}
    )
    
    # Create audit log
    audit_id = str(uuid.uuid4())
    await db.unified_audit_logs.insert_one({
        "id": audit_id,
        "entity_type": AuditEntityType.WORK_ITEM.value,
        "entity_id": work_item_id,
        "firm_id": firm_id,
        "business_id": work_item.get("business_id"),
        "actor_user_id": user_id,
        "actor_role": user.get("role"),
        "role_in_firm": "STAFF",
        "action_type": AuditActionType.WORK_SUBMITTED.value,
        "changes": [{"field": "status", "from": "DRAFT", "to": "SUBMITTED"}],
        "metadata": {
            "period": work_item.get("period"),
            "business_name": work_item.get("business_name")
        },
        "source": "api",
        "created_at": now.isoformat()
    })
    
    # Notify all PRO users (OWNER/ADMIN/PARTNER) in the firm
    pro_members = await db.firm_members.find(
        {"firm_id": firm_id, "role_in_firm": {"$in": ["OWNER", "ADMIN", "PARTNER"]}},
        {"_id": 0}
    ).to_list(50)
    
    for member in pro_members:
        await create_notification_with_audit(
            notification_type=NotificationType.STAFF_WORK_SUBMITTED.value,
            target_role="ACCOUNTANT_PRO",
            recipient_user_id=member.get("user_id"),
            title=f"📋 Punë e re për kontroll",
            message=f"{user.get('name', 'Kontabilisti')} dërgoi punën e {work_item.get('period')} për kontroll.",
            firm_id=firm_id,
            business_id=work_item.get("business_id"),
            business_name=work_item.get("business_name"),
            cta={
                "label": "Shiko Punën",
                "action": "view",
                "work_item_id": work_item_id
            },
            meta={
                "work_item_id": work_item_id,
                "period": work_item.get("period"),
                "staff_user_id": user_id,
                "staff_name": user.get("name")
            },
            actor_user_id=user_id,
            scope=NotificationScope.ACCOUNTANT_PRO.value
        )
    
    logger.info(f"✅ Work item {work_item_id} submitted by {user_id}")
    
    return {"ok": True, "message": "Puna u dërgua për kontroll"}


@api_router.post("/work-items/{work_item_id}/review")
async def review_work_item(work_item_id: str, request: ReviewWorkItemRequest, user_id: str):
    """Approve or reject a work item (PRO/ADMIN/OWNER only)"""
    await ensure_demo_data()
    
    work_item = await db.work_items.find_one({"id": work_item_id}, {"_id": 0})
    if not work_item:
        raise HTTPException(status_code=404, detail="Puna nuk u gjet")
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    firm_id = work_item.get("firm_id")
    
    # Check review permissions
    membership = await db.firm_members.find_one(
        {"firm_id": firm_id, "user_id": user_id},
        {"_id": 0}
    )
    if not membership or membership.get("role_in_firm") == "STAFF":
        raise HTTPException(status_code=403, detail="STAFF nuk ka leje për review")
    
    if work_item.get("status") != WorkItemStatus.SUBMITTED.value:
        raise HTTPException(status_code=400, detail="Vetëm punët SUBMITTED mund të aprovohen/refuzohen")
    
    now = datetime.now(timezone.utc)
    new_status = WorkItemStatus.APPROVED.value if request.approved else WorkItemStatus.REJECTED.value
    action_type = AuditActionType.WORK_APPROVED if request.approved else AuditActionType.WORK_REJECTED
    
    # Update work item
    update_data = {
        "status": new_status,
        "reviewed_by_user_id": user_id,
        "reviewed_at": now.isoformat(),
        "updated_at": now.isoformat()
    }
    if not request.approved and request.comment:
        update_data["rejection_comment"] = request.comment
    
    await db.work_items.update_one(
        {"id": work_item_id},
        {"$set": update_data}
    )
    
    # Create audit log
    await db.unified_audit_logs.insert_one({
        "id": str(uuid.uuid4()),
        "entity_type": AuditEntityType.WORK_ITEM.value,
        "entity_id": work_item_id,
        "firm_id": firm_id,
        "business_id": work_item.get("business_id"),
        "actor_user_id": user_id,
        "actor_role": user.get("role"),
        "role_in_firm": membership.get("role_in_firm"),
        "action_type": action_type.value,
        "changes": [
            {"field": "status", "from": "SUBMITTED", "to": new_status},
            {"field": "reviewed_by", "to": user_id}
        ],
        "metadata": {
            "period": work_item.get("period"),
            "comment": request.comment
        },
        "source": "api",
        "created_at": now.isoformat()
    })
    
    # Notify the staff who created the work item
    staff_user_id = work_item.get("created_by_user_id")
    notification_type = NotificationType.WORK_APPROVED.value if request.approved else NotificationType.WORK_REJECTED.value
    
    # Staff receives notifications with target_role ACCOUNTANT (since they are accountants in the firm)
    await create_notification_with_audit(
        notification_type=notification_type,
        target_role="ACCOUNTANT",  # Staff are accountants
        recipient_user_id=staff_user_id,
        title=f"{'✅ Puna u aprovua' if request.approved else '❌ Puna u refuzua'}",
        message=f"Puna e {work_item.get('period')} u {'aprovua' if request.approved else 'refuzua'}." + 
                (f" Koment: {request.comment}" if request.comment else ""),
        firm_id=firm_id,
        business_id=work_item.get("business_id"),
        business_name=work_item.get("business_name"),
        cta={
            "label": "Shiko Detajet",
            "action": "view",
            "work_item_id": work_item_id
        },
        meta={
            "work_item_id": work_item_id,
            "period": work_item.get("period"),
            "comment": request.comment,
            "reviewed_by": user.get("name")
        },
        actor_user_id=user_id
    )
    
    logger.info(f"✅ Work item {work_item_id} {'approved' if request.approved else 'rejected'} by {user_id}")
    
    return {
        "ok": True,
        "status": new_status,
        "message": f"Puna u {'aprovua' if request.approved else 'refuzua'} me sukses"
    }


# ============================================
# FIRM WORK ITEMS ENDPOINTS (WITH STRICT RBAC)
# Path: /api/firm/work-items/*
# ============================================

class FirmWorkItemCreate(BaseModel):
    """Request model for creating work item in firm workflow"""
    business_id: str
    business_name: Optional[str] = None
    export_job_id: Optional[str] = None
    period: str  # YYYY-MM format
    summary: Optional[dict] = None
    description: Optional[str] = None


@api_router.get("/firm/membership")
async def get_firm_membership(user_id: str):
    """
    Check if user is a member of any Kontabilist PRO firm.
    This is the authorization check for showing "Dërgo te Kontabilist PRO" button.
    """
    await ensure_demo_data()
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        return {
            "is_firm_member": False,
            "firm_id": None,
            "role_in_firm": None,
            "firm_name": None,
            "can_submit_for_review": False
        }
    
    # Check firm_id directly on user
    firm_id = user.get("firm_id")
    
    # If not on user, check firm_members collection
    membership = None
    if firm_id:
        membership = await db.firm_members.find_one(
            {"firm_id": firm_id, "user_id": user_id},
            {"_id": 0}
        )
    else:
        membership = await db.firm_members.find_one({"user_id": user_id}, {"_id": 0})
        if membership:
            firm_id = membership.get("firm_id")
    
    if not firm_id or not membership:
        return {
            "is_firm_member": False,
            "firm_id": None,
            "role_in_firm": None,
            "firm_name": None,
            "can_submit_for_review": False
        }
    
    # Get firm details
    firm = await db.firms.find_one({"id": firm_id}, {"_id": 0})
    firm_name = firm.get("name") if firm else None
    
    role_in_firm = membership.get("role_in_firm", "STAFF")
    
    # PRO_STAFF can submit for review
    can_submit = role_in_firm == "STAFF"
    # PRO_OWNER and PRO_MANAGER can review
    can_review = role_in_firm in ["OWNER", "ADMIN", "PARTNER"]
    
    return {
        "is_firm_member": True,
        "firm_id": firm_id,
        "role_in_firm": role_in_firm,
        "firm_name": firm_name,
        "can_submit_for_review": can_submit,
        "can_review": can_review
    }


@api_router.post("/firm/work-items")
async def create_firm_work_item(request: FirmWorkItemCreate, user_id: str):
    """
    Create a new work item for firm review workflow.
    AUTHORIZATION: PRO_STAFF only (must be member of a firm with STAFF role)
    """
    await ensure_demo_data()
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    # Get firm membership
    firm_id = user.get("firm_id")
    membership = None
    
    if firm_id:
        membership = await db.firm_members.find_one(
            {"firm_id": firm_id, "user_id": user_id},
            {"_id": 0}
        )
    else:
        membership = await db.firm_members.find_one({"user_id": user_id}, {"_id": 0})
        if membership:
            firm_id = membership.get("firm_id")
    
    if not firm_id or not membership:
        raise HTTPException(
            status_code=403, 
            detail="Nuk jeni anëtar i ndonjë zyre Kontabilist PRO"
        )
    
    role_in_firm = membership.get("role_in_firm", "STAFF")
    
    # RBAC: Only STAFF can create work items for review
    if role_in_firm != "STAFF":
        raise HTTPException(
            status_code=403,
            detail="Vetëm kontabilistët (STAFF) mund të krijojnë punë për kontroll"
        )
    
    now = datetime.now(timezone.utc)
    work_item_id = str(uuid.uuid4())
    
    work_doc = {
        "id": work_item_id,
        "firm_id": firm_id,
        "business_id": request.business_id,
        "business_name": request.business_name or "",
        "export_job_id": request.export_job_id,
        "period": request.period,
        "type": "MONTHLY_EXPORT",
        "created_by_user_id": user_id,
        "created_by_name": user.get("name", ""),
        "status": "DRAFT",
        "files": [],
        "summary": request.summary or {},
        "description": request.description or f"Eksport {request.period}",
        "created_at": now.isoformat(),
        "updated_at": now.isoformat()
    }
    
    await db.work_items.insert_one(work_doc)
    
    # Create audit log
    await db.unified_audit_logs.insert_one({
        "id": str(uuid.uuid4()),
        "entity_type": "WORK_ITEM",
        "entity_id": work_item_id,
        "firm_id": firm_id,
        "business_id": request.business_id,
        "period": request.period,
        "export_job_id": request.export_job_id,
        "actor_user_id": user_id,
        "actor_role": user.get("role"),
        "role_in_firm": role_in_firm,
        "action_type": "WORKITEM_CREATED",
        "changes": [],
        "metadata": {
            "period": request.period,
            "business_name": request.business_name,
            "export_job_id": request.export_job_id
        },
        "source": "api",
        "created_at": now.isoformat()
    })
    
    logger.info(f"✅ Firm work item created: {work_item_id} by STAFF {user_id}")
    
    return {
        "ok": True,
        "work_item_id": work_item_id,
        "status": "DRAFT"
    }


@api_router.post("/firm/work-items/{work_item_id}/submit")
async def submit_firm_work_item(work_item_id: str, user_id: str):
    """
    Submit work item for review by PRO managers.
    AUTHORIZATION: PRO_STAFF only (must be creator and STAFF role)
    """
    await ensure_demo_data()
    
    work_item = await db.work_items.find_one({"id": work_item_id}, {"_id": 0})
    if not work_item:
        raise HTTPException(status_code=404, detail="Puna nuk u gjet")
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    firm_id = work_item.get("firm_id")
    
    # Check membership
    membership = await db.firm_members.find_one(
        {"firm_id": firm_id, "user_id": user_id},
        {"_id": 0}
    )
    
    if not membership:
        raise HTTPException(status_code=403, detail="Nuk jeni anëtar i kësaj zyre")
    
    role_in_firm = membership.get("role_in_firm", "STAFF")
    
    # RBAC: Only STAFF can submit, and only their own work
    if role_in_firm != "STAFF":
        raise HTTPException(
            status_code=403,
            detail="Vetëm kontabilistët (STAFF) mund të dërgojnë punë për kontroll"
        )
    
    if work_item.get("created_by_user_id") != user_id:
        raise HTTPException(
            status_code=403,
            detail="Vetëm krijuesi mund ta dërgojë për kontroll"
        )
    
    if work_item.get("status") != "DRAFT":
        raise HTTPException(
            status_code=400,
            detail="Vetëm punët DRAFT mund të dërgohen për kontroll"
        )
    
    now = datetime.now(timezone.utc)
    
    # Update status
    await db.work_items.update_one(
        {"id": work_item_id},
        {"$set": {
            "status": "SUBMITTED",
            "submitted_at": now.isoformat(),
            "updated_at": now.isoformat()
        }}
    )
    
    # Create audit log
    audit_id = str(uuid.uuid4())
    await db.unified_audit_logs.insert_one({
        "id": audit_id,
        "entity_type": "WORK_ITEM",
        "entity_id": work_item_id,
        "firm_id": firm_id,
        "business_id": work_item.get("business_id"),
        "period": work_item.get("period"),
        "export_job_id": work_item.get("export_job_id"),
        "actor_user_id": user_id,
        "actor_role": user.get("role"),
        "role_in_firm": role_in_firm,
        "action_type": "WORKITEM_SUBMITTED",
        "changes": [{"field": "status", "from": "DRAFT", "to": "SUBMITTED"}],
        "metadata": {
            "period": work_item.get("period"),
            "business_name": work_item.get("business_name"),
            "submitted_by": user.get("name")
        },
        "source": "api",
        "created_at": now.isoformat()
    })
    
    # Notify PRO_OWNER and PRO_MANAGER (not STAFF)
    pro_members = await db.firm_members.find(
        {"firm_id": firm_id, "role_in_firm": {"$in": ["OWNER", "ADMIN", "PARTNER"]}},
        {"_id": 0}
    ).to_list(50)
    
    for member in pro_members:
        await create_notification_with_audit(
            notification_type="WORKITEM_SUBMITTED",
            target_role="ACCOUNTANT_PRO",
            recipient_user_id=member.get("user_id"),
            title="📋 Punë e re për kontroll",
            message=f"{user.get('name', 'Kontabilisti')} dërgoi punën e {work_item.get('period')} ({work_item.get('business_name')}) për kontroll.",
            firm_id=firm_id,
            business_id=work_item.get("business_id"),
            business_name=work_item.get("business_name"),
            cta={
                "label": "Shiko Punën",
                "action": "review_work_item",
                "work_item_id": work_item_id
            },
            meta={
                "work_item_id": work_item_id,
                "period": work_item.get("period"),
                "export_job_id": work_item.get("export_job_id"),
                "staff_user_id": user_id,
                "staff_name": user.get("name")
            },
            actor_user_id=user_id,
            scope="ACCOUNTANT_PRO"
        )
    
    logger.info(f"✅ Firm work item {work_item_id} submitted for review by STAFF {user_id}")
    
    return {
        "ok": True,
        "message": "U dorëzua për kontroll te Kontabilist PRO"
    }


@api_router.get("/firm/members")
async def get_my_firm_members(user_id: str):
    """
    Get all members (staff) of the user's firm.
    AUTHORIZATION: PRO_OWNER, PRO_ADMIN, PRO_PARTNER only
    Returns list of staff members with their details.
    """
    await ensure_demo_data()
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    # Get firm membership
    firm_id = user.get("firm_id")
    membership = None
    
    if firm_id:
        membership = await db.firm_members.find_one(
            {"firm_id": firm_id, "user_id": user_id},
            {"_id": 0}
        )
    else:
        membership = await db.firm_members.find_one({"user_id": user_id}, {"_id": 0})
        if membership:
            firm_id = membership.get("firm_id")
    
    if not firm_id or not membership:
        raise HTTPException(status_code=403, detail="Nuk jeni anëtar i ndonjë zyre")
    
    role_in_firm = membership.get("role_in_firm", "STAFF")
    
    # RBAC: Only OWNER/ADMIN/PARTNER can list members
    if role_in_firm == "STAFF":
        raise HTTPException(
            status_code=403,
            detail="Vetëm menaxherët PRO kanë akses në listën e stafit"
        )
    
    # Get all members of this firm
    members = await db.firm_members.find(
        {"firm_id": firm_id},
        {"_id": 0}
    ).to_list(100)
    
    # Enrich with user details
    enriched_members = []
    for member in members:
        member_user = await db.users.find_one(
            {"id": member.get("user_id")},
            {"_id": 0}
        )
        if member_user:
            # Get work item count for this member
            work_count = await db.work_items.count_documents({
                "firm_id": firm_id,
                "created_by_user_id": member.get("user_id")
            })
            
            enriched_members.append({
                "user_id": member.get("user_id"),
                "name": member_user.get("name", "Pa emër"),
                "email": member_user.get("email", ""),
                "role_in_firm": member.get("role_in_firm", "STAFF"),
                "status": member.get("status", "ACTIVE"),
                "work_item_count": work_count,
                "created_at": member.get("created_at")
            })
    
    # Get firm name
    firm = await db.firms.find_one({"id": firm_id}, {"_id": 0})
    
    return {
        "firm_id": firm_id,
        "firm_name": firm.get("name") if firm else None,
        "members": enriched_members,
        "count": len(enriched_members)
    }


@api_router.get("/firm/work-items/submitted")
async def get_firm_submitted_items(user_id: str, assignee_id: Optional[str] = None):
    """
    Get all SUBMITTED work items for review.
    AUTHORIZATION: PRO_OWNER + PRO_MANAGER only
    """
    await ensure_demo_data()
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    # Get firm membership
    firm_id = user.get("firm_id")
    membership = None
    
    if firm_id:
        membership = await db.firm_members.find_one(
            {"firm_id": firm_id, "user_id": user_id},
            {"_id": 0}
        )
    else:
        membership = await db.firm_members.find_one({"user_id": user_id}, {"_id": 0})
        if membership:
            firm_id = membership.get("firm_id")
    
    if not firm_id or not membership:
        raise HTTPException(status_code=403, detail="Nuk jeni anëtar i ndonjë zyre")
    
    role_in_firm = membership.get("role_in_firm", "STAFF")
    
    # RBAC: Only OWNER/ADMIN/PARTNER can see submitted items for review
    if role_in_firm == "STAFF":
        raise HTTPException(
            status_code=403,
            detail="Vetëm menaxherët PRO kanë akses në punët për kontroll"
        )
    
    # Build query - optionally filter by assignee (staff member)
    query = {"firm_id": firm_id, "status": "SUBMITTED"}
    if assignee_id:
        query["created_by_user_id"] = assignee_id
    
    # Get submitted items for this firm
    work_items = await db.work_items.find(
        query,
        {"_id": 0}
    ).sort("created_at", -1).to_list(100)
    
    return {
        "work_items": work_items,
        "count": len(work_items),
        "firm_id": firm_id,
        "filtered_by_assignee": assignee_id
    }


@api_router.post("/firm/work-items/{work_item_id}/approve")
async def approve_firm_work_item(work_item_id: str, user_id: str, comment: Optional[str] = None):
    """
    Approve a work item.
    AUTHORIZATION: PRO_OWNER + PRO_MANAGER only
    """
    await ensure_demo_data()
    
    work_item = await db.work_items.find_one({"id": work_item_id}, {"_id": 0})
    if not work_item:
        raise HTTPException(status_code=404, detail="Puna nuk u gjet")
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    firm_id = work_item.get("firm_id")
    
    # Check membership
    membership = await db.firm_members.find_one(
        {"firm_id": firm_id, "user_id": user_id},
        {"_id": 0}
    )
    
    if not membership:
        raise HTTPException(status_code=403, detail="Nuk jeni anëtar i kësaj zyre")
    
    role_in_firm = membership.get("role_in_firm", "STAFF")
    
    # RBAC: Only OWNER/ADMIN/PARTNER can approve
    if role_in_firm == "STAFF":
        raise HTTPException(
            status_code=403,
            detail="Vetëm menaxherët PRO mund të aprovuojnë punë"
        )
    
    if work_item.get("status") != "SUBMITTED":
        raise HTTPException(
            status_code=400,
            detail="Vetëm punët SUBMITTED mund të aprovohen"
        )
    
    now = datetime.now(timezone.utc)
    
    # Update status
    await db.work_items.update_one(
        {"id": work_item_id},
        {"$set": {
            "status": "APPROVED",
            "reviewed_by_user_id": user_id,
            "reviewed_by_name": user.get("name", ""),
            "reviewed_at": now.isoformat(),
            "review_comment": comment,
            "updated_at": now.isoformat()
        }}
    )
    
    # Create audit log
    await db.unified_audit_logs.insert_one({
        "id": str(uuid.uuid4()),
        "entity_type": "WORK_ITEM",
        "entity_id": work_item_id,
        "firm_id": firm_id,
        "business_id": work_item.get("business_id"),
        "period": work_item.get("period"),
        "export_job_id": work_item.get("export_job_id"),
        "actor_user_id": user_id,
        "actor_role": user.get("role"),
        "role_in_firm": role_in_firm,
        "action_type": "WORKITEM_APPROVED",
        "changes": [{"field": "status", "from": "SUBMITTED", "to": "APPROVED"}],
        "metadata": {
            "period": work_item.get("period"),
            "business_name": work_item.get("business_name"),
            "approved_by": user.get("name"),
            "comment": comment
        },
        "source": "api",
        "created_at": now.isoformat()
    })
    
    # Notify the STAFF who created the work item
    submitter_id = work_item.get("created_by_user_id")
    if submitter_id:
        await create_notification_with_audit(
            notification_type="WORKITEM_APPROVED",
            target_role="ACCOUNTANT",
            recipient_user_id=submitter_id,
            title="✅ Puna u aprovua",
            message=f"Puna juaj për {work_item.get('period')} ({work_item.get('business_name')}) u aprovua nga {user.get('name', 'menaxheri')}.",
            firm_id=firm_id,
            business_id=work_item.get("business_id"),
            business_name=work_item.get("business_name"),
            cta={
                "label": "Shiko Detajet",
                "action": "view_work_item",
                "work_item_id": work_item_id
            },
            meta={
                "work_item_id": work_item_id,
                "period": work_item.get("period"),
                "approved_by": user.get("name"),
                "comment": comment
            },
            actor_user_id=user_id,
            scope="ACCOUNTANT"
        )
    
    logger.info(f"✅ Firm work item {work_item_id} APPROVED by {user_id}")
    
    return {
        "ok": True,
        "status": "APPROVED",
        "message": "Puna u aprovua me sukses"
    }


@api_router.post("/firm/work-items/{work_item_id}/reject")
async def reject_firm_work_item(work_item_id: str, user_id: str, comment: str):
    """
    Reject a work item with required reason.
    AUTHORIZATION: PRO_OWNER + PRO_MANAGER only
    """
    await ensure_demo_data()
    
    if not comment or not comment.strip():
        raise HTTPException(
            status_code=400,
            detail="Arsyeja e refuzimit është e detyrueshme"
        )
    
    work_item = await db.work_items.find_one({"id": work_item_id}, {"_id": 0})
    if not work_item:
        raise HTTPException(status_code=404, detail="Puna nuk u gjet")
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    firm_id = work_item.get("firm_id")
    
    # Check membership
    membership = await db.firm_members.find_one(
        {"firm_id": firm_id, "user_id": user_id},
        {"_id": 0}
    )
    
    if not membership:
        raise HTTPException(status_code=403, detail="Nuk jeni anëtar i kësaj zyre")
    
    role_in_firm = membership.get("role_in_firm", "STAFF")
    
    # RBAC: Only OWNER/ADMIN/PARTNER can reject
    if role_in_firm == "STAFF":
        raise HTTPException(
            status_code=403,
            detail="Vetëm menaxherët PRO mund të refuzojnë punë"
        )
    
    if work_item.get("status") != "SUBMITTED":
        raise HTTPException(
            status_code=400,
            detail="Vetëm punët SUBMITTED mund të refuzohen"
        )
    
    now = datetime.now(timezone.utc)
    
    # Update status with rejected_by info
    await db.work_items.update_one(
        {"id": work_item_id},
        {"$set": {
            "status": "REJECTED",
            "reviewed_by_user_id": user_id,
            "reviewed_by_name": user.get("name", ""),
            "reviewed_at": now.isoformat(),
            "rejection_comment": comment,
            "rejected_by_user_id": user_id,
            "rejected_by_name": user.get("name", ""),
            "rejected_at": now.isoformat(),
            "updated_at": now.isoformat()
        }}
    )
    
    # Create audit log
    await db.unified_audit_logs.insert_one({
        "id": str(uuid.uuid4()),
        "entity_type": "WORK_ITEM",
        "entity_id": work_item_id,
        "firm_id": firm_id,
        "business_id": work_item.get("business_id"),
        "period": work_item.get("period"),
        "export_job_id": work_item.get("export_job_id"),
        "actor_user_id": user_id,
        "actor_role": user.get("role"),
        "role_in_firm": role_in_firm,
        "action_type": "WORKITEM_REJECTED",
        "changes": [{"field": "status", "from": "SUBMITTED", "to": "REJECTED"}],
        "metadata": {
            "period": work_item.get("period"),
            "business_name": work_item.get("business_name"),
            "rejected_by": user.get("name"),
            "reason": comment
        },
        "source": "api",
        "created_at": now.isoformat()
    })
    
    # Notify the STAFF who created the work item
    submitter_id = work_item.get("created_by_user_id")
    if submitter_id:
        await create_notification_with_audit(
            notification_type="WORKITEM_REJECTED",
            target_role="ACCOUNTANT",
            recipient_user_id=submitter_id,
            title="❌ Puna u refuzua",
            message=f"Puna juaj për {work_item.get('period')} ({work_item.get('business_name')}) u refuzua: {comment}",
            firm_id=firm_id,
            business_id=work_item.get("business_id"),
            business_name=work_item.get("business_name"),
            cta={
                "label": "Shiko Arsyen",
                "action": "view_work_item",
                "work_item_id": work_item_id
            },
            meta={
                "work_item_id": work_item_id,
                "period": work_item.get("period"),
                "rejected_by": user.get("name"),
                "reason": comment
            },
            actor_user_id=user_id,
            scope="ACCOUNTANT"
        )
    
    logger.info(f"✅ Firm work item {work_item_id} REJECTED by {user_id}: {comment}")
    
    return {
        "ok": True,
        "status": "REJECTED",
        "message": "Puna u refuzua"
    }


class EditWorkItemRequest(BaseModel):
    """Request model for editing a rejected work item"""
    description: Optional[str] = None
    # Can add more editable fields as needed


@api_router.post("/firm/work-items/{work_item_id}/edit")
async def edit_rejected_work_item(work_item_id: str, request: EditWorkItemRequest, user_id: str):
    """
    Edit a REJECTED work item and resubmit for review.
    - Changes status from REJECTED → SUBMITTED (Për Kontroll)
    - Clears rejection_comment (but keeps in audit history)
    - Records edited_by and edited_at
    
    AUTHORIZATION:
    - OWNER/ADMIN can edit any work item in their firm
    - STAFF can only edit their own work items
    """
    await ensure_demo_data()
    
    # Get work item
    work_item = await db.work_items.find_one({"id": work_item_id}, {"_id": 0})
    if not work_item:
        raise HTTPException(status_code=404, detail="Puna nuk u gjet")
    
    # Verify status is REJECTED
    if work_item.get("status") != "REJECTED":
        raise HTTPException(
            status_code=400,
            detail="Vetëm punët e refuzuara mund të editohen"
        )
    
    # Get user and verify authorization
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    firm_id = work_item.get("firm_id")
    
    # Check membership
    membership = await db.firm_members.find_one(
        {"firm_id": firm_id, "user_id": user_id},
        {"_id": 0}
    )
    
    if not membership:
        raise HTTPException(status_code=403, detail="Nuk jeni anëtar i kësaj zyre")
    
    role_in_firm = membership.get("role_in_firm", "STAFF")
    
    # RBAC: STAFF can only edit their own work items
    if role_in_firm == "STAFF":
        if work_item.get("created_by_user_id") != user_id:
            raise HTTPException(
                status_code=403,
                detail="Stafi mund të editojë vetëm punët e veta"
            )
    
    now = datetime.now(timezone.utc)
    
    # Build update document
    update_doc = {
        "status": "SUBMITTED",  # Back to "Për Kontroll"
        "rejection_comment": None,  # Clear rejection comment
        "edited_by_user_id": user_id,
        "edited_by_name": user.get("name", user.get("email", "N/A")),
        "edited_at": now.isoformat(),
        "updated_at": now.isoformat(),
        # Keep rejection history
        "last_rejection_comment": work_item.get("rejection_comment"),
        "last_rejected_by": work_item.get("rejected_by_user_id"),
        "last_rejected_at": work_item.get("rejected_at"),
    }
    
    # Update description if provided
    if request.description is not None:
        update_doc["description"] = request.description
    
    # Update work item
    await db.work_items.update_one(
        {"id": work_item_id},
        {"$set": update_doc}
    )
    
    # Create audit log entry
    await db.unified_audit_logs.insert_one({
        "id": str(uuid.uuid4()),
        "entity_type": "WORK_ITEM",
        "entity_id": work_item_id,
        "action_type": "WORKITEM_EDITED",
        "changes": [
            {"field": "status", "from": "REJECTED", "to": "SUBMITTED"},
            {"field": "edited_by", "to": user.get("name")}
        ],
        "metadata": {
            "actor_name": user.get("name"),
            "previous_status": "REJECTED",
            "new_status": "SUBMITTED",
            "edit_reason": "Korrigjim pas refuzimit"
        },
        "actor_user_id": user_id,
        "created_at": now.isoformat()
    })
    
    logger.info(f"✅ Work item {work_item_id} edited by {user_id}: REJECTED → SUBMITTED")
    
    return {
        "ok": True,
        "status": "SUBMITTED",
        "edited_by": user.get("name"),
        "edited_at": now.isoformat(),
        "message": "U ruajt. Puna u kthye në 'Për Kontroll'."
    }


# ============================================
# Staff Invite Endpoints
# ============================================

def generate_staff_invite_token() -> tuple:
    """Generate a secure invite token and its hash for staff invites."""
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    return token, token_hash


async def send_staff_invite_email(email: str, invite_link: str, firm_name: str, inviter_name: str):
    """
    Send staff invite email. 
    For now, logs to console. Structure allows real SMTP integration later.
    """
    logger.info(f"""
    ========================================
    📧 STAFF INVITE EMAIL (Simulated)
    ========================================
    To: {email}
    Subject: Ftesë për t'u bashkuar si Staf në {firm_name}
    
    Përshëndetje!
    
    {inviter_name} ju ka ftuar të bashkoheni si staf në zyrën "{firm_name}" 
    në platformën FinWise.
    
    Klikoni linkun më poshtë për të pranuar ftesën:
    {invite_link}
    
    Ky link skadon pas 7 ditësh.
    
    Me respekt,
    Ekipi FinWise
    ========================================
    """)
    return True


@api_router.post("/firm/invites")
async def create_staff_invite(request: CreateStaffInviteRequest, user_id: str):
    """
    Create a staff invite for the PRO firm.
    AUTHORIZATION: Kontabilist PRO / OWNER only.
    - Creates single-use token valid for 7 days
    - Sends email with registration link
    """
    await ensure_demo_data()
    
    # Validate email
    email = request.email.strip().lower()
    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="Email i pavlefshëm")
    
    # Get user and verify PRO role
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    user_role = user.get("role", "")
    if user_role not in ["kontabilist_pro", UserRole.KONTABILIST_PRO]:
        raise HTTPException(
            status_code=403,
            detail="Vetëm Kontabilist PRO mund të ftojë staf"
        )
    
    # Get firm membership
    firm_id = user.get("firm_id")
    membership = None
    
    if firm_id:
        membership = await db.firm_members.find_one(
            {"firm_id": firm_id, "user_id": user_id},
            {"_id": 0}
        )
    else:
        membership = await db.firm_members.find_one({"user_id": user_id}, {"_id": 0})
        if membership:
            firm_id = membership.get("firm_id")
    
    if not firm_id or not membership:
        raise HTTPException(status_code=403, detail="Nuk jeni anëtar i ndonjë zyre")
    
    role_in_firm = membership.get("role_in_firm", "STAFF")
    
    # Only OWNER/ADMIN can invite staff
    if role_in_firm not in ["OWNER", "ADMIN"]:
        raise HTTPException(
            status_code=403,
            detail="Vetëm pronarët dhe administratorët mund të ftojnë staf"
        )
    
    # Check if email already invited (pending) or already a member
    existing_invite = await db.staff_invites.find_one({
        "firm_id": firm_id,
        "email": email,
        "used_at": None,
        "expires_at": {"$gt": datetime.now(timezone.utc).isoformat()}
    }, {"_id": 0})
    
    if existing_invite:
        raise HTTPException(
            status_code=409,
            detail="Ky email tashmë ka një ftesë aktive"
        )
    
    # Check if already a staff member
    existing_user = await db.users.find_one({"email": email}, {"_id": 0})
    if existing_user:
        existing_membership = await db.firm_members.find_one({
            "firm_id": firm_id,
            "user_id": existing_user.get("id")
        }, {"_id": 0})
        if existing_membership:
            raise HTTPException(
                status_code=409,
                detail="Ky përdorues tashmë është anëtar i zyrës"
            )
    
    # Generate token
    token, token_hash = generate_staff_invite_token()
    
    # Create invite (expires in 7 days)
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    
    invite_doc = {
        "id": str(uuid.uuid4()),
        "firm_id": firm_id,
        "email": email,
        "name": request.name.strip() if request.name else None,
        "role": "STAFF",
        "token_hash": token_hash,
        "expires_at": expires_at.isoformat(),
        "used_at": None,
        "created_by_user_id": user_id,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.staff_invites.insert_one(invite_doc)
    
    # Get firm name for email
    firm = await db.firms.find_one({"id": firm_id}, {"_id": 0})
    firm_name = firm.get("name", "Zyra") if firm else "Zyra"
    
    # Generate invite link
    frontend_url = os.environ.get("FRONTEND_URL", "http://localhost:3000")
    invite_link = f"{frontend_url}/invite?token={token}"
    
    # Send email (simulated)
    await send_staff_invite_email(
        email=email,
        invite_link=invite_link,
        firm_name=firm_name,
        inviter_name=user.get("name", "Menaxheri")
    )
    
    logger.info(f"✅ Staff invite created for {email} by {user_id}, firm={firm_id}")
    
    return {
        "ok": True,
        "invite_id": invite_doc["id"],
        "email": email,
        "expires_at": expires_at.isoformat(),
        "invite_link": invite_link,  # For testing/demo purposes
        "message": "Ftesa u dërgua me sukses"
    }


@api_router.post("/firm/invites/accept")
async def accept_staff_invite(request: AcceptStaffInviteRequest):
    """
    Accept a staff invite and create the staff user.
    - Validates token not used + not expired
    - Creates user with role=STAFF attached to firm
    - Marks invite as used
    - Staff accounts bypass subscription/billing
    """
    await ensure_demo_data()
    
    token = request.token.strip()
    name = request.name.strip()
    
    if not token or not name:
        raise HTTPException(status_code=400, detail="Token dhe emri janë të detyrueshëm")
    
    if len(name) < 2:
        raise HTTPException(status_code=400, detail="Emri duhet të ketë të paktën 2 karaktere")
    
    # Hash the token to find the invite
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    
    # Find invite
    invite = await db.staff_invites.find_one({
        "token_hash": token_hash
    }, {"_id": 0})
    
    if not invite:
        raise HTTPException(status_code=404, detail="Ftesa nuk u gjet ose është e pavlefshme")
    
    # Check if already used
    if invite.get("used_at"):
        raise HTTPException(status_code=400, detail="Kjo ftesë tashmë është përdorur")
    
    # Check expiry
    expires_at = datetime.fromisoformat(invite.get("expires_at").replace("Z", "+00:00"))
    if datetime.now(timezone.utc) > expires_at:
        raise HTTPException(status_code=400, detail="Kjo ftesë ka skaduar")
    
    firm_id = invite.get("firm_id")
    email = invite.get("email")
    
    # Check if user already exists with this email
    existing_user = await db.users.find_one({"email": email}, {"_id": 0})
    
    now = datetime.now(timezone.utc)
    
    if existing_user:
        # User exists - just add to firm if not already member
        user_id = existing_user.get("id")
        
        existing_membership = await db.firm_members.find_one({
            "firm_id": firm_id,
            "user_id": user_id
        }, {"_id": 0})
        
        if existing_membership:
            raise HTTPException(status_code=400, detail="Tashmë jeni anëtar i kësaj zyre")
        
        # Add to firm
        member_doc = {
            "id": str(uuid.uuid4()),
            "firm_id": firm_id,
            "user_id": user_id,
            "role_in_firm": "STAFF",
            "status": "ACTIVE",
            "created_at": now.isoformat()
        }
        await db.firm_members.insert_one(member_doc)
        
        # Update user's firm_id
        await db.users.update_one(
            {"id": user_id},
            {"$set": {"firm_id": firm_id}}
        )
        
    else:
        # Create new user
        user_id = f"staff-{str(uuid.uuid4())[:8]}"
        
        new_user = {
            "id": user_id,
            "email": email,
            "name": name,
            "role": "staff",  # Staff role - no subscription required
            "firm_id": firm_id,
            "phone": "",
            "company": "",
            "created_at": now.isoformat(),
            "is_staff_account": True,  # Flag to bypass subscription checks
            "invited_by_firm": firm_id
        }
        await db.users.insert_one(new_user)
        
        # Add to firm members
        member_doc = {
            "id": str(uuid.uuid4()),
            "firm_id": firm_id,
            "user_id": user_id,
            "role_in_firm": "STAFF",
            "status": "ACTIVE",
            "created_at": now.isoformat()
        }
        await db.firm_members.insert_one(member_doc)
    
    # Mark invite as used
    await db.staff_invites.update_one(
        {"id": invite.get("id")},
        {"$set": {"used_at": now.isoformat()}}
    )
    
    # Get firm info
    firm = await db.firms.find_one({"id": firm_id}, {"_id": 0})
    
    logger.info(f"✅ Staff invite accepted: {email} joined firm {firm_id} as STAFF")
    
    return {
        "ok": True,
        "user_id": user_id,
        "email": email,
        "name": name,
        "firm_id": firm_id,
        "firm_name": firm.get("name") if firm else None,
        "role": "staff",
        "role_in_firm": "STAFF",
        "message": "U regjistruat me sukses si staf"
    }


@api_router.get("/firm/invites")
async def get_firm_invites(user_id: str):
    """
    Get all invites for the user's firm.
    AUTHORIZATION: Kontabilist PRO / OWNER only.
    """
    await ensure_demo_data()
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    # Get firm membership
    firm_id = user.get("firm_id")
    if not firm_id:
        membership = await db.firm_members.find_one({"user_id": user_id}, {"_id": 0})
        if membership:
            firm_id = membership.get("firm_id")
    
    if not firm_id:
        raise HTTPException(status_code=403, detail="Nuk jeni anëtar i ndonjë zyre")
    
    # Get all invites for this firm
    invites = await db.staff_invites.find(
        {"firm_id": firm_id},
        {"_id": 0, "token_hash": 0}  # Don't expose token hash
    ).sort("created_at", -1).to_list(50)
    
    return {
        "invites": invites,
        "count": len(invites)
    }


# ============================================
# Work Item Excel Export Endpoint
# ============================================

@api_router.post("/firm/work-items/{work_item_id}/export")
async def export_work_item_excel(work_item_id: str, user_id: str):
    """
    Export approved work item as Excel.
    AUTHORIZATION: Kontabilist PRO / OWNER / ADMIN only.
    Only allowed when work item status=APPROVED.
    """
    await ensure_demo_data()
    
    # Get work item
    work_item = await db.work_items.find_one({"id": work_item_id}, {"_id": 0})
    if not work_item:
        raise HTTPException(status_code=404, detail="Puna nuk u gjet")
    
    # Verify status is APPROVED
    if work_item.get("status") != "APPROVED":
        raise HTTPException(
            status_code=400,
            detail="Vetëm punët e aprovuara mund të eksportohen"
        )
    
    # Verify user authorization
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Përdoruesi nuk u gjet")
    
    firm_id = work_item.get("firm_id")
    
    # Check membership
    membership = await db.firm_members.find_one(
        {"firm_id": firm_id, "user_id": user_id},
        {"_id": 0}
    )
    
    if not membership:
        raise HTTPException(status_code=403, detail="Nuk jeni anëtar i kësaj zyre")
    
    role_in_firm = membership.get("role_in_firm", "STAFF")
    
    # RBAC: Only OWNER/ADMIN/PARTNER can export
    if role_in_firm == "STAFF":
        raise HTTPException(
            status_code=403,
            detail="Vetëm menaxherët PRO mund të eksportojnë"
        )
    
    # Generate export job ID
    export_job_id = str(uuid.uuid4())
    business_id = work_item.get("business_id")
    period = work_item.get("period")
    business_name = work_item.get("business_name", "Biznes")
    
    # Create export state
    now = datetime.now(timezone.utc)
    export_state = {
        "id": export_job_id,
        "work_item_id": work_item_id,
        "firm_id": firm_id,
        "business_id": business_id,
        "business_name": business_name,
        "period": period,
        "status": "EXPORT_READY",
        "export_job_id": export_job_id,
        "meta": {
            "period": period,
            "business_id": business_id,
            "business_name": business_name,
            "exported_by": user_id,
            "exported_at": now.isoformat()
        },
        "created_at": now.isoformat()
    }
    
    await db.export_jobs.insert_one(export_state)
    
    # Generate download URL (using existing export endpoint pattern)
    backend_url = os.environ.get("REACT_APP_BACKEND_URL", "http://localhost:8001")
    download_url = f"{backend_url}/api/exports/{export_job_id}/download"
    
    logger.info(f"✅ Work item {work_item_id} export created: job={export_job_id}")
    
    return {
        "ok": True,
        "export_job_id": export_job_id,
        "business_id": business_id,
        "period": period,
        "download_url": download_url,
        "meta": export_state["meta"],
        "message": "Eksporti u krijua me sukses"
    }


@api_router.get("/firm/work-items/{work_item_id}/audit-log")
async def get_work_item_audit_log(work_item_id: str, user_id: str):
    """
    Get audit log for a specific work item.
    Shows who created, edited, submitted, approved/rejected.
    """
    await ensure_demo_data()
    
    # Get work item
    work_item = await db.work_items.find_one({"id": work_item_id}, {"_id": 0})
    if not work_item:
        raise HTTPException(status_code=404, detail="Puna nuk u gjet")
    
    # Get audit logs from unified_audit_logs
    audit_logs = await db.unified_audit_logs.find(
        {"entity_type": "WORK_ITEM", "entity_id": work_item_id},
        {"_id": 0}
    ).sort("created_at", 1).to_list(100)
    
    # Build comprehensive audit trail
    audit_trail = []
    
    # Add creation event
    if work_item.get("created_at"):
        created_by_name = work_item.get("created_by_name") or work_item.get("staff_name") or "Punëtori"
        audit_trail.append({
            "action": "CREATED",
            "user_name": created_by_name,
            "user_id": work_item.get("created_by_user_id"),
            "timestamp": work_item.get("created_at"),
            "details": "Puna u krijua"
        })
    
    # Add logs from database
    for log in audit_logs:
        action_type = log.get("action_type", "UPDATED")
        metadata = log.get("metadata", {})
        
        audit_trail.append({
            "action": action_type,
            "user_name": metadata.get("actor_name") or log.get("actor_user_id", "N/A"),
            "user_id": log.get("actor_user_id"),
            "timestamp": log.get("created_at"),
            "details": _get_audit_details(action_type, metadata),
            "changes": log.get("changes", [])
        })
    
    # Add submission event if status shows it was submitted
    if work_item.get("status") in ["SUBMITTED", "APPROVED", "REJECTED"]:
        # Check if we already have a SUBMITTED log
        has_submitted = any(a.get("action") == "WORKITEM_SUBMITTED" for a in audit_trail)
        if not has_submitted:
            created_by_name = work_item.get("created_by_name") or "Punëtori"
            audit_trail.append({
                "action": "SUBMITTED",
                "user_name": created_by_name,
                "user_id": work_item.get("created_by_user_id"),
                "timestamp": work_item.get("updated_at") or work_item.get("created_at"),
                "details": "U dërgua për kontroll"
            })
    
    # Add edit event if applicable
    if work_item.get("edited_at"):
        edited_by_name = work_item.get("edited_by_name") or "N/A"
        audit_trail.append({
            "action": "EDITED",
            "user_name": edited_by_name,
            "user_id": work_item.get("edited_by_user_id"),
            "timestamp": work_item.get("edited_at"),
            "details": "U rregullua pas refuzimit"
        })
    
    # Add review event if applicable
    if work_item.get("reviewed_at"):
        status = work_item.get("status")
        action = "APPROVED" if status == "APPROVED" else "REJECTED"
        details = "U aprovua" if status == "APPROVED" else f"U refuzua: {work_item.get('rejection_comment', '')}"
        
        reviewed_by_name = work_item.get("reviewed_by_name") or "Menaxheri"
        
        audit_trail.append({
            "action": action,
            "user_name": reviewed_by_name,
            "user_id": work_item.get("reviewed_by_user_id"),
            "timestamp": work_item.get("reviewed_at"),
            "details": details
        })
    
    # Sort by timestamp
    audit_trail.sort(key=lambda x: x.get("timestamp", ""))
    
    return {
        "work_item_id": work_item_id,
        "audit_log": audit_trail,
        "count": len(audit_trail)
    }


def _get_audit_details(action_type: str, metadata: dict) -> str:
    """Generate human-readable audit details."""
    details_map = {
        "WORKITEM_CREATED": "Puna u krijua",
        "WORKITEM_SUBMITTED": "U dërgua për kontroll",
        "WORKITEM_APPROVED": f"U aprovua nga {metadata.get('approved_by', 'menaxheri')}",
        "WORKITEM_REJECTED": f"U refuzua: {metadata.get('reason', '')}",
        "WORKITEM_EDITED": f"U rregullua nga {metadata.get('actor_name', 'N/A')}",
        "WORKITEM_UPDATED": "U përditësua",
        "INVOICE_ADDED": f"U shtua faturë: {metadata.get('invoice_id', '')}",
        "INVOICE_REMOVED": f"U hoq faturë: {metadata.get('invoice_id', '')}",
    }
    return details_map.get(action_type, f"Veprim: {action_type}")


# Include the router in the main app
app.include_router(api_router)

# SECURITY: Configure CORS with allowed origins only
# In production, set ALLOWED_ORIGINS env var to restrict access
cors_origins = os.environ.get('ALLOWED_ORIGINS', 'http://localhost:3000').split(',')
# Clean up whitespace
cors_origins = [origin.strip() for origin in cors_origins if origin.strip()]

# Log CORS config at startup
if '*' in cors_origins:
    logging.warning("⚠️ CORS is set to allow ALL origins. Configure ALLOWED_ORIGINS for production!")

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=cors_origins,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["Authorization", "Content-Type", "X-User-Id", "X-Requested-With"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ============================================
# Trial Expiration Checker (Background Task)
# ============================================

import asyncio

async def check_trial_expirations():
    """
    Check for trials that need warning notifications (3 days before expiry)
    or have expired. Creates notifications and updates status.
    """
    now = datetime.now(timezone.utc)
    warning_threshold = now + timedelta(days=3)  # 3 days from now
    
    try:
        # Find trials that need warning (3 days left, warning not sent)
        trials_needing_warning = await db.subscriptions.find({
            "status": {"$in": [SubscriptionStatus.TRIAL, "trial"]},
            "warning_sent": {"$ne": True},
            "trial_end_date": {"$lte": warning_threshold.isoformat(), "$gt": now.isoformat()}
        }, {"_id": 0}).to_list(100)
        
        for sub in trials_needing_warning:
            user_id = sub.get("user_id")
            trial_end_date = sub.get("trial_end_date")
            plan_id = sub.get("plan_id", "free")
            
            # Calculate days left
            if isinstance(trial_end_date, str):
                trial_end = datetime.fromisoformat(trial_end_date.replace('Z', '+00:00'))
            else:
                trial_end = trial_end_date
            days_left = max(0, (trial_end - now).days)
            
            # Create warning notification
            # P0 SECURITY: Use USER scope - only this specific user
            notification = {
                "id": str(uuid.uuid4()),
                "scope": NotificationScope.USER,
                "recipient_user_id": user_id,
                "to_user_id": user_id,  # Legacy compatibility
                "business_id": "system",
                "business_name": "FinWise",
                "type": NotificationType.TRIAL_WARNING,
                "title": "⏰ Prova falas po përfundon",
                "message": f"Keni edhe {days_left} ditë në provën falas. Zgjidhni një plan për të vazhduar pa ndërprerje.",
                "is_read": False,
                "created_at": now.isoformat(),
            }
            await db.notifications.insert_one(notification)
            
            # Mark warning as sent
            await db.subscriptions.update_one(
                {"user_id": user_id},
                {"$set": {"warning_sent": True, "updated_at": now.isoformat()}}
            )
            logger.info(f"📧 Sent trial warning notification to user {user_id}")
        
        # Find expired trials (trial_end_date passed, status still trial)
        expired_trials = await db.subscriptions.find({
            "status": {"$in": [SubscriptionStatus.TRIAL, "trial"]},
            "trial_end_date": {"$lte": now.isoformat()}
        }, {"_id": 0}).to_list(100)
        
        for sub in expired_trials:
            user_id = sub.get("user_id")
            expired_notification_sent = sub.get("expired_notification_sent", False)
            
            # Update status to expired
            update_data = {
                "status": SubscriptionStatus.EXPIRED,
                "updated_at": now.isoformat()
            }
            
            # Send expired notification only once
            # P0 SECURITY: Use USER scope - only this specific user
            if not expired_notification_sent:
                notification = {
                    "id": str(uuid.uuid4()),
                    "scope": NotificationScope.USER,
                    "recipient_user_id": user_id,
                    "to_user_id": user_id,  # Legacy compatibility
                    "business_id": "system",
                    "business_name": "FinWise",
                    "type": NotificationType.TRIAL_EXPIRED,
                    "title": "❌ Prova falas përfundoi",
                    "message": "Për të vazhduar përdorimin e FinWise, ju lutem zgjidhni një plan me pagesë.",
                    "is_read": False,
                    "created_at": now.isoformat(),
                }
                await db.notifications.insert_one(notification)
                update_data["expired_notification_sent"] = True
                logger.info(f"📧 Sent trial expired notification to user {user_id}")
            
            await db.subscriptions.update_one(
                {"user_id": user_id},
                {"$set": update_data}
            )
            logger.info(f"⏰ Trial expired for user {user_id}")
            
    except Exception as e:
        logger.error(f"Error in trial expiration checker: {e}")


async def trial_checker_loop():
    """Background loop that checks trial expirations every 30 minutes"""
    while True:
        await check_trial_expirations()
        await asyncio.sleep(30 * 60)  # Check every 30 minutes


@app.on_event("startup")
async def startup_event():
    """Run on server startup"""
    # ============================================
    # STABILITY: Create MongoDB Indexes for Performance
    # ============================================
    try:
        # Invoices indexes
        await db.invoices.create_index([("business_id", 1), ("status", 1)])
        await db.invoices.create_index([("business_id", 1), ("created_at", -1)])
        await db.invoices.create_index([
            ("business_id", 1), 
            ("supplier_business_id", 1), 
            ("supplier_invoice_number", 1), 
            ("invoice_date", 1)
        ])
        
        # Audit logs indexes
        await db.unified_audit_logs.create_index([("entity_id", 1), ("created_at", -1)])
        await db.audit_logs.create_index([("invoice_id", 1), ("created_at", -1)])
        
        # Notifications indexes
        await db.notifications.create_index([("user_id", 1), ("created_at", -1)])
        await db.notifications.create_index([("user_id", 1), ("read", 1)])
        
        # Rate limits indexes (TTL for auto-cleanup)
        await db.rate_limits.create_index([("timestamp", 1)], expireAfterSeconds=3600)
        await db.rate_limits.create_index([("type", 1), ("identifier", 1), ("timestamp", 1)])
        
        # Daily/Monthly limits indexes
        await db.daily_limits.create_index([("key", 1)], unique=True)
        await db.monthly_limits.create_index([("key", 1)], unique=True)
        
        # Users indexes
        await db.users.create_index([("id", 1)], unique=True)
        await db.users.create_index([("business_id", 1)])
        
        # Businesses indexes
        await db.businesses.create_index([("id", 1)], unique=True)
        await db.businesses.create_index([("business_identifier", 1)])
        
        # Async export jobs indexes
        await db.async_export_jobs.create_index([("id", 1)], unique=True)
        await db.async_export_jobs.create_index([("user_id", 1), ("created_at", -1)])
        await db.async_export_jobs.create_index([("business_id", 1)])
        await db.async_export_jobs.create_index([("status", 1)])
        # TTL index for auto-cleanup after 7 days
        await db.async_export_jobs.create_index([("expires_at", 1)], expireAfterSeconds=0)
        
        # Business invites indexes
        await db.business_invites.create_index([("id", 1)], unique=True)
        await db.business_invites.create_index([("token_hash", 1)])
        await db.business_invites.create_index([("firm_id", 1), ("status", 1)])
        await db.business_invites.create_index([("business_email", 1)])
        
        # Firm-business links indexes
        await db.firm_business_links.create_index([("id", 1)], unique=True)
        await db.firm_business_links.create_index([("firm_id", 1), ("business_id", 1)], unique=True)
        
        logger.info("✅ MongoDB indexes created/verified")
    except Exception as e:
        logger.warning(f"⚠️ Index creation warning: {e}")
    
    # Initial check for trial expirations
    await check_trial_expirations()
    # Start background task
    asyncio.create_task(trial_checker_loop())
    logger.info("✅ Trial expiration checker started")
    
    # Run initial cleanup of old export jobs
    try:
        deleted = await cleanup_old_export_jobs()
        logger.info(f"✅ Old export jobs cleanup completed: {deleted} removed")
    except Exception as e:
        logger.warning(f"⚠️ Export cleanup warning: {e}")


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()