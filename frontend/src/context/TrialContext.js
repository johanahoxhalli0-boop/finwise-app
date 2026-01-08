import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Default demo user ID (in real app, this would come from auth)
const DEMO_USER_ID = 'demo-user-123';

// Plan hierarchy (higher index = more features)
const PLAN_HIERARCHY = {
  free: 0,
  fillestar: 1,
  biznes: 2,
  business: 2,  // New plan name
  kontabilist: 3,
  accountant: 3,  // New plan name
  kontabilist_pro: 4,  // New Kontabilist PRO plan
  BUSINESS: 2,    // Uppercase version
  ACCOUNTANT: 3,  // Uppercase version
  KONTABILIST_PRO: 4,  // Uppercase version
};

// Feature definitions with required plan
export const FEATURES = {
  // Fillestar features (available to all paid plans)
  INVOICE_OCR: {
    id: 'invoice_ocr',
    name: 'Skanim OCR Faturash',
    requiredPlan: 'business',
    description: 'Skanoni faturat me teknologji OCR',
  },
  
  // Business features
  DOWNLOAD_EXCEL: {
    id: 'download_excel',
    name: 'Shkarko Excel',
    requiredPlan: 'business',
    description: 'Shkarko Excel-in për përdorim personal/arkivim',
  },
  SEND_EXCEL_TO_ACCOUNTANT: {
    id: 'send_excel_to_accountant',
    name: 'Dërgo te Kontabilisti',
    requiredPlan: 'business',
    description: 'Dërgo Excel-in te kontabilisti brenda app-it',
  },
  ADVANCED_REPORTS: {
    id: 'advanced_reports',
    name: 'Raporte të Avancuara',
    requiredPlan: 'business',
    description: 'Analiza dhe raporte vizuale për performancën e biznesit',
  },
  
  // Kontabilist PRO-only features
  API_ACCESS: {
    id: 'api_access',
    name: 'API Akses',
    requiredPlan: 'kontabilist_pro',  // Now requires Kontabilist PRO plan
    description: 'Lidhje teknike për integrim direkt me sisteme të jashtme (ERP, programe kontabiliteti ose sisteme financiare). Vetëm për planin Kontabilist PRO.',
  },
  
  // Kontabilist/Accountant features
  MULTI_BUSINESS: {
    id: 'multi_business',
    name: 'Multi-Biznes',
    requiredPlan: 'kontabilist_pro',  // Now requires Kontabilist PRO plan
    description: 'Menaxhoni shumë biznese në një llogari',
  },
  PRIORITY_SUPPORT: {
    id: 'priority_support',
    name: 'Suport Prioritar 24/7',
    requiredPlan: 'accountant',
    description: 'Suport i dedikuar me prioritet',
  },
  ACCOUNTING_INTEGRATION: {
    id: 'accounting_integration',
    name: 'Integrimi me Kontabilitet',
    requiredPlan: 'accountant',
    description: 'Integrim direkt me softuerin e kontabilitetit',
  },
};

// Get plan display name
export const getPlanDisplayName = (planId) => {
  const id = planId?.toLowerCase();
  switch (id) {
    case 'fillestar': return 'Fillestar';
    case 'biznes':
    case 'business': return 'Biznes';
    case 'kontabilist':
    case 'accountant': return 'Kontabilist';
    case 'kontabilist_pro': return 'Kontabilist PRO';
    default: return planId;
  }
};

// Get plan price
export const getPlanPrice = (planId, yearly = false) => {
  const prices = {
    fillestar: { monthly: 15, yearly: 150 },
    biznes: { monthly: 19.99, yearly: 199.90 },
    business: { monthly: 19.99, yearly: 199.90 },
    kontabilist: { monthly: 49, yearly: 490 },
    accountant: { monthly: 49, yearly: 490 },
    kontabilist_pro: { monthly: 99, yearly: 990 },
  };
  const plan = prices[planId?.toLowerCase()] || { monthly: 0, yearly: 0 };
  return yearly ? plan.yearly : plan.monthly;
};

const TrialContext = createContext(null);

export const useTrialContext = () => {
  const context = useContext(TrialContext);
  if (!context) {
    throw new Error('useTrialContext must be used within a TrialProvider');
  }
  return context;
};

