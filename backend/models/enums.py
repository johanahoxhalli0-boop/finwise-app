"""
FinWise Backend Enums
Centralized enumeration definitions for the application.
"""
from enum import Enum


class BusinessCountry(str, Enum):
    """Supported business countries for invoice management"""
    KOSOVO = "KOSOVO"
    ALBANIA = "ALBANIA"
    NORTH_MACEDONIA = "NORTH_MACEDONIA"
    MONTENEGRO = "MONTENEGRO"


class BusinessIdStatus(str, Enum):
    """Business Identifier Verification Status"""
    NOT_SET = "NOT_SET"
    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"


class PlanType(str, Enum):
    """Subscription plan types"""
    FREE = "free"
    FILLESTAR = "fillestar"
    BIZNES = "biznes"
    BUSINESS = "business"
    KONTABILIST = "kontabilist"
    ACCOUNTANT = "accountant"
    KONTABILIST_PRO = "kontabilist_pro"


class SubscriptionStatus(str, Enum):
    """Subscription status states"""
    TRIAL = "trial"           # Local trial (without Stripe)
    TRIALING = "trialing"     # Stripe trial period
    ACTIVE = "active"         # Active paid subscription
    PAST_DUE = "past_due"     # Payment failed but still active
    EXPIRED = "expired"       # Subscription ended
    CANCELLED = "cancelled"   # User cancelled


class ExportJobStatus(str, Enum):
    """Excel export job status"""
    PENDING = "PENDING"       # Job created, waiting to start
    PROCESSING = "PROCESSING" # Job is being processed
    DONE = "DONE"            # Job completed successfully
    FAILED = "FAILED"        # Job failed


class NotificationType(str, Enum):
    """
    Type-safe notification types organized by recipient role.
    Each type is designed for a SPECIFIC role and should NEVER cross roles.
    """
    # ===== BUSINESS ROLE NOTIFICATIONS ONLY =====
    TRIAL_ENDING = "TRIAL_ENDING"
    TRIAL_ENDED = "TRIAL_ENDED"
    SUBSCRIPTION_ENDING = "SUBSCRIPTION_ENDING"
    SUBSCRIPTION_ENDED = "SUBSCRIPTION_ENDED"
    NIPT_VERIFIED = "NIPT_VERIFIED"
    NIPT_REJECTED = "NIPT_REJECTED"
    INVOICE_FLAGGED = "INVOICE_FLAGGED"
    ACCOUNTANT_REQUEST = "ACCOUNTANT_REQUEST"
    PROFILE_INCOMPLETE = "PROFILE_INCOMPLETE"
    # Legacy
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
    BUSINESS_VERIFIED = "BUSINESS_VERIFIED"
    BUSINESS_TRIAL_ENDING = "BUSINESS_TRIAL_ENDING"
    BUSINESS_SUBSCRIPTION_ENDING = "BUSINESS_SUBSCRIPTION_ENDING"
    EXPORT_READY = "EXPORT_READY"
    INVOICE_STATUS_CHANGED = "INVOICE_STATUS_CHANGED"
    # Legacy
    CLIENT_TRIAL_WARNING = "CLIENT_TRIAL_WARNING"
    CLIENT_TRIAL_EXPIRED = "CLIENT_TRIAL_EXPIRED"
    CLIENT_SUBSCRIPTION_WARNING = "CLIENT_SUBSCRIPTION_WARNING"
    CLIENT_SUBSCRIPTION_EXPIRED = "CLIENT_SUBSCRIPTION_EXPIRED"
    MONTHLY_EXCEL_UPLOADED = "MONTHLY_EXCEL_UPLOADED"
    INVOICE_APPROVED = "INVOICE_APPROVED"
    
    # ===== ACCOUNTANT_PRO NOTIFICATIONS =====
    FIRM_SUBSCRIPTION_ENDING = "FIRM_SUBSCRIPTION_ENDING"
    FIRM_SUBSCRIPTION_ENDED = "FIRM_SUBSCRIPTION_ENDED"
    STAFF_TASK_COMPLETED = "STAFF_TASK_COMPLETED"
    STAFF_TASK_FAILED = "STAFF_TASK_FAILED"
    AUDIT_SUMMARY = "AUDIT_SUMMARY"
    STAFF_WORK_SUBMITTED = "STAFF_WORK_SUBMITTED"
    WORK_APPROVED = "WORK_APPROVED"
    WORK_REJECTED = "WORK_REJECTED"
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
    """Strict target role for notifications"""
    BUSINESS = "BUSINESS"
    ACCOUNTANT = "ACCOUNTANT"
    ACCOUNTANT_PRO = "ACCOUNTANT_PRO"
    ADMIN = "ADMIN"


