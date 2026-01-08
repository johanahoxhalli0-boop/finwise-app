#!/usr/bin/env python3
"""
PRO Invoice Form Testing with Country-Specific Validation
Tests all new PRO invoice fields and country-specific validation features.

Test Requirements:
1. Country-specific VAT rates and defaults
2. Business ID validation with warnings (not errors)
3. All PRO fields saved correctly
4. VAT auto-calculation
5. RBAC for notes_internal field
6. Expense category and deductibility editable by ACCOUNTANT
"""

import requests
import json
import time
from pathlib import Path

# Backend URL from frontend .env
BACKEND_URL = "https://invoice-manager-271.preview.emergentagent.com/api"

# Test users
BUSINESS_USER_ID = "demo-user-123"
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

def test_pro_invoice_form():
    """Test PRO Invoice Form with country-specific validation and all new fields"""
    print("\n🧾 TESTING PRO INVOICE FORM WITH COUNTRY-SPECIFIC VALIDATION")
    print("=" * 80)
    
    results = TestResults()
    created_invoice_id = None
    
    # Test 1: Get Invoice Config for Albania
    print("\n1. Testing Get Invoice Config for Albania...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/invoice-config",
            params={"country": "AL"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            vat_rates = data.get("vat_rates", [])
            default_vat_rate = data.get("default_vat_rate")
            default_currency = data.get("default_currency")
            
            # Expected: vat_rates [0,6,10,20], default_vat_rate 20, default_currency ALL
            expected_vat_rates = [0, 6, 10, 20]
            expected_default_vat = 20
            expected_currency = "ALL"
            
            vat_rates_correct = vat_rates == expected_vat_rates
            default_vat_correct = default_vat_rate == expected_default_vat
            currency_correct = default_currency == expected_currency
            
            results.add_result(
                "Albania Config - VAT rates correct", 
                vat_rates_correct, 
                f"Got: {vat_rates}, Expected: {expected_vat_rates}"
            )
            
            results.add_result(
                "Albania Config - Default VAT rate correct", 
                default_vat_correct, 
                f"Got: {default_vat_rate}, Expected: {expected_default_vat}"
            )
            
            results.add_result(
                "Albania Config - Default currency correct", 
                currency_correct, 
                f"Got: {default_currency}, Expected: {expected_currency}"
            )
        else:
            results.add_result(
                "Albania Config - API response", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Albania Config - API response", False, f"Exception: {str(e)}")
    
    # Test 2: Get Invoice Config for Kosovo
    print("\n2. Testing Get Invoice Config for Kosovo...")
    try:
        response = requests.get(
            f"{BACKEND_URL}/invoice-config",
            params={"country": "XK"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            vat_rates = data.get("vat_rates", [])
            default_vat_rate = data.get("default_vat_rate")
            default_currency = data.get("default_currency")
            
            # Expected: vat_rates [0,8,18], default_vat_rate 18, default_currency EUR
            expected_vat_rates = [0, 8, 18]
            expected_default_vat = 18
            expected_currency = "EUR"
            
            vat_rates_correct = vat_rates == expected_vat_rates
            default_vat_correct = default_vat_rate == expected_default_vat
            currency_correct = default_currency == expected_currency
            
            results.add_result(
                "Kosovo Config - VAT rates correct", 
                vat_rates_correct, 
                f"Got: {vat_rates}, Expected: {expected_vat_rates}"
            )
            
            results.add_result(
                "Kosovo Config - Default VAT rate correct", 
                default_vat_correct, 
                f"Got: {default_vat_rate}, Expected: {expected_default_vat}"
            )
            
            results.add_result(
                "Kosovo Config - Default currency correct", 
                currency_correct, 
                f"Got: {default_currency}, Expected: {expected_currency}"
            )
        else:
            results.add_result(
                "Kosovo Config - API response", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("Kosovo Config - API response", False, f"Exception: {str(e)}")
    
    # Test 3: Validate Business ID - AL Valid
    print("\n3. Testing Validate Business ID - AL Valid...")
    try:
        response = requests.post(
            f"{BACKEND_URL}/invoice-validate-business-id",
            params={"country": "AL", "business_id": "K12345678A"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            valid = data.get("valid", False)
            warning = data.get("warning")
            
            # Expected: valid=true, warning=null
            results.add_result(
                "AL Valid Business ID - Validation passes", 
                valid and warning is None, 
                f"Valid: {valid}, Warning: {warning}"
            )
        else:
            results.add_result(
                "AL Valid Business ID - Validation passes", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("AL Valid Business ID - Validation passes", False, f"Exception: {str(e)}")
    
    # Test 4: Validate Business ID - AL Invalid (warning only)
    print("\n4. Testing Validate Business ID - AL Invalid (warning only)...")
    try:
        response = requests.post(
            f"{BACKEND_URL}/invoice-validate-business-id",
            params={"country": "AL", "business_id": "123"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            valid = data.get("valid", True)
            warning = data.get("warning")
            allow_save = data.get("allow_save", False)
            
            # Expected: valid=false, warning not null, allow_save=true
            results.add_result(
                "AL Invalid Business ID - Returns warning but allows save", 
                not valid and warning is not None and allow_save, 
                f"Valid: {valid}, Warning: {warning}, Allow save: {allow_save}"
            )
        else:
            results.add_result(
                "AL Invalid Business ID - Returns warning but allows save", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("AL Invalid Business ID - Returns warning but allows save", False, f"Exception: {str(e)}")
    
    # Test 5: Create PRO Invoice with all fields (BUSINESS)
    print("\n5. Testing Create PRO Invoice with all fields (BUSINESS)...")
    try:
        invoice_data = {
            "user_id": BUSINESS_USER_ID,
            "supplier_name": "Test PRO Supplier",
            "supplier_country": "AL",
            "supplier_business_id": "K12345678A",
            "supplier_vat_registered": True,
            "supplier_invoice_number": "PRO-2026-001",
            "invoice_date": "2026-01-15",
            "invoice_type": "PURCHASE",
            "description_activity": "PRO test invoice",
            "currency": "ALL",
            "net_amount": 100,
            "vat_rate": 20,
            "expense_category": "SERVICES",
            "deductibility": "DEDUCTIBLE",
            "notes_internal": "Shënim i brendshëm test",
            "payment_method": "BANK",
            "payment_status": "UNPAID"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/invoices",
            json=invoice_data,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            ok_status = data.get("ok", False)
            status = data.get("status")
            invoice = data.get("invoice", {})
            invoice_id = invoice.get("id")
            
            # Store for later tests
            created_invoice_id = invoice_id
            
            # Expected calculations
            expected_vat_amount = 20  # 100 * 20%
            expected_total_with_vat = 120  # 100 + 20
            
            vat_amount = invoice.get("vat_amount")
            total_with_vat = invoice.get("total_with_vat")
            supplier_country = invoice.get("supplier_country")
            expense_category = invoice.get("expense_category")
            notes_internal = invoice.get("notes_internal")
            
            # Check if creation was successful (either ok=True or status="success")
            creation_successful = (ok_status or status == "success") and invoice_id is not None
            
            results.add_result(
                "PRO Invoice - Creation successful", 
                creation_successful, 
                f"OK: {ok_status}, Status: {status}, Invoice ID: {invoice_id}"
            )
            
            results.add_result(
                "PRO Invoice - VAT amount calculated correctly", 
                vat_amount == expected_vat_amount, 
                f"Got: {vat_amount}, Expected: {expected_vat_amount}"
            )
            
            results.add_result(
                "PRO Invoice - Total with VAT calculated correctly", 
                total_with_vat == expected_total_with_vat, 
                f"Got: {total_with_vat}, Expected: {expected_total_with_vat}"
            )
            
            results.add_result(
                "PRO Invoice - Supplier country saved correctly", 
                supplier_country == "AL", 
                f"Got: {supplier_country}, Expected: AL"
            )
            
            results.add_result(
                "PRO Invoice - Expense category saved correctly", 
                expense_category == "SERVICES", 
                f"Got: {expense_category}, Expected: SERVICES"
            )
            
            results.add_result(
                "PRO Invoice - Internal notes saved correctly", 
                notes_internal == "Shënim i brendshëm test", 
                f"Got: {notes_internal}, Expected: Shënim i brendshëm test"
            )
        else:
            results.add_result(
                "PRO Invoice - Creation successful", 
                False, 
                f"HTTP {response.status_code}: {response.text}",
                response.text
            )
            
    except Exception as e:
        results.add_result("PRO Invoice - Creation successful", False, f"Exception: {str(e)}")
    
    # Test 6: Verify ACCOUNTANT sees but cannot edit notes_internal
    print("\n6. Testing ACCOUNTANT cannot edit notes_internal...")
    if created_invoice_id:
        try:
            update_data = {
                "user_id": ACCOUNTANT_USER_ID,
                "invoice_id": created_invoice_id,
                "action": "update",
                "updated_data": {
                    "notes_internal": "Accountant trying to change"
                }
            }
            
            response = requests.post(
                f"{BACKEND_URL}/invoices/action",
                json=update_data,
                timeout=30
            )
            
            # Request should succeed but notes_internal should NOT change
            if response.status_code == 200:
                # Get the invoice to check if notes_internal was changed
                get_response = requests.get(
                    f"{BACKEND_URL}/invoices",
                    params={"user_id": BUSINESS_USER_ID},
                    timeout=30
                )
                
                notes_unchanged = False
                if get_response.status_code == 200:
                    invoices = get_response.json().get("invoices", [])
                    for invoice in invoices:
                        if invoice.get("id") == created_invoice_id:
                            current_notes = invoice.get("notes_internal")
                            notes_unchanged = current_notes == "Shënim i brendshëm test"
                            break
                
                results.add_result(
                    "ACCOUNTANT - Cannot edit notes_internal (protected)", 
                    notes_unchanged, 
                    f"Notes unchanged: {notes_unchanged}"
                )
            else:
                results.add_result(
                    "ACCOUNTANT - Cannot edit notes_internal (protected)", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("ACCOUNTANT - Cannot edit notes_internal (protected)", False, f"Exception: {str(e)}")
    else:
        results.add_result("ACCOUNTANT - Cannot edit notes_internal (protected)", False, "No invoice ID available")
    
    # Test 7: ACCOUNTANT can set expense_category and deductibility
    print("\n7. Testing ACCOUNTANT can set expense_category and deductibility...")
    if created_invoice_id:
        try:
            update_data = {
                "user_id": ACCOUNTANT_USER_ID,
                "invoice_id": created_invoice_id,
                "action": "update",
                "updated_data": {
                    "expense_category": "FUEL",
                    "deductibility": "PARTIAL"
                }
            }
            
            response = requests.post(
                f"{BACKEND_URL}/invoices/action",
                json=update_data,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                ok_status = data.get("ok", False)
                status = data.get("status")
                
                # Check if update was successful (either ok=True or status="success")
                update_successful = ok_status or status == "success"
                
                # Verify the fields were actually updated
                get_response = requests.get(
                    f"{BACKEND_URL}/invoices",
                    params={"user_id": BUSINESS_USER_ID},
                    timeout=30
                )
                
                fields_updated = False
                current_expense_category = None
                current_deductibility = None
                if get_response.status_code == 200:
                    invoices = get_response.json().get("invoices", [])
                    for invoice in invoices:
                        if invoice.get("id") == created_invoice_id:
                            current_expense_category = invoice.get("expense_category")
                            current_deductibility = invoice.get("deductibility")
                            fields_updated = (current_expense_category == "FUEL" and current_deductibility == "PARTIAL")
                            break
                
                results.add_result(
                    "ACCOUNTANT - Can update expense_category and deductibility", 
                    update_successful and fields_updated, 
                    f"OK: {ok_status}, Status: {status}, Fields updated: {fields_updated}, Current expense_category: {current_expense_category}, Current deductibility: {current_deductibility}"
                )
            else:
                results.add_result(
                    "ACCOUNTANT - Can update expense_category and deductibility", 
                    False, 
                    f"HTTP {response.status_code}: {response.text}",
                    response.text
                )
                
        except Exception as e:
            results.add_result("ACCOUNTANT - Can update expense_category and deductibility", False, f"Exception: {str(e)}")
    else:
        results.add_result("ACCOUNTANT - Can update expense_category and deductibility", False, "No invoice ID available")
    
    return results.summary()

def main():
    """Run PRO Invoice Form tests"""
    print("🧾 PRO INVOICE FORM TESTING WITH COUNTRY-SPECIFIC VALIDATION")
    print("=" * 80)
    
    # Run the comprehensive test
    passed = test_pro_invoice_form()
    
    # Final summary
    print("\n" + "=" * 80)
    if passed:
        print("🎉 ALL PRO INVOICE FORM TESTS PASSED!")
        print("✅ Country-specific validation and PRO fields working correctly")
        print("✅ Success Criteria Met:")
        print("  1. ✅ Country-specific VAT rates and defaults work")
        print("  2. ✅ Business ID validation returns warnings (not errors)")
        print("  3. ✅ All PRO fields saved correctly")
        print("  4. ✅ VAT auto-calculated: net_amount * vat_rate")
        print("  5. ✅ total_with_vat auto-calculated")
        print("  6. ✅ notes_internal protected from ACCOUNTANT")
        print("  7. ✅ Expense category and deductibility editable by ACCOUNTANT")
    else:
        print("❌ PRO INVOICE FORM TESTS FAILED")
        print("🚨 Country-specific validation or PRO fields have issues")
    print("=" * 80)
    
    return passed

if __name__ == "__main__":
    main()