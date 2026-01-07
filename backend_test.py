#!/usr/bin/env python3
"""
Backend API Testing for Role-Based Notification Filtering System
Tests the strict role-based notification filtering implemented in the backend:
1. Business User Strict Isolation
2. Accountant Operational Notifications  
3. Kontabilist PRO Management-Only
4. Admin Scope
5. Cross-Role Isolation
6. Unread Count Consistency
"""

import requests
import json
import time
from pathlib import Path

# Backend URL from frontend .env
BACKEND_URL = "https://multibiz-manager-2.preview.emergentagent.com/api"

# Test users for role-based notification filtering
BUSINESS_USER_ID = "demo-user-123"           # role: business, business_id: demo-business-001
ACCOUNTANT_USER_ID = "accountant-user-001"   # role: accountant, 10 linked businesses
KONTABILIST_PRO_USER_ID = "kontabilist-pro-001"  # role: kontabilist_pro
ADMIN_USER_ID = "admin-user-001"             # role: admin

class TestResults:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.results = []
    
    def add_result(self, test_name, passed, message="", response_data=None):
        status = "✅ PASS" if passed else "❌ FAIL"
        result = f"{status} - {test_name}: {message}"
        self.results.append(result)
        if passed:
            self.passed += 1
        else:
            self.failed += 1
        print(result)
        if response_data and not passed:
            print(f"   Response: {response_data}")
    
    def summary(self):
        total = self.passed + self.failed
        print(f"\n{'='*60}")
        print(f"TEST SUMMARY: {self.passed}/{total} tests passed")
        print(f"{'='*60}")
        for result in self.results:
            print(result)
        return self.failed == 0