export const TrialProvider = ({ children }) => {
  const [trialStatus, setTrialStatus] = useState({
    user_id: DEMO_USER_ID,
    plan_id: 'free',
    status: 'expired',
    is_trial_active: false,
    trial_start_date: null,
    trial_end_date: null,
    days_remaining: 0,
    has_full_access: false,
    is_trial_used: false,
    stripe_customer_id: null,
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Fetch current trial status
  const fetchTrialStatus = useCallback(async (userId = DEMO_USER_ID) => {
    try {
      setLoading(true);
      const response = await axios.get(`${API}/trial/status/${userId}`);
      setTrialStatus(response.data);
      setError(null);
    } catch (err) {
      console.error('Error fetching trial status:', err);
      setError(err.response?.data?.detail || 'Gabim në marrjen e statusit');
    } finally {
      setLoading(false);
    }
  }, []);

  // Start a trial for a plan
  const startTrial = async (planId, userId = DEMO_USER_ID) => {
    try {
      setLoading(true);
      const response = await axios.post(`${API}/trial/start`, {
        user_id: userId,
        plan_id: planId,
      });
      setTrialStatus(response.data);
      setError(null);
      return { success: true, data: response.data };
    } catch (err) {
      console.error('Error starting trial:', err);
      const errorMessage = err.response?.data?.detail || 'Gabim në fillimin e trial-it';
      setError(errorMessage);
      return { success: false, error: errorMessage };
    } finally {
      setLoading(false);
    }
  };

  // Activate a paid subscription
  const activatePlan = async (planId, billingCycle = 'monthly', userId = DEMO_USER_ID) => {
    try {
      setLoading(true);
      const response = await axios.post(`${API}/subscription/activate`, {
        user_id: userId,
        plan_id: planId,
        billing_cycle: billingCycle,
      });
      setTrialStatus(response.data);
      setError(null);
      return { success: true, data: response.data };
    } catch (err) {
      console.error('Error activating plan:', err);
      const errorMessage = err.response?.data?.detail || 'Gabim në aktivizimin e planit';
      setError(errorMessage);
      return { success: false, error: errorMessage };
    } finally {
      setLoading(false);
    }
  };

  // Cancel/reset subscription (for testing)
  const cancelSubscription = async (userId = DEMO_USER_ID) => {
    try {
      setLoading(true);
      await axios.delete(`${API}/subscription/${userId}`);
      setTrialStatus({
        user_id: userId,
        plan_id: 'free',
        status: 'expired',
        is_trial_active: false,
        trial_start_date: null,
        trial_end_date: null,
        days_remaining: 0,
        has_full_access: false,
        is_trial_used: false,
      });
      setError(null);
      return { success: true };
    } catch (err) {
      console.error('Error cancelling subscription:', err);
      return { success: false, error: err.response?.data?.detail };
    } finally {
      setLoading(false);
    }
  };

  // Check if user has access to a specific feature based on their plan
  const canAccessFeature = (feature) => {
    // If no trial/subscription is active, no access to paid features
    if (!trialStatus.has_full_access) {
      return false;
    }
    
    // Normalize plan_id to lowercase for comparison
    const planId = (trialStatus.plan_id || '').toLowerCase();
    const currentPlanLevel = PLAN_HIERARCHY[planId] || PLAN_HIERARCHY[trialStatus.plan_id] || 0;
    const requiredPlanLevel = PLAN_HIERARCHY[feature.requiredPlan] || 0;
    
    return currentPlanLevel >= requiredPlanLevel;
  };

  // Check if a feature is locked for the current plan
  const isFeatureLocked = (feature) => {
    return !canAccessFeature(feature);
  };

  // Get the minimum plan required for a feature
  const getRequiredPlanForFeature = (feature) => {
    return feature.requiredPlan;
  };

  // Get all features available for a specific plan
  const getFeaturesForPlan = (planId) => {
    const normalizedPlanId = (planId || '').toLowerCase();
    const planLevel = PLAN_HIERARCHY[normalizedPlanId] || PLAN_HIERARCHY[planId] || 0;
    return Object.values(FEATURES).filter(feature => {
      const featureLevel = PLAN_HIERARCHY[feature.requiredPlan] || 0;
      return featureLevel <= planLevel;
    });
  };

  // Get all locked features for current plan
  const getLockedFeatures = () => {
    return Object.values(FEATURES).filter(feature => isFeatureLocked(feature));
  };

  // Format trial end date for display
  const getTrialEndDateFormatted = () => {
    if (!trialStatus.trial_end_date) return null;
    const date = new Date(trialStatus.trial_end_date);
    return date.toLocaleDateString('sq-AL', {
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    });
  };

  // Initial fetch on mount
  useEffect(() => {
    fetchTrialStatus();
  }, [fetchTrialStatus]);

  // Check if subscription is in an active paid state (not trial)
  const isActivePaidSubscription = ['active', 'past_due'].includes(trialStatus.status);
  
  const value = {
    trialStatus,
    loading,
    error,
    startTrial,
    activatePlan,
    cancelSubscription,
    fetchTrialStatus,
    getTrialEndDateFormatted,
    // Plan-based access
    canAccessFeature,
    isFeatureLocked,
    getRequiredPlanForFeature,
    getFeaturesForPlan,
    getLockedFeatures,
    // Convenience getters
    // Trial is only expired if status is 'expired', trial was used, AND user is NOT in active/past_due state
    isTrialExpired: trialStatus.status === 'expired' && trialStatus.is_trial_used && !isActivePaidSubscription,
    isTrialActive: trialStatus.is_trial_active,
    hasFullAccess: trialStatus.has_full_access,
    daysRemaining: trialStatus.days_remaining,
    currentPlan: trialStatus.plan_id,
    currentPlanLevel: PLAN_HIERARCHY[trialStatus.plan_id] || 0,
    isActivePaidSubscription,
  };

  return (
    <TrialContext.Provider value={value}>
      {children}
    </TrialContext.Provider>
  );
};

export default TrialContext;
