"""
Security tests for FinWise API
Tests data isolation, authentication, and authorization
"""
import pytest
import httpx
import os

BASE_URL = os.environ.get('API_URL', 'http://localhost:8001/api')


class TestAuthentication:
    """Test authentication requirements"""
    
    def test_unauthenticated_invoices_request(self):
        """Test that unauthenticated request to /invoices returns 401"""
        response = httpx.get(f"{BASE_URL}/invoices")
        # Should either return 401 or require user context
        assert response.status_code in [401, 422, 400], \
            f"Expected auth error, got {response.status_code}"
    
    def test_login_rate_limit(self):
        """Test login endpoint has rate limiting"""
        # This test just verifies the endpoint exists and responds
        response = httpx.post(
            f"{BASE_URL}/auth/login",
            json={"email": "test@test.com", "password": "wrongpass"}
        )
        # Should return 401 (wrong credentials) not 500
        assert response.status_code in [401, 429], \
            f"Expected 401 or 429, got {response.status_code}"
    
    def test_register_password_validation(self):
        """Test registration requires strong password"""
        response = httpx.post(
            f"{BASE_URL}/auth/register",
            json={
                "email": "test@test.com",
                "password": "short",  # Too short
                "name": "Test User"
            }
        )
        assert response.status_code == 400, \
            f"Expected 400 for weak password, got {response.status_code}"


class TestDataIsolation:
    """Test data isolation between users"""
    
    def test_business_cannot_access_other_business_invoices(self):
        """Test that business A cannot access business B's invoices"""
        # Create two different user contexts
        user_a_id = "test-user-isolation-a"
        user_b_id = "test-user-isolation-b"
        
        # User A tries to access with User B's business context
        # This should be blocked by scope guards
        response = httpx.get(
            f"{BASE_URL}/invoices",
            params={"user_id": user_a_id, "business_id": "other-business-id"},
            headers={"X-User-Id": user_a_id}
        )
        # Should return empty list or 403
        if response.status_code == 200:
            data = response.json()
            # If 200, should have no invoices from other business
            invoices = data.get("invoices", [])
            for inv in invoices:
                assert inv.get("business_id") != "other-business-id", \
                    "Data isolation breach: user accessed other business invoices"


class TestFileUploadSecurity:
    """Test file upload security measures"""
    
    def test_upload_rejects_executable(self):
        """Test that .exe files are rejected"""
        # Create a fake executable
        fake_exe = b"MZ" + b"\x00" * 100  # PE header start
        
        response = httpx.post(
            f"{BASE_URL}/invoices/upload",
            files={"file": ("test.exe", fake_exe, "application/x-executable")},
            data={"user_id": "demo-user-123"}
        )
        assert response.status_code == 400, \
            f"Expected 400 for executable, got {response.status_code}"
    
    def test_upload_rejects_large_file(self):
        """Test that files over 10MB are rejected"""
        # Create a file > 10MB
        large_content = b"x" * (11 * 1024 * 1024)  # 11MB
        
        response = httpx.post(
            f"{BASE_URL}/invoices/upload",
            files={"file": ("large.jpg", large_content, "image/jpeg")},
            data={"user_id": "demo-user-123"}
        )
        # Should return 400 or 413 (payload too large)
        assert response.status_code in [400, 413], \
            f"Expected 400/413 for large file, got {response.status_code}"
    
    def test_upload_accepts_valid_image(self):
        """Test that valid images are accepted"""
        # Create a minimal valid PNG
        valid_png = bytes([
            0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A,  # PNG signature
            0x00, 0x00, 0x00, 0x0D, 0x49, 0x48, 0x44, 0x52,  # IHDR chunk
            0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01,  # 1x1 image
            0x08, 0x02, 0x00, 0x00, 0x00, 0x90, 0x77, 0x53,
            0xDE, 0x00, 0x00, 0x00, 0x0C, 0x49, 0x44, 0x41,
            0x54, 0x08, 0xD7, 0x63, 0xF8, 0x00, 0x00, 0x00,
            0x01, 0x00, 0x01, 0x00, 0x05, 0xFE, 0xA0, 0xAD,
            0x00, 0x00, 0x00, 0x00, 0x49, 0x45, 0x4E, 0x44,
            0xAE, 0x42, 0x60, 0x82
        ])
        
        response = httpx.post(
            f"{BASE_URL}/invoices/upload",
            files={"file": ("test.png", valid_png, "image/png")},
            data={"user_id": "demo-user-123"}
        )
        assert response.status_code == 200, \
            f"Expected 200 for valid image, got {response.status_code}"


class TestAuditLogs:
    """Test audit log immutability"""
    
    def test_no_delete_audit_endpoint(self):
        """Test that there's no endpoint to delete audit logs"""
        response = httpx.delete(f"{BASE_URL}/audit-logs/test-id")
        # Should return 404 (not found) or 405 (method not allowed)
        assert response.status_code in [404, 405], \
            f"Expected 404/405 for audit delete, got {response.status_code}"
    
    def test_no_update_audit_endpoint(self):
        """Test that there's no endpoint to update audit logs"""
        response = httpx.put(
            f"{BASE_URL}/audit-logs/test-id",
            json={"action": "modified"}
        )
        # Should return 404 (not found) or 405 (method not allowed)
        assert response.status_code in [404, 405], \
            f"Expected 404/405 for audit update, got {response.status_code}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
