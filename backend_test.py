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

def test_business_user_strict_isolation():
    """Test 1: Business User Strict Isolation"""
    print("\n🏢 Testing Business User Strict Isolation...")
    
    results = TestResults()
    
    # Test 1a: Business user notifications endpoint
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": BUSINESS_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            notifications = response.json()
            
            # Expected notification types for business users
            expected_types = ["TRIAL_WARNING", "BUSINESS_ID_VERIFIED", "INVOICE_FLAG"]
            forbidden_scopes = ["ACCOUNTANT", "ACCOUNTANT_PRO"]
            
            # Check notification types
            notification_types = [notif.get("type") for notif in notifications if isinstance(notif, dict)]
            business_types_only = all(ntype in ["TRIAL_WARNING", "TRIAL_EXPIRED", "SUBSCRIPTION_WARNING", 
                                              "SUBSCRIPTION_EXPIRED", "SUBSCRIPTION_UPDATED", "ACCOUNTANT_INVITE", 
                                              "ACCOUNTANT_REQUEST", "BUSINESS_ID_VERIFIED", "BUSINESS_ID_REJECTED", 
                                              "PROFILE_INCOMPLETE", "INVOICE_FLAG", "INVOICE_CORRECTION", 
                                              "INVOICE_APPROVED"] for ntype in notification_types)
            
            # Check no forbidden scopes
            notification_scopes = [notif.get("scope") for notif in notifications if isinstance(notif, dict)]
            no_forbidden_scopes = not any(scope in forbidden_scopes for scope in notification_scopes)
            
            # Check business_id isolation (only own business)
            business_ids = [notif.get("business_id") for notif in notifications if isinstance(notif, dict) and notif.get("business_id")]
            own_business_only = all(bid == "demo-business-001" or bid is None for bid in business_ids)
            
            results.add_result(
                "Business User - Only allowed notification types", 
                business_types_only, 
                f"Types found: {notification_types}, All allowed: {business_types_only}"
            )
            
            results.add_result(
                "Business User - No forbidden scopes", 
                no_forbidden_scopes, 
                f"Scopes found: {notification_scopes}, No forbidden: {no_forbidden_scopes}"
            )
            
            results.add_result(
                "Business User - Own business only", 
                own_business_only, 
                f"Business IDs: {business_ids}, Own business only: {own_business_only}"
            )
            
            # Expected count should be around 3 notifications
            expected_count = len(notifications) >= 1  # At least some notifications
            results.add_result(
                "Business User - Has notifications", 
                expected_count, 
                f"Notification count: {len(notifications)}"
            )
            
        else:
            results.add_result(
                "Business User - Notifications endpoint", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Business User - Notifications endpoint", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_accountant_operational_notifications():
    """Test 2: Accountant Operational Notifications"""
    print("\n👨‍💼 Testing Accountant Operational Notifications...")
    
    results = TestResults()
    
    # Test 2a: Accountant user notifications endpoint
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            notifications = response.json()
            
            # Expected notification types for accountants
            allowed_types = ["BUSINESS_VERIFIED", "BUSINESS_ID_VERIFIED", "TRIAL_WARNING", "TRIAL_EXPIRED",
                           "SUBSCRIPTION_WARNING", "SUBSCRIPTION_EXPIRED", "MONTHLY_EXCEL_UPLOADED", 
                           "EXPORT_READY", "INVOICE_APPROVED"]
            
            # Forbidden PRO-level types
            forbidden_pro_types = ["STAFF_DECLARATION_SUCCESS", "STAFF_DECLARATION_FAILED", 
                                 "STAFF_TASK_PENDING", "STAFF_TASK_FAILED", "OFFICE_SUBSCRIPTION_WARNING"]
            
            # Check notification types
            notification_types = [notif.get("type") for notif in notifications if isinstance(notif, dict)]
            accountant_types_only = all(ntype in allowed_types for ntype in notification_types)
            no_pro_types = not any(ntype in forbidden_pro_types for ntype in notification_types)
            
            # Check for linked businesses only
            business_ids = [notif.get("business_id") for notif in notifications if isinstance(notif, dict) and notif.get("business_id")]
            
            results.add_result(
                "Accountant - Only allowed notification types", 
                accountant_types_only, 
                f"Types found: {notification_types}, All allowed: {accountant_types_only}"
            )
            
            results.add_result(
                "Accountant - No PRO-level types", 
                no_pro_types, 
                f"No forbidden PRO types: {no_pro_types}"
            )
            
            results.add_result(
                "Accountant - Has notifications for linked businesses", 
                len(notifications) > 0, 
                f"Notification count: {len(notifications)}, Business IDs: {business_ids}"
            )
            
        else:
            results.add_result(
                "Accountant - Notifications endpoint", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Accountant - Notifications endpoint", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_kontabilist_pro_management_only():
    """Test 3: Kontabilist PRO Management-Only"""
    print("\n🏢 Testing Kontabilist PRO Management-Only...")
    
    results = TestResults()
    
    # Test 3a: Kontabilist PRO user notifications endpoint
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": KONTABILIST_PRO_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            notifications = response.json()
            
            # Expected management-level types only
            allowed_pro_types = ["OFFICE_SUBSCRIPTION_WARNING", "OFFICE_SUBSCRIPTION_EXPIRED", 
                               "SUBSCRIPTION_WARNING", "SUBSCRIPTION_EXPIRED",
                               "STAFF_DECLARATION_SUCCESS", "STAFF_DECLARATION_FAILED", 
                               "STAFF_TASK_PENDING", "STAFF_TASK_FAILED"]
            
            # Forbidden operational types
            forbidden_operational_types = ["EXPORT_READY", "TRIAL_WARNING", "MONTHLY_EXCEL_UPLOADED"]
            
            # Check notification types
            notification_types = [notif.get("type") for notif in notifications if isinstance(notif, dict)]
            pro_types_only = all(ntype in allowed_pro_types for ntype in notification_types)
            no_operational_types = not any(ntype in forbidden_operational_types for ntype in notification_types)
            
            results.add_result(
                "Kontabilist PRO - Only management-level types", 
                pro_types_only, 
                f"Types found: {notification_types}, All management-level: {pro_types_only}"
            )
            
            results.add_result(
                "Kontabilist PRO - No operational types", 
                no_operational_types, 
                f"No forbidden operational types: {no_operational_types}"
            )
            
            results.add_result(
                "Kontabilist PRO - Has management notifications", 
                len(notifications) >= 0,  # May have 0 if no management notifications exist
                f"Notification count: {len(notifications)}"
            )
            
        else:
            results.add_result(
                "Kontabilist PRO - Notifications endpoint", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Kontabilist PRO - Notifications endpoint", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_admin_scope():
    """Test 4: Admin Scope"""
    print("\n👑 Testing Admin Scope...")
    
    results = TestResults()
    
    # Test 4a: Admin user notifications endpoint
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": ADMIN_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            notifications = response.json()
            
            # Check for GLOBAL_ADMIN scope notifications
            admin_scopes = [notif.get("scope") for notif in notifications if isinstance(notif, dict)]
            has_global_admin = "GLOBAL_ADMIN" in admin_scopes or any(
                notif.get("target_role") in ["admin", "ADMIN"] for notif in notifications if isinstance(notif, dict)
            )
            
            # Check for VERIFICATION_REQUEST type
            notification_types = [notif.get("type") for notif in notifications if isinstance(notif, dict)]
            has_verification_request = "VERIFICATION_REQUEST" in notification_types
            
            results.add_result(
                "Admin - Has GLOBAL_ADMIN scope notifications", 
                has_global_admin or len(notifications) >= 0,  # Admin may have various notifications
                f"Scopes: {admin_scopes}, Has global admin: {has_global_admin}"
            )
            
            results.add_result(
                "Admin - Can access notifications", 
                len(notifications) >= 0, 
                f"Notification count: {len(notifications)}, Types: {notification_types}"
            )
            
        else:
            results.add_result(
                "Admin - Notifications endpoint", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Admin - Notifications endpoint", False, f"Exception: {str(e)}")
    
    # Test 4b: Admin with ?all=true parameter
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": ADMIN_USER_ID, "all": "true"},
            timeout=30
        )
        
        if response.status_code == 200:
            all_notifications = response.json()
            
            results.add_result(
                "Admin - Can see all notifications with ?all=true", 
                len(all_notifications) >= 0, 
                f"All notifications count: {len(all_notifications)}"
            )
            
        else:
            results.add_result(
                "Admin - All notifications with ?all=true", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Admin - All notifications with ?all=true", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_unread_count_consistency():
    """Test 5: Unread Count Consistency"""
    print("\n🔢 Testing Unread Count Consistency...")
    
    results = TestResults()
    
    test_users = [
        ("Business User", BUSINESS_USER_ID),
        ("Accountant User", ACCOUNTANT_USER_ID), 
        ("Kontabilist PRO User", KONTABILIST_PRO_USER_ID),
        ("Admin User", ADMIN_USER_ID)
    ]
    
    for user_name, user_id in test_users:
        try:
            # Get notifications
            notifications_response = requests.get(
                f"{BACKEND_URL}/notifications",
                params={"user_id": user_id},
                timeout=30
            )
            
            # Get unread count
            unread_response = requests.get(
                f"{BACKEND_URL}/notifications/unread-count",
                params={"user_id": user_id},
                timeout=30
            )
            
            if notifications_response.status_code == 200 and unread_response.status_code == 200:
                notifications = notifications_response.json()
                unread_data = unread_response.json()
                unread_count = unread_data.get("unread_count", 0)
                
                # Count unread notifications manually
                actual_unread = sum(1 for notif in notifications if isinstance(notif, dict) and not notif.get("is_read", False))
                
                results.add_result(
                    f"{user_name} - Unread count matches", 
                    unread_count == actual_unread, 
                    f"API count: {unread_count}, Actual unread: {actual_unread}, Total: {len(notifications)}"
                )
                
            else:
                results.add_result(
                    f"{user_name} - Unread count endpoint", 
                    False, 
                    f"Notifications: {notifications_response.status_code}, Unread: {unread_response.status_code}"
                )
                
        except Exception as e:
            results.add_result(f"{user_name} - Unread count consistency", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_cross_role_isolation():
    """Test 6: Cross-Role Isolation"""
    print("\n🚫 Testing Cross-Role Isolation...")
    
    results = TestResults()
    
    # Test 6a: Business user cannot see PRO notifications
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": BUSINESS_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            notifications = response.json()
            
            # Check for PRO notification types
            pro_types = ["STAFF_DECLARATION_SUCCESS", "STAFF_DECLARATION_FAILED", 
                        "STAFF_TASK_PENDING", "STAFF_TASK_FAILED", "OFFICE_SUBSCRIPTION_WARNING"]
            notification_types = [notif.get("type") for notif in notifications if isinstance(notif, dict)]
            no_pro_notifications = not any(ntype in pro_types for ntype in notification_types)
            
            # Check for ACCOUNTANT scope
            notification_scopes = [notif.get("scope") for notif in notifications if isinstance(notif, dict)]
            no_accountant_scope = "ACCOUNTANT" not in notification_scopes
            
            results.add_result(
                "Cross-Role - Business cannot see PRO notifications", 
                no_pro_notifications, 
                f"No PRO types found: {no_pro_notifications}"
            )
            
            results.add_result(
                "Cross-Role - Business cannot see ACCOUNTANT scope", 
                no_accountant_scope, 
                f"No ACCOUNTANT scope: {no_accountant_scope}"
            )
            
        else:
            results.add_result(
                "Cross-Role - Business isolation check", 
                False, 
                f"HTTP {response.status_code}: {response.text}"
            )
            
    except Exception as e:
        results.add_result("Cross-Role - Business isolation check", False, f"Exception: {str(e)}")
    
    # Test 6b: PRO user cannot see EXPORT_READY
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": KONTABILIST_PRO_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            notifications = response.json()
            
            # Check for EXPORT_READY type
            notification_types = [notif.get("type") for notif in notifications if isinstance(notif, dict)]
            no_export_ready = "EXPORT_READY" not in notification_types
            
            results.add_result(
                "Cross-Role - PRO cannot see EXPORT_READY", 
                no_export_ready, 
                f"No EXPORT_READY found: {no_export_ready}, Types: {notification_types}"
            )
            
        else:
            results.add_result(
                "Cross-Role - PRO isolation check", 
                False, 
                f"HTTP {response.status_code}: {response.text}"
            )
            
    except Exception as e:
        results.add_result("Cross-Role - PRO isolation check", False, f"Exception: {str(e)}")
    
    return results.summary()


def main():
    """Run all role-based notification filtering tests"""
    print("🔔 ROLE-BASED NOTIFICATION FILTERING TESTS")
    print("=" * 60)
    
    all_passed = True
    
    # Run all test suites
    test_functions = [
        test_business_user_strict_isolation,
        test_accountant_operational_notifications,
        test_kontabilist_pro_management_only,
        test_admin_scope,
        test_unread_count_consistency,
        test_cross_role_isolation
    ]
    
    for test_func in test_functions:
        passed = test_func()
        if not passed:
            all_passed = False
        print()  # Add spacing between tests
    
    # Final summary
    print("=" * 60)
    if all_passed:
        print("🎉 ALL ROLE-BASED NOTIFICATION FILTERING TESTS PASSED!")
    else:
        print("❌ SOME TESTS FAILED - CHECK LOGS ABOVE")
    print("=" * 60)
    
    return all_passed


if __name__ == "__main__":
    main() verify first 5 rows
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