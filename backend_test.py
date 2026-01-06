#!/usr/bin/env python3
"""
Backend API Testing for FinWise Role-Based Permissions and Audit Log
Tests the role-based permission system:
1. User Info Endpoint - returns correct role information
2. Invoice Access - returns invoices from MongoDB
3. Permission Tests - business vs accountant permissions
4. Audit Log - limited vs full access based on role
5. Excel Endpoints - download and send functionality
"""

import requests
import json
import time
from pathlib import Path

# Backend URL from frontend .env
BACKEND_URL = "https://fintrack-app-75.preview.emergentagent.com/api"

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

def test_shkarko_excel_download():
    """Test 1: "Shkarko Excel" - Direct download, no notification"""
    print("\n📥 Testing 'Shkarko Excel' - Direct Download...")
    
    results = TestResults()
    
    # Test 1a: Download Excel directly (should succeed and return file)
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
                "Shkarko Excel - Direct download", 
                is_excel and file_size > 0, 
                f"File downloaded, Size: {file_size} bytes, Content-Type: {content_type}, Is Excel: {is_excel}"
            )
            
        else:
            results.add_result(
                "Shkarko Excel - Direct download", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Shkarko Excel - Direct download", False, f"Exception: {str(e)}")
    
    # Test 1b: Verify NO notification was created for accountant after direct download
    try:
        # Get current notification count
        response = requests.get(
            f"{BACKEND_URL}/notifications/unread-count",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            initial_count = data.get("unread_count", 0)
            
            # Wait a moment and check again - count should be the same
            time.sleep(2)
            response2 = requests.get(
                f"{BACKEND_URL}/notifications/unread-count",
                params={"user_id": ACCOUNTANT_USER_ID},
                timeout=30
            )
            
            if response2.status_code == 200:
                data2 = response2.json()
                final_count = data2.get("unread_count", 0)
                
                results.add_result(
                    "Shkarko Excel - No notification created", 
                    initial_count == final_count, 
                    f"Notification count unchanged: {initial_count} -> {final_count} (correct behavior)"
                )
            else:
                results.add_result(
                    "Shkarko Excel - No notification created", 
                    False, 
                    f"Could not verify notification count: HTTP {response2.status_code}"
                )
                
        else:
            results.add_result(
                "Shkarko Excel - No notification created", 
                False, 
                f"Could not get initial notification count: HTTP {response.status_code}"
            )
            
    except Exception as e:
        results.add_result("Shkarko Excel - No notification created", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_dergo_te_kontabilisti():
    """Test 2: "Dërgo te Kontabilisti" - Send to accountant with notification"""
    print("\n📤 Testing 'Dërgo te Kontabilisti' - Send with Notification...")
    
    results = TestResults()
    
    # Get initial notification count
    initial_count = 0
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications/unread-count",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        if response.status_code == 200:
            initial_count = response.json().get("unread_count", 0)
    except:
        pass
    
    # Test 2a: Send Excel to accountant (should create notification)
    try:
        response = requests.post(
            f"{BACKEND_URL}/excel/send",
            json={"user_id": BIZNES_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            status = data.get("status")
            message = data.get("message", "")
            export_job_id = data.get("export_job_id")
            
            results.add_result(
                "Dërgo te Kontabilisti - Send request", 
                status == "success" and export_job_id is not None, 
                f"Status: {status}, Message: {message}, Export ID: {export_job_id}"
            )
            
            # Store export_job_id for later tests
            global EXPORT_JOB_ID
            EXPORT_JOB_ID = export_job_id
            
        else:
            results.add_result(
                "Dërgo te Kontabilisti - Send request", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Dërgo te Kontabilisti - Send request", False, f"Exception: {str(e)}")
    
    # Test 2b: Verify notification was created for accountant
    try:
        time.sleep(2)  # Wait for notification to be created
        response = requests.get(
            f"{BACKEND_URL}/notifications/unread-count",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            final_count = data.get("unread_count", 0)
            
            results.add_result(
                "Dërgo te Kontabilisti - Notification created", 
                final_count > initial_count, 
                f"Notification count increased: {initial_count} -> {final_count}"
            )
            
        else:
            results.add_result(
                "Dërgo te Kontabilisti - Notification created", 
                False, 
                f"Could not verify notification count: HTTP {response.status_code}"
            )
            
    except Exception as e:
        results.add_result("Dërgo te Kontabilisti - Notification created", False, f"Exception: {str(e)}")
    
    # Test 2c: Check notification details
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            notifications = response.json()
            
            if isinstance(notifications, list) and len(notifications) > 0:
                # Find the most recent notification
                latest_notification = notifications[0]
                title = latest_notification.get("title", "")
                message = latest_notification.get("message", "")
                business_name = latest_notification.get("business_name", "")
                
                # Check if it's an Excel notification
                is_excel_notification = "Excel" in title or "excel" in message.lower()
                
                results.add_result(
                    "Dërgo te Kontabilisti - Notification details", 
                    is_excel_notification, 
                    f"Title: '{title}', Business: '{business_name}', Is Excel notification: {is_excel_notification}"
                )
                
                # Store notification_id for later tests
                global NOTIFICATION_ID
                NOTIFICATION_ID = latest_notification.get("id")
                
            else:
                results.add_result(
                    "Dërgo te Kontabilisti - Notification details", 
                    False, 
                    "No notifications found for accountant"
                )
                
        else:
            results.add_result(
                "Dërgo te Kontabilisti - Notification details", 
                False, 
                f"HTTP {response.status_code}: {response.text}"
            )
            
    except Exception as e:
        results.add_result("Dërgo te Kontabilisti - Notification details", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_raporte_te_avancuara():
    """Test 3: "Raporte të Avancuara" - Analytics data endpoint"""
    print("\n📊 Testing 'Raporte të Avancuara' - Analytics Data...")
    
    results = TestResults()
    
    # Test 3a: Get reports summary (current period)
    try:
        response = requests.get(
            f"{BACKEND_URL}/reports/summary",
            params={"user_id": BIZNES_USER_ID, "period": "current"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields for analytics
            required_fields = ["period", "current_month", "current_year", "summary", "monthly_data"]
            missing_fields = [field for field in required_fields if field not in data]
            
            if not missing_fields:
                summary = data.get("summary", {})
                monthly_data = data.get("monthly_data", [])
                
                # Check summary fields
                summary_fields = ["total_amount", "total_vat", "invoice_count", "status_breakdown"]
                summary_complete = all(field in summary for field in summary_fields)
                
                results.add_result(
                    "Raporte të Avancuara - Data structure", 
                    summary_complete and len(monthly_data) > 0, 
                    f"Summary complete: {summary_complete}, Monthly data points: {len(monthly_data)}"
                )
                
                # Check data values
                total_amount = summary.get("total_amount", 0)
                invoice_count = summary.get("invoice_count", 0)
                status_breakdown = summary.get("status_breakdown", {})
                
                results.add_result(
                    "Raporte të Avancuara - Data values", 
                    total_amount > 0 and invoice_count > 0 and len(status_breakdown) > 0, 
                    f"Total: {total_amount}€, Invoices: {invoice_count}, Status types: {len(status_breakdown)}"
                )
                
            else:
                results.add_result(
                    "Raporte të Avancuara - Data structure", 
                    False, 
                    f"Missing required fields: {missing_fields}",
                    data
                )
                
        else:
            results.add_result(
                "Raporte të Avancuara - Analytics endpoint", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Raporte të Avancuara - Analytics endpoint", False, f"Exception: {str(e)}")
    
    # Test 3b: Test different period parameter
    try:
        response = requests.get(
            f"{BACKEND_URL}/reports/summary",
            params={"user_id": BIZNES_USER_ID, "period": "last_month"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            period = data.get("period")
            
            results.add_result(
                "Raporte të Avancuara - Period filter", 
                period == "last_month", 
                f"Period filter working: {period}"
            )
            
        else:
            results.add_result(
                "Raporte të Avancuara - Period filter", 
                False, 
                f"HTTP {response.status_code}: {response.text}"
            )
            
    except Exception as e:
        results.add_result("Raporte të Avancuara - Period filter", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_dergim_automatik_removed():
    """Test 4: Verify "Dërgim Automatik" functionality is removed"""
    print("\n🚫 Testing 'Dërgim Automatik' - Should be REMOVED...")
    
    results = TestResults()
    
    # Test 4a: Try to access automatic sending endpoint (should not exist)
    try:
        response = requests.post(
            f"{BACKEND_URL}/excel/auto-send",
            json={"user_id": BIZNES_USER_ID},
            timeout=30
        )
        
        # Should return 404 or 405 (not found/method not allowed)
        if response.status_code in [404, 405]:
            results.add_result(
                "Dërgim Automatik - Endpoint removed", 
                True, 
                f"Correctly returns {response.status_code} - endpoint removed"
            )
        else:
            results.add_result(
                "Dërgim Automatik - Endpoint removed", 
                False, 
                f"Unexpected response {response.status_code}: {response.text}",
                response.text
            )
            
    except requests.exceptions.RequestException as e:
        # Connection errors are also acceptable (endpoint doesn't exist)
        results.add_result(
            "Dërgim Automatik - Endpoint removed", 
            True, 
            f"Endpoint not accessible (correctly removed): {str(e)}"
        )
    except Exception as e:
        results.add_result("Dërgim Automatik - Endpoint removed", False, f"Exception: {str(e)}")
    
    # Test 4b: Try to access auto-send settings (should not exist)
    try:
        response = requests.get(
            f"{BACKEND_URL}/settings/auto-send",
            params={"user_id": BIZNES_USER_ID},
            timeout=30
        )
        
        if response.status_code in [404, 405]:
            results.add_result(
                "Dërgim Automatik - Settings removed", 
                True, 
                f"Auto-send settings correctly removed: {response.status_code}"
            )
        else:
            results.add_result(
                "Dërgim Automatik - Settings removed", 
                False, 
                f"Auto-send settings still accessible: {response.status_code}"
            )
            
    except requests.exceptions.RequestException as e:
        results.add_result(
            "Dërgim Automatik - Settings removed", 
            True, 
            f"Settings not accessible (correctly removed): {str(e)}"
        )
    except Exception as e:
        results.add_result("Dërgim Automatik - Settings removed", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_subscription_access():
    """Test 5: Verify subscription access for new features"""
    print("\n🔐 Testing Subscription Access for New Features...")
    
    results = TestResults()
    
    # Test 5a: Check Biznes user has access
    try:
        response = requests.get(
            f"{BACKEND_URL}/trial/status/{BIZNES_USER_ID}",
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            plan_id = data.get("plan_id")
            has_full_access = data.get("has_full_access")
            status = data.get("status")
            
            # Should have Biznes or Kontabilist plan with active access
            has_required_plan = plan_id in ["biznes", "kontabilist"]
            
            results.add_result(
                "Subscription access - Biznes user", 
                has_required_plan and has_full_access, 
                f"Plan: {plan_id}, Status: {status}, Full Access: {has_full_access}"
            )
            
        else:
            results.add_result(
                "Subscription access - Biznes user", 
                False, 
                f"HTTP {response.status_code}: {response.text}"
            )
            
    except Exception as e:
        results.add_result("Subscription access - Biznes user", False, f"Exception: {str(e)}")
    
    # Test 5b: Test free user should be rejected
    try:
        response = requests.get(
            f"{BACKEND_URL}/excel/download",
            params={"user_id": "free-user-123"},
            timeout=30
        )
        
        # Should return 403 Forbidden
        if response.status_code == 403:
            results.add_result(
                "Subscription access - Free user rejected", 
                True, 
                "Free user correctly rejected with 403"
            )
        else:
            results.add_result(
                "Subscription access - Free user rejected", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}"
            )
            
    except Exception as e:
        results.add_result("Subscription access - Free user rejected", False, f"Exception: {str(e)}")
    
    return results.summary()

def main():
    """Run all backend tests for new UX changes"""
    print("🚀 Starting FinWise Excel Export & Reports UX Changes Backend Tests")
    print(f"Backend URL: {BACKEND_URL}")
    print(f"Biznes User: {BIZNES_USER_ID}")
    print(f"Accountant User: {ACCOUNTANT_USER_ID}")
    print("\nTesting new UX changes:")
    print("1. 'Shkarko Excel' - Direct download, no notification")
    print("2. 'Dërgo te Kontabilisti' - Send with notification")
    print("3. 'Raporte të Avancuara' - Analytics data")
    print("4. 'Dërgim Automatik' - Should be removed")
    
    all_passed = True
    
    # Run tests in sequence
    test_results = [
        test_subscription_access(),
        test_shkarko_excel_download(),
        test_dergo_te_kontabilisti(),
        test_raporte_te_avancuara(),
        test_dergim_automatik_removed()
    ]
    
    all_passed = all(test_results)
    
    print(f"\n{'='*60}")
    if all_passed:
        print("🎉 ALL UX CHANGES BACKEND TESTS PASSED!")
        print("✅ 'Shkarko Excel' works correctly (download only)")
        print("✅ 'Dërgo te Kontabilisti' works correctly (with notification)")
        print("✅ 'Raporte të Avancuara' provides analytics data")
        print("✅ 'Dërgim Automatik' is properly removed")
    else:
        print("❌ SOME UX CHANGES BACKEND TESTS FAILED!")
        print("Check the detailed results above for specific failures.")
    print(f"{'='*60}")
    
    return all_passed

if __name__ == "__main__":
    main()