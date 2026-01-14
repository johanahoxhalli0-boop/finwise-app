import { useState, useEffect, useCallback } from 'react';
import axios from 'axios';

const API = process.env.REACT_APP_BACKEND_URL;

/**
 * Custom hook for fetching and managing user data
 * Extracts user-related logic from DashboardPage
 */
export function useUserData(userId) {
  const [currentUser, setCurrentUser] = useState(null);
  const [userRole, setUserRole] = useState('business');
  const [userPermissions, setUserPermissions] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchUserData = useCallback(async () => {
    if (!userId) return;
    
    setLoading(true);
    setError(null);
    
    try {
      const response = await axios.get(`${API}/api/user`, {
        params: { user_id: userId }
      });
      
      const userData = response.data;
      setCurrentUser(userData);
      setUserRole(userData.role || 'business');
      
      return userData;
    } catch (err) {
      console.error('Error fetching user data:', err);
      setError(err.response?.data?.detail || 'Error fetching user data');
      return null;
    } finally {
      setLoading(false);
    }
  }, [userId]);

  const fetchUserPermissions = useCallback(async () => {
    if (!userId) return;
    
    try {
      const response = await axios.get(`${API}/api/user/permissions`, {
        params: { user_id: userId }
      });
      setUserPermissions(response.data);
      return response.data;
    } catch (err) {
      console.error('Error fetching permissions:', err);
      return null;
    }
  }, [userId]);

  useEffect(() => {
    fetchUserData();
    fetchUserPermissions();
  }, [fetchUserData, fetchUserPermissions]);

  const isAccountant = userRole === 'accountant' || userRole === 'kontabilist_pro';
  const isAdmin = userRole === 'admin';
  const isInternal = currentUser?.is_internal === true;

  return {
    currentUser,
    userRole,
    userPermissions,
    loading,
    error,
    isAccountant,
    isAdmin,
    isInternal,
    refetch: fetchUserData,
    refetchPermissions: fetchUserPermissions,
  };
}

/**
 * Custom hook for fetching invoices
 * Extracts invoice-fetching logic from DashboardPage
 */
export function useInvoices(userId, businessId) {
  const [invoices, setInvoices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [stats, setStats] = useState({
    total: 0,
    totalAmount: 0,
    totalTvsh: 0,
    byStatus: {}
  });

  const fetchInvoices = useCallback(async (filters = {}) => {
    if (!userId) return;
    
    setLoading(true);
    setError(null);
    
    try {
      const params = { user_id: userId, ...filters };
      if (businessId) {
        params.business_id = businessId;
      }
      
      const response = await axios.get(`${API}/api/invoices`, { params });
      const data = response.data.invoices || [];
      
      setInvoices(data);
      
      // Calculate stats
      const totalAmount = data.reduce((sum, inv) => sum + (inv.amount || 0), 0);
      const totalTvsh = data.reduce((sum, inv) => sum + (inv.tvsh || 0), 0);
      const byStatus = data.reduce((acc, inv) => {
        const status = inv.status || 'pending';
        acc[status] = (acc[status] || 0) + 1;
        return acc;
      }, {});
      
      setStats({
        total: data.length,
        totalAmount,
        totalTvsh,
        byStatus
      });
      
      return data;
    } catch (err) {
      console.error('Error fetching invoices:', err);
      setError(err.response?.data?.detail || 'Error fetching invoices');
      return [];
    } finally {
      setLoading(false);
    }
  }, [userId, businessId]);

  useEffect(() => {
    fetchInvoices();
  }, [fetchInvoices]);

  return {
    invoices,
    stats,
    loading,
    error,
    refetch: fetchInvoices,
    setInvoices,
  };
}

/**
 * Custom hook for managing businesses (for accountants)
 * Extracts business management logic from DashboardPage
 */
export function useBusinesses(userId, userRole) {
  const [businesses, setBusinesses] = useState([]);
  const [selectedBusinessId, setSelectedBusinessId] = useState(null);
  const [currentBusinessInfo, setCurrentBusinessInfo] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const isAccountant = userRole === 'accountant' || userRole === 'kontabilist_pro';

  const fetchBusinesses = useCallback(async () => {
    if (!userId || !isAccountant) return;
    
    setLoading(true);
    setError(null);
    
    try {
      const response = await axios.get(`${API}/api/accountant/businesses`, {
        params: { user_id: userId }
      });
      
      const data = response.data.businesses || [];
      setBusinesses(data);
      
      // Auto-select first business if none selected
      if (data.length > 0 && !selectedBusinessId) {
        const firstBiz = data[0];
        setSelectedBusinessId(firstBiz.id);
        setCurrentBusinessInfo(firstBiz);
      }
      
      return data;
    } catch (err) {
      console.error('Error fetching businesses:', err);
      setError(err.response?.data?.detail || 'Error fetching businesses');
      return [];
    } finally {
      setLoading(false);
    }
  }, [userId, isAccountant, selectedBusinessId]);

  const selectBusiness = useCallback((businessId) => {
    setSelectedBusinessId(businessId);
    const bizInfo = businesses.find(b => b.id === businessId);
    setCurrentBusinessInfo(bizInfo || null);
  }, [businesses]);

  useEffect(() => {
    if (isAccountant) {
      fetchBusinesses();
    }
  }, [fetchBusinesses, isAccountant]);

  return {
    businesses,
    selectedBusinessId,
    currentBusinessInfo,
    loading,
    error,
    selectBusiness,
    refetch: fetchBusinesses,
  };
}

/**
 * Custom hook for feature access control
 * Extracts permission checking logic from DashboardPage
 */
export function useFeatureAccess(userPermissions, userRole, isInternal) {
  const canAccessFeature = useCallback((featureName) => {
    // Internal users bypass all restrictions
    if (isInternal) return true;
    
    // Admin always has access
    if (userRole === 'admin') return true;
    
    // Check permissions
    if (!userPermissions) return false;
    
    const features = userPermissions.features || {};
    return features[featureName]?.enabled === true;
  }, [userPermissions, userRole, isInternal]);

  const getFeatureLimit = useCallback((featureName) => {
    if (isInternal) return Infinity;
    
    if (!userPermissions) return 0;
    
    const features = userPermissions.features || {};
    return features[featureName]?.limit || 0;
  }, [userPermissions, isInternal]);

  return {
    canAccessFeature,
    getFeatureLimit,
  };
}

export default {
  useUserData,
  useInvoices,
  useBusinesses,
  useFeatureAccess,
};