class NotificationScope(str, Enum):
    """Determines the scope/visibility of a notification"""
    USER = "USER"
    BUSINESS = "BUSINESS"
    ACCOUNTANT = "ACCOUNTANT"
    ACCOUNTANT_PRO = "ACCOUNTANT_PRO"
    GLOBAL_ADMIN = "GLOBAL_ADMIN"


class WorkItemStatus(str, Enum):
    """Status for accountant work items"""
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class WorkItemType(str, Enum):
    """Types of accountant work items"""
    INVOICE_PROCESSING = "INVOICE_PROCESSING"
    TAX_DECLARATION = "TAX_DECLARATION"
    MONTHLY_REPORT = "MONTHLY_REPORT"
    QUARTERLY_REPORT = "QUARTERLY_REPORT"
    ANNUAL_REPORT = "ANNUAL_REPORT"


# ============================================
# Country-specific business ID labels
# ============================================
BUSINESS_ID_LABELS = {
    BusinessCountry.KOSOVO: "NUI",
    BusinessCountry.ALBANIA: "NIPT",
    BusinessCountry.NORTH_MACEDONIA: "EDB",
    BusinessCountry.MONTENEGRO: "PIB",
}

# ============================================
# STRICT Role-Based Notification Type Mapping
# ============================================

# Types EXCLUSIVELY for BUSINESS role - NO OVERLAP
BUSINESS_ONLY_TYPES = [
    NotificationType.TRIAL_ENDING.value,
    NotificationType.TRIAL_ENDED.value,
    NotificationType.SUBSCRIPTION_ENDING.value,
    NotificationType.SUBSCRIPTION_ENDED.value,
    NotificationType.NIPT_VERIFIED.value,
    NotificationType.NIPT_REJECTED.value,
    NotificationType.INVOICE_FLAGGED.value,
    NotificationType.ACCOUNTANT_REQUEST.value,
    NotificationType.PROFILE_INCOMPLETE.value,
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
    NotificationType.BUSINESS_VERIFIED.value,
    NotificationType.BUSINESS_TRIAL_ENDING.value,
    NotificationType.BUSINESS_SUBSCRIPTION_ENDING.value,
    NotificationType.EXPORT_READY.value,
    NotificationType.INVOICE_STATUS_CHANGED.value,
    NotificationType.CLIENT_TRIAL_WARNING.value,
    NotificationType.CLIENT_TRIAL_EXPIRED.value,
    NotificationType.CLIENT_SUBSCRIPTION_WARNING.value,
    NotificationType.CLIENT_SUBSCRIPTION_EXPIRED.value,
    NotificationType.MONTHLY_EXCEL_UPLOADED.value,
    NotificationType.INVOICE_APPROVED.value,
]

# Types EXCLUSIVELY for ACCOUNTANT_PRO role - NO OVERLAP
ACCOUNTANT_PRO_ONLY_TYPES = [
    NotificationType.FIRM_SUBSCRIPTION_ENDING.value,
    NotificationType.FIRM_SUBSCRIPTION_ENDED.value,
    NotificationType.STAFF_TASK_COMPLETED.value,
    NotificationType.STAFF_TASK_FAILED.value,
    NotificationType.AUDIT_SUMMARY.value,
    NotificationType.STAFF_WORK_SUBMITTED.value,
    NotificationType.WORK_APPROVED.value,
    NotificationType.WORK_REJECTED.value,
    NotificationType.PRO_SUBSCRIPTION_WARNING.value,
    NotificationType.PRO_SUBSCRIPTION_EXPIRED.value,
    NotificationType.STAFF_TASK_SUCCESS.value,
    NotificationType.STAFF_TASK_PENDING.value,
    NotificationType.STAFF_DECLARATION_SUCCESS.value,
    NotificationType.STAFF_DECLARATION_FAILED.value,
    NotificationType.OFFICE_SUBSCRIPTION_WARNING.value,
    NotificationType.OFFICE_SUBSCRIPTION_EXPIRED.value,
]

# Types EXCLUSIVELY for ADMIN role
ADMIN_ONLY_TYPES = [
    NotificationType.VERIFICATION_REQUEST.value,
]
