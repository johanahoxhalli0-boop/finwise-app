# Test Plan: Kontabilist PRO Pricing Page Updates

## Test Objective
Verify the new pricing page UI clearly explains the Kontabilist PRO model as an "Accounting Office" level upgrade, not an individual plan.

## Test Cases

### 1. Pricing Page - Plan Cards Display
**URL**: `/pricing`
**Expected**:
- ✅ Biznes card shows "Për pronarë biznesi" subtitle
- ✅ Kontabilist card shows "Për kontabilistë individualë" subtitle  
- ✅ Kontabilist PRO card shows "Për zyra kontabiliteti" subtitle
- ✅ Kontabilist PRO shows highlighted features in violet color
- ✅ Kontabilist PRO shows "E RËNDËSISHME" clarifications section

### 2. Pricing Page - Plan Comparison Section
**Expected**:
- ✅ "Cili plan është për mua?" section is visible
- ✅ Three explanation cards for Biznes, Kontabilist, Kontabilist PRO
- ✅ Kontabilist PRO card explains it's for "zyra kontabiliteti me staf"
- ✅ Clarification text: "Kontabilistët e zyrës vazhdojnë të punojnë normalisht"

### 3. Pricing Page - FAQ Section
**Expected**:
- ✅ FAQ "Cila është diferenca mes Kontabilist dhe Kontabilist PRO?" is present
- ✅ FAQ explains PRO is for offices with multiple workers
- ✅ FAQ shows note: "PRO paguhet nga zyra, kontabilistët punojnë brenda kësaj zyre"
- ✅ FAQ "Si funksionon plani FALAS për kontabilistët?" is present

### 4. Dashboard Functionality (Regression)
**Expected**:
- ✅ Accountant dashboard loads correctly at `/dashboard?user=accountant`
- ✅ Business dashboard loads correctly at `/dashboard?user=business`
- ✅ No breaking changes to existing functionality

## Test Status
**Status**: READY FOR TESTING
**Last Updated**: 2026-01-07
