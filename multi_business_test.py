#!/usr/bin/env python3
"""
Multi-Business Selection Feature Testing for Accountants
Tests the new Multi-Business Selection feature (P0 priority)

Backend API Tests:
1. GET /api/accountant/businesses?user_id=accountant-user-001 - Should return 10 businesses
2. GET /api/accountant/businesses?user_id=accountant-user-001&search=Demo - Should filter to 1 business
3. GET /api/accountant/businesses?user_id=demo-user-123 - Should return 403 (business user not allowed)
4. GET /api/accountant/business/demo-business-001?user_id=accountant-user-001 - Should return detailed business info
5. GET /api/users/me?user_id=accountant-user-001 - Role should be "accountant", linked_business_ids should have 10 items
6. GET /api/users/me?user_id=demo-user-123 - Role should be "business"
"""

import requests
import json
import time
from pathlib import Path

# Backend URL from frontend .env
BACKEND_URL = "https://invoice-manager-271.preview.emergentagent.com/api"

# Test credentials
ACCOUNTANT_USER_ID = "accountant-user-001"
BUSINESS_USER_ID = "demo-user-123"
TEST_BUSINESS_ID = "demo-business-001"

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
        print(f"\n{'='*80}")
        print(f"MULTI-BUSINESS SELECTION TEST SUMMARY: {self.passed}/{total} tests passed")
        print(f"{'='*80}")
        for result in self.results:
            print(result)
        return self.failed == 0

