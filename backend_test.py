#!/usr/bin/env python3
"""
Backend API Testing for FinWise Subscription Plans and Feature Gating
Tests the new subscription plan system:
1. User Plan Derivation - returns correct plan based on role
2. API Access Status - Enterprise plan gating
3. API Keys Endpoint - Enterprise only access
4. API Key Regeneration - Enterprise only access
5. Legacy Role-Based Permissions - existing functionality
"""

import requests
import json
import time
from pathlib import Path

# Backend URL from frontend .env
BACKEND_URL = "https://finwise-subs.preview.emergentagent.com/api"

# Test credentials for subscription plan testing
BIZNES_USER_ID = "demo-user-123"           # Should get BUSINESS plan
ACCOUNTANT_USER_ID = "accountant-user-001" # Should get ACCOUNTANT plan  
ENTERPRISE_USER_ID = "enterprise-user-001" # Should get ENTERPRISE plan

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


def main():
    """Run all backend tests including NIPT Verification System"""
    print("🚀 Starting FinWise Backend Tests - NIPT Verification System")
    print(f"Backend URL: {BACKEND_URL}")
    print(f"Business User: {BIZNES_USER_ID}")
    print(f"Accountant User: {ACCOUNTANT_USER_ID}")
    print(f"Enterprise User: {ENTERPRISE_USER_ID}")
    print("\nTesting NIPT Verification System:")
    print("1. Accountant Linked Businesses - NIPT status and eligibility")
    print("2. Accountant Eligibility - qualifying business count")
    print("3. NIPT Format Validation - Albanian format enforcement")
    print("4. NIPT Uniqueness - duplicate rejection")
    print("5. NIPT Verification Request - pending status")
    print("6. Anti-Abuse Protection - linked accountant blocked")
    print("7. Admin Verification - only admin can verify")
    print("8. NIPT Status Endpoint - verification details")
    
    all_passed = True
    
    # Run NIPT tests
    test_results = [
        test_nipt_verification_system(),
    ]
    
    all_passed = all(test_results)
    
    print(f"\n{'='*60}")
    if all_passed:
        print("🎉 ALL NIPT VERIFICATION TESTS PASSED!")
        print("✅ NIPT format validation working")
        print("✅ NIPT uniqueness enforced")
        print("✅ Anti-abuse protection active")
        print("✅ Admin-only verification working")
        print("✅ Eligibility calculation correct")
        print("✅ Qualifying business logic functional")
    else:
        print("❌ SOME NIPT VERIFICATION TESTS FAILED!")
        print("Check the detailed results above for specific failures.")
    print(f"{'='*60}")
    
    return all_passed

if __name__ == "__main__":
    main()