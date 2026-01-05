from fastapi import FastAPI, APIRouter, HTTPException, Request, Header
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
from enum import Enum
import stripe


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

# Trial duration in days
TRIAL_DURATION_DAYS = 14

# Plan types enum
class PlanType(str, Enum):
    FREE = "free"
    FILLESTAR = "fillestar"
    BIZNES = "biznes"
    KONTABILIST = "kontabilist"

# Subscription status enum
class SubscriptionStatus(str, Enum):
    TRIAL = "trial"
    ACTIVE = "active"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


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
    
    # If status is already expired, return expired
    if status == SubscriptionStatus.EXPIRED or status == "expired":
        return {
            "is_trial_active": False,
            "days_remaining": 0,
            "has_full_access": False,
            "status": SubscriptionStatus.EXPIRED
        }
    
    # Parse trial_end_date if it's a string
    if trial_end_date and isinstance(trial_end_date, str):
        trial_end_date = datetime.fromisoformat(trial_end_date.replace('Z', '+00:00'))
    
    # Check if trial is still active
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
    
    # Check if subscription is active
    if status == SubscriptionStatus.ACTIVE or status == "active":
        return {
            "is_trial_active": False,
            "days_remaining": 0,
            "has_full_access": True,
            "status": SubscriptionStatus.ACTIVE
        }
    
    return {
        "is_trial_active": False,
        "days_remaining": 0,
        "has_full_access": False,
        "status": SubscriptionStatus.EXPIRED
    }


@api_router.post("/trial/start", response_model=TrialStatusResponse)
async def start_trial(request: StartTrialRequest):
    """Start a 14-day free trial for a user"""
    
    # Check if user already has a subscription
    existing = await db.subscriptions.find_one({"user_id": request.user_id}, {"_id": 0})
    
    if existing and existing.get("is_trial_used"):
        raise HTTPException(
            status_code=400, 
            detail="Trial-i tashmë është përdorur për këtë llogari."
        )
    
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
    
    if existing:
        # Update existing subscription
        await db.subscriptions.update_one(
            {"user_id": request.user_id},
            {"$set": doc}
        )
    else:
        # Create new subscription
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
        is_trial_used=subscription.get("is_trial_used", False)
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


@api_router.delete("/subscription/{user_id}")
async def cancel_subscription(user_id: str):
    """Cancel/reset subscription (for testing purposes)"""
    
    result = await db.subscriptions.delete_one({"user_id": user_id})
    
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Subscription not found")
    
    return {"message": "Subscription cancelled successfully"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()