def test_accountant_businesses_list():
    """Test 1: GET /api/accountant/businesses?user_id=accountant-user-001"""
    print("\n🏢 Testing Accountant Businesses List...")
    
    results = TestResults()
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/accountant/businesses",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            businesses = data.get("businesses", [])
            
            # Check we have 10 businesses
            has_10_businesses = len(businesses) == 10
            
            # Check each business has required fields
            required_fields = ["id", "name", "nipt", "country", "country_label", "invoice_count", "total_amount", "nipt_verified"]
            all_have_fields = True
            sorted_by_name = True
            
            if businesses:
                # Check fields
                for business in businesses:
                    if not all(field in business for field in required_fields):
                        all_have_fields = False
                        break
                
                # Check alphabetical sorting by name
                business_names = [b.get("name", "") for b in businesses]
                sorted_names = sorted(business_names)
                sorted_by_name = business_names == sorted_names
            
            results.add_result(
                "Accountant Businesses - Returns 10 businesses", 
                has_10_businesses, 
                f"Found {len(businesses)} businesses (expected 10)"
            )
            
            results.add_result(
                "Accountant Businesses - Each has required fields", 
                all_have_fields, 
                f"Required fields: {required_fields}"
            )
            
            results.add_result(
                "Accountant Businesses - Sorted alphabetically by name", 
                sorted_by_name, 
                f"Names: {[b.get('name', '') for b in businesses[:3]]}..."
            )
            
            # Store first business for detailed tests
            if businesses:
                global FIRST_BUSINESS
                FIRST_BUSINESS = businesses[0]
                
        else:
            results.add_result(
                "Accountant Businesses - Returns 10 businesses", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Accountant Businesses - Returns 10 businesses", False, f"Exception: {str(e)}")
    
    return results.summary()

def test_accountant_businesses_search():
    """Test 2: GET /api/accountant/businesses?user_id=accountant-user-001&search=Demo"""
    print("\n🔍 Testing Accountant Businesses Search...")
    
    results = TestResults()
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/accountant/businesses",
            params={"user_id": ACCOUNTANT_USER_ID, "search": "Demo"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            businesses = data.get("businesses", [])
            
            # Should filter to only businesses matching "Demo"
            has_demo_results = len(businesses) >= 1
            all_contain_demo = True
            
            if businesses:
                for business in businesses:
                    name = business.get("name", "").lower()
                    nipt = business.get("nipt", "").lower()
                    if "demo" not in name and "demo" not in nipt:
                        all_contain_demo = False
                        break
            
            results.add_result(
                "Accountant Businesses Search - Filters by 'Demo'", 
                has_demo_results and all_contain_demo, 
                f"Found {len(businesses)} businesses matching 'Demo'"
            )
            
        else:
            results.add_result(
                "Accountant Businesses Search - Filters by 'Demo'", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Accountant Businesses Search - Filters by 'Demo'", False, f"Exception: {str(e)}")
    
    return results.summary()

def test_business_user_access_denied():
    """Test 3: GET /api/accountant/businesses?user_id=demo-user-123 - Should return 403"""
    print("\n🚫 Testing Business User Access Denied...")
    
    results = TestResults()
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/accountant/businesses",
            params={"user_id": BUSINESS_USER_ID},
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            # Check for appropriate error message
            has_permission_error = any(word in response_text.lower() for word in ["permission", "access", "forbidden", "accountant", "kontabilist"])
            
            results.add_result(
                "Business User Access - Correctly denied with 403", 
                has_permission_error, 
                f"403 response with message: {response_text}"
            )
        else:
            results.add_result(
                "Business User Access - Correctly denied with 403", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Business User Access - Correctly denied with 403", False, f"Exception: {str(e)}")
    
    return results.summary()

def test_accountant_business_detail():
    """Test 4: GET /api/accountant/business/demo-business-001?user_id=accountant-user-001"""
    print("\n📊 Testing Accountant Business Detail...")
    
    results = TestResults()
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/accountant/business/{TEST_BUSINESS_ID}",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check for business info and stats
            has_business_info = "id" in data and "name" in data
            has_stats = "stats" in data or "invoice_count" in data or "total_amount" in data
            
            results.add_result(
                "Business Detail - Returns detailed business info with stats", 
                has_business_info and has_stats, 
                f"Business ID: {data.get('id')}, Name: {data.get('name')}, Has stats: {has_stats}"
            )
            
        else:
            results.add_result(
                "Business Detail - Returns detailed business info with stats", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Business Detail - Returns detailed business info with stats", False, f"Exception: {str(e)}")
    
    return results.summary()

def test_accountant_user_info():
    """Test 5: GET /api/users/me?user_id=accountant-user-001"""
    print("\n👤 Testing Accountant User Info...")
    
    results = TestResults()
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/users/me",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            role = data.get("role")
            linked_business_ids = data.get("linked_business_ids", [])
            
            # Check role is "accountant"
            is_accountant = role == "accountant"
            
            # Check linked_business_ids has 10 items
            has_10_linked = len(linked_business_ids) == 10
            
            results.add_result(
                "Accountant User Info - Role is 'accountant'", 
                is_accountant, 
                f"Role: {role}"
            )
            
            results.add_result(
                "Accountant User Info - linked_business_ids has 10 items", 
                has_10_linked, 
                f"Linked businesses count: {len(linked_business_ids)}"
            )
            
        else:
            results.add_result(
                "Accountant User Info - Role is 'accountant'", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Accountant User Info - Role is 'accountant'", False, f"Exception: {str(e)}")
    
    return results.summary()

def test_business_user_info():
    """Test 6: GET /api/users/me?user_id=demo-user-123"""
    print("\n👤 Testing Business User Info...")
    
    results = TestResults()
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/users/me",
            params={"user_id": BUSINESS_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            role = data.get("role")
            
            # Check role is "business"
            is_business = role == "business"
            
            results.add_result(
                "Business User Info - Role is 'business'", 
                is_business, 
                f"Role: {role}"
            )
            
        else:
            results.add_result(
                "Business User Info - Role is 'business'", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Business User Info - Role is 'business'", False, f"Exception: {str(e)}")
    
    return results.summary()

def run_all_tests():
    """Run all Multi-Business Selection tests"""
    print("🚀 Starting Multi-Business Selection Feature Tests...")
    print(f"Backend URL: {BACKEND_URL}")
    print(f"Accountant User: {ACCOUNTANT_USER_ID}")
    print(f"Business User: {BUSINESS_USER_ID}")
    print(f"Test Business: {TEST_BUSINESS_ID}")
    
    all_passed = True
    
    # Run all tests
    test_results = [
        test_accountant_businesses_list(),
        test_accountant_businesses_search(),
        test_business_user_access_denied(),
        test_accountant_business_detail(),
        test_accountant_user_info(),
        test_business_user_info()
    ]
    
    # Check if all tests passed
    all_passed = all(result for result in test_results)
    
    print(f"\n{'='*80}")
    print(f"🎯 FINAL RESULT: {'✅ ALL TESTS PASSED' if all_passed else '❌ SOME TESTS FAILED'}")
    print(f"{'='*80}")
    
    return all_passed

if __name__ == "__main__":
    success = run_all_tests()
    exit(0 if success else 1)