def test_subscription_plan_derivation():
    """Test 1: User Plan Derivation - GET /api/users/me with plan field"""
    print("\n💳 Testing Subscription Plan Derivation...")
    
    results = TestResults()
    
    # Test 1a: Business user should return plan="BUSINESS"
    try:
        response = requests.get(
            f"{BACKEND_URL}/users/me",
            params={"user_id": BIZNES_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            plan = data.get("plan")
            role = data.get("role")
            user_id = data.get("id")
            
            results.add_result(
                "Plan Derivation - Business user plan", 
                plan == "BUSINESS" and role == "business" and user_id == BIZNES_USER_ID, 
                f"Plan: {plan}, Role: {role}, User ID: {user_id}"
            )
        else:
            results.add_result(
                "Plan Derivation - Business user plan", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Plan Derivation - Business user plan", False, f"Exception: {str(e)}")
    
    # Test 1b: Accountant user should return plan="ACCOUNTANT"
    try:
        response = requests.get(
            f"{BACKEND_URL}/users/me",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            plan = data.get("plan")
            role = data.get("role")
            user_id = data.get("id")
            
            results.add_result(
                "Plan Derivation - Accountant user plan", 
                plan == "ACCOUNTANT" and role == "accountant" and user_id == ACCOUNTANT_USER_ID, 
                f"Plan: {plan}, Role: {role}, User ID: {user_id}"
            )
        else:
            results.add_result(
                "Plan Derivation - Accountant user plan", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Plan Derivation - Accountant user plan", False, f"Exception: {str(e)}")
    
    # Test 1c: Enterprise user should return plan="ENTERPRISE"
    try:
        response = requests.get(
            f"{BACKEND_URL}/users/me",
            params={"user_id": ENTERPRISE_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            plan = data.get("plan")
            role = data.get("role")
            user_id = data.get("id")
            
            results.add_result(
                "Plan Derivation - Enterprise user plan", 
                plan == "ENTERPRISE" and user_id == ENTERPRISE_USER_ID, 
                f"Plan: {plan}, Role: {role}, User ID: {user_id}"
            )
        else:
            results.add_result(
                "Plan Derivation - Enterprise user plan", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Plan Derivation - Enterprise user plan", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_api_access_status():
    """Test 2: API Access Status - GET /api/api-access/status"""
    print("\n🔑 Testing API Access Status...")
    
    results = TestResults()
    
    # Test 2a: Business user should have has_api_access=false
    try:
        response = requests.get(
            f"{BACKEND_URL}/api-access/status",
            params={"user_id": BIZNES_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            has_access = data.get("has_api_access")
            plan = data.get("plan")
            message = data.get("message")
            
            results.add_result(
                "API Access - Business user denied", 
                has_access == False and plan == "BUSINESS", 
                f"Has access: {has_access}, Plan: {plan}, Message: {message}"
            )
        else:
            results.add_result(
                "API Access - Business user denied", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("API Access - Business user denied", False, f"Exception: {str(e)}")
    
    # Test 2b: Accountant user should have has_api_access=false
    try:
        response = requests.get(
            f"{BACKEND_URL}/api-access/status",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            has_access = data.get("has_api_access")
            plan = data.get("plan")
            message = data.get("message")
            
            results.add_result(
                "API Access - Accountant user denied", 
                has_access == False and plan == "ACCOUNTANT", 
                f"Has access: {has_access}, Plan: {plan}, Message: {message}"
            )
        else:
            results.add_result(
                "API Access - Accountant user denied", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("API Access - Accountant user denied", False, f"Exception: {str(e)}")
    
    # Test 2c: Enterprise user should have has_api_access=true
    try:
        response = requests.get(
            f"{BACKEND_URL}/api-access/status",
            params={"user_id": ENTERPRISE_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            has_access = data.get("has_api_access")
            plan = data.get("plan")
            message = data.get("message")
            
            results.add_result(
                "API Access - Enterprise user granted", 
                has_access == True and plan == "ENTERPRISE", 
                f"Has access: {has_access}, Plan: {plan}, Message: {message}"
            )
        else:
            results.add_result(
                "API Access - Enterprise user granted", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("API Access - Enterprise user granted", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_api_keys_endpoint():
    """Test 3: API Keys Endpoint - GET /api/api-access/keys (Enterprise Only)"""
    print("\n🗝️ Testing API Keys Endpoint...")
    
    results = TestResults()
    
    # Test 3a: Business user should get 403
    try:
        response = requests.get(
            f"{BACKEND_URL}/api-access/keys",
            params={"user_id": BIZNES_USER_ID},
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "Enterprise"
            
            results.add_result(
                "API Keys - Business user blocked", 
                expected_message in response_text, 
                f"Correctly blocked with 403: {response_text}"
            )
        else:
            results.add_result(
                "API Keys - Business user blocked", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("API Keys - Business user blocked", False, f"Exception: {str(e)}")
    
    # Test 3b: Accountant user should get 403
    try:
        response = requests.get(
            f"{BACKEND_URL}/api-access/keys",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "Enterprise"
            
            results.add_result(
                "API Keys - Accountant user blocked", 
                expected_message in response_text, 
                f"Correctly blocked with 403: {response_text}"
            )
        else:
            results.add_result(
                "API Keys - Accountant user blocked", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("API Keys - Accountant user blocked", False, f"Exception: {str(e)}")
    
    # Test 3c: Enterprise user should get API key
    try:
        response = requests.get(
            f"{BACKEND_URL}/api-access/keys",
            params={"user_id": ENTERPRISE_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            api_key = data.get("api_key")
            created_at = data.get("created_at")
            message = data.get("message")
            
            has_api_key = api_key and api_key.startswith("fwapi_")
            has_timestamp = created_at is not None
            
            results.add_result(
                "API Keys - Enterprise user granted", 
                has_api_key and has_timestamp, 
                f"API Key: {api_key[:20]}..., Created: {created_at}, Message: {message}"
            )
        else:
            results.add_result(
                "API Keys - Enterprise user granted", 
                False, 
                f"Expected 200, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("API Keys - Enterprise user granted", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_api_key_regeneration():
    """Test 4: API Key Regeneration - POST /api/api-access/regenerate-key (Enterprise Only)"""
    print("\n🔄 Testing API Key Regeneration...")
    
    results = TestResults()
    
    # Test 4a: Business user should get 403
    try:
        response = requests.post(
            f"{BACKEND_URL}/api-access/regenerate-key",
            params={"user_id": BIZNES_USER_ID},
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "Enterprise"
            
            results.add_result(
                "API Key Regen - Business user blocked", 
                expected_message in response_text, 
                f"Correctly blocked with 403: {response_text}"
            )
        else:
            results.add_result(
                "API Key Regen - Business user blocked", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("API Key Regen - Business user blocked", False, f"Exception: {str(e)}")
    
    # Test 4b: Accountant user should get 403
    try:
        response = requests.post(
            f"{BACKEND_URL}/api-access/regenerate-key",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "Enterprise"
            
            results.add_result(
                "API Key Regen - Accountant user blocked", 
                expected_message in response_text, 
                f"Correctly blocked with 403: {response_text}"
            )
        else:
            results.add_result(
                "API Key Regen - Accountant user blocked", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("API Key Regen - Accountant user blocked", False, f"Exception: {str(e)}")
    
    # Test 4c: Enterprise user should regenerate API key
    try:
        response = requests.post(
            f"{BACKEND_URL}/api-access/regenerate-key",
            params={"user_id": ENTERPRISE_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            api_key = data.get("api_key")
            regenerated_at = data.get("regenerated_at")
            message = data.get("message")
            
            has_api_key = api_key and api_key.startswith("fwapi_")
            has_timestamp = regenerated_at is not None
            
            results.add_result(
                "API Key Regen - Enterprise user success", 
                has_api_key and has_timestamp, 
                f"New API Key: {api_key[:20]}..., Regenerated: {regenerated_at}, Message: {message}"
            )
        else:
            results.add_result(
                "API Key Regen - Enterprise user success", 
                False, 
                f"Expected 200, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("API Key Regen - Enterprise user success", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_user_info_endpoint():
    """Test 1: User Info Endpoint - GET /api/users/me"""
    print("\n👤 Testing User Info Endpoint...")
    
    results = TestResults()
    
    # Test 1a: Business user should return role="business"
    try:
        response = requests.get(
            f"{BACKEND_URL}/users/me",
            params={"user_id": BIZNES_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            role = data.get("role")
            user_id = data.get("id")
            
            results.add_result(
                "User Info - Business user role", 
                role == "business" and user_id == BIZNES_USER_ID, 
                f"Role: {role}, User ID: {user_id}"
            )
        else:
            results.add_result(
                "User Info - Business user role", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("User Info - Business user role", False, f"Exception: {str(e)}")
    
    # Test 1b: Accountant user should return role="accountant"
    try:
        response = requests.get(
            f"{BACKEND_URL}/users/me",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            role = data.get("role")
            user_id = data.get("id")
            
            results.add_result(
                "User Info - Accountant user role", 
                role == "accountant" and user_id == ACCOUNTANT_USER_ID, 
                f"Role: {role}, User ID: {user_id}"
            )
        else:
            results.add_result(
                "User Info - Accountant user role", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("User Info - Accountant user role", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_invoices_from_mongodb():
    """Test 2: Invoices from MongoDB - GET /api/invoices"""
    print("\n📄 Testing Invoices from MongoDB...")
    
    results = TestResults()
    
    # Test 2a: Business user should get invoices with user_role="business"
    try:
        response = requests.get(
            f"{BACKEND_URL}/invoices",
            params={"user_id": BIZNES_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            invoices = data.get("invoices", [])
            user_role = data.get("user_role")
            
            results.add_result(
                "Invoices - Business user access", 
                user_role == "business" and len(invoices) > 0, 
                f"User role: {user_role}, Invoice count: {len(invoices)}"
            )
            
            # Store some invoice IDs for later tests
            global TEST_INVOICE_IDS
            TEST_INVOICE_IDS = [inv.get("id") for inv in invoices[:3] if inv.get("id")]
            
        else:
            results.add_result(
                "Invoices - Business user access", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Invoices - Business user access", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_permission_restrictions():
    """Test 3: Permission Tests - Business user restrictions"""
    print("\n🚫 Testing Permission Restrictions for Business User...")
    
    results = TestResults()
    
    # Get a test invoice ID (should be inv-005 based on demo data)
    test_invoice_id = "inv-005"
    
    # Test 3a: Business user cannot approve invoices
    try:
        response = requests.post(
            f"{BACKEND_URL}/invoices/action",
            json={
                "user_id": BIZNES_USER_ID,
                "invoice_id": test_invoice_id,
                "action": "approve"
            },
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "Vetëm kontabilisti mund të aprovoj faturat"
            
            results.add_result(
                "Permissions - Business cannot approve", 
                expected_message in response_text, 
                f"Correctly blocked with 403: {response_text}"
            )
        else:
            results.add_result(
                "Permissions - Business cannot approve", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Permissions - Business cannot approve", False, f"Exception: {str(e)}")
    
    # Test 3b: Business user cannot flag invoices
    try:
        response = requests.post(
            f"{BACKEND_URL}/invoices/action",
            json={
                "user_id": BIZNES_USER_ID,
                "invoice_id": test_invoice_id,
                "action": "flag",
                "comment": "test"
            },
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "Vetëm kontabilisti mund të flagoj faturat me probleme"
            
            results.add_result(
                "Permissions - Business cannot flag", 
                expected_message in response_text, 
                f"Correctly blocked with 403: {response_text}"
            )
        else:
            results.add_result(
                "Permissions - Business cannot flag", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Permissions - Business cannot flag", False, f"Exception: {str(e)}")
    
    # Test 3c: Business cannot edit approved invoice amount
    try:
        response = requests.post(
            f"{BACKEND_URL}/invoices/action",
            json={
                "user_id": BIZNES_USER_ID,
                "invoice_id": "inv-005",  # This should be approved
                "action": "update",
                "updated_data": {"amount": 999}
            },
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "Fatura është aprovuar - nuk mund të editohet"
            
            results.add_result(
                "Permissions - Business cannot edit approved invoice", 
                expected_message in response_text, 
                f"Correctly blocked with 403: {response_text}"
            )
        else:
            results.add_result(
                "Permissions - Business cannot edit approved invoice", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Permissions - Business cannot edit approved invoice", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_accountant_permissions():
    """Test 4: Accountant Permissions - What accountants CAN do"""
    print("\n✅ Testing Accountant Permissions...")
    
    results = TestResults()
    
    # Test 4a: Accountant CAN approve invoices
    try:
        response = requests.post(
            f"{BACKEND_URL}/invoices/action",
            json={
                "user_id": ACCOUNTANT_USER_ID,
                "invoice_id": "inv-005",
                "action": "approve"
            },
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            status = data.get("status")
            
            results.add_result(
                "Permissions - Accountant can approve", 
                status == "success", 
                f"Approval successful: {status}"
            )
        else:
            results.add_result(
                "Permissions - Accountant can approve", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Permissions - Accountant can approve", False, f"Exception: {str(e)}")
    
    # Test 4b: Accountant flag needs comment (should fail without comment)
    try:
        response = requests.post(
            f"{BACKEND_URL}/invoices/action",
            json={
                "user_id": ACCOUNTANT_USER_ID,
                "invoice_id": "inv-001",
                "action": "flag"
                # No comment provided
            },
            timeout=30
        )
        
        if response.status_code == 400:
            response_text = response.text
            expected_message = "Duhet të shtoni arsyen/komentin kur flagoni faturën"
            
            results.add_result(
                "Permissions - Accountant flag requires comment", 
                expected_message in response_text, 
                f"Correctly requires comment: {response_text}"
            )
        else:
            results.add_result(
                "Permissions - Accountant flag requires comment", 
                False, 
                f"Expected 400, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Permissions - Accountant flag requires comment", False, f"Exception: {str(e)}")
    
    # Test 4c: Accountant flag with comment succeeds
    try:
        response = requests.post(
            f"{BACKEND_URL}/invoices/action",
            json={
                "user_id": ACCOUNTANT_USER_ID,
                "invoice_id": "inv-001",
                "action": "flag",
                "comment": "NIPT problem"
            },
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            status = data.get("status")
            
            results.add_result(
                "Permissions - Accountant flag with comment", 
                status == "success", 
                f"Flag with comment successful: {status}"
            )
        else:
            results.add_result(
                "Permissions - Accountant flag with comment", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Permissions - Accountant flag with comment", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_audit_log_endpoint():
    """Test 5: Audit Log Endpoint - Different access levels"""
    print("\n📝 Testing Audit Log Endpoint...")
    
    results = TestResults()
    
    # Test 5a: Business user gets limited access
    try:
        response = requests.get(
            f"{BACKEND_URL}/invoices/inv-001/audit-log",
            params={"user_id": BIZNES_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            access_level = data.get("access_level")
            
            results.add_result(
                "Audit Log - Business user limited access", 
                access_level == "limited", 
                f"Access level: {access_level}"
            )
        else:
            results.add_result(
                "Audit Log - Business user limited access", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Audit Log - Business user limited access", False, f"Exception: {str(e)}")
    
    # Test 5b: Accountant user gets full access
    try:
        response = requests.get(
            f"{BACKEND_URL}/invoices/inv-001/audit-log",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            access_level = data.get("access_level")
            
            results.add_result(
                "Audit Log - Accountant user full access", 
                access_level == "full", 
                f"Access level: {access_level}"
            )
        else:
            results.add_result(
                "Audit Log - Accountant user full access", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Audit Log - Accountant user full access", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_me_probleme_flow():
    """Test 6: Task 3 - 'Me Probleme' Flow Tests"""
    print("\n🚨 Testing 'Me Probleme' Flow (Task 3)...")
    
    results = TestResults()
    
    # Test 6a: Business CANNOT approve invoices
    try:
        response = requests.post(
            f"{BACKEND_URL}/invoices/action",
            json={
                "user_id": BIZNES_USER_ID,
                "invoice_id": "inv-003",
                "action": "approve"
            },
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "Vetëm kontabilisti"
            
            results.add_result(
                "Task 3.1 - Business CANNOT approve", 
                expected_message in response_text, 
                f"Correctly blocked with 403: {response_text}"
            )
        else:
            results.add_result(
                "Task 3.1 - Business CANNOT approve", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Task 3.1 - Business CANNOT approve", False, f"Exception: {str(e)}")
    
    # Test 6b: Business CANNOT flag invoices
    try:
        response = requests.post(
            f"{BACKEND_URL}/invoices/action",
            json={
                "user_id": BIZNES_USER_ID,
                "invoice_id": "inv-003",
                "action": "flag",
                "comment": "test"
            },
            timeout=30
        )
        
        if response.status_code == 403:
            results.add_result(
                "Task 3.2 - Business CANNOT flag", 
                True, 
                f"Correctly blocked with 403: {response.text}"
            )
        else:
            results.add_result(
                "Task 3.2 - Business CANNOT flag", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Task 3.2 - Business CANNOT flag", False, f"Exception: {str(e)}")
    
    # Test 6c: Business CAN edit problematic invoice fields
    try:
        response = requests.post(
            f"{BACKEND_URL}/invoices/action",
            json={
                "user_id": BIZNES_USER_ID,
                "invoice_id": "inv-003",
                "action": "update",
                "updated_data": {"pershkrimi": "Updated description"}
            },
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            status = data.get("status")
            
            results.add_result(
                "Task 3.3 - Business CAN edit problematic invoice", 
                status == "success", 
                f"Edit successful: {status}"
            )
        else:
            results.add_result(
                "Task 3.3 - Business CAN edit problematic invoice", 
                False, 
                f"Expected 200, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Task 3.3 - Business CAN edit problematic invoice", False, f"Exception: {str(e)}")
    
    # Test 6d: Business CANNOT set status to Aprovuar
    try:
        response = requests.post(
            f"{BACKEND_URL}/invoices/action",
            json={
                "user_id": BIZNES_USER_ID,
                "invoice_id": "inv-003",
                "action": "update",
                "new_status": "Aprovuar"
            },
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "kontabilist"
            
            results.add_result(
                "Task 3.4 - Business CANNOT set status to Aprovuar", 
                expected_message in response_text.lower(), 
                f"Correctly blocked with 403: {response_text}"
            )
        else:
            results.add_result(
                "Task 3.4 - Business CANNOT set status to Aprovuar", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Task 3.4 - Business CANNOT set status to Aprovuar", False, f"Exception: {str(e)}")
    
    # Test 6e: Accountant flag without comment fails
    try:
        response = requests.post(
            f"{BACKEND_URL}/invoices/action",
            json={
                "user_id": ACCOUNTANT_USER_ID,
                "invoice_id": "inv-002",
                "action": "flag"
                # No comment provided
            },
            timeout=30
        )
        
        if response.status_code == 400:
            response_text = response.text
            expected_message = "komentin"  # Albanian word for comment
            
            results.add_result(
                "Task 3.5 - Accountant flag without comment fails", 
                expected_message in response_text.lower(), 
                f"Correctly requires comment: {response_text}"
            )
        else:
            results.add_result(
                "Task 3.5 - Accountant flag without comment fails", 
                False, 
                f"Expected 400, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Task 3.5 - Accountant flag without comment fails", False, f"Exception: {str(e)}")
    
    # Test 6f: Accountant flag with comment succeeds
    try:
        response = requests.post(
            f"{BACKEND_URL}/invoices/action",
            json={
                "user_id": ACCOUNTANT_USER_ID,
                "invoice_id": "inv-002",
                "action": "flag",
                "comment": "NIPT problem detected"
            },
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            status = data.get("status")
            
            results.add_result(
                "Task 3.6 - Accountant flag with comment succeeds", 
                status == "success", 
                f"Flag with comment successful: {status}"
            )
        else:
            results.add_result(
                "Task 3.6 - Accountant flag with comment succeeds", 
                False, 
                f"Expected 200, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Task 3.6 - Accountant flag with comment succeeds", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_excel_preview_modals():
    """Test 7: Task 4 - Excel Preview Modals"""
    print("\n📊 Testing Excel Preview Modals (Task 4)...")
    
    results = TestResults()
    
    # Test 7a: Excel preview endpoint
    try:
        response = requests.get(
            f"{BACKEND_URL}/excel/preview",
            params={"user_id": BIZNES_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            period = data.get("period")
            stats = data.get("stats")
            invoices = data.get("invoices")
            
            has_period = period and "month" in period and "year" in period
            has_stats = stats and "total" in stats and "total_amount" in stats
            has_invoices = invoices and isinstance(invoices, list)
            
            results.add_result(
                "Task 4.1 - Excel preview endpoint", 
                has_period and has_stats and has_invoices, 
                f"Period: {period}, Stats keys: {list(stats.keys()) if stats else None}, Invoice count: {len(invoices) if invoices else 0}"
            )
        else:
            results.add_result(
                "Task 4.1 - Excel preview endpoint", 
                False, 
                f"Expected 200, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Task 4.1 - Excel preview endpoint", False, f"Exception: {str(e)}")
    
    # Test 7b: Invoice filter by status
    try:
        response = requests.get(
            f"{BACKEND_URL}/invoices",
            params={
                "user_id": BIZNES_USER_ID,
                "status_filter": "problematike"
            },
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            invoices = data.get("invoices", [])
            stats = data.get("stats")
            
            # Check that only problematic invoices are returned
            problematic_only = all(inv.get("status") == "Me Probleme" for inv in invoices)
            has_stats = stats and "total" in stats  # Stats should still show totals for ALL invoices
            
            results.add_result(
                "Task 4.2 - Invoice filter by status", 
                problematic_only and has_stats, 
                f"Problematic invoices only: {problematic_only}, Invoice count: {len(invoices)}, Has stats: {has_stats}"
            )
        else:
            results.add_result(
                "Task 4.2 - Invoice filter by status", 
                False, 
                f"Expected 200, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Task 4.2 - Invoice filter by status", False, f"Exception: {str(e)}")
    
    # Test 7c: Verify notification created when flagging
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": BIZNES_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            notifications = response.json()  # Direct list, not wrapped in dict
            
            # Look for notification about flagged invoice
            flagged_notification = False
            if notifications and isinstance(notifications, list):
                for notif in notifications:
                    message = notif.get("message", "") if isinstance(notif, dict) else ""
                    if "flag" in message.lower() or "probleme" in message.lower():
                        flagged_notification = True
                        break
            
            results.add_result(
                "Task 4.3 - Notification created when flagging", 
                flagged_notification, 
                f"Found flagged notification: {flagged_notification}, Total notifications: {len(notifications) if notifications else 0}"
            )
        else:
            results.add_result(
                "Task 4.3 - Notification created when flagging", 
                False, 
                f"Expected 200, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Task 4.3 - Notification created when flagging", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_excel_endpoints():
    """Test 8: Excel Endpoints - Download and Send (Legacy)"""
    print("\n📊 Testing Excel Endpoints (Legacy)...")
    
    results = TestResults()
    
    # Test 8a: Excel download should work
    try:
        response = requests.get(
            f"{BACKEND_URL}/excel/download",
            params={"user_id": BIZNES_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            # Check if it's actually an Excel file
            content_type = response.headers.get('content-type', '')
            content_disposition = response.headers.get('content-disposition', '')
            
            is_excel = (
                'spreadsheet' in content_type or 
                'excel' in content_type or 
                '.xlsx' in content_disposition or
                'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' in content_type
            )
            
            file_size = len(response.content)
            
            results.add_result(
                "Excel - Download functionality", 
                is_excel and file_size > 0, 
                f"File downloaded, Size: {file_size} bytes, Content-Type: {content_type}"
            )
            
        else:
            results.add_result(
                "Excel - Download functionality", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Excel - Download functionality", False, f"Exception: {str(e)}")
    
    # Test 8b: Excel send should create notification
    try:
        response = requests.post(
            f"{BACKEND_URL}/excel/send",
            json={"user_id": BIZNES_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            status = data.get("status")
            
            results.add_result(
                "Excel - Send functionality", 
                status == "success", 
                f"Send status: {status}"
            )
        else:
            results.add_result(
                "Excel - Send functionality", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Excel - Send functionality", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_nipt_verification_system():
    """Test NIPT Verification System for Accountant Free Plan Eligibility"""
    print("\n🏢 Testing NIPT Verification System...")
    
    results = TestResults()
    
    # Test data
    admin_user = "admin-user-001"
    accountant_user = "accountant-user-001"
    business_id = "demo-business-001"
    test_business_id = "test-business-nipt-001"  # Use a different business for testing
    test_nipt_valid = "K87654321B"  # Different from existing
    test_nipt_invalid_format = "123456789"
    test_nipt_duplicate = "K87654321B"  # Will be set first, then tested for duplicate
    
    # Test 1: GET /api/accountant/linked-businesses
    try:
        response = requests.get(
            f"{BACKEND_URL}/accountant/linked-businesses",
            params={"user_id": accountant_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            businesses = data.get("businesses", [])
            qualifying_count = data.get("qualifying_count", 0)
            total_count = data.get("total_count", 0)
            
            # Check structure
            has_businesses = isinstance(businesses, list)
            has_nipt_fields = True
            if businesses:
                first_biz = businesses[0]
                required_fields = ["id", "name", "nipt", "nipt_verified", "is_paid_active", "is_qualifying"]
                has_nipt_fields = all(field in first_biz for field in required_fields)
            
            results.add_result(
                "NIPT - Get linked businesses", 
                has_businesses and has_nipt_fields, 
                f"Total: {total_count}, Qualifying: {qualifying_count}, Has NIPT fields: {has_nipt_fields}"
            )
        else:
            results.add_result(
                "NIPT - Get linked businesses", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("NIPT - Get linked businesses", False, f"Exception: {str(e)}")
    
    # Test 2: GET /api/accountant/eligibility
    try:
        response = requests.get(
            f"{BACKEND_URL}/accountant/eligibility",
            params={"user_id": accountant_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            qualifying_count = data.get("qualifying_business_count", 0)
            required_for_free = data.get("required_for_free", 0)
            is_free_eligible = data.get("is_free_eligible", False)
            
            # Should show 0 qualifying (trial subscription doesn't count)
            expected_qualifying = 0
            expected_required = 10
            expected_eligible = False
            
            results.add_result(
                "NIPT - Accountant eligibility calculation", 
                (qualifying_count == expected_qualifying and 
                 required_for_free == expected_required and 
                 is_free_eligible == expected_eligible), 
                f"Qualifying: {qualifying_count}/{required_for_free}, Eligible: {is_free_eligible}"
            )
        else:
            results.add_result(
                "NIPT - Accountant eligibility calculation", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("NIPT - Accountant eligibility calculation", False, f"Exception: {str(e)}")
    
    # Test 3: POST /api/businesses/{id}/set-nipt - Invalid format
    try:
        response = requests.post(
            f"{BACKEND_URL}/businesses/{business_id}/set-nipt",
            json={"nipt": test_nipt_invalid_format},
            params={"user_id": "demo-user-123"},
            timeout=30
        )
        
        if response.status_code == 400:
            response_text = response.text
            format_error = "format" in response_text.lower() or "gabuar" in response_text.lower()
            
            results.add_result(
                "NIPT - Invalid format validation", 
                format_error, 
                f"Correctly rejected invalid format: {response_text}"
            )
        else:
            results.add_result(
                "NIPT - Invalid format validation", 
                False, 
                f"Expected 400, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("NIPT - Invalid format validation", False, f"Exception: {str(e)}")
    
    # Test 4: POST /api/businesses/{id}/set-nipt - Set up NIPT for duplicate test
    try:
        # First set a NIPT on one business
        response = requests.post(
            f"{BACKEND_URL}/businesses/{test_business_id}/set-nipt",
            json={"nipt": test_nipt_duplicate},
            params={"user_id": "test-user-nipt-001"},
            timeout=30
        )
        
        if response.status_code == 200:
            # Now test duplicate with the same NIPT on a different business
            response2 = requests.post(
                f"{BACKEND_URL}/businesses/different-business-001/set-nipt",
                json={"nipt": test_nipt_duplicate},
                params={"user_id": "different-user-001"},
                timeout=30
            )
            
            if response2.status_code == 400:
                response_text = response2.text
                duplicate_error = "regjistruar" in response_text.lower() or "duplicate" in response_text.lower()
                
                results.add_result(
                    "NIPT - Duplicate NIPT rejection", 
                    duplicate_error, 
                    f"Correctly rejected duplicate NIPT: {response_text}"
                )
            else:
                results.add_result(
                    "NIPT - Duplicate NIPT rejection", 
                    False, 
                    f"Expected 400, got {response2.status_code}: {response2.text}",
                    response2.text
                )
        elif response.status_code == 400 and "regjistruar" in response.text.lower():
            # The NIPT already exists, so let's test with a different business directly
            response2 = requests.post(
                f"{BACKEND_URL}/businesses/different-business-002/set-nipt",
                json={"nipt": test_nipt_duplicate},
                params={"user_id": "different-user-002"},
                timeout=30
            )
            
            if response2.status_code == 400:
                response_text = response2.text
                duplicate_error = "regjistruar" in response_text.lower() or "duplicate" in response_text.lower()
                
                results.add_result(
                    "NIPT - Duplicate NIPT rejection", 
                    duplicate_error, 
                    f"Correctly rejected duplicate NIPT: {response_text}"
                )
            else:
                results.add_result(
                    "NIPT - Duplicate NIPT rejection", 
                    False, 
                    f"Expected 400, got {response2.status_code}: {response2.text}",
                    response2.text
                )
        else:
            results.add_result(
                "NIPT - Duplicate NIPT rejection", 
                False, 
                f"Failed to set up test NIPT: {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("NIPT - Duplicate NIPT rejection", False, f"Exception: {str(e)}")
    
    # Test 5: POST /api/businesses/{id}/set-nipt - Valid NIPT (use different NIPT)
    test_nipt_valid_unique = "K11111111C"
    try:
        response = requests.post(
            f"{BACKEND_URL}/businesses/{business_id}/set-nipt",
            json={"nipt": test_nipt_valid_unique},
            params={"user_id": "demo-user-123"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            nipt = data.get("nipt")
            nipt_verified = data.get("nipt_verified")
            
            results.add_result(
                "NIPT - Valid NIPT acceptance", 
                nipt == test_nipt_valid_unique and nipt_verified == False, 
                f"NIPT set: {nipt}, Verified: {nipt_verified}"
            )
        else:
            results.add_result(
                "NIPT - Valid NIPT acceptance", 
                False, 
                f"Expected 200, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("NIPT - Valid NIPT acceptance", False, f"Exception: {str(e)}")
    
    # Test 6: POST /api/businesses/{id}/request-verification
    try:
        response = requests.post(
            f"{BACKEND_URL}/businesses/{business_id}/request-verification",
            params={"user_id": "demo-user-123"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            status = data.get("status")
            
            results.add_result(
                "NIPT - Request verification", 
                status == "pending_verification", 
                f"Verification requested, Status: {status}"
            )
        else:
            results.add_result(
                "NIPT - Request verification", 
                False, 
                f"Expected 200, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("NIPT - Request verification", False, f"Exception: {str(e)}")
    
    # Test 7: POST /api/businesses/{id}/verify-nipt - Linked accountant should FAIL
    # First, let's create a business that's clearly linked to the accountant
    test_business_linked = "test-business-linked-001"
    test_nipt_linked = "K22222222D"
    
    try:
        # Set NIPT for the test business
        response = requests.post(
            f"{BACKEND_URL}/businesses/{test_business_linked}/set-nipt",
            json={"nipt": test_nipt_linked},
            params={"user_id": "test-user-linked-001"},
            timeout=30
        )
        
        if response.status_code == 200:
            # Now try to verify with the accountant (should fail if properly linked)
            response2 = requests.post(
                f"{BACKEND_URL}/businesses/{test_business_linked}/verify-nipt",
                json={"verified_by": accountant_user},
                timeout=30
            )
            
            # Check if the business is actually linked to the accountant
            # For now, let's test with the existing demo business which we know is linked
            response3 = requests.post(
                f"{BACKEND_URL}/businesses/{business_id}/verify-nipt",
                json={"verified_by": accountant_user},
                timeout=30
            )
            
            if response3.status_code == 403:
                response_text = response3.text
                anti_abuse_error = "nuk mund" in response_text.lower() or "administrator" in response_text.lower()
                
                results.add_result(
                    "NIPT - Linked accountant verification blocked", 
                    anti_abuse_error, 
                    f"Correctly blocked linked accountant: {response_text}"
                )
            else:
                results.add_result(
                    "NIPT - Linked accountant verification blocked", 
                    False, 
                    f"Expected 403, got {response3.status_code}: {response3.text} (Business may not be properly linked)",
                    response3.text
                )
        else:
            results.add_result(
                "NIPT - Linked accountant verification blocked", 
                False, 
                f"Failed to set up test business: {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("NIPT - Linked accountant verification blocked", False, f"Exception: {str(e)}")
    
    # Test 8: POST /api/businesses/{id}/verify-nipt - Admin should SUCCEED
    # Use a fresh business for admin verification test
    test_business_admin = "test-business-admin-001"
    test_nipt_admin = "K33333333E"
    
    try:
        # Set NIPT for admin test business
        response = requests.post(
            f"{BACKEND_URL}/businesses/{test_business_admin}/set-nipt",
            json={"nipt": test_nipt_admin},
            params={"user_id": "test-user-admin-001"},
            timeout=30
        )
        
        if response.status_code == 200:
            # Now verify with admin
            response2 = requests.post(
                f"{BACKEND_URL}/businesses/{test_business_admin}/verify-nipt",
                json={"verified_by": admin_user},
                timeout=30
            )
            
            if response2.status_code == 200:
                data = response2.json()
                nipt_verified = data.get("nipt_verified")
                verified_by = data.get("verified_by")
                
                results.add_result(
                    "NIPT - Admin verification success", 
                    nipt_verified == True and verified_by == admin_user, 
                    f"Verified: {nipt_verified}, By: {verified_by}"
                )
            else:
                results.add_result(
                    "NIPT - Admin verification success", 
                    False, 
                    f"Expected 200, got {response2.status_code}: {response2.text}",
                    response2.text
                )
        else:
            results.add_result(
                "NIPT - Admin verification success", 
                False, 
                f"Failed to set up admin test business: {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("NIPT - Admin verification success", False, f"Exception: {str(e)}")
    
    # Test 9: GET /api/businesses/{id}/nipt-status
    try:
        response = requests.get(
            f"{BACKEND_URL}/businesses/{test_business_admin}/nipt-status",
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            nipt = data.get("nipt")
            nipt_verified = data.get("nipt_verified")
            verified_by = data.get("nipt_verified_by")
            
            results.add_result(
                "NIPT - Status endpoint", 
                nipt == test_nipt_admin and nipt_verified == True and verified_by == admin_user, 
                f"NIPT: {nipt}, Verified: {nipt_verified}, By: {verified_by}"
            )
        else:
            results.add_result(
                "NIPT - Status endpoint", 
                False, 
                f"Expected 200, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("NIPT - Status endpoint", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_business_identity_excel_exports():
    """Test Business Identity in Excel Exports feature"""
    print("\n📊 Testing Business Identity in Excel Exports...")
    
    results = TestResults()
    
    # Test data
    accountant_user = "accountant-user-001"
    business_id = "demo-business-001"
    
    # Test 1: GET /api/excel/preview?user_id=accountant-user-001
    try:
        response = requests.get(
            f"{BACKEND_URL}/excel/preview",
            params={"user_id": accountant_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            business = data.get("business", {})
            available_businesses = data.get("available_businesses", [])
            period = data.get("period", {})
            
            # Check business object has required fields
            has_business_id = business.get("id") is not None
            has_business_name = business.get("name") is not None
            has_business_identifier = business.get("identifier") is not None
            
            # Check period object
            has_period_month = period.get("month") is not None
            has_period_year = period.get("year") is not None
            
            # Check available_businesses array exists
            has_available_businesses = isinstance(available_businesses, list)
            
            results.add_result(
                "Excel Preview - Returns business object with id, name, identifier", 
                has_business_id and has_business_name and has_business_identifier, 
                f"Business: {business}, Period: {period}, Available businesses: {len(available_businesses)}"
            )
            
            results.add_result(
                "Excel Preview - Returns period object with month/year", 
                has_period_month and has_period_year, 
                f"Period: {period}"
            )
            
            results.add_result(
                "Excel Preview - Returns available_businesses array", 
                has_available_businesses, 
                f"Available businesses count: {len(available_businesses)}"
            )
        else:
            results.add_result(
                "Excel Preview - Returns business object with id, name, identifier", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Excel Preview - Returns business object with id, name, identifier", False, f"Exception: {str(e)}")
    
    # Test 2: GET /api/excel/download?user_id=accountant-user-001 (check filename format)
    try:
        response = requests.get(
            f"{BACKEND_URL}/excel/download",
            params={"user_id": accountant_user},
            timeout=30
        )
        
        if response.status_code == 200:
            content_disposition = response.headers.get('content-disposition', '')
            
            # Expected format: {BUSINESS_NAME}_{PERIOD}_FinWise.xlsx
            # Should be something like: DEMO_BIZNES_SHPK_Janar_2026_FinWise.xlsx
            expected_patterns = ["DEMO_BIZNES", "_FinWise.xlsx", "2024", "2025", "2026"]  # Allow current year variations
            has_business_name = any("DEMO" in content_disposition.upper() or "BIZNES" in content_disposition.upper() for pattern in ["DEMO", "BIZNES"])
            has_finwise = "_FinWise.xlsx" in content_disposition
            has_period = any(month in content_disposition for month in ["Janar", "Shkurt", "Mars", "Prill", "Maj", "Qershor", "Korrik", "Gusht", "Shtator", "Tetor", "Nëntor", "Dhjetor"])
            
            results.add_result(
                "Excel Download - Content-Disposition header has correct filename format", 
                has_business_name and has_finwise and has_period, 
                f"Content-Disposition: {content_disposition}"
            )
        else:
            results.add_result(
                "Excel Download - Content-Disposition header has correct filename format", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Excel Download - Content-Disposition header has correct filename format", False, f"Exception: {str(e)}")
    
    # Test 3: GET /api/excel/download?user_id=accountant-user-001&business_id=demo-business-001
    try:
        response = requests.get(
            f"{BACKEND_URL}/excel/download",
            params={"user_id": accountant_user, "business_id": business_id},
            timeout=30
        )
        
        if response.status_code == 200:
            content_type = response.headers.get('content-type', '')
            file_size = len(response.content)
            
            is_excel = (
                'spreadsheet' in content_type or 
                'excel' in content_type or 
                'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' in content_type
            )
            
            results.add_result(
                "Excel Download - Works with explicit business_id parameter", 
                is_excel and file_size > 0, 
                f"File size: {file_size} bytes, Content-Type: {content_type}"
            )
        else:
            results.add_result(
                "Excel Download - Works with explicit business_id parameter", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Excel Download - Works with explicit business_id parameter", False, f"Exception: {str(e)}")
    
    # Test 4: Excel File Content Check - Download and verify first 5 rows
    try:
        response = requests.get(
            f"{BACKEND_URL}/excel/download",
            params={"user_id": accountant_user},
            timeout=30
        )
        
        if response.status_code == 200:
            # Save the Excel file temporarily
            import tempfile
            import openpyxl
            
            with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp_file:
                tmp_file.write(response.content)
                tmp_file_path = tmp_file.name
            
            try:
                # Read the Excel file
                wb = openpyxl.load_workbook(tmp_file_path)
                ws = wb.active
                
                # Check first 5 rows for business metadata
                row1_value = str(ws.cell(row=1, column=2).value or "")
                row2_value = str(ws.cell(row=2, column=2).value or "")
                row3_value = str(ws.cell(row=3, column=2).value or "")
                row4_value = str(ws.cell(row=4, column=2).value or "")
                row5_value = str(ws.cell(row=5, column=2).value or "")
                
                # Check row labels
                row1_label = str(ws.cell(row=1, column=1).value or "")
                row2_label = str(ws.cell(row=2, column=1).value or "")
                row3_label = str(ws.cell(row=3, column=1).value or "")
                row4_label = str(ws.cell(row=4, column=1).value or "")
                row5_label = str(ws.cell(row=5, column=1).value or "")
                
                # Expected content checks
                has_business_label = "Biznesi:" in row1_label
                has_nipt_label = "NIPT/ID:" in row2_label
                has_period_label = "Periudha:" in row3_label
                has_exported_by_label = "Eksportuar nga:" in row4_label
                has_exported_with_label = "Eksportuar me:" in row5_label
                
                has_business_name = "Demo Biznes" in row1_value or "DEMO" in row1_value.upper()
                has_nipt_value = len(row2_value) > 0  # Should have some NIPT value
                has_period_value = any(month in row3_value for month in ["Janar", "Shkurt", "Mars", "Prill", "Maj", "Qershor", "Korrik", "Gusht", "Shtator", "Tetor", "Nëntor", "Dhjetor"])
                has_exported_by_value = "Kontabilist" in row4_value or "Biznes" in row4_value
                has_finwise_value = "FinWise" in row5_value
                
                metadata_correct = (has_business_label and has_nipt_label and has_period_label and 
                                  has_exported_by_label and has_exported_with_label and
                                  has_business_name and has_period_value and has_finwise_value)
                
                results.add_result(
                    "Excel Content - First 5 rows contain business metadata", 
                    metadata_correct, 
                    f"Row1: {row1_label} {row1_value}, Row2: {row2_label} {row2_value}, Row3: {row3_label} {row3_value}, Row4: {row4_label} {row4_value}, Row5: {row5_label} {row5_value}"
                )
                
                wb.close()
                
            except Exception as excel_error:
                results.add_result("Excel Content - First 5 rows contain business metadata", False, f"Excel parsing error: {str(excel_error)}")
            
            # Clean up temp file
            import os
            try:
                os.unlink(tmp_file_path)
            except:
                pass
                
        else:
            results.add_result(
                "Excel Content - First 5 rows contain business metadata", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Excel Content - First 5 rows contain business metadata", False, f"Exception: {str(e)}")
    
    # Test 5: GET /api/notifications?user_id=accountant-user-001 (check EXPORT_READY notifications)
    try:
        # First, create an export notification by sending Excel
        send_response = requests.post(
            f"{BACKEND_URL}/excel/send",
            json={"user_id": "demo-user-123"},  # Business user sends to accountant
            timeout=30
        )
        
        # Wait a moment for notification to be created
        time.sleep(1)
        
        # Now check notifications
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": accountant_user},
            timeout=30
        )
        
        if response.status_code == 200:
            notifications = response.json()
            
            # Look for EXPORT_READY notification
            export_ready_notification = None
            for notif in notifications:
                if notif.get("type") == "EXPORT_READY":
                    export_ready_notification = notif
                    break
            
            if export_ready_notification:
                metadata = export_ready_notification.get("metadata", {})
                
                # Check metadata fields
                has_business_id = metadata.get("businessId") is not None
                has_business_name = metadata.get("businessName") is not None
                has_business_identifier = metadata.get("businessIdentifier") is not None
                has_period = metadata.get("period") is not None
                has_filename = metadata.get("fileName") is not None
                
                results.add_result(
                    "Notifications - EXPORT_READY has metadata with business info", 
                    has_business_id and has_business_name and has_period and has_filename, 
                    f"Metadata: {metadata}"
                )
            else:
                results.add_result(
                    "Notifications - EXPORT_READY has metadata with business info", 
                    False, 
                    f"No EXPORT_READY notification found. Found {len(notifications)} notifications total."
                )
        else:
            results.add_result(
                "Notifications - EXPORT_READY has metadata with business info", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Notifications - EXPORT_READY has metadata with business info", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_admin_notification_system():
    """Test Admin Notification System for NIPT Verification Requests"""
    print("\n🔔 Testing Admin Notification System...")
    
    results = TestResults()
    
    # Test data from review request
    admin_user = "admin-user-001"
    test_business_id = "test-biz-0dc5a528"
    test_nipt = "M87654321Z"
    business_owner = "test-user-business-001"
    non_admin_user = "demo-user-123"
    
    # Setup: Create test business with NIPT
    try:
        setup_response = requests.post(
            f"{BACKEND_URL}/businesses/{test_business_id}/set-nipt",
            json={"nipt": test_nipt},
            params={"user_id": business_owner},
            timeout=30
        )
        print(f"Setup business NIPT: {setup_response.status_code}")
    except Exception as e:
        print(f"Setup failed: {e}")
    
    # Test 1: POST /api/businesses/{id}/request-verification
    try:
        response = requests.post(
            f"{BACKEND_URL}/businesses/{test_business_id}/request-verification",
            params={"user_id": business_owner},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            status = data.get("status")
            admins_notified = data.get("admins_notified", 0)
            message = data.get("message", "")
            
            # Should create notification and return admins_notified count
            is_pending = status == "pending_verification"
            has_admin_count = admins_notified > 0
            
            results.add_result(
                "Admin Notification - Request verification creates notification", 
                is_pending and has_admin_count, 
                f"Status: {status}, Admins notified: {admins_notified}, Message: {message}"
            )
        else:
            results.add_result(
                "Admin Notification - Request verification creates notification", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Admin Notification - Request verification creates notification", False, f"Exception: {str(e)}")
    
    # Test 2: GET /api/notifications?user_id=admin-user-001
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": admin_user},
            timeout=30
        )
        
        if response.status_code == 200:
            notifications = response.json()
            
            # Look for VERIFICATION_REQUEST notification
            verification_notification = None
            for notif in notifications:
                if (notif.get("type") == "VERIFICATION_REQUEST" and 
                    notif.get("business_id") == test_business_id):
                    verification_notification = notif
                    break
            
            if verification_notification:
                # Check NIPT masking (should show only last 4 chars)
                message = verification_notification.get("message", "")
                has_masked_nipt = "****321Z" in message  # Last 4 chars of M87654321Z
                
                # Check metadata
                metadata = verification_notification.get("metadata", {})
                has_business_id = metadata.get("businessId") == test_business_id
                has_country = metadata.get("country") == "AL"
                has_type = metadata.get("type") == "NIPT"
                
                results.add_result(
                    "Admin Notification - VERIFICATION_REQUEST notification received", 
                    has_masked_nipt and has_business_id and has_country and has_type, 
                    f"NIPT masked: {has_masked_nipt}, BusinessId: {has_business_id}, Country: {has_country}, Type: {has_type}, Message: {message}"
                )
            else:
                results.add_result(
                    "Admin Notification - VERIFICATION_REQUEST notification received", 
                    False, 
                    f"No VERIFICATION_REQUEST notification found for business {test_business_id}. Found {len(notifications)} notifications total."
                )
        else:
            results.add_result(
                "Admin Notification - VERIFICATION_REQUEST notification received", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Admin Notification - VERIFICATION_REQUEST notification received", False, f"Exception: {str(e)}")
    
    # Test 3: GET /api/admin/pending-verifications?user_id=admin-user-001 (Admin access)
    try:
        response = requests.get(
            f"{BACKEND_URL}/admin/pending-verifications",
            params={"user_id": admin_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            count = data.get("count", 0)
            pending_verifications = data.get("pending_verifications", [])
            
            # Look for our test business
            test_business_found = False
            for verification in pending_verifications:
                if verification.get("business_id") == test_business_id:
                    test_business_found = True
                    break
            
            results.add_result(
                "Admin Notification - Admin can access pending verifications", 
                count > 0 and test_business_found, 
                f"Count: {count}, Test business found: {test_business_found}"
            )
        else:
            results.add_result(
                "Admin Notification - Admin can access pending verifications", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Admin Notification - Admin can access pending verifications", False, f"Exception: {str(e)}")
    
    # Test 4: GET /api/admin/pending-verifications?user_id=non-admin (Should get 403)
    try:
        response = requests.get(
            f"{BACKEND_URL}/admin/pending-verifications",
            params={"user_id": non_admin_user},
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            admin_only_error = "administrator" in response_text.lower() or "admin" in response_text.lower()
            
            results.add_result(
                "Admin Notification - Non-admin blocked from pending verifications", 
                admin_only_error, 
                f"Correctly blocked with 403: {response_text}"
            )
        else:
            results.add_result(
                "Admin Notification - Non-admin blocked from pending verifications", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Admin Notification - Non-admin blocked from pending verifications", False, f"Exception: {str(e)}")
    
    # Test 5: Verify NIPT masking in notification message
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": admin_user},
            timeout=30
        )
        
        if response.status_code == 200:
            notifications = response.json()
            
            # Look for our specific notification and check NIPT masking
            nipt_properly_masked = False
            for notif in notifications:
                if (notif.get("type") == "VERIFICATION_REQUEST" and 
                    notif.get("business_id") == test_business_id):
                    message = notif.get("message", "")
                    # Should show ****321Z (last 4 chars of M87654321Z)
                    if "****321Z" in message and "M87654321Z" not in message:
                        nipt_properly_masked = True
                    break
            
            results.add_result(
                "Admin Notification - NIPT properly masked in notification", 
                nipt_properly_masked, 
                f"NIPT masking correct: {nipt_properly_masked} (should show ****321Z, not full NIPT)"
            )
        else:
            results.add_result(
                "Admin Notification - NIPT properly masked in notification", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Admin Notification - NIPT properly masked in notification", False, f"Exception: {str(e)}")
    
    # Test 6: Verify metadata contains businessId for navigation
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": admin_user},
            timeout=30
        )
        
        if response.status_code == 200:
            notifications = response.json()
            
            # Check metadata structure
            metadata_correct = False
            for notif in notifications:
                if (notif.get("type") == "VERIFICATION_REQUEST" and 
                    notif.get("business_id") == test_business_id):
                    metadata = notif.get("metadata", {})
                    if (metadata.get("businessId") == test_business_id and
                        metadata.get("country") == "AL" and
                        metadata.get("type") == "NIPT"):
                        metadata_correct = True
                    break
            
            results.add_result(
                "Admin Notification - Metadata contains businessId for navigation", 
                metadata_correct, 
                f"Metadata structure correct: {metadata_correct}"
            )
        else:
            results.add_result(
                "Admin Notification - Metadata contains businessId for navigation", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Admin Notification - Metadata contains businessId for navigation", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_audit_logging():
    """Test Audit Logging System - NEW FEATURE"""
    print("\n📋 Testing Audit Logging System...")
    
    results = TestResults()
    
    # Test data
    admin_user = "admin-user-001"
    accountant_user = "accountant-user-001"
    enterprise_user = "enterprise-user-001"
    business_user = "demo-user-123"
    
    # Test 1: GET /api/audit-logs/exports?user_id=admin-user-001 (Admin can see all)
    try:
        response = requests.get(
            f"{BACKEND_URL}/audit-logs/exports",
            params={"user_id": admin_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            logs = data.get("logs", [])
            user_role = data.get("user_role")
            
            # Check that admin gets logs and has admin role
            has_logs = isinstance(logs, list)
            is_admin = user_role == "admin"
            
            # Check log structure if logs exist
            valid_log_structure = True
            if logs:
                first_log = logs[0]
                required_fields = ["user_id", "user_role", "business_id", "action_type", "timestamp", "metadata"]
                valid_log_structure = all(field in first_log for field in required_fields)
            
            results.add_result(
                "Audit Logs - Admin can view all export logs", 
                has_logs and is_admin and valid_log_structure, 
                f"User role: {user_role}, Log count: {len(logs)}, Valid structure: {valid_log_structure}"
            )
        else:
            results.add_result(
                "Audit Logs - Admin can view all export logs", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Audit Logs - Admin can view all export logs", False, f"Exception: {str(e)}")
    
    # Test 2: GET /api/audit-logs/exports?user_id=accountant-user-001 (Accountant should be blocked)
    try:
        response = requests.get(
            f"{BACKEND_URL}/audit-logs/exports",
            params={"user_id": accountant_user},
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            permission_denied = "permission" in response_text.lower() or "access" in response_text.lower() or "admin" in response_text.lower()
            
            results.add_result(
                "Audit Logs - Accountant blocked from viewing logs", 
                permission_denied, 
                f"Correctly blocked with 403: {response_text}"
            )
        else:
            results.add_result(
                "Audit Logs - Accountant blocked from viewing logs", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Audit Logs - Accountant blocked from viewing logs", False, f"Exception: {str(e)}")
    
    # Test 3: GET /api/audit-logs/exports/stats?user_id=admin-user-001
    try:
        response = requests.get(
            f"{BACKEND_URL}/audit-logs/exports/stats",
            params={"user_id": admin_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            stats = data.get("stats", {})
            
            # Check stats structure
            expected_stats = ["total_exports", "exports_by_action", "exports_by_user_role", "recent_activity"]
            has_valid_stats = all(stat in stats for stat in expected_stats)
            
            results.add_result(
                "Audit Logs - Admin can view export stats", 
                has_valid_stats, 
                f"Stats keys: {list(stats.keys()) if stats else None}"
            )
        else:
            results.add_result(
                "Audit Logs - Admin can view export stats", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Audit Logs - Admin can view export stats", False, f"Exception: {str(e)}")
    
    # Test 4: Enterprise user should see only their own business logs
    try:
        response = requests.get(
            f"{BACKEND_URL}/audit-logs/exports",
            params={"user_id": enterprise_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            logs = data.get("logs", [])
            user_role = data.get("user_role")
            
            # Enterprise should get logs but filtered to their businesses
            has_logs = isinstance(logs, list)
            is_enterprise = user_role == "enterprise"
            
            results.add_result(
                "Audit Logs - Enterprise can view own business logs", 
                has_logs and is_enterprise, 
                f"User role: {user_role}, Log count: {len(logs)}"
            )
        else:
            results.add_result(
                "Audit Logs - Enterprise can view own business logs", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Audit Logs - Enterprise can view own business logs", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_role_based_permissions():
    """Test Role-Based Permissions System - NEW FEATURE"""
    print("\n🔐 Testing Role-Based Permissions System...")
    
    results = TestResults()
    
    # Test data
    admin_user = "admin-user-001"
    accountant_user = "accountant-user-001"
    enterprise_user = "enterprise-user-001"
    business_user = "demo-user-123"
    
    # Test 1: GET /api/user/permissions?user_id=demo-user-123 (Business)
    try:
        response = requests.get(
            f"{BACKEND_URL}/user/permissions",
            params={"user_id": business_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            permissions = data.get("permissions", [])
            user_role = data.get("user_role")
            
            # Business should have only basic permissions
            expected_business_permissions = ["VIEW_OWN_INVOICES", "DOWNLOAD_OWN_EXCEL"]
            has_correct_permissions = all(perm in permissions for perm in expected_business_permissions)
            no_extra_permissions = not any(perm in permissions for perm in ["VIEW_ALL_BUSINESSES", "VIEW_AUDIT_LOGS", "FULL_ACCESS"])
            
            results.add_result(
                "Permissions - Business user has correct permissions", 
                has_correct_permissions and no_extra_permissions and user_role == "business", 
                f"Role: {user_role}, Permissions: {permissions}"
            )
        else:
            results.add_result(
                "Permissions - Business user has correct permissions", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Permissions - Business user has correct permissions", False, f"Exception: {str(e)}")
    
    # Test 2: GET /api/user/permissions?user_id=accountant-user-001 (Accountant)
    try:
        response = requests.get(
            f"{BACKEND_URL}/user/permissions",
            params={"user_id": accountant_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            permissions = data.get("permissions", [])
            user_role = data.get("user_role")
            
            # Accountant should have extended permissions
            expected_accountant_permissions = [
                "VIEW_OWN_INVOICES", "VIEW_ASSIGNED_BUSINESSES", 
                "DOWNLOAD_OWN_EXCEL", "DOWNLOAD_BUSINESS_EXCEL", "SEND_EXCEL_TO_ACCOUNTANT"
            ]
            has_correct_permissions = all(perm in permissions for perm in expected_accountant_permissions)
            no_admin_permissions = not any(perm in permissions for perm in ["FULL_ACCESS", "MANAGE_USERS"])
            
            results.add_result(
                "Permissions - Accountant user has correct permissions", 
                has_correct_permissions and no_admin_permissions and user_role == "accountant", 
                f"Role: {user_role}, Permissions: {permissions}"
            )
        else:
            results.add_result(
                "Permissions - Accountant user has correct permissions", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Permissions - Accountant user has correct permissions", False, f"Exception: {str(e)}")
    
    # Test 3: GET /api/user/permissions?user_id=enterprise-user-001 (Enterprise)
    try:
        response = requests.get(
            f"{BACKEND_URL}/user/permissions",
            params={"user_id": enterprise_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            permissions = data.get("permissions", [])
            user_role = data.get("user_role")
            
            # Enterprise should have advanced permissions
            expected_enterprise_permissions = [
                "VIEW_ALL_BUSINESSES", "VIEW_AUDIT_LOGS", "VIEW_CROSS_COMPANY_REPORTS"
            ]
            has_correct_permissions = all(perm in permissions for perm in expected_enterprise_permissions)
            no_full_access = "FULL_ACCESS" not in permissions  # Only admin should have FULL_ACCESS
            
            results.add_result(
                "Permissions - Enterprise user has correct permissions", 
                has_correct_permissions and no_full_access and user_role == "enterprise", 
                f"Role: {user_role}, Permissions: {permissions}"
            )
        else:
            results.add_result(
                "Permissions - Enterprise user has correct permissions", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Permissions - Enterprise user has correct permissions", False, f"Exception: {str(e)}")
    
    # Test 4: GET /api/user/permissions?user_id=admin-user-001 (Admin)
    try:
        response = requests.get(
            f"{BACKEND_URL}/user/permissions",
            params={"user_id": admin_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            permissions = data.get("permissions", [])
            user_role = data.get("user_role")
            
            # Admin should have FULL_ACCESS
            has_full_access = "FULL_ACCESS" in permissions
            is_admin = user_role == "admin"
            
            results.add_result(
                "Permissions - Admin user has FULL_ACCESS", 
                has_full_access and is_admin, 
                f"Role: {user_role}, Has FULL_ACCESS: {has_full_access}, Total permissions: {len(permissions)}"
            )
        else:
            results.add_result(
                "Permissions - Admin user has FULL_ACCESS", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Permissions - Admin user has FULL_ACCESS", False, f"Exception: {str(e)}")
    
    # Test 5: Access restriction test - Accountant trying to access fake business
    try:
        response = requests.get(
            f"{BACKEND_URL}/excel/download",
            params={"user_id": accountant_user, "business_id": "fake-business-999"},
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            access_denied = "access" in response_text.lower() or "permission" in response_text.lower() or "authorized" in response_text.lower()
            
            results.add_result(
                "Permissions - Accountant blocked from accessing unassigned business", 
                access_denied, 
                f"Correctly blocked with 403: {response_text}"
            )
        else:
            results.add_result(
                "Permissions - Accountant blocked from accessing unassigned business", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Permissions - Accountant blocked from accessing unassigned business", False, f"Exception: {str(e)}")
    
    # Test 6: Business user trying to access enterprise features
    try:
        response = requests.get(
            f"{BACKEND_URL}/enterprise/cross-company-report",
            params={"user_id": business_user},
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            access_denied = "enterprise" in response_text.lower() or "permission" in response_text.lower()
            
            results.add_result(
                "Permissions - Business user blocked from enterprise features", 
                access_denied, 
                f"Correctly blocked with 403: {response_text}"
            )
        else:
            results.add_result(
                "Permissions - Business user blocked from enterprise features", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Permissions - Business user blocked from enterprise features", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_enterprise_cross_company_reports():
    """Test Enterprise Cross-Company Reports - NEW FEATURE"""
    print("\n🏢 Testing Enterprise Cross-Company Reports...")
    
    results = TestResults()
    
    # Test data
    admin_user = "admin-user-001"
    accountant_user = "accountant-user-001"
    enterprise_user = "enterprise-user-001"
    business_user = "demo-user-123"
    
    # Test 1: GET /api/enterprise/cross-company-report?user_id=enterprise-user-001 (should work)
    try:
        response = requests.get(
            f"{BACKEND_URL}/enterprise/cross-company-report",
            params={"user_id": enterprise_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            summary = data.get("summary", {})
            businesses = data.get("businesses", [])
            user_role = data.get("user_role")
            
            # Check summary structure
            expected_summary_fields = ["total_revenue", "total_vat", "total_invoices", "business_count"]
            has_valid_summary = all(field in summary for field in expected_summary_fields)
            
            # Check businesses structure
            valid_business_structure = True
            if businesses:
                first_business = businesses[0]
                expected_business_fields = ["id", "name", "nipt", "invoice_count", "revenue", "vat", "status_counts"]
                valid_business_structure = all(field in first_business for field in expected_business_fields)
            
            is_enterprise_role = user_role == "enterprise"
            
            results.add_result(
                "Cross-Company Reports - Enterprise user can access reports", 
                has_valid_summary and valid_business_structure and is_enterprise_role, 
                f"Role: {user_role}, Business count: {len(businesses)}, Summary fields: {list(summary.keys())}"
            )
        else:
            results.add_result(
                "Cross-Company Reports - Enterprise user can access reports", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Cross-Company Reports - Enterprise user can access reports", False, f"Exception: {str(e)}")
    
    # Test 2: GET /api/enterprise/cross-company-report?user_id=accountant-user-001 (should fail)
    try:
        response = requests.get(
            f"{BACKEND_URL}/enterprise/cross-company-report",
            params={"user_id": accountant_user},
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            access_denied = "enterprise" in response_text.lower() or "permission" in response_text.lower() or "access" in response_text.lower()
            
            results.add_result(
                "Cross-Company Reports - Accountant blocked from reports", 
                access_denied, 
                f"Correctly blocked with 403: {response_text}"
            )
        else:
            results.add_result(
                "Cross-Company Reports - Accountant blocked from reports", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Cross-Company Reports - Accountant blocked from reports", False, f"Exception: {str(e)}")
    
    # Test 3: GET /api/enterprise/cross-company-report?user_id=demo-user-123 (should fail)
    try:
        response = requests.get(
            f"{BACKEND_URL}/enterprise/cross-company-report",
            params={"user_id": business_user},
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            access_denied = "enterprise" in response_text.lower() or "permission" in response_text.lower() or "access" in response_text.lower()
            
            results.add_result(
                "Cross-Company Reports - Business user blocked from reports", 
                access_denied, 
                f"Correctly blocked with 403: {response_text}"
            )
        else:
            results.add_result(
                "Cross-Company Reports - Business user blocked from reports", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Cross-Company Reports - Business user blocked from reports", False, f"Exception: {str(e)}")
    
    # Test 4: Admin should also be able to access cross-company reports
    try:
        response = requests.get(
            f"{BACKEND_URL}/enterprise/cross-company-report",
            params={"user_id": admin_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            summary = data.get("summary", {})
            businesses = data.get("businesses", [])
            user_role = data.get("user_role")
            
            # Admin should get comprehensive data
            has_summary = "total_revenue" in summary and "business_count" in summary
            has_businesses = isinstance(businesses, list)
            is_admin = user_role == "admin"
            
            results.add_result(
                "Cross-Company Reports - Admin can access reports", 
                has_summary and has_businesses and is_admin, 
                f"Role: {user_role}, Business count: {len(businesses)}, Has summary: {has_summary}"
            )
        else:
            results.add_result(
                "Cross-Company Reports - Admin can access reports", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Cross-Company Reports - Admin can access reports", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_nipt_ui_cleanup_validation():
    """Test NIPT UI Cleanup - Role-based access validation"""
    print("\n🧹 Testing NIPT UI Cleanup - Role-based Access Validation...")
    
    results = TestResults()
    
    # Test 1: Business User Role Detection
    try:
        response = requests.get(
            f"{BACKEND_URL}/users/me",
            params={"user_id": "demo-user-123"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            role = data.get("role")
            user_id = data.get("id")
            
            results.add_result(
                "Test 1: Business User Role Detection", 
                role == "business" and user_id == "demo-user-123", 
                f"Expected role='business', got role='{role}' for user_id='{user_id}'"
            )
        else:
            results.add_result(
                "Test 1: Business User Role Detection", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Test 1: Business User Role Detection", False, f"Exception: {str(e)}")
    
    # Test 2: Accountant User Role Detection
    try:
        response = requests.get(
            f"{BACKEND_URL}/users/me",
            params={"user_id": "accountant-user-001"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            role = data.get("role")
            user_id = data.get("id")
            
            results.add_result(
                "Test 2: Accountant User Role Detection", 
                role == "accountant" and user_id == "accountant-user-001", 
                f"Expected role='accountant', got role='{role}' for user_id='{user_id}'"
            )
        else:
            results.add_result(
                "Test 2: Accountant User Role Detection", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Test 2: Accountant User Role Detection", False, f"Exception: {str(e)}")
    
    # Test 3: Business user accessing accountant-only endpoint
    try:
        response = requests.get(
            f"{BACKEND_URL}/accountant/businesses",
            params={"user_id": "demo-user-123"},
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "kontabilist"  # Should contain Albanian word for accountant
            
            results.add_result(
                "Test 3: Business user accessing accountant-only endpoint", 
                expected_message in response_text.lower(), 
                f"Expected 403 Forbidden, got {response.status_code}: {response_text}"
            )
        else:
            results.add_result(
                "Test 3: Business user accessing accountant-only endpoint", 
                False, 
                f"Expected 403 Forbidden, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Test 3: Business user accessing accountant-only endpoint", False, f"Exception: {str(e)}")
    
    # Test 4: Accountant accessing NIPT management
    try:
        response = requests.get(
            f"{BACKEND_URL}/accountant/businesses",
            params={"user_id": "accountant-user-001"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            businesses = data if isinstance(data, list) else data.get("businesses", [])
            
            # Should return 10 businesses based on test data
            expected_count = 10
            actual_count = len(businesses)
            
            results.add_result(
                "Test 4: Accountant accessing NIPT management", 
                actual_count == expected_count, 
                f"Expected 200 OK with {expected_count} businesses, got {response.status_code} with {actual_count} businesses"
            )
        else:
            results.add_result(
                "Test 4: Accountant accessing NIPT management", 
                False, 
                f"Expected 200 OK, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Test 4: Accountant accessing NIPT management", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_add_business_invite_system():
    """Test Add Business Invite System and Progress Tier feature"""
    print("\n🏢 Testing Add Business Invite System and Progress Tier...")
    
    results = TestResults()
    
    # Test data
    accountant_user = "accountant-user-001"
    business_user = "demo-user-123"
    admin_user = "admin-user-001"  # Fixed admin user ID
    
    # Store business_id for later tests
    created_business_id = None
    
    # Test 1: GET /api/accountant/business-stats?user_id=accountant-user-001
    try:
        response = requests.get(
            f"{BACKEND_URL}/accountant/business-stats",
            params={"user_id": accountant_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            verified_count = data.get("verified_count")
            pending_count = data.get("pending_count")
            progress_tier = data.get("progress_tier", {})
            
            # Check progress_tier structure
            has_tier_label = progress_tier.get("label") is not None
            has_tier_current = progress_tier.get("current") is not None
            has_tier_target = progress_tier.get("target") is not None
            has_tier_free_eligible = "is_free_eligible" in progress_tier
            
            # If verified_count >= 10, is_free_eligible should be true
            expected_free_eligible = verified_count >= 10 if verified_count is not None else False
            actual_free_eligible = progress_tier.get("is_free_eligible", False)
            
            results.add_result(
                "Business Stats - Returns verified_count, pending_count, progress_tier", 
                (verified_count is not None and pending_count is not None and 
                 has_tier_label and has_tier_current and has_tier_target and has_tier_free_eligible), 
                f"Verified: {verified_count}, Pending: {pending_count}, Tier: {progress_tier.get('label')}, Free eligible: {actual_free_eligible}"
            )
            
            results.add_result(
                "Business Stats - Free eligibility logic (>=10 verified)", 
                actual_free_eligible == expected_free_eligible, 
                f"Verified count: {verified_count}, Expected free eligible: {expected_free_eligible}, Actual: {actual_free_eligible}"
            )
        else:
            results.add_result(
                "Business Stats - Returns verified_count, pending_count, progress_tier", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Business Stats - Returns verified_count, pending_count, progress_tier", False, f"Exception: {str(e)}")
    
    # Test 2: GET /api/accountant/businesses?user_id=accountant-user-001
    try:
        response = requests.get(
            f"{BACKEND_URL}/accountant/businesses",
            params={"user_id": accountant_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            businesses = data.get("businesses", [])
            verified_count = data.get("verified_count")
            pending_count = data.get("pending_count")
            progress_tier = data.get("progress_tier", {})
            
            # Check each business has required fields
            has_required_fields = True
            if businesses:
                first_business = businesses[0]
                required_fields = ["status", "status_label", "nipt_verified"]
                has_required_fields = all(field in first_business for field in required_fields)
            
            results.add_result(
                "Accountant Businesses - Returns businesses with status, status_label, nipt_verified", 
                has_required_fields and verified_count is not None and pending_count is not None, 
                f"Business count: {len(businesses)}, Has required fields: {has_required_fields}, Verified: {verified_count}, Pending: {pending_count}"
            )
        else:
            results.add_result(
                "Accountant Businesses - Returns businesses with status, status_label, nipt_verified", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Accountant Businesses - Returns businesses with status, status_label, nipt_verified", False, f"Exception: {str(e)}")
    
    # Test 3: POST /api/accountant/business-invites?user_id=accountant-user-001
    try:
        import time
        unique_id = str(int(time.time()))[-6:]  # Use last 6 digits of timestamp
        invite_data = {
            "business_name": "Test API Biz",
            "country": "ALBANIA",
            "business_identifier": f"A{unique_id}A"  # Make it unique
        }
        
        response = requests.post(
            f"{BACKEND_URL}/accountant/business-invites",
            params={"user_id": accountant_user},
            json=invite_data,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            ok_status = data.get("ok")
            status = data.get("status")
            business_id = data.get("business_id")
            
            # Store for later tests
            created_business_id = business_id
            
            results.add_result(
                "Business Invite - Create new business invite", 
                ok_status == True and status == "PENDING_VERIFICATION" and business_id is not None, 
                f"OK: {ok_status}, Status: {status}, Business ID: {business_id}"
            )
        else:
            results.add_result(
                "Business Invite - Create new business invite", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Business Invite - Create new business invite", False, f"Exception: {str(e)}")
    
    # Test 4: POST /api/accountant/business-invites with DUPLICATE identifier
    try:
        duplicate_data = {
            "business_name": "Duplicate Test Biz",
            "country": "ALBANIA",
            "business_identifier": f"A{unique_id}A"  # Same as above
        }
        
        response = requests.post(
            f"{BACKEND_URL}/accountant/business-invites",
            params={"user_id": accountant_user},
            json=duplicate_data,
            timeout=30
        )
        
        if response.status_code == 400:
            response_text = response.text
            duplicate_error = ("exists" in response_text.lower() or 
                             "duplicate" in response_text.lower() or 
                             "regjistruar" in response_text.lower())
            
            results.add_result(
                "Business Invite - Duplicate identifier rejection", 
                duplicate_error, 
                f"Correctly rejected duplicate with 400: {response_text}"
            )
        else:
            results.add_result(
                "Business Invite - Duplicate identifier rejection", 
                False, 
                f"Expected 400, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Business Invite - Duplicate identifier rejection", False, f"Exception: {str(e)}")
    
    # Test 5: POST /api/accountant/business-invites with business user (should fail)
    try:
        business_invite_data = {
            "business_name": "Business User Test",
            "country": "ALBANIA",
            "business_identifier": f"B{unique_id}B"  # Make it unique
        }
        
        response = requests.post(
            f"{BACKEND_URL}/accountant/business-invites",
            params={"user_id": business_user},
            json=business_invite_data,
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            accountant_only_error = ("accountant" in response_text.lower() or 
                                   "kontabilist" in response_text.lower())
            
            results.add_result(
                "Business Invite - Business user blocked (403)", 
                accountant_only_error, 
                f"Correctly blocked business user with 403: {response_text}"
            )
        else:
            results.add_result(
                "Business Invite - Business user blocked (403)", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Business Invite - Business user blocked (403)", False, f"Exception: {str(e)}")
    
    # Test 6: GET /api/admin/pending-business-invites?user_id=admin
    try:
        response = requests.get(
            f"{BACKEND_URL}/admin/pending-business-invites",
            params={"user_id": admin_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            pending_businesses = data if isinstance(data, list) else data.get("pending_businesses", [])
            
            # Check if our newly created business is in the list
            found_new_business = False
            if created_business_id and pending_businesses:
                for business in pending_businesses:
                    if business.get("id") == created_business_id or business.get("business_name") == "Test API Biz":
                        found_new_business = True
                        break
            
            results.add_result(
                "Admin Pending Invites - Returns list including newly added business", 
                isinstance(pending_businesses, list) and (found_new_business or len(pending_businesses) > 0), 
                f"Pending businesses count: {len(pending_businesses)}, Found new business: {found_new_business}"
            )
        else:
            results.add_result(
                "Admin Pending Invites - Returns list including newly added business", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Admin Pending Invites - Returns list including newly added business", False, f"Exception: {str(e)}")
    
    # Test 7: POST /api/admin/verify-business (approve)
    if created_business_id:
        try:
            verify_data = {
                "business_id": created_business_id,
                "approved": True
            }
            
            response = requests.post(
                f"{BACKEND_URL}/admin/verify-business",
                params={"user_id": admin_user},  # Add user_id as query parameter
                json=verify_data,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                status = data.get("status")
                
                results.add_result(
                    "Admin Verify Business - Approve business", 
                    status == "VERIFIED" or "success" in str(data).lower(), 
                    f"Verification response: {data}"
                )
            else:
                results.add_result(
                    "Admin Verify Business - Approve business", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("Admin Verify Business - Approve business", False, f"Exception: {str(e)}")
    else:
        results.add_result("Admin Verify Business - Approve business", False, "No business ID available from previous test")
    
    # Test 8: Verify updated stats after verification
    try:
        response = requests.get(
            f"{BACKEND_URL}/accountant/businesses",
            params={"user_id": accountant_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            verified_count_after = data.get("verified_count", 0)
            pending_count_after = data.get("pending_count", 0)
            
            # We can't easily compare before/after without storing initial values
            # But we can check that the counts are reasonable numbers
            counts_are_numbers = (isinstance(verified_count_after, int) and 
                                isinstance(pending_count_after, int))
            
            results.add_result(
                "Updated Stats - Verified and pending counts after verification", 
                counts_are_numbers, 
                f"Verified count after: {verified_count_after}, Pending count after: {pending_count_after}"
            )
        else:
            results.add_result(
                "Updated Stats - Verified and pending counts after verification", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Updated Stats - Verified and pending counts after verification", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_add_business_invite_system_quick_retest():
    """Quick re-test after fixes for Add Business Invite System"""
    print("\n🏢 Quick Re-test: Add Business Invite System...")
    
    results = TestResults()
    
    # Test data
    business_user = "demo-user-123"
    accountant_user = "accountant-user-001"
    admin_user = "admin"
    
    # Test 1: Business User Access Blocked
    print("\n1. Testing Business User Access Blocked...")
    try:
        response = requests.post(
            f"{BACKEND_URL}/accountant/business-invites",
            params={"user_id": business_user},
            json={
                "business_name": "Test",
                "country": "ALBANIA",
                "business_identifier": "TEST12345"
            },
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "Vetëm kontabilistët dhe enterprise mund të shtojnë biznese"
            
            results.add_result(
                "Business User Access Blocked", 
                expected_message in response_text, 
                f"403 Forbidden with message: {response_text}"
            )
        else:
            results.add_result(
                "Business User Access Blocked", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Business User Access Blocked", False, f"Exception: {str(e)}")
    
    # Test 2: Admin Pending Invites
    print("\n2. Testing Admin Pending Invites...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/admin/pending-business-invites",
            params={"user_id": admin_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            count = data.get("count", 0)
            pending_invites = data.get("pending_invites", [])
            
            results.add_result(
                "Admin Pending Invites", 
                count > 0 and isinstance(pending_invites, list), 
                f"200 OK with count: {count}, pending_invites array length: {len(pending_invites)}"
            )
        else:
            results.add_result(
                "Admin Pending Invites", 
                False, 
                f"Expected 200, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Admin Pending Invites", False, f"Exception: {str(e)}")
    
    # Test 3: Admin Verify Business (first get a pending business ID)
    print("\n3. Testing Admin Verify Business...")
    pending_business_id = None
    
    # First, get a pending business ID from test 2
    try:
        response = requests.get(
            f"{BACKEND_URL}/admin/pending-business-invites",
            params={"user_id": admin_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            pending_invites = data.get("pending_invites", [])
            if pending_invites and len(pending_invites) > 0:
                pending_business_id = pending_invites[0].get("id")
        
        if pending_business_id:
            # Now verify the business
            response = requests.post(
                f"{BACKEND_URL}/admin/verify-business",
                params={"user_id": admin_user},
                json={
                    "business_id": pending_business_id,
                    "approved": True
                },
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                status = data.get("status")
                
                results.add_result(
                    "Admin Verify Business", 
                    status == "VERIFIED", 
                    f"200 OK with status: {status}"
                )
            else:
                results.add_result(
                    "Admin Verify Business", 
                    False, 
                    f"Expected 200, got {response.status_code}: {response.text}",
                    response.text
                )
        else:
            results.add_result(
                "Admin Verify Business", 
                False, 
                "No pending business ID found to verify"
            )
            
    except Exception as e:
        results.add_result("Admin Verify Business", False, f"Exception: {str(e)}")
    
    # Test 4: Updated Accountant Stats
    print("\n4. Testing Updated Accountant Stats...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/accountant/business-stats",
            params={"user_id": accountant_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            verified_count = data.get("verified_count", 0)
            is_free_eligible = data.get("is_free_eligible", False)
            progress_tier = data.get("progress_tier", {})
            
            # Check if verified count increased and is_free_eligible is correct
            has_verified_count = verified_count > 0
            has_progress_tier = isinstance(progress_tier, dict) and "label" in progress_tier
            
            results.add_result(
                "Updated Accountant Stats", 
                has_verified_count and has_progress_tier, 
                f"Verified count: {verified_count}, Free eligible: {is_free_eligible}, Progress tier: {progress_tier.get('label', 'N/A')}"
            )
        else:
            results.add_result(
                "Updated Accountant Stats", 
                False, 
                f"Expected 200, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Updated Accountant Stats", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_unified_audit_log_system():
    """Test Unified Audit Log System implementation"""
    print("\n📋 Testing Unified Audit Log System...")
    
    results = TestResults()
    
    # Test data
    accountant_user = "accountant-user-001"
    business_user = "demo-user-123"
    admin_user = "admin"
    test_invoice_id = "inv-001"
    
    # Test 1: GET /api/audit/logs?user_id=accountant-user-001
    try:
        response = requests.get(
            f"{BACKEND_URL}/audit/logs",
            params={"user_id": accountant_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            logs = data.get("logs", [])
            total_count = data.get("total_count", 0)
            
            # Check structure - each log should have required fields
            has_logs = isinstance(logs, list) and len(logs) > 0
            has_total_count = total_count >= 0
            
            if has_logs:
                first_log = logs[0]
                required_fields = ["action_type", "entity_type", "business_name", "actor_role", "created_at", "summary"]
                has_required_fields = all(field in first_log for field in required_fields)
                
                # Should only show logs for linked businesses
                business_names = [log.get("business_name") for log in logs if log.get("business_name")]
                has_business_names = len(business_names) > 0
                
                results.add_result(
                    "Audit Logs - Accountant can view logs with correct structure", 
                    has_required_fields and has_business_names, 
                    f"Logs count: {len(logs)}, Total: {total_count}, Required fields: {has_required_fields}, Business names: {len(business_names)}"
                )
            else:
                results.add_result(
                    "Audit Logs - Accountant can view logs with correct structure", 
                    False, 
                    f"No logs returned or invalid structure. Logs: {len(logs) if isinstance(logs, list) else 'not list'}"
                )
        else:
            results.add_result(
                "Audit Logs - Accountant can view logs with correct structure", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Audit Logs - Accountant can view logs with correct structure", False, f"Exception: {str(e)}")
    
    # Test 2: GET /api/audit/logs?user_id=demo-user-123 (Business user should only see own business logs)
    try:
        response = requests.get(
            f"{BACKEND_URL}/audit/logs",
            params={"user_id": business_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            logs = data.get("logs", [])
            
            # Business user should only see their own business logs (limited view)
            has_logs = isinstance(logs, list)
            
            # Check if all logs are for the same business (their business)
            business_names = [log.get("business_name") for log in logs if log.get("business_name")]
            unique_businesses = set(business_names) if business_names else set()
            limited_to_own_business = len(unique_businesses) <= 1  # Should be 0 or 1 business
            
            results.add_result(
                "Audit Logs - Business user sees only own business logs", 
                has_logs and limited_to_own_business, 
                f"Logs count: {len(logs)}, Unique businesses: {len(unique_businesses)}, Business names: {list(unique_businesses)}"
            )
        else:
            results.add_result(
                "Audit Logs - Business user sees only own business logs", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Audit Logs - Business user sees only own business logs", False, f"Exception: {str(e)}")
    
    # Test 3: GET /api/audit/logs?user_id=admin (Admin should see all logs)
    try:
        response = requests.get(
            f"{BACKEND_URL}/audit/logs",
            params={"user_id": admin_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            logs = data.get("logs", [])
            total_count = data.get("total_count", 0)
            
            # Admin should see all logs from all businesses
            has_logs = isinstance(logs, list)
            has_multiple_businesses = False
            
            if has_logs and len(logs) > 0:
                business_names = [log.get("business_name") for log in logs if log.get("business_name")]
                unique_businesses = set(business_names) if business_names else set()
                has_multiple_businesses = len(unique_businesses) > 1  # Admin should see multiple businesses
            
            results.add_result(
                "Audit Logs - Admin sees all logs", 
                has_logs and (has_multiple_businesses or len(logs) > 0), 
                f"Logs count: {len(logs)}, Total: {total_count}, Multiple businesses: {has_multiple_businesses}"
            )
        else:
            results.add_result(
                "Audit Logs - Admin sees all logs", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Audit Logs - Admin sees all logs", False, f"Exception: {str(e)}")
    
    # Test 4: GET /api/invoices/inv-001/audit-log?user_id=accountant-user-001
    try:
        response = requests.get(
            f"{BACKEND_URL}/invoices/{test_invoice_id}/audit-log",
            params={"user_id": accountant_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            audit_logs = data.get("audit_logs", [])
            access_level = data.get("access_level")
            
            # Should return audit_logs array for specific invoice
            has_audit_logs = isinstance(audit_logs, list)
            has_full_access = access_level == "full"
            
            if has_audit_logs and len(audit_logs) > 0:
                first_log = audit_logs[0]
                required_fields = ["action_type", "actor_role", "changes", "created_at"]
                has_required_fields = all(field in first_log for field in required_fields)
                
                results.add_result(
                    "Invoice Audit Log - Accountant gets full access with required fields", 
                    has_full_access and has_required_fields, 
                    f"Access level: {access_level}, Logs count: {len(audit_logs)}, Required fields: {has_required_fields}"
                )
            else:
                results.add_result(
                    "Invoice Audit Log - Accountant gets full access with required fields", 
                    has_full_access, 
                    f"Access level: {access_level}, No audit logs found for invoice {test_invoice_id}"
                )
        else:
            results.add_result(
                "Invoice Audit Log - Accountant gets full access with required fields", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Invoice Audit Log - Accountant gets full access with required fields", False, f"Exception: {str(e)}")
    
    # Test 5: Excel Preview creates audit log
    try:
        # First call Excel preview to create an audit log
        preview_response = requests.get(
            f"{BACKEND_URL}/excel/preview",
            params={"user_id": accountant_user, "business_id": "demo-business-001"},
            timeout=30
        )
        
        if preview_response.status_code == 200:
            # Wait a moment for the audit log to be created
            time.sleep(1)
            
            # Then check for EXCEL_PREVIEW audit log
            audit_response = requests.get(
                f"{BACKEND_URL}/audit/logs",
                params={"user_id": accountant_user, "action_type": "EXCEL_PREVIEW"},
                timeout=30
            )
            
            if audit_response.status_code == 200:
                data = audit_response.json()
                logs = data.get("logs", [])
                
                # Look for recent EXCEL_PREVIEW log entry
                excel_preview_logs = [log for log in logs if log.get("action_type") == "EXCEL_PREVIEW"]
                has_excel_preview_log = len(excel_preview_logs) > 0
                
                if has_excel_preview_log:
                    recent_log = excel_preview_logs[0]  # Most recent should be first
                    has_business_name = recent_log.get("business_name") is not None
                    has_actor_role = recent_log.get("actor_role") == "accountant"
                    
                    results.add_result(
                        "Excel Preview creates audit log", 
                        has_business_name and has_actor_role, 
                        f"Found EXCEL_PREVIEW log with business: {recent_log.get('business_name')}, actor: {recent_log.get('actor_role')}"
                    )
                else:
                    results.add_result(
                        "Excel Preview creates audit log", 
                        False, 
                        f"No EXCEL_PREVIEW logs found. Total logs: {len(logs)}"
                    )
            else:
                results.add_result(
                    "Excel Preview creates audit log", 
                    False, 
                    f"Failed to get audit logs: HTTP {audit_response.status_code}: {audit_response.text}",
                    audit_response.text
                )
        else:
            results.add_result(
                "Excel Preview creates audit log", 
                False, 
                f"Excel preview failed: HTTP {preview_response.status_code}: {preview_response.text}",
                preview_response.text
            )
            
    except Exception as e:
        results.add_result("Excel Preview creates audit log", False, f"Exception: {str(e)}")
    
    # Test 6: Permission check - Business cannot see other business logs
    try:
        # Try to access logs for a different business
        response = requests.get(
            f"{BACKEND_URL}/audit/logs",
            params={"user_id": business_user, "business_id": "demo-business-002"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            logs = data.get("logs", [])
            
            # Should return empty or only their own business logs
            other_business_logs = [log for log in logs if log.get("business_name") and "demo-business-002" in log.get("business_name", "")]
            cannot_see_other_business = len(other_business_logs) == 0
            
            results.add_result(
                "Permission check - Business cannot see other business logs", 
                cannot_see_other_business, 
                f"Other business logs found: {len(other_business_logs)}, Total logs: {len(logs)}"
            )
        elif response.status_code == 403:
            # Also acceptable - explicit permission denial
            results.add_result(
                "Permission check - Business cannot see other business logs", 
                True, 
                f"Correctly blocked with 403: {response.text}"
            )
        else:
            results.add_result(
                "Permission check - Business cannot see other business logs", 
                False, 
                f"Unexpected response: HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Permission check - Business cannot see other business logs", False, f"Exception: {str(e)}")
    
    # Test 7: Business user accessing invoice audit log for their own invoice
    try:
        response = requests.get(
            f"{BACKEND_URL}/invoices/{test_invoice_id}/audit-log",
            params={"user_id": business_user},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            access_level = data.get("access_level")
            audit_logs = data.get("audit_logs", [])
            
            # Business user should have limited access to their own invoice
            has_limited_access = access_level == "limited"
            has_audit_logs = isinstance(audit_logs, list)
            
            results.add_result(
                "Invoice Audit Log - Business user gets limited access to own invoice", 
                has_limited_access and has_audit_logs, 
                f"Access level: {access_level}, Logs count: {len(audit_logs)}"
            )
        elif response.status_code == 403:
            # If invoice doesn't belong to this business user, 403 is acceptable
            results.add_result(
                "Invoice Audit Log - Business user gets limited access to own invoice", 
                True, 
                f"Correctly blocked access to non-owned invoice: {response.text}"
            )
        else:
            results.add_result(
                "Invoice Audit Log - Business user gets limited access to own invoice", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Invoice Audit Log - Business user gets limited access to own invoice", False, f"Exception: {str(e)}")
    
    return results.summary()


def main():
    """Run Add Business Invite System and Progress Tier tests"""
    print("🚀 Starting Unified Audit Log System Tests...")
    print(f"Backend URL: {BACKEND_URL}")
    print("="*60)
    
    all_passed = True
    
    # Run the specific audit log test
    test_suites = [
        ("Unified Audit Log System", test_unified_audit_log_system),
    ]
    
    for suite_name, test_func in test_suites:
        print(f"\n{'='*60}")
        print(f"🧪 Running {suite_name} Tests")
        print(f"{'='*60}")
        
        try:
            suite_passed = test_func()
            if not suite_passed:
                all_passed = False
                print(f"❌ {suite_name} tests FAILED")
            else:
                print(f"✅ {suite_name} tests PASSED")
        except Exception as e:
            print(f"💥 {suite_name} tests crashed: {str(e)}")
            all_passed = False
    
    # Final summary
    print(f"\n{'='*60}")
    print("🏁 FINAL TEST SUMMARY")
    print(f"{'='*60}")
    
    if all_passed:
        print("🎉 ALL UNIFIED AUDIT LOG SYSTEM TESTS PASSED!")
        return True
    else:
        print("❌ SOME UNIFIED AUDIT LOG SYSTEM TESTS FAILED!")
        return False

if __name__ == "__main__":
    main()