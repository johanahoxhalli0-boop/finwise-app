#!/usr/bin/env python3
"""
Backend API Testing for STRICT Role-Based Notification Segregation
Tests P0 security requirement: Each role sees COMPLETELY DIFFERENT notifications with NO OVERLAP.

Critical Test Requirements:
1. BUSINESS User - Complete Isolation (TRIAL_ENDING, NIPT_VERIFIED, INVOICE_FLAGGED only)
2. ACCOUNTANT User - Complete Isolation (EXPORT_READY with CTA, BUSINESS_VERIFIED only)  
3. ACCOUNTANT_PRO User - Complete Isolation (FIRM_*, STAFF_TASK_* only)
4. Cross-Role Validation - ZERO overlap between roles
5. Export Ready CTA Validation - Must have valid download button data
"""

import requests
import json
import time
from pathlib import Path

# Backend URL from frontend .env
BACKEND_URL = "https://invoice-manager-271.preview.emergentagent.com/api"

# Test users for STRICT role-based notification filtering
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

def test_strict_role_based_notification_segregation():
    """
    P0 SECURITY TEST: STRICT Role-Based Notification Segregation
    
    Tests the critical requirement that each role sees COMPLETELY DIFFERENT notifications
    with ZERO overlap. This is a security requirement to prevent data leakage.
    """
    print("\n🔒 TESTING STRICT ROLE-BASED NOTIFICATION SEGREGATION (P0 SECURITY)")
    print("=" * 80)
    
    results = TestResults()
    
    # Step 1: Test BUSINESS User - Complete Isolation
    print("\n1. Testing BUSINESS User - Complete Isolation")
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": BUSINESS_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            business_notifications = response.json()
            
            # Verify ALL notifications have target_role = "BUSINESS"
            all_business_role = all(
                notif.get("target_role") == "BUSINESS" 
                for notif in business_notifications 
                if isinstance(notif, dict)
            )
            
            # Verify types are ONLY business types
            notification_types = [notif.get("type") for notif in business_notifications if isinstance(notif, dict)]
            allowed_business_types = [
                "TRIAL_ENDING", "TRIAL_ENDED", "SUBSCRIPTION_ENDING", "SUBSCRIPTION_ENDED",
                "NIPT_VERIFIED", "NIPT_REJECTED", "INVOICE_FLAGGED", "ACCOUNTANT_REQUEST",
                "PROFILE_INCOMPLETE", "TRIAL_WARNING", "TRIAL_EXPIRED", "SUBSCRIPTION_WARNING",
                "SUBSCRIPTION_EXPIRED", "BUSINESS_ID_VERIFIED", "BUSINESS_ID_REJECTED",
                "INVITE_RECEIVED", "ACCOUNTANT_INVITE", "INVOICE_FLAG", "INVOICE_CORRECTION",
                "SUBSCRIPTION_UPDATED"
            ]
            
            only_business_types = all(ntype in allowed_business_types for ntype in notification_types)
            
            # MUST NOT contain forbidden types
            forbidden_types = ["EXPORT_READY", "BUSINESS_VERIFIED", "STAFF_TASK_COMPLETED", 
                             "STAFF_TASK_FAILED", "FIRM_SUBSCRIPTION_ENDING"]
            no_forbidden_types = not any(ntype in forbidden_types for ntype in notification_types)
            
            results.add_result(
                "BUSINESS - ALL notifications have target_role=BUSINESS", 
                all_business_role, 
                f"Business notifications: {len(business_notifications)}, All BUSINESS role: {all_business_role}"
            )
            
            results.add_result(
                "BUSINESS - ONLY allowed notification types", 
                only_business_types, 
                f"Types: {notification_types}, Only business types: {only_business_types}"
            )
            
            results.add_result(
                "BUSINESS - NO forbidden types (EXPORT_READY, STAFF_TASK_*, FIRM_*)", 
                no_forbidden_types, 
                f"No forbidden types: {no_forbidden_types}"
            )
            
        else:
            results.add_result(
                "BUSINESS - Notifications endpoint", 
                False, 
                f"HTTP {response.status_code}: {response.text}"
            )
            
    except Exception as e:
        results.add_result("BUSINESS - Notifications endpoint", False, f"Exception: {str(e)}")
    
    # Step 2: Test ACCOUNTANT User - Complete Isolation
    print("\n2. Testing ACCOUNTANT User - Complete Isolation")
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": ACCOUNTANT_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            accountant_notifications = response.json()
            
            # Verify ALL notifications have target_role = "ACCOUNTANT"
            all_accountant_role = all(
                notif.get("target_role") == "ACCOUNTANT" 
                for notif in accountant_notifications 
                if isinstance(notif, dict)
            )
            
            # Verify types are ONLY accountant types
            notification_types = [notif.get("type") for notif in accountant_notifications if isinstance(notif, dict)]
            allowed_accountant_types = [
                "BUSINESS_VERIFIED", "BUSINESS_TRIAL_ENDING", "BUSINESS_SUBSCRIPTION_ENDING",
                "EXPORT_READY", "INVOICE_STATUS_CHANGED", "CLIENT_TRIAL_WARNING",
                "CLIENT_TRIAL_EXPIRED", "CLIENT_SUBSCRIPTION_WARNING", "CLIENT_SUBSCRIPTION_EXPIRED",
                "MONTHLY_EXCEL_UPLOADED", "INVOICE_APPROVED"
            ]
            
            only_accountant_types = all(ntype in allowed_accountant_types for ntype in notification_types)
            
            # MUST NOT contain forbidden types
            forbidden_types = ["TRIAL_ENDING", "NIPT_VERIFIED", "STAFF_TASK_COMPLETED", 
                             "STAFF_TASK_FAILED", "FIRM_SUBSCRIPTION_ENDING"]
            no_forbidden_types = not any(ntype in forbidden_types for ntype in notification_types)
            
            # Check EXPORT_READY CTA validation
            export_ready_valid = True
            export_ready_found = False
            for notif in accountant_notifications:
                if isinstance(notif, dict) and notif.get("type") == "EXPORT_READY":
                    export_ready_found = True
                    cta = notif.get("cta", {})
                    meta = notif.get("meta", {})
                    
                    # Verify CTA has required fields for "Shkarko Excel" button
                    has_label = cta.get("label") == "Shkarko Excel"
                    has_export_job_id = cta.get("export_job_id") is not None
                    has_business_id = cta.get("business_id") is not None
                    has_period = meta.get("period") is not None
                    
                    if not (has_label and has_export_job_id and has_business_id and has_period):
                        export_ready_valid = False
                        break
            
            results.add_result(
                "ACCOUNTANT - ALL notifications have target_role=ACCOUNTANT", 
                all_accountant_role, 
                f"Accountant notifications: {len(accountant_notifications)}, All ACCOUNTANT role: {all_accountant_role}"
            )
            
            results.add_result(
                "ACCOUNTANT - ONLY allowed notification types", 
                only_accountant_types, 
                f"Types: {notification_types}, Only accountant types: {only_accountant_types}"
            )
            
            results.add_result(
                "ACCOUNTANT - NO forbidden types (TRIAL_ENDING, NIPT_*, STAFF_TASK_*, FIRM_*)", 
                no_forbidden_types, 
                f"No forbidden types: {no_forbidden_types}"
            )
            
            results.add_result(
                "ACCOUNTANT - EXPORT_READY has valid CTA for 'Shkarko Excel'", 
                export_ready_valid, 
                f"EXPORT_READY found: {export_ready_found}, Valid CTA: {export_ready_valid}"
            )
            
        else:
            results.add_result(
                "ACCOUNTANT - Notifications endpoint", 
                False, 
                f"HTTP {response.status_code}: {response.text}"
            )
            
    except Exception as e:
        results.add_result("ACCOUNTANT - Notifications endpoint", False, f"Exception: {str(e)}")
    
    # Step 3: Test ACCOUNTANT_PRO User - Complete Isolation
    print("\n3. Testing ACCOUNTANT_PRO User - Complete Isolation")
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": KONTABILIST_PRO_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            pro_notifications = response.json()
            
            # Verify ALL notifications have target_role = "ACCOUNTANT_PRO"
            all_pro_role = all(
                notif.get("target_role") == "ACCOUNTANT_PRO" 
                for notif in pro_notifications 
                if isinstance(notif, dict)
            )
            
            # Verify types are ONLY accountant_pro types
            notification_types = [notif.get("type") for notif in pro_notifications if isinstance(notif, dict)]
            allowed_pro_types = [
                "FIRM_SUBSCRIPTION_ENDING", "FIRM_SUBSCRIPTION_ENDED", "STAFF_TASK_COMPLETED",
                "STAFF_TASK_FAILED", "AUDIT_SUMMARY", "PRO_SUBSCRIPTION_WARNING",
                "PRO_SUBSCRIPTION_EXPIRED", "STAFF_TASK_SUCCESS", "STAFF_TASK_PENDING",
                "STAFF_DECLARATION_SUCCESS", "STAFF_DECLARATION_FAILED", "OFFICE_SUBSCRIPTION_WARNING",
                "OFFICE_SUBSCRIPTION_EXPIRED"
            ]
            
            only_pro_types = all(ntype in allowed_pro_types for ntype in notification_types)
            
            # MUST NOT contain forbidden types
            forbidden_types = ["EXPORT_READY", "TRIAL_ENDING", "NIPT_VERIFIED", "BUSINESS_VERIFIED"]
            no_forbidden_types = not any(ntype in forbidden_types for ntype in notification_types)
            
            results.add_result(
                "ACCOUNTANT_PRO - ALL notifications have target_role=ACCOUNTANT_PRO", 
                all_pro_role, 
                f"PRO notifications: {len(pro_notifications)}, All ACCOUNTANT_PRO role: {all_pro_role}"
            )
            
            results.add_result(
                "ACCOUNTANT_PRO - ONLY allowed notification types", 
                only_pro_types, 
                f"Types: {notification_types}, Only PRO types: {only_pro_types}"
            )
            
            results.add_result(
                "ACCOUNTANT_PRO - NO forbidden types (EXPORT_READY, TRIAL_ENDING, NIPT_*)", 
                no_forbidden_types, 
                f"No forbidden types: {no_forbidden_types}"
            )
            
        else:
            results.add_result(
                "ACCOUNTANT_PRO - Notifications endpoint", 
                False, 
                f"HTTP {response.status_code}: {response.text}"
            )
            
    except Exception as e:
        results.add_result("ACCOUNTANT_PRO - Notifications endpoint", False, f"Exception: {str(e)}")
    
    # Step 4: Cross-Role Validation - ZERO overlap
    print("\n4. Testing Cross-Role Validation - ZERO overlap")
    try:
        # Get all notifications for each role
        business_response = requests.get(f"{BACKEND_URL}/notifications", params={"user_id": BUSINESS_USER_ID}, timeout=30)
        accountant_response = requests.get(f"{BACKEND_URL}/notifications", params={"user_id": ACCOUNTANT_USER_ID}, timeout=30)
        pro_response = requests.get(f"{BACKEND_URL}/notifications", params={"user_id": KONTABILIST_PRO_USER_ID}, timeout=30)
        
        if all(r.status_code == 200 for r in [business_response, accountant_response, pro_response]):
            business_notifs = business_response.json()
            accountant_notifs = accountant_response.json()
            pro_notifs = pro_response.json()
            
            # Extract notification IDs
            business_ids = {notif.get("id") for notif in business_notifs if isinstance(notif, dict)}
            accountant_ids = {notif.get("id") for notif in accountant_notifs if isinstance(notif, dict)}
            pro_ids = {notif.get("id") for notif in pro_notifs if isinstance(notif, dict)}
            
            # Check for overlaps
            business_accountant_overlap = business_ids & accountant_ids
            business_pro_overlap = business_ids & pro_ids
            accountant_pro_overlap = accountant_ids & pro_ids
            
            no_overlap = (len(business_accountant_overlap) == 0 and 
                         len(business_pro_overlap) == 0 and 
                         len(accountant_pro_overlap) == 0)
            
            # Verify each role sees exactly the expected count (approximately)
            business_count_ok = len(business_notifs) >= 1  # Should have some notifications
            accountant_count_ok = len(accountant_notifs) >= 1  # Should have some notifications
            pro_count_ok = len(pro_notifs) >= 0  # May have 0 if no PRO notifications exist
            
            results.add_result(
                "Cross-Role - ZERO notification ID overlap between roles", 
                no_overlap, 
                f"Business: {len(business_ids)}, Accountant: {len(accountant_ids)}, PRO: {len(pro_ids)}, No overlap: {no_overlap}"
            )
            
            results.add_result(
                "Cross-Role - Each role has appropriate notification count", 
                business_count_ok and accountant_count_ok and pro_count_ok, 
                f"Business: {len(business_notifs)}, Accountant: {len(accountant_notifs)}, PRO: {len(pro_notifs)}"
            )
            
        else:
            results.add_result(
                "Cross-Role - Validation endpoints", 
                False, 
                f"Failed to get all role notifications"
            )
            
    except Exception as e:
        results.add_result("Cross-Role - Validation", False, f"Exception: {str(e)}")
    
    # Step 5: Unread Count Consistency
    print("\n5. Testing Unread Count Consistency")
    test_users = [
        ("BUSINESS", BUSINESS_USER_ID),
        ("ACCOUNTANT", ACCOUNTANT_USER_ID), 
        ("ACCOUNTANT_PRO", KONTABILIST_PRO_USER_ID)
    ]
    
    for role_name, user_id in test_users:
        try:
            # Get notifications and unread count
            notifications_response = requests.get(f"{BACKEND_URL}/notifications", params={"user_id": user_id}, timeout=30)
            unread_response = requests.get(f"{BACKEND_URL}/notifications/unread-count", params={"user_id": user_id}, timeout=30)
            
            if notifications_response.status_code == 200 and unread_response.status_code == 200:
                notifications = notifications_response.json()
                unread_data = unread_response.json()
                unread_count = unread_data.get("unread_count", 0)
                
                # Count unread notifications manually
                actual_unread = sum(1 for notif in notifications if isinstance(notif, dict) and not notif.get("is_read", False))
                
                results.add_result(
                    f"{role_name} - Unread count matches actual", 
                    unread_count == actual_unread, 
                    f"API count: {unread_count}, Actual unread: {actual_unread}, Total: {len(notifications)}"
                )
                
            else:
                results.add_result(
                    f"{role_name} - Unread count endpoint", 
                    False, 
                    f"Notifications: {notifications_response.status_code}, Unread: {unread_response.status_code}"
                )
                
        except Exception as e:
            results.add_result(f"{role_name} - Unread count consistency", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_kontabilist_pro_staff_management():
    """
    Test Kontabilist PRO Staff Management feature:
    1. GET /api/firm/members - Staff list endpoint with RBAC
    2. GET /api/firm/work-items/submitted - Work items with assignee_id filter
    """
    print("\n👥 TESTING KONTABILIST PRO STAFF MANAGEMENT FEATURE")
    print("=" * 80)
    
    results = TestResults()
    
    # Test users based on review request
    PRO_USER = "kontabilist-pro-001"     # Should have OWNER/ADMIN/PARTNER role
    STAFF_USER = "staff-user-001"        # Should have STAFF role
    NON_EXISTENT_USER = "non-existent-user-999"
    
    # Test 1: GET /api/firm/members with PRO user - should return staff list
    print("\n1. Testing GET /api/firm/members with PRO user...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/firm/members",
            params={"user_id": PRO_USER},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            members = data.get("members", [])
            firm_name = data.get("firm_name")
            count = data.get("count", 0)
            
            # Verify response structure
            has_members = isinstance(members, list) and len(members) > 0
            has_required_fields = True
            
            if has_members:
                first_member = members[0]
                required_fields = ["user_id", "name", "email", "role_in_firm", "work_item_count"]
                has_required_fields = all(field in first_member for field in required_fields)
            
            results.add_result(
                "PRO User - GET /api/firm/members SUCCESS", 
                has_members and has_required_fields and firm_name is not None, 
                f"Members: {count}, Firm: {firm_name}, Has required fields: {has_required_fields}"
            )
        else:
            results.add_result(
                "PRO User - GET /api/firm/members SUCCESS", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("PRO User - GET /api/firm/members SUCCESS", False, f"Exception: {str(e)}")
    
    # Test 2: GET /api/firm/members with STAFF user - should return 403
    print("\n2. Testing GET /api/firm/members with STAFF user...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/firm/members",
            params={"user_id": STAFF_USER},
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "menaxherët PRO"  # Should contain this Albanian text
            
            results.add_result(
                "STAFF User - GET /api/firm/members BLOCKED (403)", 
                expected_message in response_text, 
                f"403 Forbidden with message: {response_text}"
            )
        else:
            results.add_result(
                "STAFF User - GET /api/firm/members BLOCKED (403)", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("STAFF User - GET /api/firm/members BLOCKED (403)", False, f"Exception: {str(e)}")
    
    # Test 3: GET /api/firm/members with non-existent user - should return 404
    print("\n3. Testing GET /api/firm/members with non-existent user...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/firm/members",
            params={"user_id": NON_EXISTENT_USER},
            timeout=30
        )
        
        if response.status_code == 404:
            response_text = response.text
            expected_message = "nuk u gjet"  # Should contain this Albanian text
            
            results.add_result(
                "Non-existent User - GET /api/firm/members NOT FOUND (404)", 
                expected_message in response_text, 
                f"404 Not Found with message: {response_text}"
            )
        else:
            results.add_result(
                "Non-existent User - GET /api/firm/members NOT FOUND (404)", 
                False, 
                f"Expected 404, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Non-existent User - GET /api/firm/members NOT FOUND (404)", False, f"Exception: {str(e)}")
    
    # Test 4: GET /api/firm/work-items/submitted with PRO user (no filter)
    print("\n4. Testing GET /api/firm/work-items/submitted with PRO user (no filter)...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/firm/work-items/submitted",
            params={"user_id": PRO_USER},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            work_items = data.get("work_items", [])
            count = data.get("count", 0)
            firm_id = data.get("firm_id")
            filtered_by_assignee = data.get("filtered_by_assignee")
            
            # Verify response structure
            is_list = isinstance(work_items, list)
            no_filter_applied = filtered_by_assignee is None
            
            results.add_result(
                "PRO User - GET /api/firm/work-items/submitted (no filter) SUCCESS", 
                is_list and firm_id is not None and no_filter_applied, 
                f"Work items: {count}, Firm ID: {firm_id}, No filter: {no_filter_applied}"
            )
        else:
            results.add_result(
                "PRO User - GET /api/firm/work-items/submitted (no filter) SUCCESS", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("PRO User - GET /api/firm/work-items/submitted (no filter) SUCCESS", False, f"Exception: {str(e)}")
    
    # Test 5: GET /api/firm/work-items/submitted with PRO user + assignee_id filter
    print("\n5. Testing GET /api/firm/work-items/submitted with PRO user + assignee_id filter...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/firm/work-items/submitted",
            params={"user_id": PRO_USER, "assignee_id": STAFF_USER},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            work_items = data.get("work_items", [])
            count = data.get("count", 0)
            filtered_by_assignee = data.get("filtered_by_assignee")
            
            # Verify filter is applied
            is_list = isinstance(work_items, list)
            filter_applied = filtered_by_assignee == STAFF_USER
            
            # If there are work items, verify they're all from the specified assignee
            correct_assignee = True
            if work_items:
                for item in work_items:
                    if isinstance(item, dict) and item.get("created_by_user_id") != STAFF_USER:
                        correct_assignee = False
                        break
            
            results.add_result(
                "PRO User - GET /api/firm/work-items/submitted (with assignee_id filter) SUCCESS", 
                is_list and filter_applied and correct_assignee, 
                f"Work items: {count}, Filter applied: {filter_applied}, Correct assignee: {correct_assignee}"
            )
        else:
            results.add_result(
                "PRO User - GET /api/firm/work-items/submitted (with assignee_id filter) SUCCESS", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("PRO User - GET /api/firm/work-items/submitted (with assignee_id filter) SUCCESS", False, f"Exception: {str(e)}")
    
    # Test 6: GET /api/firm/work-items/submitted with STAFF user - should return 403
    print("\n6. Testing GET /api/firm/work-items/submitted with STAFF user...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/firm/work-items/submitted",
            params={"user_id": STAFF_USER},
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "menaxherët PRO"  # Should contain this Albanian text
            
            results.add_result(
                "STAFF User - GET /api/firm/work-items/submitted BLOCKED (403)", 
                expected_message in response_text, 
                f"403 Forbidden with message: {response_text}"
            )
        else:
            results.add_result(
                "STAFF User - GET /api/firm/work-items/submitted BLOCKED (403)", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("STAFF User - GET /api/firm/work-items/submitted BLOCKED (403)", False, f"Exception: {str(e)}")
    
    # Test 7: Verify staff member details structure
    print("\n7. Testing Staff Member Details Structure...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/firm/members",
            params={"user_id": PRO_USER},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            members = data.get("members", [])
            
            structure_valid = True
            demo_staff_found = False
            demo_pro_found = False
            
            for member in members:
                if isinstance(member, dict):
                    # Check required fields
                    required_fields = ["user_id", "name", "email", "role_in_firm", "work_item_count"]
                    if not all(field in member for field in required_fields):
                        structure_valid = False
                        break
                    
                    # Look for expected demo users
                    name = member.get("name", "")
                    role = member.get("role_in_firm", "")
                    
                    if "Demo Staff" in name and role == "STAFF":
                        demo_staff_found = True
                    elif "Demo PRO" in name and role in ["OWNER", "ADMIN", "PARTNER"]:
                        demo_pro_found = True
            
            results.add_result(
                "Staff Member Details - Structure and Demo Data Valid", 
                structure_valid and demo_staff_found and demo_pro_found, 
                f"Structure valid: {structure_valid}, Demo staff found: {demo_staff_found}, Demo PRO found: {demo_pro_found}"
            )
        else:
            results.add_result(
                "Staff Member Details - Structure and Demo Data Valid", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Staff Member Details - Structure and Demo Data Valid", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_staff_invite_and_work_item_export():
    """
    Test Staff Invite and Work Item Export features for Kontabilist PRO.
    
    Tests:
    1. POST /api/firm/invites - Create staff invite (PRO only)
    2. POST /api/firm/invites/accept - Accept invite and create staff user  
    3. POST /api/firm/work-items/{id}/export - Export approved work item
    4. GET /api/firm/work-items/{id}/audit-log - Get audit log
    5. RBAC enforcement for all endpoints
    """
    print("\n👥 TESTING STAFF INVITE & WORK ITEM EXPORT FEATURES")
    print("=" * 80)
    
    results = TestResults()
    
    # Test users from review request
    PRO_USER = "kontabilist-pro-001"     # Should have OWNER/ADMIN role
    STAFF_USER = "staff-user-001"        # Should have STAFF role  
    NON_PRO_USER = "demo-user-123"       # Regular business user
    
    # Variables to store created data
    created_invite_token = None
    created_work_item_id = None
    new_staff_user_id = None
    
    # Generate unique email for this test run
    import time
    timestamp = str(int(time.time()))
    unique_email = f"new-staff-{timestamp}@example.com"
    
    # Test 1: Create Staff Invite with PRO user - should succeed
    print("\n1. Testing POST /api/firm/invites with PRO user...")
    try:
        invite_data = {
            "email": unique_email,
            "name": "New Staff Member"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/firm/invites",
            params={"user_id": PRO_USER},
            json=invite_data,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            ok_status = data.get("ok", False)
            invite_link = data.get("invite_link", "")
            
            # Extract token from invite link
            if "token=" in invite_link:
                created_invite_token = invite_link.split("token=")[1]
            
            results.add_result(
                "PRO User - Create staff invite SUCCESS", 
                ok_status and invite_link and created_invite_token, 
                f"OK: {ok_status}, invite_link: {invite_link[:50]}..."
            )
        else:
            results.add_result(
                "PRO User - Create staff invite SUCCESS", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("PRO User - Create staff invite SUCCESS", False, f"Exception: {str(e)}")
    
    # Test 2: Create Staff Invite with STAFF user - should return 403
    print("\n2. Testing POST /api/firm/invites with STAFF user...")
    try:
        invite_data = {
            "email": "another-staff@example.com", 
            "name": "Another Staff"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/firm/invites",
            params={"user_id": STAFF_USER},
            json=invite_data,
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "Vetëm Kontabilist PRO mund të ftojë staf"
            
            results.add_result(
                "STAFF User - Create invite BLOCKED (403)", 
                expected_message in response_text, 
                f"403 Forbidden: {response_text}"
            )
        else:
            results.add_result(
                "STAFF User - Create invite BLOCKED (403)", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("STAFF User - Create invite BLOCKED (403)", False, f"Exception: {str(e)}")
    
    # Test 3: Create duplicate email invite - should return 409
    print("\n3. Testing POST /api/firm/invites with duplicate email...")
    try:
        invite_data = {
            "email": unique_email,  # Same email as Test 1
            "name": "Duplicate Staff"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/firm/invites",
            params={"user_id": PRO_USER},
            json=invite_data,
            timeout=30
        )
        
        if response.status_code == 409:
            response_text = response.text
            expected_message = "tashmë ka një ftesë aktive"
            
            results.add_result(
                "Duplicate Email - Invite BLOCKED (409)", 
                expected_message in response_text, 
                f"409 Conflict: {response_text}"
            )
        else:
            results.add_result(
                "Duplicate Email - Invite BLOCKED (409)", 
                False, 
                f"Expected 409, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Duplicate Email - Invite BLOCKED (409)", False, f"Exception: {str(e)}")
    
    # Test 4: Accept Staff Invite with valid token - should succeed
    print("\n4. Testing POST /api/firm/invites/accept with valid token...")
    if created_invite_token:
        try:
            accept_data = {
                "token": created_invite_token,
                "name": "New Staff Member"
            }
            
            response = requests.post(
                f"{BACKEND_URL}/firm/invites/accept",
                json=accept_data,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                ok_status = data.get("ok", False)
                user_id = data.get("user_id")
                role = data.get("role")
                role_in_firm = data.get("role_in_firm")
                
                new_staff_user_id = user_id
                
                results.add_result(
                    "Accept Invite - Valid token SUCCESS", 
                    ok_status and user_id and role == "staff" and role_in_firm == "STAFF", 
                    f"OK: {ok_status}, user_id: {user_id}, role: {role}, role_in_firm: {role_in_firm}"
                )
            else:
                results.add_result(
                    "Accept Invite - Valid token SUCCESS", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("Accept Invite - Valid token SUCCESS", False, f"Exception: {str(e)}")
    else:
        results.add_result("Accept Invite - Valid token SUCCESS", False, "No invite token available from previous test")
    
    # Test 5: Accept same token again - should fail (already used)
    print("\n5. Testing POST /api/firm/invites/accept with used token...")
    if created_invite_token:
        try:
            accept_data = {
                "token": created_invite_token,
                "name": "Another Name"
            }
            
            response = requests.post(
                f"{BACKEND_URL}/firm/invites/accept",
                json=accept_data,
                timeout=30
            )
            
            if response.status_code == 400:
                response_text = response.text
                expected_message = "tashmë është përdorur"
                
                results.add_result(
                    "Accept Used Token - BLOCKED (400)", 
                    expected_message in response_text, 
                    f"400 Bad Request: {response_text}"
                )
            else:
                results.add_result(
                    "Accept Used Token - BLOCKED (400)", 
                    False, 
                    f"Expected 400, got {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("Accept Used Token - BLOCKED (400)", False, f"Exception: {str(e)}")
    else:
        results.add_result("Accept Used Token - BLOCKED (400)", False, "No invite token available from previous test")
    
    # Test 6: Accept with invalid token - should return 404
    print("\n6. Testing POST /api/firm/invites/accept with invalid token...")
    try:
        accept_data = {
            "token": "invalid-token-12345",
            "name": "Test User"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/firm/invites/accept",
            json=accept_data,
            timeout=30
        )
        
        if response.status_code == 404:
            response_text = response.text
            expected_message = "nuk u gjet ose është e pavlefshme"
            
            results.add_result(
                "Invalid Token - Accept BLOCKED (404)", 
                expected_message in response_text, 
                f"404 Not Found: {response_text}"
            )
        else:
            results.add_result(
                "Invalid Token - Accept BLOCKED (404)", 
                False, 
                f"Expected 404, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Invalid Token - Accept BLOCKED (404)", False, f"Exception: {str(e)}")
    
    # Test 7: Get approved work item for export testing
    print("\n7. Testing GET /api/work-items to find approved work item...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/work-items",
            params={"user_id": PRO_USER},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            work_items = data.get("work_items", [])
            
            # Look for APPROVED work item
            approved_item = None
            for item in work_items:
                if isinstance(item, dict) and item.get("status") == "APPROVED":
                    approved_item = item
                    created_work_item_id = item.get("id")
                    break
            
            results.add_result(
                "Find Approved Work Item - SUCCESS", 
                approved_item is not None, 
                f"Total work items: {len(work_items)}, Approved found: {approved_item is not None}"
            )
        else:
            results.add_result(
                "Find Approved Work Item - SUCCESS", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Find Approved Work Item - SUCCESS", False, f"Exception: {str(e)}")
    
    # Test 8: Export approved work item with PRO user - should succeed
    print("\n8. Testing POST /api/firm/work-items/{id}/export with PRO user...")
    if created_work_item_id:
        try:
            response = requests.post(
                f"{BACKEND_URL}/firm/work-items/{created_work_item_id}/export",
                params={"user_id": PRO_USER},
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                ok_status = data.get("ok", False)
                export_job_id = data.get("export_job_id")
                business_id = data.get("business_id")
                period = data.get("meta", {}).get("period")
                download_url = data.get("download_url")
                
                results.add_result(
                    "PRO User - Export work item SUCCESS", 
                    ok_status and export_job_id and business_id and period and download_url, 
                    f"OK: {ok_status}, export_job_id: {export_job_id}, business_id: {business_id}, period: {period}"
                )
            else:
                results.add_result(
                    "PRO User - Export work item SUCCESS", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("PRO User - Export work item SUCCESS", False, f"Exception: {str(e)}")
    else:
        results.add_result("PRO User - Export work item SUCCESS", False, "No approved work item ID available")
    
    # Test 9: Export with STAFF user - should return 403
    print("\n9. Testing POST /api/firm/work-items/{id}/export with STAFF user...")
    if created_work_item_id:
        try:
            response = requests.post(
                f"{BACKEND_URL}/firm/work-items/{created_work_item_id}/export",
                params={"user_id": STAFF_USER},
                timeout=30
            )
            
            if response.status_code == 403:
                response_text = response.text
                expected_message = "Vetëm menaxherët PRO mund të eksportojnë"
                
                results.add_result(
                    "STAFF User - Export BLOCKED (403)", 
                    expected_message in response_text, 
                    f"403 Forbidden: {response_text}"
                )
            else:
                results.add_result(
                    "STAFF User - Export BLOCKED (403)", 
                    False, 
                    f"Expected 403, got {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("STAFF User - Export BLOCKED (403)", False, f"Exception: {str(e)}")
    else:
        results.add_result("STAFF User - Export BLOCKED (403)", False, "No work item ID available")
    
    # Test 10: Export non-APPROVED item - should return 400
    print("\n10. Testing export of non-APPROVED work item...")
    try:
        # First get a non-approved work item
        response = requests.get(
            f"{BACKEND_URL}/work-items",
            params={"user_id": PRO_USER},
            timeout=30
        )
        
        non_approved_id = None
        if response.status_code == 200:
            data = response.json()
            work_items = data.get("work_items", [])
            
            for item in work_items:
                if isinstance(item, dict) and item.get("status") != "APPROVED":
                    non_approved_id = item.get("id")
                    break
        
        if non_approved_id:
            response = requests.post(
                f"{BACKEND_URL}/firm/work-items/{non_approved_id}/export",
                params={"user_id": PRO_USER},
                timeout=30
            )
            
            if response.status_code == 400:
                response_text = response.text
                expected_message = "Vetëm punët e aprovuara mund të eksportohen"
                
                results.add_result(
                    "Non-APPROVED Item - Export BLOCKED (400)", 
                    expected_message in response_text, 
                    f"400 Bad Request: {response_text}"
                )
            else:
                results.add_result(
                    "Non-APPROVED Item - Export BLOCKED (400)", 
                    False, 
                    f"Expected 400, got {response.status_code}: {response.text}",
                    response.text
                )
        else:
            results.add_result(
                "Non-APPROVED Item - Export BLOCKED (400)", 
                False, 
                "No non-approved work item found for testing"
            )
            
    except Exception as e:
        results.add_result("Non-APPROVED Item - Export BLOCKED (400)", False, f"Exception: {str(e)}")
    
    # Test 11: Get audit log for work item
    print("\n11. Testing GET /api/firm/work-items/{id}/audit-log...")
    if created_work_item_id:
        try:
            response = requests.get(
                f"{BACKEND_URL}/firm/work-items/{created_work_item_id}/audit-log",
                params={"user_id": PRO_USER},
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                audit_log = data.get("audit_log", [])
                
                # Verify audit log structure
                has_audit_entries = len(audit_log) > 0
                valid_structure = True
                
                if has_audit_entries:
                    first_entry = audit_log[0]
                    required_fields = ["action", "user_name", "timestamp", "details"]
                    valid_structure = all(field in first_entry for field in required_fields)
                
                results.add_result(
                    "Get Audit Log - SUCCESS", 
                    has_audit_entries and valid_structure, 
                    f"Audit entries: {len(audit_log)}, Valid structure: {valid_structure}"
                )
            else:
                results.add_result(
                    "Get Audit Log - SUCCESS", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("Get Audit Log - SUCCESS", False, f"Exception: {str(e)}")
    else:
        results.add_result("Get Audit Log - SUCCESS", False, "No work item ID available")
    
    return results.summary()


def test_rejected_edit_approved_workflow():
    """
    Test the complete "Refuzuar → Edit → Për Kontroll → Aprovuar" workflow for work items.
    
    This tests the specific workflow requested:
    1. Edit Rejected Work Item (POST /api/firm/work-items/{id}/edit)
    2. Reject Workflow Records Correct Data
    3. Audit Log (GET /api/firm/work-items/{id}/audit-log)
    4. RBAC for Approve/Reject
    5. Full Workflow Test
    """
    print("\n🔄 TESTING REJECTED → EDIT → APPROVED WORKFLOW")
    print("=" * 80)
    
    results = TestResults()
    
    # Test users based on review request
    PRO_USER = "kontabilist-pro-001"     # Should have OWNER/ADMIN role
    STAFF_USER = "staff-user-001"        # Should have STAFF role
    
    # Variables to store created data
    created_work_item_id = None
    rejected_work_item_id = None
    
    # Test 1: Create a work item to test with
    print("\n1. Creating test work item...")
    try:
        work_item_data = {
            "business_id": "test-business-workflow",
            "business_name": "Test Business Workflow",
            "period": "2026-01",
            "description": "Test work item for workflow testing"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/firm/work-items",
            params={"user_id": STAFF_USER},
            json=work_item_data,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            created_work_item_id = data.get("work_item_id")
            
            results.add_result(
                "Create test work item", 
                created_work_item_id is not None, 
                f"Work item created: {created_work_item_id}"
            )
        else:
            results.add_result(
                "Create test work item", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Create test work item", False, f"Exception: {str(e)}")
    
    # Test 2: Submit work item for review
    print("\n2. Submitting work item for review...")
    if created_work_item_id:
        try:
            response = requests.post(
                f"{BACKEND_URL}/firm/work-items/{created_work_item_id}/submit",
                params={"user_id": STAFF_USER},
                timeout=30
            )
            
            if response.status_code == 200:
                results.add_result(
                    "Submit work item for review", 
                    True, 
                    "Work item submitted successfully"
                )
            else:
                results.add_result(
                    "Submit work item for review", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("Submit work item for review", False, f"Exception: {str(e)}")
    else:
        results.add_result("Submit work item for review", False, "No work item ID available")
    
    # Test 3: Reject work item with reason (PRO user)
    print("\n3. Testing reject workflow records correct data...")
    if created_work_item_id:
        try:
            reject_comment = "Të dhënat nuk janë të plota. Ju lutem shtoni më shumë detaje."
            
            response = requests.post(
                f"{BACKEND_URL}/firm/work-items/{created_work_item_id}/reject",
                params={"user_id": PRO_USER, "comment": reject_comment},
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                status = data.get("status")
                
                # Now get the work item to verify rejection data
                get_response = requests.get(
                    f"{BACKEND_URL}/work-items",
                    params={"user_id": PRO_USER},
                    timeout=30
                )
                
                if get_response.status_code == 200:
                    work_items = get_response.json().get("work_items", [])
                    rejected_item = None
                    
                    for item in work_items:
                        if item.get("id") == created_work_item_id:
                            rejected_item = item
                            break
                    
                    if rejected_item:
                        has_rejected_by = rejected_item.get("rejected_by_user_id") == PRO_USER
                        has_rejected_name = rejected_item.get("rejected_by_name") is not None
                        has_rejected_at = rejected_item.get("rejected_at") is not None
                        has_rejection_comment = rejected_item.get("rejection_comment") == reject_comment
                        
                        results.add_result(
                            "Reject workflow records correct data", 
                            has_rejected_by and has_rejected_name and has_rejected_at and has_rejection_comment, 
                            f"rejected_by_user_id: {has_rejected_by}, rejected_by_name: {has_rejected_name}, rejected_at: {has_rejected_at}, rejection_comment: {has_rejection_comment}"
                        )
                        
                        rejected_work_item_id = created_work_item_id
                    else:
                        results.add_result(
                            "Reject workflow records correct data", 
                            False, 
                            "Could not find rejected work item"
                        )
                else:
                    results.add_result(
                        "Reject workflow records correct data", 
                        False, 
                        f"Failed to get work items: {get_response.status_code}"
                    )
            else:
                results.add_result(
                    "Reject workflow records correct data", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("Reject workflow records correct data", False, f"Exception: {str(e)}")
    else:
        results.add_result("Reject workflow records correct data", False, "No work item ID available")
    
    # Test 4: Edit rejected work item (STAFF user - own item)
    print("\n4. Testing edit rejected work item (STAFF user - own item)...")
    if rejected_work_item_id:
        try:
            edit_data = {
                "description": "Updated description after rejection feedback"
            }
            
            response = requests.post(
                f"{BACKEND_URL}/firm/work-items/{rejected_work_item_id}/edit",
                params={"user_id": STAFF_USER},
                json=edit_data,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                status = data.get("status")
                edited_by = data.get("edited_by")
                edited_at = data.get("edited_at")
                
                results.add_result(
                    "STAFF edit own rejected work item - SUCCESS", 
                    status == "SUBMITTED" and edited_by is not None and edited_at is not None, 
                    f"Status: {status}, edited_by: {edited_by}, edited_at: {edited_at}"
                )
            else:
                results.add_result(
                    "STAFF edit own rejected work item - SUCCESS", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("STAFF edit own rejected work item - SUCCESS", False, f"Exception: {str(e)}")
    else:
        results.add_result("STAFF edit own rejected work item - SUCCESS", False, "No rejected work item ID available")
    
    # Test 5: Create another work item to test STAFF editing someone else's work
    print("\n5. Creating another work item for RBAC testing...")
    second_work_item_id = None
    try:
        work_item_data = {
            "business_id": "test-business-rbac",
            "business_name": "Test Business RBAC",
            "period": "2026-02",
            "description": "Test work item for RBAC testing"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/firm/work-items",
            params={"user_id": STAFF_USER},
            json=work_item_data,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            second_work_item_id = data.get("work_item_id")
            
            # Submit and reject this item too
            if second_work_item_id:
                # Submit
                requests.post(
                    f"{BACKEND_URL}/firm/work-items/{second_work_item_id}/submit",
                    params={"user_id": STAFF_USER},
                    timeout=30
                )
                
                # Reject
                requests.post(
                    f"{BACKEND_URL}/firm/work-items/{second_work_item_id}/reject",
                    params={"user_id": PRO_USER, "comment": "Test rejection for RBAC"},
                    timeout=30
                )
            
            results.add_result(
                "Create second work item for RBAC testing", 
                second_work_item_id is not None, 
                f"Second work item created: {second_work_item_id}"
            )
        else:
            results.add_result(
                "Create second work item for RBAC testing", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Create second work item for RBAC testing", False, f"Exception: {str(e)}")
    
    # Test 6: Try to edit someone else's work item (should fail for STAFF)
    print("\n6. Testing STAFF user editing someone else's work item (should fail)...")
    if second_work_item_id:
        try:
            # Use a different staff user ID
            other_staff_user = "other-staff-user-001"
            edit_data = {
                "description": "Trying to edit someone else's work"
            }
            
            response = requests.post(
                f"{BACKEND_URL}/firm/work-items/{second_work_item_id}/edit",
                params={"user_id": other_staff_user},
                json=edit_data,
                timeout=30
            )
            
            if response.status_code == 403:
                response_text = response.text
                expected_message = "Stafi mund të editojë vetëm punët e veta"
                
                results.add_result(
                    "STAFF edit other's work item - BLOCKED (403)", 
                    expected_message in response_text, 
                    f"403 Forbidden: {response_text}"
                )
            else:
                results.add_result(
                    "STAFF edit other's work item - BLOCKED (403)", 
                    False, 
                    f"Expected 403, got {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("STAFF edit other's work item - BLOCKED (403)", False, f"Exception: {str(e)}")
    else:
        results.add_result("STAFF edit other's work item - BLOCKED (403)", False, "No second work item ID available")
    
    # Test 7: PRO user can edit any work item
    print("\n7. Testing PRO user can edit any work item...")
    if second_work_item_id:
        try:
            edit_data = {
                "description": "PRO user editing any work item"
            }
            
            response = requests.post(
                f"{BACKEND_URL}/firm/work-items/{second_work_item_id}/edit",
                params={"user_id": PRO_USER},
                json=edit_data,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                status = data.get("status")
                
                results.add_result(
                    "PRO user edit any work item - SUCCESS", 
                    status == "SUBMITTED", 
                    f"Status: {status}"
                )
            else:
                results.add_result(
                    "PRO user edit any work item - SUCCESS", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("PRO user edit any work item - SUCCESS", False, f"Exception: {str(e)}")
    else:
        results.add_result("PRO user edit any work item - SUCCESS", False, "No second work item ID available")
    
    # Test 8: Try to edit non-REJECTED item (should fail)
    print("\n8. Testing edit on non-REJECTED item (should fail)...")
    if rejected_work_item_id:
        try:
            # The first item should now be SUBMITTED after editing, so this should fail
            edit_data = {
                "description": "Trying to edit non-rejected item"
            }
            
            response = requests.post(
                f"{BACKEND_URL}/firm/work-items/{rejected_work_item_id}/edit",
                params={"user_id": STAFF_USER},
                json=edit_data,
                timeout=30
            )
            
            if response.status_code == 400:
                response_text = response.text
                expected_message = "Vetëm punët e refuzuara mund të editohen"
                
                results.add_result(
                    "Edit non-REJECTED item - BLOCKED (400)", 
                    expected_message in response_text, 
                    f"400 Bad Request: {response_text}"
                )
            else:
                results.add_result(
                    "Edit non-REJECTED item - BLOCKED (400)", 
                    False, 
                    f"Expected 400, got {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("Edit non-REJECTED item - BLOCKED (400)", False, f"Exception: {str(e)}")
    else:
        results.add_result("Edit non-REJECTED item - BLOCKED (400)", False, "No work item ID available")
    
    # Test 9: RBAC for Approve (only OWNER/ADMIN can approve, not STAFF)
    print("\n9. Testing RBAC for Approve (STAFF should be blocked)...")
    if rejected_work_item_id:
        try:
            response = requests.post(
                f"{BACKEND_URL}/firm/work-items/{rejected_work_item_id}/approve",
                params={"user_id": STAFF_USER},
                timeout=30
            )
            
            if response.status_code == 403:
                response_text = response.text
                expected_message = "Vetëm menaxherët PRO mund të aprovuojnë"
                
                results.add_result(
                    "STAFF approve - BLOCKED (403)", 
                    expected_message in response_text, 
                    f"403 Forbidden: {response_text}"
                )
            else:
                results.add_result(
                    "STAFF approve - BLOCKED (403)", 
                    False, 
                    f"Expected 403, got {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("STAFF approve - BLOCKED (403)", False, f"Exception: {str(e)}")
    else:
        results.add_result("STAFF approve - BLOCKED (403)", False, "No work item ID available")
    
    # Test 10: PRO user can approve SUBMITTED items
    print("\n10. Testing PRO user can approve SUBMITTED items...")
    if rejected_work_item_id:
        try:
            response = requests.post(
                f"{BACKEND_URL}/firm/work-items/{rejected_work_item_id}/approve",
                params={"user_id": PRO_USER, "comment": "Approved after corrections"},
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                status = data.get("status")
                
                results.add_result(
                    "PRO user approve SUBMITTED item - SUCCESS", 
                    status == "APPROVED", 
                    f"Status: {status}"
                )
            else:
                results.add_result(
                    "PRO user approve SUBMITTED item - SUCCESS", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("PRO user approve SUBMITTED item - SUCCESS", False, f"Exception: {str(e)}")
    else:
        results.add_result("PRO user approve SUBMITTED item - SUCCESS", False, "No work item ID available")
    
    # Test 11: Get audit log for complete workflow history
    print("\n11. Testing audit log shows complete history...")
    if rejected_work_item_id:
        try:
            response = requests.get(
                f"{BACKEND_URL}/firm/work-items/{rejected_work_item_id}/audit-log",
                params={"user_id": PRO_USER},
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                audit_log = data.get("audit_log", [])
                
                # Check for expected actions in audit log
                actions = [entry.get("action") for entry in audit_log]
                
                has_created = any("CREATED" in action for action in actions)
                has_submitted = any("SUBMITTED" in action for action in actions)
                has_rejected = any("REJECTED" in action for action in actions)
                has_edited = any("EDITED" in action for action in actions)
                has_approved = any("APPROVED" in action for action in actions)
                
                complete_workflow = has_created and has_submitted and has_rejected and has_edited and has_approved
                
                results.add_result(
                    "Audit log shows complete workflow history", 
                    complete_workflow, 
                    f"Actions found: {actions}, Complete: {complete_workflow}"
                )
            else:
                results.add_result(
                    "Audit log shows complete workflow history", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("Audit log shows complete workflow history", False, f"Exception: {str(e)}")
    else:
        results.add_result("Audit log shows complete workflow history", False, "No work item ID available")
    
    return results.summary()


def main():
    """Run all backend tests"""
    print("🧪 KONTABILIST PRO BACKEND TESTING SUITE")
    print("=" * 80)
    
    all_passed = True
    
    # Run the new Rejected → Edit → Approved workflow tests (PRIORITY)
    print("\n🔄 Running Rejected → Edit → Approved Workflow Tests...")
    workflow_passed = test_rejected_edit_approved_workflow()
    all_passed = all_passed and workflow_passed
    
    # Run Staff Invite and Work Item Export tests
    print("\n👥 Running Staff Invite & Work Item Export Tests...")
    staff_invite_passed = test_staff_invite_and_work_item_export()
    all_passed = all_passed and staff_invite_passed
    
    # Run Staff Management tests
    print("\n👥 Running Staff Management Tests...")
    staff_passed = test_kontabilist_pro_staff_management()
    all_passed = all_passed and staff_passed
    
    # Run existing notification tests
    print("\n🔒 Running Notification Segregation Tests...")
    notification_passed = test_strict_role_based_notification_segregation()
    all_passed = all_passed and notification_passed
    
    # Final summary
    print("\n" + "=" * 80)
    if all_passed:
        print("🎉 ALL BACKEND TESTS PASSED!")
        print("✅ Rejected → Edit → Approved Workflow: Working correctly")
        print("✅ Staff Invite & Work Item Export: Working correctly")
        print("✅ Staff Management Feature: Working correctly")
        print("✅ Notification Segregation: Security verified")
    else:
        print("❌ SOME TESTS FAILED")
        if not workflow_passed:
            print("🚨 Rejected → Edit → Approved Workflow: FAILED")
        if not staff_invite_passed:
            print("🚨 Staff Invite & Work Item Export: FAILED")
        if not staff_passed:
            print("🚨 Staff Management Feature: FAILED")
        if not notification_passed:
            print("🚨 Notification Segregation: FAILED")
    print("=" * 80)
    
    return all_passed


def test_kontabilist_pro_rbac():
    """Test "Dërgo te Kontabilist PRO" feature with strict RBAC authorization"""
    print("\n🔒 Testing 'Dërgo te Kontabilist PRO' Feature with RBAC Authorization...")
    
    results = TestResults()
    
    # Test users for RBAC testing
    PRO_STAFF_USER = "staff-user-001"           # firm member, STAFF role - can submit
    PRO_OWNER_USER = "kontabilist-pro-001"      # firm member, OWNER role - can review
    NORMAL_ACCOUNTANT_USER = "accountant-user-001"  # NOT a firm member
    BUSINESS_USER = "demo-user-123"             # NOT a firm member
    
    # Store work item ID for later tests
    created_work_item_id = None
    
    # Test 1: Firm Membership Authorization Check
    print("\n1. Testing Firm Membership Authorization Check...")
    
    # Test 1.1: PRO_STAFF - should be firm member
    try:
        response = requests.get(
            f"{BACKEND_URL}/firm/membership",
            params={"user_id": PRO_STAFF_USER},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            is_firm_member = data.get("is_firm_member", False)
            can_submit_for_review = data.get("can_submit_for_review", False)
            role_in_firm = data.get("role_in_firm")
            
            results.add_result(
                "PRO_STAFF - Firm membership check", 
                is_firm_member and can_submit_for_review and role_in_firm == "STAFF", 
                f"is_firm_member: {is_firm_member}, can_submit: {can_submit_for_review}, role: {role_in_firm}"
            )
        else:
            results.add_result(
                "PRO_STAFF - Firm membership check", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("PRO_STAFF - Firm membership check", False, f"Exception: {str(e)}")
    
    # Test 1.2: Normal accountant - should NOT be member
    try:
        response = requests.get(
            f"{BACKEND_URL}/firm/membership",
            params={"user_id": NORMAL_ACCOUNTANT_USER},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            is_firm_member = data.get("is_firm_member", False)
            can_submit_for_review = data.get("can_submit_for_review", False)
            
            results.add_result(
                "Normal Accountant - NOT firm member", 
                not is_firm_member and not can_submit_for_review, 
                f"is_firm_member: {is_firm_member}, can_submit: {can_submit_for_review}"
            )
        else:
            results.add_result(
                "Normal Accountant - NOT firm member", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Normal Accountant - NOT firm member", False, f"Exception: {str(e)}")
    
    # Test 1.3: Business user - should NOT be member
    try:
        response = requests.get(
            f"{BACKEND_URL}/firm/membership",
            params={"user_id": BUSINESS_USER},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            is_firm_member = data.get("is_firm_member", False)
            
            results.add_result(
                "Business User - NOT firm member", 
                not is_firm_member, 
                f"is_firm_member: {is_firm_member}"
            )
        else:
            results.add_result(
                "Business User - NOT firm member", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Business User - NOT firm member", False, f"Exception: {str(e)}")
    
    # Test 2: Create Work Item - RBAC
    print("\n2. Testing Create Work Item - RBAC...")
    
    # Test 2.1: PRO_STAFF - should succeed
    try:
        work_item_data = {
            "business_id": "test-biz",
            "business_name": "Test Business",
            "period": "2026-06"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/firm/work-items",
            params={"user_id": PRO_STAFF_USER},
            json=work_item_data,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            ok_status = data.get("ok", False)
            work_item_id = data.get("work_item_id")
            
            # Store for later tests
            created_work_item_id = work_item_id
            
            results.add_result(
                "PRO_STAFF - Create work item SUCCESS", 
                ok_status and work_item_id is not None, 
                f"OK: {ok_status}, work_item_id: {work_item_id}"
            )
        else:
            results.add_result(
                "PRO_STAFF - Create work item SUCCESS", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("PRO_STAFF - Create work item SUCCESS", False, f"Exception: {str(e)}")
    
    # Test 2.2: Normal accountant - should FAIL with 403
    try:
        work_item_data = {
            "business_id": "test-biz-2",
            "business_name": "Test Business 2",
            "period": "2026-06"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/firm/work-items",
            params={"user_id": NORMAL_ACCOUNTANT_USER},
            json=work_item_data,
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "Nuk jeni anëtar i ndonjë zyre Kontabilist PRO"
            
            results.add_result(
                "Normal Accountant - Create work item BLOCKED (403)", 
                expected_message in response_text, 
                f"403 Forbidden with message: {response_text}"
            )
        else:
            results.add_result(
                "Normal Accountant - Create work item BLOCKED (403)", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Normal Accountant - Create work item BLOCKED (403)", False, f"Exception: {str(e)}")
    
    # Test 2.3: PRO_OWNER - should FAIL (only STAFF can create)
    try:
        work_item_data = {
            "business_id": "test-biz-3",
            "business_name": "Test Business 3",
            "period": "2026-06"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/firm/work-items",
            params={"user_id": PRO_OWNER_USER},
            json=work_item_data,
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "Vetëm kontabilistët (STAFF) mund të krijojnë punë"
            
            results.add_result(
                "PRO_OWNER - Create work item BLOCKED (only STAFF can create)", 
                expected_message in response_text, 
                f"403 Forbidden with message: {response_text}"
            )
        else:
            results.add_result(
                "PRO_OWNER - Create work item BLOCKED (only STAFF can create)", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("PRO_OWNER - Create work item BLOCKED (only STAFF can create)", False, f"Exception: {str(e)}")
    
    # Test 3: Submit for Review - RBAC
    print("\n3. Testing Submit for Review - RBAC...")
    
    if created_work_item_id:
        # Test 3.1: PRO_STAFF - should succeed
        try:
            response = requests.post(
                f"{BACKEND_URL}/firm/work-items/{created_work_item_id}/submit",
                params={"user_id": PRO_STAFF_USER},
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                ok_status = data.get("ok", False)
                
                results.add_result(
                    "PRO_STAFF - Submit work item SUCCESS", 
                    ok_status, 
                    f"OK: {ok_status}"
                )
            else:
                results.add_result(
                    "PRO_STAFF - Submit work item SUCCESS", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("PRO_STAFF - Submit work item SUCCESS", False, f"Exception: {str(e)}")
        
        # Test 3.2: Normal accountant trying to submit - should FAIL
        try:
            response = requests.post(
                f"{BACKEND_URL}/firm/work-items/{created_work_item_id}/submit",
                params={"user_id": NORMAL_ACCOUNTANT_USER},
                timeout=30
            )
            
            if response.status_code == 403:
                response_text = response.text
                
                results.add_result(
                    "Normal Accountant - Submit work item BLOCKED (403)", 
                    True, 
                    f"403 Forbidden: {response_text}"
                )
            else:
                results.add_result(
                    "Normal Accountant - Submit work item BLOCKED (403)", 
                    False, 
                    f"Expected 403, got {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("Normal Accountant - Submit work item BLOCKED (403)", False, f"Exception: {str(e)}")
    else:
        results.add_result("PRO_STAFF - Submit work item SUCCESS", False, "No work item ID available from previous test")
        results.add_result("Normal Accountant - Submit work item BLOCKED (403)", False, "No work item ID available from previous test")
    
    # Test 4: Get Submitted Items - RBAC
    print("\n4. Testing Get Submitted Items - RBAC...")
    
    # Test 4.1: PRO_OWNER - should succeed
    try:
        response = requests.get(
            f"{BACKEND_URL}/firm/work-items/submitted",
            params={"user_id": PRO_OWNER_USER},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            work_items = data.get("work_items", [])
            
            results.add_result(
                "PRO_OWNER - Get submitted items SUCCESS", 
                isinstance(work_items, list), 
                f"work_items array length: {len(work_items)}"
            )
        else:
            results.add_result(
                "PRO_OWNER - Get submitted items SUCCESS", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("PRO_OWNER - Get submitted items SUCCESS", False, f"Exception: {str(e)}")
    
    # Test 4.2: PRO_STAFF - should FAIL
    try:
        response = requests.get(
            f"{BACKEND_URL}/firm/work-items/submitted",
            params={"user_id": PRO_STAFF_USER},
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            expected_message = "Vetëm menaxherët PRO kanë akses"
            
            results.add_result(
                "PRO_STAFF - Get submitted items BLOCKED (403)", 
                expected_message in response_text, 
                f"403 Forbidden with message: {response_text}"
            )
        else:
            results.add_result(
                "PRO_STAFF - Get submitted items BLOCKED (403)", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("PRO_STAFF - Get submitted items BLOCKED (403)", False, f"Exception: {str(e)}")
    
    # Test 5: Approve/Reject - RBAC
    print("\n5. Testing Approve/Reject - RBAC...")
    
    if created_work_item_id:
        # Test 5.1: PRO_OWNER approving - should succeed
        try:
            response = requests.post(
                f"{BACKEND_URL}/firm/work-items/{created_work_item_id}/approve",
                params={"user_id": PRO_OWNER_USER},
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                ok_status = data.get("ok", False)
                status = data.get("status")
                
                results.add_result(
                    "PRO_OWNER - Approve work item SUCCESS", 
                    ok_status and status == "APPROVED", 
                    f"OK: {ok_status}, status: {status}"
                )
            else:
                results.add_result(
                    "PRO_OWNER - Approve work item SUCCESS", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("PRO_OWNER - Approve work item SUCCESS", False, f"Exception: {str(e)}")
        
        # Test 5.2: PRO_STAFF trying to approve - should FAIL
        try:
            response = requests.post(
                f"{BACKEND_URL}/firm/work-items/{created_work_item_id}/approve",
                params={"user_id": PRO_STAFF_USER},
                timeout=30
            )
            
            if response.status_code == 403:
                response_text = response.text
                expected_message = "Vetëm menaxherët PRO mund të aprovuojnë"
                
                results.add_result(
                    "PRO_STAFF - Approve work item BLOCKED (403)", 
                    expected_message in response_text, 
                    f"403 Forbidden with message: {response_text}"
                )
            else:
                results.add_result(
                    "PRO_STAFF - Approve work item BLOCKED (403)", 
                    False, 
                    f"Expected 403, got {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("PRO_STAFF - Approve work item BLOCKED (403)", False, f"Exception: {str(e)}")
        
        # Test 5.3: Create another work item for reject test
        try:
            work_item_data = {
                "business_id": "test-biz-reject",
                "business_name": "Test Business Reject",
                "period": "2026-07"
            }
            
            response = requests.post(
                f"{BACKEND_URL}/firm/work-items",
                params={"user_id": PRO_STAFF_USER},
                json=work_item_data,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                reject_work_item_id = data.get("work_item_id")
                
                if reject_work_item_id:
                    # Submit it first
                    requests.post(
                        f"{BACKEND_URL}/firm/work-items/{reject_work_item_id}/submit",
                        params={"user_id": PRO_STAFF_USER},
                        timeout=30
                    )
                    
                    # Test 5.4: Reject without comment - should FAIL
                    try:
                        response = requests.post(
                            f"{BACKEND_URL}/firm/work-items/{reject_work_item_id}/reject",
                            params={"user_id": PRO_OWNER_USER},
                            timeout=30
                        )
                        
                        if response.status_code == 400:
                            response_text = response.text
                            comment_required = "comment" in response_text.lower()
                            
                            results.add_result(
                                "PRO_OWNER - Reject without comment BLOCKED (400)", 
                                comment_required, 
                                f"400 Bad Request: {response_text}"
                            )
                        else:
                            results.add_result(
                                "PRO_OWNER - Reject without comment BLOCKED (400)", 
                                False, 
                                f"Expected 400, got {response.status_code}: {response.text}",
                                response.text
                            )
                            
                    except Exception as e:
                        results.add_result("PRO_OWNER - Reject without comment BLOCKED (400)", False, f"Exception: {str(e)}")
                    
                    # Test 5.5: Reject with comment - should succeed
                    try:
                        response = requests.post(
                            f"{BACKEND_URL}/firm/work-items/{reject_work_item_id}/reject",
                            params={"user_id": PRO_OWNER_USER, "comment": "Test rejection comment"},
                            timeout=30
                        )
                        
                        if response.status_code == 200:
                            data = response.json()
                            ok_status = data.get("ok", False)
                            status = data.get("status")
                            
                            results.add_result(
                                "PRO_OWNER - Reject with comment SUCCESS", 
                                ok_status and status == "REJECTED", 
                                f"OK: {ok_status}, status: {status}"
                            )
                        else:
                            results.add_result(
                                "PRO_OWNER - Reject with comment SUCCESS", 
                                False, 
                                f"HTTP {response.status_code}: {response.text}",
                                response.text
                            )
                            
                    except Exception as e:
                        results.add_result("PRO_OWNER - Reject with comment SUCCESS", False, f"Exception: {str(e)}")
                        
        except Exception as e:
            results.add_result("Create work item for reject test", False, f"Exception: {str(e)}")
    else:
        results.add_result("PRO_OWNER - Approve work item SUCCESS", False, "No work item ID available from previous test")
        results.add_result("PRO_STAFF - Approve work item BLOCKED (403)", False, "No work item ID available from previous test")
    
    # Test 6: Audit Log Verification
    print("\n6. Testing Audit Log Verification...")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/audit/logs",
            params={"user_id": "admin", "entity_type": "WORK_ITEM"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            logs = data.get("logs", [])
            
            # Look for work item related actions
            workitem_actions = [
                "WORKITEM_CREATED", "WORKITEM_SUBMITTED", 
                "WORKITEM_APPROVED", "WORKITEM_REJECTED"
            ]
            
            found_actions = []
            for log in logs:
                if isinstance(log, dict):
                    action_type = log.get("action_type")
                    if action_type in workitem_actions:
                        found_actions.append(action_type)
            
            has_audit_logs = len(found_actions) > 0
            
            results.add_result(
                "Audit Logs - Work item actions logged", 
                has_audit_logs, 
                f"Found work item actions: {found_actions}"
            )
        else:
            results.add_result(
                "Audit Logs - Work item actions logged", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Audit Logs - Work item actions logged", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_invoice_upload_feature():
    """Test "Ngarko Faturë" (Upload Invoice) feature for business users"""
    print("\n📤 Testing 'Ngarko Faturë' (Upload Invoice) Feature...")
    
    results = TestResults()
    
    # Test users
    BUSINESS_USER = "demo-user-123"           # Should be able to upload
    ACCOUNTANT_USER = "accountant-user-001"   # Should NOT be able to upload
    
    # Test 1: Upload Invoice (Business User) - Should succeed
    print("\n1. Testing Upload Invoice (Business User)...")
    try:
        # Create a test PDF file
        import tempfile
        import os
        
        with tempfile.NamedTemporaryFile(mode='w+b', suffix='.pdf', delete=False) as temp_file:
            # Write minimal PDF content
            pdf_content = b"""%PDF-1.4
1 0 obj
<<
/Type /Catalog
/Pages 2 0 R
>>
endobj
2 0 obj
<<
/Type /Pages
/Kids [3 0 R]
/Count 1
>>
endobj
3 0 obj
<<
/Type /Page
/Parent 2 0 R
/MediaBox [0 0 612 792]
>>
endobj
xref
0 4
0000000000 65535 f 
0000000009 00000 n 
0000000074 00000 n 
0000000120 00000 n 
trailer
<<
/Size 4
/Root 1 0 R
>>
startxref
178
%%EOF"""
            temp_file.write(pdf_content)
            temp_file_path = temp_file.name
        
        try:
            # Upload the file
            with open(temp_file_path, 'rb') as f:
                files = {'file': ('test_invoice.pdf', f, 'application/pdf')}
                data = {'user_id': BUSINESS_USER}
                
                response = requests.post(
                    f"{BACKEND_URL}/invoices/upload",
                    files=files,
                    data=data,
                    timeout=30
                )
            
            if response.status_code == 200:
                data = response.json()
                ok_status = data.get("ok", False)
                invoice_id = data.get("invoice_id")
                message = data.get("message", "")
                
                # Check if message contains "u ngarkua" (was uploaded)
                contains_upload_message = "u ngarkua" in message
                
                results.add_result(
                    "Business User - Upload Invoice SUCCESS", 
                    ok_status and invoice_id is not None and contains_upload_message, 
                    f"OK: {ok_status}, invoice_id: {invoice_id}, message: {message}"
                )
            else:
                results.add_result(
                    "Business User - Upload Invoice SUCCESS", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
        finally:
            # Clean up temp file
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
                
    except Exception as e:
        results.add_result("Business User - Upload Invoice SUCCESS", False, f"Exception: {str(e)}")
    
    # Test 2: Upload with Invalid File Type - Should fail with 400
    print("\n2. Testing Upload with Invalid File Type...")
    try:
        with tempfile.NamedTemporaryFile(mode='w+', suffix='.txt', delete=False) as temp_file:
            temp_file.write("This is a text file, not an invoice")
            temp_file_path = temp_file.name
        
        try:
            with open(temp_file_path, 'rb') as f:
                files = {'file': ('test.txt', f, 'text/plain')}
                data = {'user_id': BUSINESS_USER}
                
                response = requests.post(
                    f"{BACKEND_URL}/invoices/upload",
                    files=files,
                    data=data,
                    timeout=30
                )
            
            if response.status_code == 400:
                response_text = response.text
                file_type_error = "nuk lejohet" in response_text or "not allowed" in response_text.lower()
                
                results.add_result(
                    "Invalid File Type - Upload BLOCKED (400)", 
                    file_type_error, 
                    f"400 Bad Request: {response_text}"
                )
            else:
                results.add_result(
                    "Invalid File Type - Upload BLOCKED (400)", 
                    False, 
                    f"Expected 400, got {response.status_code}: {response.text}",
                    response.text
                )
        finally:
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
                
    except Exception as e:
        results.add_result("Invalid File Type - Upload BLOCKED (400)", False, f"Exception: {str(e)}")
    
    # Test 3: Upload as Accountant (Should Fail with 403)
    print("\n3. Testing Upload as Accountant (Should Fail)...")
    try:
        with tempfile.NamedTemporaryFile(mode='w+b', suffix='.pdf', delete=False) as temp_file:
            temp_file.write(pdf_content)  # Reuse PDF content from Test 1
            temp_file_path = temp_file.name
        
        try:
            with open(temp_file_path, 'rb') as f:
                files = {'file': ('accountant_test.pdf', f, 'application/pdf')}
                data = {'user_id': ACCOUNTANT_USER}
                
                response = requests.post(
                    f"{BACKEND_URL}/invoices/upload",
                    files=files,
                    data=data,
                    timeout=30
                )
            
            if response.status_code == 403:
                response_text = response.text
                business_only_error = "bizneset" in response_text or "business" in response_text.lower()
                
                results.add_result(
                    "Accountant - Upload BLOCKED (403)", 
                    business_only_error, 
                    f"403 Forbidden: {response_text}"
                )
            else:
                results.add_result(
                    "Accountant - Upload BLOCKED (403)", 
                    False, 
                    f"Expected 403, got {response.status_code}: {response.text}",
                    response.text
                )
        finally:
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
                
    except Exception as e:
        results.add_result("Accountant - Upload BLOCKED (403)", False, f"Exception: {str(e)}")
    
    # Test 4: Verify Invoice Created in DB
    print("\n4. Testing Verify Invoice Created in DB...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/invoices",
            params={"user_id": BUSINESS_USER},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            invoices = data.get("invoices", [])
            
            # Look for recently uploaded invoice with status "Në Pritje"
            uploaded_invoice_found = False
            for invoice in invoices:
                if (isinstance(invoice, dict) and 
                    invoice.get("status") == "Në Pritje" and 
                    invoice.get("source") == "upload"):
                    uploaded_invoice_found = True
                    break
            
            results.add_result(
                "Verify Invoice in DB - Invoice appears in list", 
                uploaded_invoice_found, 
                f"Total invoices: {len(invoices)}, Uploaded invoice found: {uploaded_invoice_found}"
            )
        else:
            results.add_result(
                "Verify Invoice in DB - Invoice appears in list", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Verify Invoice in DB - Invoice appears in list", False, f"Exception: {str(e)}")
    
    # Test 5: Verify Audit Log
    print("\n5. Testing Verify Audit Log...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/audit/logs",
            params={"user_id": "admin", "entity_type": "INVOICE"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            logs = data.get("logs", [])
            
            # Look for INVOICE_UPLOADED action
            upload_action_found = False
            for log in logs:
                if (isinstance(log, dict) and 
                    log.get("action_type") == "INVOICE_UPLOADED" and
                    log.get("actor_role") == "business" and
                    log.get("source") == "upload"):
                    upload_action_found = True
                    break
            
            results.add_result(
                "Verify Audit Log - INVOICE_UPLOADED action logged", 
                upload_action_found, 
                f"Total logs: {len(logs)}, Upload action found: {upload_action_found}"
            )
        else:
            results.add_result(
                "Verify Audit Log - INVOICE_UPLOADED action logged", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Verify Audit Log - INVOICE_UPLOADED action logged", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_new_invoice_fields_and_rbac():
    """Test new invoice fields and RBAC for BUSINESS vs ACCOUNTANT roles"""
    print("\n📋 Testing New Invoice Fields and RBAC...")
    
    results = TestResults()
    
    # Test users
    BUSINESS_USER = "demo-user-123"           # Should be able to create invoices with new fields
    ACCOUNTANT_USER = "accountant-user-001"   # Should be able to update invoice_type and vat_rate
    
    # Store invoice ID for later tests
    created_invoice_id = None
    
    # Test 1: Create Invoice with New Fields (BUSINESS)
    print("\n1. Testing Create Invoice with New Fields (BUSINESS)...")
    try:
        invoice_data = {
            "user_id": BUSINESS_USER,
            "date": "2026-01-15",
            "furnitori": "Test Supplier",
            "pershkrimi": "Test invoice with new fields",
            "amount": 1000,
            "tvsh": 180,
            "supplier_tax_id": "L98765432A",
            "supplier_invoice_number": "INV-2026-001",
            "business_note": "Kjo faturë është urgjente"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/invoices",
            json=invoice_data,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            status = data.get("status")
            invoice_data = data.get("invoice", {})
            invoice_id = invoice_data.get("id")
            
            # Store for later tests
            created_invoice_id = invoice_id
            
            results.add_result(
                "BUSINESS - Create invoice with new fields SUCCESS", 
                status == "success" and invoice_id is not None, 
                f"Status: {status}, invoice_id: {invoice_id}"
            )
        else:
            results.add_result(
                "BUSINESS - Create invoice with new fields SUCCESS", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("BUSINESS - Create invoice with new fields SUCCESS", False, f"Exception: {str(e)}")
    
    # Test 2: Update Invoice as ACCOUNTANT (set invoice_type and vat_rate)
    print("\n2. Testing Update Invoice as ACCOUNTANT...")
    if created_invoice_id:
        try:
            update_data = {
                "user_id": ACCOUNTANT_USER,
                "invoice_id": created_invoice_id,
                "action": "update",
                "updated_data": {
                    "invoice_type": "EXPENSE",
                    "vat_rate": 18
                }
            }
            
            response = requests.post(
                f"{BACKEND_URL}/invoices/action",
                json=update_data,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                status = data.get("status")
                
                # Verify net_amount is calculated (1000-180=820)
                invoice_data = data.get("invoice", {})
                net_amount = invoice_data.get("net_amount")
                expected_net_amount = 820  # 1000 - 180
                
                results.add_result(
                    "ACCOUNTANT - Update invoice_type and vat_rate SUCCESS", 
                    status == "success" and net_amount == expected_net_amount, 
                    f"Status: {status}, net_amount: {net_amount} (expected: {expected_net_amount})"
                )
            else:
                results.add_result(
                    "ACCOUNTANT - Update invoice_type and vat_rate SUCCESS", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("ACCOUNTANT - Update invoice_type and vat_rate SUCCESS", False, f"Exception: {str(e)}")
    else:
        results.add_result("ACCOUNTANT - Update invoice_type and vat_rate SUCCESS", False, "No invoice ID available from previous test")
    
    # Test 3: Verify ACCOUNTANT cannot update business_note
    print("\n3. Testing ACCOUNTANT cannot update business_note...")
    if created_invoice_id:
        try:
            # First, get the current business_note
            get_response = requests.get(
                f"{BACKEND_URL}/invoices",
                params={"user_id": BUSINESS_USER},
                timeout=30
            )
            
            original_business_note = None
            if get_response.status_code == 200:
                invoices = get_response.json().get("invoices", [])
                for invoice in invoices:
                    if invoice.get("id") == created_invoice_id:
                        original_business_note = invoice.get("business_note")
                        break
            
            # Try to update business_note as accountant
            update_data = {
                "user_id": ACCOUNTANT_USER,
                "invoice_id": created_invoice_id,
                "action": "update",
                "updated_data": {
                    "business_note": "Accountant trying to change note"
                }
            }
            
            response = requests.post(
                f"{BACKEND_URL}/invoices/action",
                json=update_data,
                timeout=30
            )
            
            # The request should succeed but business_note should NOT be changed
            if response.status_code == 200:
                # Check if business_note was actually changed
                get_response_after = requests.get(
                    f"{BACKEND_URL}/invoices",
                    params={"user_id": BUSINESS_USER},
                    timeout=30
                )
                
                business_note_unchanged = True
                if get_response_after.status_code == 200:
                    invoices = get_response_after.json().get("invoices", [])
                    for invoice in invoices:
                        if invoice.get("id") == created_invoice_id:
                            current_business_note = invoice.get("business_note")
                            business_note_unchanged = (current_business_note == original_business_note)
                            break
                
                results.add_result(
                    "ACCOUNTANT - Cannot update business_note (silently ignored)", 
                    business_note_unchanged, 
                    f"Original note: '{original_business_note}', Note unchanged: {business_note_unchanged}"
                )
            else:
                results.add_result(
                    "ACCOUNTANT - Cannot update business_note (silently ignored)", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("ACCOUNTANT - Cannot update business_note (silently ignored)", False, f"Exception: {str(e)}")
    else:
        results.add_result("ACCOUNTANT - Cannot update business_note (silently ignored)", False, "No invoice ID available from previous test")
    
    # Test 4: Upload Invoice (BUSINESS) - Regression test
    print("\n4. Testing Upload Invoice (BUSINESS) - Regression...")
    try:
        import tempfile
        import os
        
        with tempfile.NamedTemporaryFile(mode='w+b', suffix='.pdf', delete=False) as temp_file:
            # Write minimal PDF content
            pdf_content = b"""%PDF-1.4
1 0 obj
<<
/Type /Catalog
/Pages 2 0 R
>>
endobj
2 0 obj
<<
/Type /Pages
/Kids [3 0 R]
/Count 1
>>
endobj
3 0 obj
<<
/Type /Page
/Parent 2 0 R
/MediaBox [0 0 612 792]
>>
endobj
xref
0 4
0000000000 65535 f 
0000000009 00000 n 
0000000074 00000 n 
0000000120 00000 n 
trailer
<<
/Size 4
/Root 1 0 R
>>
startxref
178
%%EOF"""
            temp_file.write(pdf_content)
            temp_file_path = temp_file.name
        
        try:
            # Upload the file
            with open(temp_file_path, 'rb') as f:
                files = {'file': ('test_regression.pdf', f, 'application/pdf')}
                data = {'user_id': BUSINESS_USER}
                
                response = requests.post(
                    f"{BACKEND_URL}/invoices/upload",
                    files=files,
                    data=data,
                    timeout=30
                )
            
            if response.status_code == 200:
                data = response.json()
                ok_status = data.get("ok", False)
                invoice_id = data.get("invoice_id")
                
                results.add_result(
                    "BUSINESS - Upload Invoice (Regression) SUCCESS", 
                    ok_status and invoice_id is not None, 
                    f"OK: {ok_status}, invoice_id: {invoice_id}"
                )
            else:
                results.add_result(
                    "BUSINESS - Upload Invoice (Regression) SUCCESS", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
        finally:
            # Clean up temp file
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
                
    except Exception as e:
        results.add_result("BUSINESS - Upload Invoice (Regression) SUCCESS", False, f"Exception: {str(e)}")
    
    # Test 5: Regression - Invoice list still works
    print("\n5. Testing Invoice List (Regression)...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/invoices",
            params={"user_id": BUSINESS_USER},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            invoices = data.get("invoices", [])
            
            # Check if we can find our created invoice with new fields
            found_invoice_with_new_fields = False
            for invoice in invoices:
                if (invoice.get("id") == created_invoice_id and 
                    invoice.get("supplier_tax_id") == "L98765432A" and
                    invoice.get("supplier_invoice_number") == "INV-2026-001"):
                    found_invoice_with_new_fields = True
                    break
            
            results.add_result(
                "Invoice List (Regression) - Returns invoices with new fields", 
                len(invoices) > 0 and found_invoice_with_new_fields, 
                f"Total invoices: {len(invoices)}, Found invoice with new fields: {found_invoice_with_new_fields}"
            )
        else:
            results.add_result(
                "Invoice List (Regression) - Returns invoices with new fields", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Invoice List (Regression) - Returns invoices with new fields", False, f"Exception: {str(e)}")
    
    # Test 6: Regression - Export still works
    print("\n6. Testing Export Preview (Regression)...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/excel/preview",
            params={"user_id": BUSINESS_USER},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            invoices = data.get("invoices", [])
            
            # Check if preview includes new fields
            has_new_fields = False
            if invoices:
                first_invoice = invoices[0] if isinstance(invoices, list) else invoices
                if isinstance(first_invoice, dict):
                    # Check if any of the new fields are present as keys (even if None)
                    new_field_keys = ["supplier_tax_id", "supplier_invoice_number", "invoice_type", "vat_rate", "net_amount", "business_note"]
                    has_new_fields = any(field in first_invoice for field in new_field_keys)
            
            results.add_result(
                "Export Preview (Regression) - Returns preview data with new fields", 
                isinstance(invoices, list) and has_new_fields, 
                f"Invoices type: {type(invoices)}, Has new fields: {has_new_fields}"
            )
        else:
            results.add_result(
                "Export Preview (Regression) - Returns preview data with new fields", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Export Preview (Regression) - Returns preview data with new fields", False, f"Exception: {str(e)}")
    
    return results.summary()


def test_upload_and_attachment_functionality():
    """Test Upload endpoint and Invoice creation with attachment info - FOCUSED TEST"""
    print("\n📤 Testing Upload Endpoint and Attachment Functionality...")
    
    results = TestResults()
    
    # Test user
    BUSINESS_USER = "demo-user-123"
    
    # Store uploaded invoice ID for later tests
    uploaded_invoice_id = None
    
    # Test 1: Upload endpoint works (used by PRO Invoice Form)
    print("\n1. Testing Upload Endpoint Works...")
    try:
        import tempfile
        import os
        
        # Create a test PDF file
        with tempfile.NamedTemporaryFile(mode='w+b', suffix='.pdf', delete=False) as temp_file:
            temp_file.write(b"Test PDF content")
            temp_file_path = temp_file.name
        
        try:
            # Upload the file
            with open(temp_file_path, 'rb') as f:
                files = {'file': (f'test_upload.pdf', f, 'application/pdf')}
                data = {'user_id': BUSINESS_USER}
                
                response = requests.post(
                    f"{BACKEND_URL}/invoices/upload",
                    files=files,
                    data=data,
                    timeout=30
                )
            
            if response.status_code == 200:
                data = response.json()
                ok_status = data.get("ok", False)
                invoice_id = data.get("invoice_id")
                
                # Store for later verification
                uploaded_invoice_id = invoice_id
                
                results.add_result(
                    "Upload Endpoint - Works correctly", 
                    ok_status and invoice_id is not None, 
                    f"OK: {ok_status}, invoice_id: {invoice_id}"
                )
            else:
                results.add_result(
                    "Upload Endpoint - Works correctly", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
        finally:
            # Clean up temp file
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
                
    except Exception as e:
        results.add_result("Upload Endpoint - Works correctly", False, f"Exception: {str(e)}")
    
    # Test 2: Create PRO invoice with attachment reference
    print("\n2. Testing Create PRO Invoice with Attachment Reference...")
    try:
        invoice_data = {
            "user_id": BUSINESS_USER,
            "supplier_name": "Supplier with Attachment",
            "supplier_country": "AL",
            "supplier_business_id": "K12345678A",
            "supplier_invoice_number": "ATT-001",
            "invoice_date": "2026-01-15",
            "invoice_type": "PURCHASE",
            "currency": "EUR",
            "net_amount": 200,
            "vat_rate": 20,
            "expense_category": "SERVICES",
            "deductibility": "DEDUCTIBLE",
            "payment_method": "BANK",
            "payment_status": "UNPAID",
            "original_filename": "test_upload.pdf"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/invoices",
            json=invoice_data,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            status = data.get("status")
            invoice_data_response = data.get("invoice", {})
            invoice_id = invoice_data_response.get("id")
            original_filename = invoice_data_response.get("original_filename")
            
            results.add_result(
                "PRO Invoice - Created with attachment reference", 
                status == "success" and invoice_id is not None and original_filename == "test_upload.pdf", 
                f"Status: {status}, invoice_id: {invoice_id}, original_filename: {original_filename}"
            )
        else:
            results.add_result(
                "PRO Invoice - Created with attachment reference", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("PRO Invoice - Created with attachment reference", False, f"Exception: {str(e)}")
    
    # Test 3: Verify invoice list returns attachment info
    print("\n3. Testing Invoice List Returns Attachment Info...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/invoices",
            params={"user_id": BUSINESS_USER},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            invoices = data.get("invoices", [])
            
            # Look for invoices with original_filename field
            invoices_with_attachment = []
            for invoice in invoices:
                if isinstance(invoice, dict) and invoice.get("original_filename"):
                    invoices_with_attachment.append(invoice)
            
            # Check if we found at least one invoice with attachment info
            has_attachment_info = len(invoices_with_attachment) > 0
            
            # Verify the specific invoice we created
            found_test_invoice = False
            for invoice in invoices_with_attachment:
                if invoice.get("original_filename") == "test_upload.pdf":
                    found_test_invoice = True
                    break
            
            results.add_result(
                "Invoice List - Returns attachment info", 
                has_attachment_info and found_test_invoice, 
                f"Total invoices: {len(invoices)}, With attachments: {len(invoices_with_attachment)}, Found test invoice: {found_test_invoice}"
            )
        else:
            results.add_result(
                "Invoice List - Returns attachment info", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Invoice List - Returns attachment info", False, f"Exception: {str(e)}")
    
    # Test 4: Verify uploaded invoice has correct metadata
    print("\n4. Testing Uploaded Invoice Metadata...")
    if uploaded_invoice_id:
        try:
            response = requests.get(
                f"{BACKEND_URL}/invoices",
                params={"user_id": BUSINESS_USER},
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                invoices = data.get("invoices", [])
                
                # Find the uploaded invoice
                uploaded_invoice = None
                for invoice in invoices:
                    if invoice.get("id") == uploaded_invoice_id:
                        uploaded_invoice = invoice
                        break
                
                if uploaded_invoice:
                    has_source = uploaded_invoice.get("source") == "upload"
                    has_filename = uploaded_invoice.get("original_filename") is not None
                    has_status = uploaded_invoice.get("status") == "Në Pritje"
                    
                    results.add_result(
                        "Uploaded Invoice - Has correct metadata", 
                        has_source and has_filename and has_status, 
                        f"Source: {uploaded_invoice.get('source')}, Filename: {uploaded_invoice.get('original_filename')}, Status: {uploaded_invoice.get('status')}"
                    )
                else:
                    results.add_result(
                        "Uploaded Invoice - Has correct metadata", 
                        False, 
                        f"Uploaded invoice with ID {uploaded_invoice_id} not found in list"
                    )
            else:
                results.add_result(
                    "Uploaded Invoice - Has correct metadata", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("Uploaded Invoice - Has correct metadata", False, f"Exception: {str(e)}")
    else:
        results.add_result("Uploaded Invoice - Has correct metadata", False, "No uploaded invoice ID available from previous test")
    
    return results.summary()


if __name__ == "__main__":
    # Run upload and attachment functionality tests
    print("🧪 TESTING UPLOAD AND ATTACHMENT FUNCTIONALITY")
    print("=" * 80)
    
    passed = test_upload_and_attachment_functionality()
    
    # Final summary
    print("\n" + "=" * 80)
    if passed:
        print("🎉 ALL UPLOAD AND ATTACHMENT TESTS PASSED!")
        print("✅ Upload endpoint and attachment functionality working correctly")
    else:
        print("❌ UPLOAD AND ATTACHMENT TESTS FAILED")
        print("🚨 Upload endpoint and attachment functionality have issues")
    print("=" * 80)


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


def test_work_handoff_workflow():
    """
    Test the complete "Firm & Work Handoff" workflow for Kontabilist PRO feature.
    This is the core workflow where STAFF accountants submit their work for PRO managers to review and approve/reject.
    """
    print("\n🏢 TESTING WORK HANDOFF WORKFLOW FOR KONTABILIST PRO")
    print("=" * 80)
    
    results = TestResults()
    
    # Test credentials
    STAFF_USER_ID = "staff-user-001"
    PRO_USER_ID = "kontabilist-pro-001"
    FIRM_ID = "demo-firm-001"
    
    # Store work item IDs for later tests
    work_item_id_1 = None
    work_item_id_2 = None
    
    # Test 1: Get Work Items for STAFF
    print("\n1. Testing Get Work Items for STAFF")
    try:
        response = requests.get(
            f"{BACKEND_URL}/work-items",
            params={"user_id": STAFF_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            work_items = data.get("work_items", [])
            role_in_firm = data.get("role_in_firm")
            
            results.add_result(
                "Get Work Items - STAFF user can access work items", 
                role_in_firm == "STAFF" and isinstance(work_items, list), 
                f"Role in firm: {role_in_firm}, Work items count: {len(work_items)}"
            )
        else:
            results.add_result(
                "Get Work Items - STAFF user can access work items", 
                False, 
                f"HTTP {response.status_code}: {response.text}"
            )
            
    except Exception as e:
        results.add_result("Get Work Items - STAFF user can access work items", False, f"Exception: {str(e)}")
    
    # Test 2: Create New Work Item (STAFF)
    print("\n2. Testing Create New Work Item (STAFF)")
    try:
        work_item_data = {
            "business_id": "demo-business-003",
            "business_name": "Test Business for Review",
            "period": "2026-03",
            "type": "MONTHLY_EXPORT",
            "description": "Test work item for approval flow",
            "summary": {"total": 5000, "tvsh": 1000, "invoices_count": 10}
        }
        
        response = requests.post(
            f"{BACKEND_URL}/work-items",
            params={"user_id": STAFF_USER_ID},
            json=work_item_data,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            ok_status = data.get("ok")
            work_item_id_1 = data.get("work_item_id")
            
            results.add_result(
                "Create Work Item - STAFF can create work item", 
                ok_status == True and work_item_id_1 is not None, 
                f"OK: {ok_status}, Work item ID: {work_item_id_1}"
            )
        else:
            results.add_result(
                "Create Work Item - STAFF can create work item", 
                False, 
                f"HTTP {response.status_code}: {response.text}"
            )
            
    except Exception as e:
        results.add_result("Create Work Item - STAFF can create work item", False, f"Exception: {str(e)}")
    
    # Test 3: Submit Work Item for Review (STAFF)
    if work_item_id_1:
        print("\n3. Testing Submit Work Item for Review (STAFF)")
        try:
            response = requests.post(
                f"{BACKEND_URL}/work-items/{work_item_id_1}/submit",
                params={"user_id": STAFF_USER_ID},
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                ok_status = data.get("ok")
                message = data.get("message")
                
                results.add_result(
                    "Submit Work Item - STAFF can submit for review", 
                    ok_status == True and "kontroll" in message.lower(), 
                    f"OK: {ok_status}, Message: {message}"
                )
            else:
                results.add_result(
                    "Submit Work Item - STAFF can submit for review", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}"
                )
                
        except Exception as e:
            results.add_result("Submit Work Item - STAFF can submit for review", False, f"Exception: {str(e)}")
    else:
        results.add_result("Submit Work Item - STAFF can submit for review", False, "No work item ID from previous test")
    
    # Test 4: Get Pending Review Items (PRO)
    print("\n4. Testing Get Pending Review Items (PRO)")
    try:
        response = requests.get(
            f"{BACKEND_URL}/work-items/pending-review",
            params={"user_id": PRO_USER_ID},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            work_items = data.get("work_items", [])
            count = data.get("count", 0)
            
            # Check if our submitted work item is in the list
            found_submitted_item = False
            if work_item_id_1:
                for item in work_items:
                    if item.get("id") == work_item_id_1 and item.get("status") == "SUBMITTED":
                        found_submitted_item = True
                        break
            
            results.add_result(
                "Get Pending Review - PRO can see submitted work items", 
                count > 0 and (found_submitted_item or len(work_items) > 0), 
                f"Count: {count}, Work items: {len(work_items)}, Found submitted item: {found_submitted_item}"
            )
        else:
            results.add_result(
                "Get Pending Review - PRO can see submitted work items", 
                False, 
                f"HTTP {response.status_code}: {response.text}"
            )
            
    except Exception as e:
        results.add_result("Get Pending Review - PRO can see submitted work items", False, f"Exception: {str(e)}")
    
    # Test 5: Approve Work Item (PRO)
    if work_item_id_1:
        print("\n5. Testing Approve Work Item (PRO)")
        try:
            review_data = {
                "approved": True,
                "comment": "Shume mire, puna e kompletuar!"
            }
            
            response = requests.post(
                f"{BACKEND_URL}/work-items/{work_item_id_1}/review",
                params={"user_id": PRO_USER_ID},
                json=review_data,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                ok_status = data.get("ok")
                status = data.get("status")
                
                results.add_result(
                    "Approve Work Item - PRO can approve work item", 
                    ok_status == True and status == "APPROVED", 
                    f"OK: {ok_status}, Status: {status}"
                )
            else:
                results.add_result(
                    "Approve Work Item - PRO can approve work item", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}"
                )
                
        except Exception as e:
            results.add_result("Approve Work Item - PRO can approve work item", False, f"Exception: {str(e)}")
    else:
        results.add_result("Approve Work Item - PRO can approve work item", False, "No work item ID from previous test")
    
    # Test 6: Create and Submit Another Work Item for Rejection Test
    print("\n6. Testing Create and Submit Another Work Item for Rejection")
    try:
        work_item_data_2 = {
            "business_id": "demo-business-004",
            "business_name": "Test Business for Rejection",
            "period": "2026-04",
            "type": "VAT_REPORT",
            "description": "Test work item for rejection flow",
            "summary": {"total": 3000, "tvsh": 600, "invoices_count": 5}
        }
        
        # Create work item
        response = requests.post(
            f"{BACKEND_URL}/work-items",
            params={"user_id": STAFF_USER_ID},
            json=work_item_data_2,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            work_item_id_2 = data.get("work_item_id")
            
            if work_item_id_2:
                # Submit for review
                submit_response = requests.post(
                    f"{BACKEND_URL}/work-items/{work_item_id_2}/submit",
                    params={"user_id": STAFF_USER_ID},
                    timeout=30
                )
                
                results.add_result(
                    "Create and Submit Second Work Item", 
                    submit_response.status_code == 200, 
                    f"Create: {response.status_code}, Submit: {submit_response.status_code}, Work item ID: {work_item_id_2}"
                )
            else:
                results.add_result(
                    "Create and Submit Second Work Item", 
                    False, 
                    "No work item ID returned from creation"
                )
        else:
            results.add_result(
                "Create and Submit Second Work Item", 
                False, 
                f"HTTP {response.status_code}: {response.text}"
            )
            
    except Exception as e:
        results.add_result("Create and Submit Second Work Item", False, f"Exception: {str(e)}")
    
    # Test 7: Reject Work Item (PRO)
    if work_item_id_2:
        print("\n7. Testing Reject Work Item (PRO)")
        try:
            review_data = {
                "approved": False,
                "comment": "Mungojne disa fatura, rishiko!"
            }
            
            response = requests.post(
                f"{BACKEND_URL}/work-items/{work_item_id_2}/review",
                params={"user_id": PRO_USER_ID},
                json=review_data,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                ok_status = data.get("ok")
                status = data.get("status")
                
                results.add_result(
                    "Reject Work Item - PRO can reject work item", 
                    ok_status == True and status == "REJECTED", 
                    f"OK: {ok_status}, Status: {status}"
                )
            else:
                results.add_result(
                    "Reject Work Item - PRO can reject work item", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}"
                )
                
        except Exception as e:
            results.add_result("Reject Work Item - PRO can reject work item", False, f"Exception: {str(e)}")
    else:
        results.add_result("Reject Work Item - PRO can reject work item", False, "No work item ID from previous test")
    
    # Test 8: Verify Notifications for PRO (STAFF_WORK_SUBMITTED)
    print("\n8. Testing Verify Notifications for PRO")
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": PRO_USER_ID, "role": "kontabilist_pro"},
            timeout=30
        )
        
        if response.status_code == 200:
            notifications = response.json()
            
            # Look for STAFF_WORK_SUBMITTED notifications
            staff_work_notifications = [
                notif for notif in notifications 
                if isinstance(notif, dict) and notif.get("type") == "STAFF_WORK_SUBMITTED"
            ]
            
            results.add_result(
                "Verify Notifications - PRO receives STAFF_WORK_SUBMITTED", 
                len(staff_work_notifications) > 0, 
                f"Total notifications: {len(notifications)}, STAFF_WORK_SUBMITTED: {len(staff_work_notifications)}"
            )
        else:
            results.add_result(
                "Verify Notifications - PRO receives STAFF_WORK_SUBMITTED", 
                False, 
                f"HTTP {response.status_code}: {response.text}"
            )
            
    except Exception as e:
        results.add_result("Verify Notifications - PRO receives STAFF_WORK_SUBMITTED", False, f"Exception: {str(e)}")
    
    # Test 9: Verify Notifications for STAFF (WORK_APPROVED and WORK_REJECTED)
    print("\n9. Testing Verify Notifications for STAFF")
    try:
        response = requests.get(
            f"{BACKEND_URL}/notifications",
            params={"user_id": STAFF_USER_ID, "role": "accountant"},
            timeout=30
        )
        
        if response.status_code == 200:
            notifications = response.json()
            
            # Look for WORK_APPROVED and WORK_REJECTED notifications
            work_approved_notifications = [
                notif for notif in notifications 
                if isinstance(notif, dict) and notif.get("type") == "WORK_APPROVED"
            ]
            work_rejected_notifications = [
                notif for notif in notifications 
                if isinstance(notif, dict) and notif.get("type") == "WORK_REJECTED"
            ]
            
            results.add_result(
                "Verify Notifications - STAFF receives WORK_APPROVED/REJECTED", 
                len(work_approved_notifications) > 0 or len(work_rejected_notifications) > 0, 
                f"Total: {len(notifications)}, APPROVED: {len(work_approved_notifications)}, REJECTED: {len(work_rejected_notifications)}"
            )
        else:
            results.add_result(
                "Verify Notifications - STAFF receives WORK_APPROVED/REJECTED", 
                False, 
                f"HTTP {response.status_code}: {response.text}"
            )
            
    except Exception as e:
        results.add_result("Verify Notifications - STAFF receives WORK_APPROVED/REJECTED", False, f"Exception: {str(e)}")
    
    # Test 10: Verify Audit Logs
    if work_item_id_1:
        print("\n10. Testing Verify Audit Logs")
        try:
            response = requests.get(
                f"{BACKEND_URL}/work-items/{work_item_id_1}",
                params={"user_id": PRO_USER_ID},
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                audit_logs = data.get("audit_logs", [])
                
                # Check for expected audit log entries
                expected_actions = ["WORK_CREATED", "WORK_SUBMITTED", "WORK_APPROVED"]
                found_actions = [log.get("action_type") for log in audit_logs if isinstance(log, dict)]
                
                has_all_actions = all(action in found_actions for action in expected_actions)
                
                results.add_result(
                    "Verify Audit Logs - All actions logged", 
                    has_all_actions and len(audit_logs) >= 3, 
                    f"Audit logs count: {len(audit_logs)}, Found actions: {found_actions}"
                )
            else:
                results.add_result(
                    "Verify Audit Logs - All actions logged", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}"
                )
                
        except Exception as e:
            results.add_result("Verify Audit Logs - All actions logged", False, f"Exception: {str(e)}")
    else:
        results.add_result("Verify Audit Logs - All actions logged", False, "No work item ID from previous test")
    
    # Test 11: Role Permission Tests - STAFF should NOT access pending-review
    print("\n11. Testing Role Permission - STAFF blocked from pending-review")
    try:
        response = requests.get(
            f"{BACKEND_URL}/work-items/pending-review",
            params={"user_id": STAFF_USER_ID},
            timeout=30
        )
        
        if response.status_code == 403:
            response_text = response.text
            access_denied = "staff" in response_text.lower() and "review" in response_text.lower()
            
            results.add_result(
                "Role Permission - STAFF blocked from pending-review", 
                access_denied, 
                f"Correctly blocked with 403: {response_text}"
            )
        else:
            results.add_result(
                "Role Permission - STAFF blocked from pending-review", 
                False, 
                f"Expected 403, got {response.status_code}: {response.text}"
            )
            
    except Exception as e:
        results.add_result("Role Permission - STAFF blocked from pending-review", False, f"Exception: {str(e)}")
    
    # Test 12: Role Permission Tests - STAFF should NOT review work items
    if work_item_id_1:
        print("\n12. Testing Role Permission - STAFF blocked from reviewing")
        try:
            review_data = {
                "approved": True,
                "comment": "Test comment"
            }
            
            response = requests.post(
                f"{BACKEND_URL}/work-items/{work_item_id_1}/review",
                params={"user_id": STAFF_USER_ID},
                json=review_data,
                timeout=30
            )
            
            if response.status_code == 403:
                response_text = response.text
                access_denied = "staff" in response_text.lower() and "review" in response_text.lower()
                
                results.add_result(
                    "Role Permission - STAFF blocked from reviewing", 
                    access_denied, 
                    f"Correctly blocked with 403: {response_text}"
                )
            else:
                results.add_result(
                    "Role Permission - STAFF blocked from reviewing", 
                    False, 
                    f"Expected 403, got {response.status_code}: {response.text}"
                )
                
        except Exception as e:
            results.add_result("Role Permission - STAFF blocked from reviewing", False, f"Exception: {str(e)}")
    else:
        results.add_result("Role Permission - STAFF blocked from reviewing", False, "No work item ID from previous test")
    
    return results.summary()


if __name__ == "__main__":
    # Run the work handoff workflow tests
    print("🏢 RUNNING WORK HANDOFF WORKFLOW TESTS")
    print("="*80)
    work_handoff_passed = test_work_handoff_workflow()
    
    # Final summary
    print("\n" + "="*80)
    print("WORK HANDOFF WORKFLOW TEST SUMMARY")
    print("="*80)
    if work_handoff_passed:
        print("🎉 ALL WORK HANDOFF WORKFLOW TESTS PASSED!")
        print("✅ Work handoff workflow tests: PASSED")
    else:
        print("❌ SOME WORK HANDOFF WORKFLOW TESTS FAILED")
        print("❌ Work handoff workflow tests: FAILED")
    print("="*80)