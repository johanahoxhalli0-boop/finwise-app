import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Default demo user ID (in real app, this would come from auth)
const DEMO_USER_ID = 'demo-user-123';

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

  // Check if a specific feature is accessible
  const hasFeatureAccess = (featureLocked) => {
    if (!featureLocked) return true;
    return trialStatus.has_full_access;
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

  const value = {
    trialStatus,
    loading,
    error,
    startTrial,
    activatePlan,
    cancelSubscription,
    fetchTrialStatus,
    hasFeatureAccess,
    getTrialEndDateFormatted,
    isTrialExpired: trialStatus.status === 'expired' && trialStatus.is_trial_used,
    isTrialActive: trialStatus.is_trial_active,
    hasFullAccess: trialStatus.has_full_access,
    daysRemaining: trialStatus.days_remaining,
    currentPlan: trialStatus.plan_id,
  };

  return (
    <TrialContext.Provider value={value}>
      {children}
    </TrialContext.Provider>
  );
};

export default TrialContext;
