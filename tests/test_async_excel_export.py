"""
Test Async Excel Export Feature - FinWise
==========================================
Tests for:
- POST /api/excel/generate - Create async export job
- GET /api/excel/status/{job_id} - Check job status
- GET /api/excel/download/{job_id} - Download file when DONE
- GET /api/excel/jobs - List export jobs
- Rate limiting for trial users (1 export/month)

Note: Rate limiting is 1 export/month for trial users, 10/month for paid.
Some tests may hit rate limits if run multiple times in same month.
"""

import pytest
import requests
import time
import os

# Get BASE_URL from environment
BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'https://app-hardening-4.preview.emergentagent.com').rstrip('/')

# Test users - accountant has higher limits
BUSINESS_USER = "business-user-001"
ACCOUNTANT_USER = "accountant-user-001"
DEMO_USER = "demo-user-123"

# Use unique test user to avoid rate limit conflicts
TEST_USER_PREFIX = f"test-export-{int(time.time())}"


class TestAsyncExcelExportAPI:
    """Test async Excel export endpoints"""
    
    def test_create_export_job_accountant_user(self):
        """Test creating an async export job as accountant user (higher rate limit)"""
        response = requests.post(
            f"{BASE_URL}/api/excel/generate",
            params={"user_id": ACCOUNTANT_USER},
            json={}
        )
        
        # Should return 200 with job details (accountant has higher limit)
        # May return 429 if limit already hit this month
        if response.status_code == 429:
            pytest.skip("Rate limit hit for accountant - expected if tests run multiple times")
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert "job_id" in data, "Response should contain job_id"
        assert "status" in data, "Response should contain status"
        assert data["status"] in ["PENDING", "PROCESSING", "DONE"], f"Unexpected status: {data['status']}"
        assert "business_id" in data, "Response should contain business_id"
        assert "period" in data, "Response should contain period"
        assert "progress_pct" in data, "Response should contain progress_pct"
        
        # Store job_id for subsequent tests
        self.__class__.accountant_job_id = data["job_id"]
        print(f"✅ Created export job: {data['job_id']} with status {data['status']}")
    
    def test_create_export_job_business_user_rate_limit(self):
        """Test that business/trial users hit rate limit (1/month)"""
        response = requests.post(
            f"{BASE_URL}/api/excel/generate",
            params={"user_id": BUSINESS_USER},
            json={}
        )
        
        # Trial users have 1 export/month limit
        # Either succeeds (first export) or hits rate limit (429)
        assert response.status_code in [200, 429], f"Expected 200 or 429, got {response.status_code}"
        
        if response.status_code == 429:
            assert "limit" in response.text.lower(), "Rate limit error should mention limit"
            print("✅ Rate limit correctly enforced for trial user")
        else:
            data = response.json()
            self.__class__.business_job_id = data["job_id"]
            print(f"✅ Business user export created: {data['job_id']}")
    
    def test_create_export_job_with_period(self):
        """Test creating export job with specific period"""
        response = requests.post(
            f"{BASE_URL}/api/excel/generate",
            params={"user_id": ACCOUNTANT_USER},
            json={"period": "2025-01"}
        )
        
        # May hit rate limit
        if response.status_code == 429:
            pytest.skip("Rate limit hit")
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert data["period"] == "2025-01", f"Expected period 2025-01, got {data['period']}"
        
        self.__class__.period_job_id = data["job_id"]
        print(f"✅ Export job with period: {data['job_id']}, period={data['period']}")
    
    def test_get_export_status(self):
        """Test getting export job status"""
        # Use job from previous test
        job_id = getattr(self.__class__, 'accountant_job_id', None)
        if not job_id:
            pytest.skip("No job_id from previous test")
        
        response = requests.get(
            f"{BASE_URL}/api/excel/status/{job_id}",
            params={"user_id": ACCOUNTANT_USER}
        )
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert data["job_id"] == job_id
        assert "status" in data
        assert "progress_pct" in data
        assert data["progress_pct"] >= 0 and data["progress_pct"] <= 100
        
        print(f"✅ Job status: {data['status']}, progress: {data['progress_pct']}%")
    
    def test_poll_until_done(self):
        """Test polling for job completion"""
        job_id = getattr(self.__class__, 'accountant_job_id', None)
        if not job_id:
            pytest.skip("No job_id from previous test")
        
        max_attempts = 20
        poll_interval = 0.5  # 500ms
        
        for attempt in range(max_attempts):
            response = requests.get(
                f"{BASE_URL}/api/excel/status/{job_id}",
                params={"user_id": ACCOUNTANT_USER}
            )
            
            assert response.status_code == 200
            data = response.json()
            
            if data["status"] == "DONE":
                assert data["progress_pct"] == 100
                assert data.get("file_name") is not None, "DONE status should have file_name"
                print(f"✅ Job completed after {attempt + 1} polls: {data['file_name']}")
                return
            elif data["status"] == "FAILED":
                pytest.fail(f"Job failed: {data.get('error_message', 'Unknown error')}")
            
            time.sleep(poll_interval)
        
        pytest.fail(f"Job did not complete within {max_attempts * poll_interval} seconds")
    
    def test_download_completed_export(self):
        """Test downloading a completed export"""
        job_id = getattr(self.__class__, 'accountant_job_id', None)
        if not job_id:
            pytest.skip("No job_id from previous test")
        
        # First ensure job is done
        status_response = requests.get(
            f"{BASE_URL}/api/excel/status/{job_id}",
            params={"user_id": ACCOUNTANT_USER}
        )
        
        if status_response.json().get("status") != "DONE":
            pytest.skip("Job not completed yet")
        
        # Download the file
        response = requests.get(
            f"{BASE_URL}/api/excel/download/{job_id}",
            params={"user_id": ACCOUNTANT_USER}
        )
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        # Check content type
        content_type = response.headers.get("content-type", "")
        assert "spreadsheet" in content_type or "octet-stream" in content_type, \
            f"Expected Excel content type, got {content_type}"
        
        # Check content disposition
        content_disp = response.headers.get("content-disposition", "")
        assert "attachment" in content_disp, "Should have attachment disposition"
        assert ".xlsx" in content_disp, "Should be .xlsx file"
        
        # Check file size
        assert len(response.content) > 0, "File should not be empty"
        
        print(f"✅ Downloaded file: {len(response.content)} bytes")
    
    def test_download_pending_job_fails(self):
        """Test that downloading a pending/processing job fails gracefully"""
        # Create a new job
        create_response = requests.post(
            f"{BASE_URL}/api/excel/generate",
            params={"user_id": DEMO_USER},
            json={}
        )
        
        assert create_response.status_code == 200
        job_id = create_response.json()["job_id"]
        
        # Immediately try to download (should fail if still processing)
        download_response = requests.get(
            f"{BASE_URL}/api/excel/download/{job_id}",
            params={"user_id": DEMO_USER}
        )
        
        # Should either succeed (if very fast) or return 400
        if download_response.status_code == 400:
            assert "nuk është gati" in download_response.text.lower() or "not ready" in download_response.text.lower() or "ende" in download_response.text.lower()
            print("✅ Correctly rejected download of pending job")
        elif download_response.status_code == 200:
            print("✅ Job completed very quickly, download succeeded")
        else:
            pytest.fail(f"Unexpected status: {download_response.status_code}")
    
    def test_list_export_jobs(self):
        """Test listing export jobs for a user"""
        response = requests.get(
            f"{BASE_URL}/api/excel/jobs",
            params={"user_id": BUSINESS_USER}
        )
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert "jobs" in data, "Response should contain jobs array"
        assert "total" in data, "Response should contain total count"
        
        # Should have at least one job from our tests
        assert len(data["jobs"]) >= 1, "Should have at least one job"
        
        # Verify job structure
        job = data["jobs"][0]
        assert "job_id" in job
        assert "status" in job
        assert "business_id" in job
        assert "period" in job
        
        print(f"✅ Listed {data['total']} export jobs")
    
    def test_list_jobs_with_status_filter(self):
        """Test listing jobs with status filter"""
        response = requests.get(
            f"{BASE_URL}/api/excel/jobs",
            params={"user_id": BUSINESS_USER, "status": "DONE"}
        )
        
        assert response.status_code == 200
        
        data = response.json()
        for job in data["jobs"]:
            assert job["status"] == "DONE", f"Expected DONE status, got {job['status']}"
        
        print(f"✅ Filtered jobs by DONE status: {len(data['jobs'])} jobs")
    
    def test_nonexistent_job_returns_404(self):
        """Test that requesting a non-existent job returns 404"""
        fake_job_id = "00000000-0000-0000-0000-000000000000"
        
        response = requests.get(
            f"{BASE_URL}/api/excel/status/{fake_job_id}",
            params={"user_id": BUSINESS_USER}
        )
        
        assert response.status_code == 404, f"Expected 404, got {response.status_code}"
        print("✅ Non-existent job correctly returns 404")
    
    def test_unauthorized_job_access(self):
        """Test that users cannot access other users' jobs"""
        # Create job as business user
        create_response = requests.post(
            f"{BASE_URL}/api/excel/generate",
            params={"user_id": BUSINESS_USER},
            json={}
        )
        
        assert create_response.status_code == 200
        job_id = create_response.json()["job_id"]
        
        # Try to access as different user (not accountant with access)
        # Note: This test may pass if the other user has access rights
        # The actual behavior depends on role-based access control
        response = requests.get(
            f"{BASE_URL}/api/excel/status/{job_id}",
            params={"user_id": "random-user-xyz"}
        )
        
        # Should be 403 or 404 (user not found)
        assert response.status_code in [403, 404], \
            f"Expected 403 or 404 for unauthorized access, got {response.status_code}"
        
        print("✅ Unauthorized access correctly rejected")


