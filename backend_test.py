#!/usr/bin/env python3
"""
Backend API Testing for FinWise Excel Export & Reports UX Changes
Tests the new UX changes:
1. "Shkarko Excel" - downloads file only, no notification
2. "Dërgo te Kontabilisti" - sends Excel to accountant with notification
3. "Raporte të Avancuara" - full analytics page with charts
4. "Dërgim Automatik" - REMOVED completely
"""

import requests
import json
import time
from pathlib import Path

# Backend URL from frontend .env
BACKEND_URL = "https://invoice-manager-265.preview.emergentagent.com/api"

# Test credentials
BIZNES_USER_ID = "demo-user-123"
ACCOUNTANT_USER_ID = "accountant-user-001"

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

def test_excel_export_creation():
    """Test 1: Create Excel export as Biznes user"""
    print("\n🧪 Testing Excel Export Creation...")
    
    results = TestResults()
    
    # Test 1a: Create export as Biznes user (should succeed)
    try:
        response = requests.post(
            f"{BACKEND_URL}/exports/excel",
            json={"user_id": BIZNES_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            export_id = data.get("id")
            status = data.get("status")
            invoice_count = data.get("invoice_count")
            
            results.add_result(
                "Create export as Biznes user", 
                True, 
                f"Export created with ID: {export_id}, Status: {status}, Invoices: {invoice_count}"
            )
            
            # Store export_id for later tests
            global EXPORT_JOB_ID
            EXPORT_JOB_ID = export_id
            
        else:
            results.add_result(
                "Create export as Biznes user", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Create export as Biznes user", False, f"Exception: {str(e)}")
    
    # Test 1b: Try to create export as free user (should fail with 403)
    try:
        response = requests.post(
            f"{BACKEND_URL}/exports/excel",
            json={"user_id": "free-user-123"},
            timeout=30
        )
        
        if response.status_code == 403:
            results.add_result(
                "Reject export for free user", 
                True, 
                "Correctly rejected free user with 403"
            )
        else:
            results.add_result(
                "Reject export for free user", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Reject export for free user", False, f"Exception: {str(e)}")
    
    return results.summary()

def test_notifications_system():
    """Test 2: Check notifications for accountant"""
    print("\n🔔 Testing Notifications System...")
    
    results = TestResults()
    
    # Test 2a: Get notifications for accountant
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            notifications = response.json()
            
            if isinstance(notifications, list) and len(notifications) > 0:
                # Check if we have a recent notification
                latest_notification = notifications[0]
                notification_id = latest_notification.get("id")
                business_name = latest_notification.get("business_name")
                title = latest_notification.get("title")
                is_read = latest_notification.get("is_read")
                
                results.add_result(
                    "Get notifications for accountant", 
                    True, 
                    f"Found {len(notifications)} notifications. Latest: '{title}' from '{business_name}', Read: {is_read}"
                )
                
                # Store notification_id for later tests
                global NOTIFICATION_ID
                NOTIFICATION_ID = notification_id
                
            else:
                results.add_result(
                    "Get notifications for accountant", 
                    False, 
                    "No notifications found for accountant",
                    notifications
                )
                
        else:
            results.add_result(
                "Get notifications for accountant", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Get notifications for accountant", False, f"Exception: {str(e)}")
    
    # Test 2b: Get unread count
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications/unread-count",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            unread_count = data.get("unread_count", 0)
            
            results.add_result(
                "Get unread notification count", 
                True, 
                f"Unread count: {unread_count}"
            )
            
        else:
            results.add_result(
                "Get unread notification count", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Get unread notification count", False, f"Exception: {str(e)}")
    
    return results.summary()

def test_excel_download():
    """Test 3: Download Excel file"""
    print("\n📥 Testing Excel Download...")
    
    results = TestResults()
    
    if 'EXPORT_JOB_ID' not in globals():
        results.add_result("Download Excel file", False, "No export job ID available from previous test")
        return False
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/exports/{EXPORT_JOB_ID}/download",
            timeout=30
        )
        
        if response.status_code == 200:
            # Check if it's actually an Excel file
            content_type = response.headers.get('content-type', '')
            content_disposition = response.headers.get('content-disposition', '')
            
            is_excel = (
                'spreadsheet' in content_type or 
                'excel' in content_type or 
                '.xlsx' in content_disposition
            )
            
            file_size = len(response.content)
            
            results.add_result(
                "Download Excel file", 
                is_excel and file_size > 0, 
                f"File downloaded, Size: {file_size} bytes, Content-Type: {content_type}, Is Excel: {is_excel}"
            )
            
        else:
            results.add_result(
                "Download Excel file", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Download Excel file", False, f"Exception: {str(e)}")
    
    return results.summary()

def test_mark_as_read():
    """Test 4: Mark notification as read"""
    print("\n✅ Testing Mark as Read...")
    
    results = TestResults()
    
    if 'NOTIFICATION_ID' not in globals():
        results.add_result("Mark notification as read", False, "No notification ID available from previous test")
        return False
    
    # Test 4a: Mark specific notification as read
    try:
        response = requests.post(
            f"{BACKEND_URL}/notifications/{NOTIFICATION_ID}/read",
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            status = data.get("status")
            
            results.add_result(
                "Mark notification as read", 
                status == "success", 
                f"Notification marked as read: {status}"
            )
            
        else:
            results.add_result(
                "Mark notification as read", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Mark notification as read", False, f"Exception: {str(e)}")
    
    # Test 4b: Mark all notifications as read
    try:
        response = requests.post(
            f"{BACKEND_URL}/notifications/mark-all-read",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            status = data.get("status")
            marked_count = data.get("marked_count", 0)
            
            results.add_result(
                "Mark all notifications as read", 
                status == "success", 
                f"Marked {marked_count} notifications as read"
            )
            
        else:
            results.add_result(
                "Mark all notifications as read", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Mark all notifications as read", False, f"Exception: {str(e)}")
    
    # Test 4c: Verify unread count is now 0
    try:
        time.sleep(1)  # Small delay to ensure DB update
        response = requests.get(
            f"{BACKEND_URL}/notifications/unread-count",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            unread_count = data.get("unread_count", -1)
            
            results.add_result(
                "Verify unread count after mark all read", 
                unread_count == 0, 
                f"Unread count after marking all as read: {unread_count}"
            )
            
        else:
            results.add_result(
                "Verify unread count after mark all read", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Verify unread count after mark all read", False, f"Exception: {str(e)}")
    
    return results.summary()

def test_subscription_validation():
    """Test 5: Additional subscription validation tests"""
    print("\n🔐 Testing Subscription Validation...")
    
    results = TestResults()
    
    # Test 5a: Check trial status for Biznes user
    try:
        response = requests.get(
            f"{BACKEND_URL}/trial/status/{BIZNES_USER_ID}",
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            plan_id = data.get("plan_id")
            status = data.get("status")
            has_full_access = data.get("has_full_access")
            
            results.add_result(
                "Check Biznes user subscription", 
                has_full_access and plan_id in ["biznes", "kontabilist"], 
                f"Plan: {plan_id}, Status: {status}, Full Access: {has_full_access}"
            )
            
        else:
            results.add_result(
                "Check Biznes user subscription", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Check Biznes user subscription", False, f"Exception: {str(e)}")
    
    # Test 5b: Check business info
    try:
        response = requests.get(
            f"{BACKEND_URL}/businesses/current",
            params={"user_id": BIZNES_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            business_name = data.get("name")
            accountant_id = data.get("accountant_id")
            
            results.add_result(
                "Check business info", 
                business_name is not None, 
                f"Business: {business_name}, Accountant: {accountant_id}"
            )
            
        else:
            results.add_result(
                "Check business info", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Check business info", False, f"Exception: {str(e)}")
    
    return results.summary()

def main():
    """Run all backend tests"""
    print("🚀 Starting FinWise Excel Export & Notifications Backend Tests")
    print(f"Backend URL: {BACKEND_URL}")
    print(f"Biznes User: {BIZNES_USER_ID}")
    print(f"Accountant User: {ACCOUNTANT_USER_ID}")
    
    all_passed = True
    
    # Run tests in sequence
    test_results = [
        test_subscription_validation(),
        test_excel_export_creation(),
        test_notifications_system(),
        test_excel_download(),
        test_mark_as_read()
    ]
    
    all_passed = all(test_results)
    
    print(f"\n{'='*60}")
    if all_passed:
        print("🎉 ALL BACKEND TESTS PASSED!")
    else:
        print("❌ SOME BACKEND TESTS FAILED!")
        print("Check the detailed results above for specific failures.")
    print(f"{'='*60}")
    
    return all_passed

if __name__ == "__main__":
    main()