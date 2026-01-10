"""
OCR Country Detection Tests
Tests for invoice upload OCR functionality with country auto-detection (XK/AL)
"""
import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

class TestOCRCountryDetection:
    """Test OCR country detection for Kosovo (XK) and Albania (AL) invoices"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup test fixtures"""
        self.xk_invoice_path = "/tmp/invoice_xk_zara.jpg"
        self.al_invoice_path = "/tmp/invoice_al_real.jpg"
        self.user_id = "business-test-user"
        
    def test_kosovo_invoice_country_detection(self):
        """Test that Kosovo invoice returns country_code: XK with HIGH confidence"""
        if not os.path.exists(self.xk_invoice_path):
            pytest.skip(f"Test file not found: {self.xk_invoice_path}")
        
        with open(self.xk_invoice_path, 'rb') as f:
            files = {'file': ('invoice_xk_zara.jpg', f, 'image/jpeg')}
            data = {'user_id': self.user_id}
            response = requests.post(f"{BASE_URL}/api/invoices/upload", files=files, data=data)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        result = response.json()
        assert result.get('ok') == True, "Upload should succeed"
        
        # Verify country detection
        extracted = result.get('extracted_fields', {})
        confidence = result.get('confidence', {})
        
        assert extracted.get('country_code') == 'XK', f"Expected country_code XK, got {extracted.get('country_code')}"
        assert confidence.get('country_code') == 'HIGH', f"Expected HIGH confidence for XK, got {confidence.get('country_code')}"
        
        # Verify date extraction
        assert extracted.get('invoice_date') is not None, "Invoice date should be extracted"
        assert confidence.get('invoice_date') == 'HIGH', "Invoice date should have HIGH confidence"
        
        print(f"✅ Kosovo invoice: country_code={extracted.get('country_code')}, confidence={confidence.get('country_code')}")
        print(f"   Date: {extracted.get('invoice_date')}, OCR source: {result.get('ocr_source')}")
    
    def test_albania_invoice_country_detection(self):
        """Test that Albania invoice returns country_code: AL with MEDIUM confidence"""
        if not os.path.exists(self.al_invoice_path):
            pytest.skip(f"Test file not found: {self.al_invoice_path}")
        
        with open(self.al_invoice_path, 'rb') as f:
            files = {'file': ('invoice_al_real.jpg', f, 'image/jpeg')}
            data = {'user_id': self.user_id}
            response = requests.post(f"{BASE_URL}/api/invoices/upload", files=files, data=data)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        result = response.json()
        assert result.get('ok') == True, "Upload should succeed"
        
        # Verify country detection
        extracted = result.get('extracted_fields', {})
        confidence = result.get('confidence', {})
        
        assert extracted.get('country_code') == 'AL', f"Expected country_code AL, got {extracted.get('country_code')}"
        assert confidence.get('country_code') in ['HIGH', 'MEDIUM'], f"Expected HIGH/MEDIUM confidence for AL, got {confidence.get('country_code')}"
        
        # Verify invoice number extraction
        assert extracted.get('invoice_number') == '129/2020/NR041', f"Expected invoice_number 129/2020/NR041, got {extracted.get('invoice_number')}"
        assert confidence.get('invoice_number') == 'HIGH', "Invoice number should have HIGH confidence"
        
        # Verify date extraction
        assert extracted.get('invoice_date') == '2020-12-16', f"Expected date 2020-12-16, got {extracted.get('invoice_date')}"
        
        # Verify supplier tax ID (NIPT)
        assert extracted.get('supplier_tax_id') == 'L52101183A', f"Expected NIPT L52101183A, got {extracted.get('supplier_tax_id')}"
        
        print(f"✅ Albania invoice: country_code={extracted.get('country_code')}, confidence={confidence.get('country_code')}")
        print(f"   Invoice#: {extracted.get('invoice_number')}, Date: {extracted.get('invoice_date')}")
        print(f"   NIPT: {extracted.get('supplier_tax_id')}, OCR source: {result.get('ocr_source')}")
    
    def test_ocr_response_structure(self):
        """Test that OCR response has correct structure for frontend auto-fill"""
        if not os.path.exists(self.al_invoice_path):
            pytest.skip(f"Test file not found: {self.al_invoice_path}")
        
        with open(self.al_invoice_path, 'rb') as f:
            files = {'file': ('invoice_al_real.jpg', f, 'image/jpeg')}
            data = {'user_id': self.user_id}
            response = requests.post(f"{BASE_URL}/api/invoices/upload", files=files, data=data)
        
        assert response.status_code == 200
        result = response.json()
        
        # Verify response structure
        assert 'ok' in result, "Response should have 'ok' field"
        assert 'invoice_id' in result, "Response should have 'invoice_id' field"
        assert 'extracted_fields' in result, "Response should have 'extracted_fields' field"
        assert 'confidence' in result, "Response should have 'confidence' field"
        
        # Verify extracted_fields structure
        extracted = result['extracted_fields']
        required_fields = ['supplier_name', 'supplier_tax_id', 'invoice_number', 
                          'invoice_date', 'country_code', 'currency']
        for field in required_fields:
            assert field in extracted, f"extracted_fields should have '{field}'"
        
        # Verify confidence structure (currency doesn't have confidence level)
        confidence = result['confidence']
        confidence_fields = ['supplier_name', 'supplier_tax_id', 'invoice_number', 
                            'invoice_date', 'country_code']
        for field in confidence_fields:
            assert field in confidence, f"confidence should have '{field}'"
            assert confidence[field] in ['HIGH', 'MEDIUM', 'LOW'], f"confidence[{field}] should be HIGH/MEDIUM/LOW"
        
        print(f"✅ OCR response structure is correct for frontend auto-fill")
    
    def test_invalid_user_returns_404(self):
        """Test that invalid user_id returns 404"""
        if not os.path.exists(self.al_invoice_path):
            pytest.skip(f"Test file not found: {self.al_invoice_path}")
        
        with open(self.al_invoice_path, 'rb') as f:
            files = {'file': ('invoice_al_real.jpg', f, 'image/jpeg')}
            data = {'user_id': 'non-existent-user-xyz'}
            response = requests.post(f"{BASE_URL}/api/invoices/upload", files=files, data=data)
        
        # Should return 404 for non-existent user
        assert response.status_code == 404, f"Expected 404 for invalid user, got {response.status_code}"
        print(f"✅ Invalid user correctly returns 404")


class TestOCRAutoFillMapping:
    """Test that OCR fields map correctly to frontend form fields"""
    
    def test_field_mapping_documentation(self):
        """Document the expected field mapping from OCR to frontend form"""
        # This test documents the expected mapping
        mapping = {
            # OCR field -> Frontend form field
            'supplier_name': 'supplier_name',
            'supplier_tax_id': 'supplier_business_id',
            'invoice_number': 'supplier_invoice_number',
            'invoice_date': 'invoice_date',
            'country_code': 'supplier_country',
            'currency': 'currency',
            'net_amount': 'net_amount',
            'vat_amount': 'vat_amount',
            'vat_rate': 'vat_rate',
            'total_amount': 'total_with_vat (calculated)',
        }
        
        print("📋 OCR to Frontend Field Mapping:")
        for ocr_field, form_field in mapping.items():
            print(f"   {ocr_field} -> {form_field}")
        
        # This is a documentation test - always passes
        assert True


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