class TestRateLimiting:
    """Test rate limiting for export feature"""
    
    def test_rate_limit_info_in_error(self):
        """Test that rate limit errors include helpful info"""
        # This test creates multiple exports to potentially hit rate limit
        # Note: Rate limit is 1/month for trial, 10/month for paid
        
        # Create a test user that might hit rate limit
        test_user = "test-rate-limit-user"
        
        # Try to create export
        response = requests.post(
            f"{BASE_URL}/api/excel/generate",
            params={"user_id": test_user},
            json={}
        )
        
        # Either succeeds or hits rate limit
        if response.status_code == 429:
            assert "limit" in response.text.lower(), "Rate limit error should mention limit"
            print("✅ Rate limit error message is informative")
        else:
            assert response.status_code == 200
            print("✅ Export created (rate limit not hit)")


class TestExportJobStatusEnum:
    """Test that status values match expected enum"""
    
    def test_valid_status_values(self):
        """Test that all status values are valid"""
        valid_statuses = ["PENDING", "PROCESSING", "DONE", "FAILED"]
        
        # Create a job and check status
        response = requests.post(
            f"{BASE_URL}/api/excel/generate",
            params={"user_id": DEMO_USER},
            json={}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] in valid_statuses, \
            f"Status {data['status']} not in valid statuses: {valid_statuses}"
        
        print(f"✅ Status '{data['status']}' is valid")


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
