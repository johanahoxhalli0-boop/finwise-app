"""
Test suite for STAFF rejected work items workflow
Tests the full cycle: REJECTED → Edit → SUBMITTED → OWNER review
"""
import pytest
import requests
import os
import uuid

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'https://app-hardening-4.preview.emergentagent.com').rstrip('/')

# Test users
STAFF_USER_ID = "staff-user-001"
OWNER_USER_ID = "kontabilist-pro-001"


class TestRejectedWorkItemsWorkflow:
    """Test STAFF workflow for rejected work items"""
    
    def test_staff_can_get_rejected_items(self):
        """STAFF should see rejected items with status=REJECTED filter"""
        response = requests.get(
            f"{BASE_URL}/api/work-items",
            params={"user_id": STAFF_USER_ID, "status": "REJECTED"}
        )
        assert response.status_code == 200
        data = response.json()
        
        # Verify response structure
        assert "work_items" in data
        assert "role_in_firm" in data
        assert data["role_in_firm"] == "STAFF"
        
        # All items should be REJECTED
        for item in data["work_items"]:
            assert item["status"] == "REJECTED"
            assert "rejection_comment" in item
            assert item["created_by_user_id"] == STAFF_USER_ID  # STAFF sees only own items
        
        print(f"✅ STAFF sees {len(data['work_items'])} rejected items")
    
    def test_rejected_item_has_required_fields(self):
        """Rejected items should have rejection_comment and reviewer info"""
        response = requests.get(
            f"{BASE_URL}/api/work-items",
            params={"user_id": STAFF_USER_ID, "status": "REJECTED"}
        )
        assert response.status_code == 200
        data = response.json()
        
        if len(data["work_items"]) > 0:
            item = data["work_items"][0]
            # Required fields for rejected items
            assert "id" in item
            assert "status" in item
            assert item["status"] == "REJECTED"
            assert "rejection_comment" in item
            assert "reviewed_by_user_id" in item
            assert "reviewed_at" in item
            print(f"✅ Rejected item has all required fields: {item['id']}")
        else:
            pytest.skip("No rejected items to test")
    
    def test_staff_can_resubmit_rejected_item(self):
        """STAFF can edit and resubmit a rejected work item"""
        # First, get a rejected item
        response = requests.get(
            f"{BASE_URL}/api/work-items",
            params={"user_id": STAFF_USER_ID, "status": "REJECTED"}
        )
        assert response.status_code == 200
        data = response.json()
        
        if len(data["work_items"]) == 0:
            pytest.skip("No rejected items to test resubmission")
        
        rejected_item = data["work_items"][0]
        work_item_id = rejected_item["id"]
        
        # Resubmit the item
        resubmit_response = requests.post(
            f"{BASE_URL}/api/firm/work-items/{work_item_id}/edit",
            params={"user_id": STAFF_USER_ID},
            json={"description": f"Korrigjuar - test resubmit {uuid.uuid4().hex[:8]}"}
        )
        
        assert resubmit_response.status_code == 200
        result = resubmit_response.json()
        
        # Verify response
        assert result["ok"] == True
        assert result["status"] == "SUBMITTED"
        assert "edited_by" in result
        assert "edited_at" in result
        assert "message" in result
        
        print(f"✅ Work item {work_item_id} resubmitted successfully")
        print(f"   Status changed to: {result['status']}")
        print(f"   Edited by: {result['edited_by']}")
    
    def test_resubmitted_item_visible_to_owner(self):
        """After resubmission, OWNER should see the item in SUBMITTED status"""
        # Get SUBMITTED items for OWNER
        response = requests.get(
            f"{BASE_URL}/api/firm/work-items/submitted",
            params={"user_id": OWNER_USER_ID}
        )
        assert response.status_code == 200
        data = response.json()
        
        assert "work_items" in data
        
        # Check that there are SUBMITTED items
        submitted_items = [item for item in data["work_items"] if item["status"] == "SUBMITTED"]
        assert len(submitted_items) > 0, "OWNER should see SUBMITTED items"
        
        # Verify resubmitted items have edit history
        for item in submitted_items:
            if item.get("edited_at"):
                assert "edited_by_name" in item or "edited_by_user_id" in item
                print(f"✅ OWNER sees resubmitted item: {item['id']}")
                print(f"   Edited at: {item.get('edited_at')}")
                print(f"   Last rejection: {item.get('last_rejection_comment', 'N/A')}")
                break
    
    def test_staff_cannot_edit_others_work_items(self):
        """STAFF should not be able to edit work items created by others"""
        # This test verifies RBAC - STAFF can only edit their own items
        # We'll try to edit an item that doesn't belong to staff-user-001
        
        # First get all work items for OWNER to find one not created by STAFF
        response = requests.get(
            f"{BASE_URL}/api/work-items",
            params={"user_id": OWNER_USER_ID}
        )
        assert response.status_code == 200
        data = response.json()
        
        # Find a rejected item not created by STAFF (if any)
        other_user_item = None
        for item in data["work_items"]:
            if item["status"] == "REJECTED" and item.get("created_by_user_id") != STAFF_USER_ID:
                other_user_item = item
                break
        
        if other_user_item is None:
            pytest.skip("No rejected items from other users to test RBAC")
        
        # Try to edit it as STAFF - should fail
        response = requests.post(
            f"{BASE_URL}/api/firm/work-items/{other_user_item['id']}/edit",
            params={"user_id": STAFF_USER_ID},
            json={"description": "Unauthorized edit attempt"}
        )
        
        # Should get 403 Forbidden
        assert response.status_code == 403
        print(f"✅ RBAC working: STAFF cannot edit others' work items")
    
    def test_cannot_edit_non_rejected_item(self):
        """Only REJECTED items can be edited via the edit endpoint"""
        # Get all work items
        response = requests.get(
            f"{BASE_URL}/api/work-items",
            params={"user_id": STAFF_USER_ID}
        )
        assert response.status_code == 200
        data = response.json()
        
        # Find a non-rejected item
        non_rejected_item = None
        for item in data["work_items"]:
            if item["status"] != "REJECTED":
                non_rejected_item = item
                break
        
        if non_rejected_item is None:
            pytest.skip("No non-rejected items to test")
        
        # Try to edit it - should fail
        response = requests.post(
            f"{BASE_URL}/api/firm/work-items/{non_rejected_item['id']}/edit",
            params={"user_id": STAFF_USER_ID},
            json={"description": "Should not work"}
        )
        
        # Should get 400 Bad Request
        assert response.status_code == 400
        print(f"✅ Cannot edit non-rejected items (status: {non_rejected_item['status']})")


class TestOwnerWorkItemReview:
    """Test OWNER can review resubmitted items"""
    
    def test_owner_can_see_submitted_items(self):
        """OWNER should see SUBMITTED items for review"""
        response = requests.get(
            f"{BASE_URL}/api/firm/work-items/submitted",
            params={"user_id": OWNER_USER_ID}
        )
        assert response.status_code == 200
        data = response.json()
        
        assert "work_items" in data
        print(f"✅ OWNER sees {len(data['work_items'])} submitted items for review")
    
    def test_owner_can_approve_resubmitted_item(self):
        """OWNER can approve a resubmitted work item"""
        # Get submitted items
        response = requests.get(
            f"{BASE_URL}/api/firm/work-items/submitted",
            params={"user_id": OWNER_USER_ID}
        )
        assert response.status_code == 200
        data = response.json()
        
        if len(data["work_items"]) == 0:
            pytest.skip("No submitted items to approve")
        
        # Find a resubmitted item (has edited_at)
        item_to_approve = None
        for item in data["work_items"]:
            if item.get("edited_at") and item["status"] == "SUBMITTED":
                item_to_approve = item
                break
        
        if item_to_approve is None:
            # Use any submitted item
            item_to_approve = data["work_items"][0]
        
        # Approve it
        approve_response = requests.post(
            f"{BASE_URL}/api/firm/work-items/{item_to_approve['id']}/approve",
            params={"user_id": OWNER_USER_ID},
            json={"comment": "Approved after corrections"}
        )
        
        assert approve_response.status_code == 200
        result = approve_response.json()
        assert result["ok"] == True
        assert result["status"] == "APPROVED"
        
        print(f"✅ OWNER approved work item: {item_to_approve['id']}")


class TestFullWorkflow:
    """Test the complete REJECTED → SUBMITTED → APPROVED workflow"""
    
    def test_full_rejection_resubmit_approve_cycle(self):
        """Test complete workflow: Create → Submit → Reject → Edit → Resubmit → Approve"""
        
        # Step 1: Create a new work item as STAFF
        create_response = requests.post(
            f"{BASE_URL}/api/firm/work-items",
            params={"user_id": STAFF_USER_ID},
            json={
                "business_id": "test-business-workflow",
                "business_name": "Test Business Workflow",
                "period": "2026-01",
                "type": "MONTHLY_EXPORT",
                "description": "Test full workflow"
            }
        )
        assert create_response.status_code == 200
        work_item_id = create_response.json()["work_item_id"]
        print(f"Step 1: Created work item {work_item_id}")
        
        # Step 2: Submit for review
        submit_response = requests.post(
            f"{BASE_URL}/api/firm/work-items/{work_item_id}/submit",
            params={"user_id": STAFF_USER_ID}
        )
        assert submit_response.status_code == 200
        print(f"Step 2: Submitted for review")
        
        # Step 3: OWNER rejects it (comment is a query param)
        reject_response = requests.post(
            f"{BASE_URL}/api/firm/work-items/{work_item_id}/reject",
            params={
                "user_id": OWNER_USER_ID,
                "comment": "Të dhënat nuk janë të plota. Ju lutem shtoni më shumë detaje."
            }
        )
        assert reject_response.status_code == 200
        assert reject_response.json()["status"] == "REJECTED"
        print(f"Step 3: OWNER rejected with comment")
        
        # Step 4: STAFF edits and resubmits
        edit_response = requests.post(
            f"{BASE_URL}/api/firm/work-items/{work_item_id}/edit",
            params={"user_id": STAFF_USER_ID},
            json={"description": "Updated description after rejection feedback"}
        )
        assert edit_response.status_code == 200
        assert edit_response.json()["status"] == "SUBMITTED"
        print(f"Step 4: STAFF edited and resubmitted")
        
        # Step 5: Verify item is back in SUBMITTED status
        get_response = requests.get(
            f"{BASE_URL}/api/work-items/{work_item_id}",
            params={"user_id": STAFF_USER_ID}
        )
        assert get_response.status_code == 200
        data = get_response.json()
        item = data.get("work_item", data)  # Handle both wrapped and unwrapped response
        assert item["status"] == "SUBMITTED"
        assert item.get("last_rejection_comment") is not None
        print(f"Step 5: Verified status is SUBMITTED with rejection history")
        
        # Step 6: OWNER approves
        approve_response = requests.post(
            f"{BASE_URL}/api/firm/work-items/{work_item_id}/approve",
            params={"user_id": OWNER_USER_ID},
            json={"comment": "Approved after corrections"}
        )
        assert approve_response.status_code == 200
        assert approve_response.json()["status"] == "APPROVED"
        print(f"Step 6: OWNER approved")
        
        print(f"✅ Full workflow completed successfully!")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
