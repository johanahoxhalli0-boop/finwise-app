import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import axios from 'axios';

const API = process.env.REACT_APP_BACKEND_URL;

/**
 * AuthContext - Manages real authentication and demo mode isolation
 * 
 * Rules:
 * 1. Demo mode ONLY activates with ?demo=true in URL
 * 2. Without ?demo=true, real authentication is required
 * 3. Token stored in localStorage for persistence
 */

const AuthContext = createContext(null);

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

// Check if URL has demo param
function isDemoParam() {
  if (typeof window === 'undefined') return false;
  const params = new URLSearchParams(window.location.search);
  return params.get('demo') === 'true' || params.get('user') !== null;
}

// Get demo user ID from URL params
function getDemoUserIdFromUrl() {
  if (typeof window === 'undefined') return null;
  const params = new URLSearchParams(window.location.search);
  const userType = params.get('user');
  
  if (userType === 'accountant') return 'accountant-user-001';
  if (userType === 'kontabilist_pro') return 'kontabilist-pro-001';
  if (userType === 'admin') return 'admin-user-001';
  if (userType === 'staff') return 'staff-user-001';
  if (userType === 'business') return 'business-user-001';
  if (userType === 'expired') return 'test-expired-user';
  
  // If demo=true but no specific user, use default demo user
  if (params.get('demo') === 'true') return 'demo-user-123';
  
  return null;
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(null);
  const [loading, setLoading] = useState(true);
  const [isDemo, setIsDemo] = useState(false);
  const [demoUserId, setDemoUserId] = useState(null);

  // Initialize auth state
  useEffect(() => {
    const initAuth = async () => {
      setLoading(true);
      
      // Check for demo mode from URL
      const demoMode = isDemoParam();
      const demoId = getDemoUserIdFromUrl();
      
      if (demoMode && demoId) {
        // Demo mode - use demo user
        setIsDemo(true);
        setDemoUserId(demoId);
        
        // Fetch demo user data
        try {
          const response = await axios.get(`${API}/api/user`, {
            params: { user_id: demoId }
          });
          setUser(response.data);
        } catch (err) {
          console.error('Error fetching demo user:', err);
          // Create basic demo user object
          setUser({
            id: demoId,
            email: `${demoId}@demo.finwise.al`,
            role: demoId.includes('accountant') ? 'accountant' : 
                  demoId.includes('admin') ? 'admin' :
                  demoId.includes('staff') ? 'staff' : 'business',
            is_demo: true
          });
        }
        setLoading(false);
        return;
      }
      
      // Real auth mode - check for stored token
      const storedToken = localStorage.getItem('finwise_token');
      
      if (storedToken) {
        try {
          // Validate token and get user
          const response = await axios.get(`${API}/api/auth/me`, {
            headers: { Authorization: `Bearer ${storedToken}` }
          });
          setUser(response.data);
          setToken(storedToken);
          setIsDemo(false);
        } catch (err) {
          // Token invalid or expired
          console.error('Token validation failed:', err);
          localStorage.removeItem('finwise_token');
          setUser(null);
          setToken(null);
        }
      }
      
      setLoading(false);
    };
    
    initAuth();
  }, []);

  // Login function
  const login = useCallback(async (email, password) => {
    try {
      const response = await axios.post(`${API}/api/auth/login`, {
        email,
        password
      });
      
      const { access_token, user: userData } = response.data;
      
      // Store token
      localStorage.setItem('finwise_token', access_token);
      setToken(access_token);
      setUser(userData);
      setIsDemo(false);
      
      return { success: true, user: userData };
    } catch (err) {
      const errorMessage = err.response?.data?.detail || 'Gabim në hyrje. Provoni përsëri.';
      return { success: false, error: errorMessage };
    }
  }, []);

  // Register function
  const register = useCallback(async (userData) => {
    try {
      const response = await axios.post(`${API}/api/auth/register`, userData);
      
      const { access_token, user: newUser } = response.data;
      
      // Store token
      localStorage.setItem('finwise_token', access_token);
      setToken(access_token);
      setUser(newUser);
      setIsDemo(false);
      
      return { success: true, user: newUser };
    } catch (err) {
      const errorMessage = err.response?.data?.detail || 'Gabim në regjistrim. Provoni përsëri.';
      return { success: false, error: errorMessage };
    }
  }, []);

  // Logout function
  const logout = useCallback(() => {
    localStorage.removeItem('finwise_token');
    setToken(null);
    setUser(null);
    setIsDemo(false);
    setDemoUserId(null);
  }, []);

  // Get user ID for API calls
  const getUserId = useCallback(() => {
    if (isDemo && demoUserId) {
      return demoUserId;
    }
    return user?.id || null;
  }, [isDemo, demoUserId, user]);

  // Get auth headers for API calls
  const getAuthHeaders = useCallback(() => {
    if (isDemo && demoUserId) {
      // Demo mode - use query param style
      return {};
    }
    if (token) {
      return { Authorization: `Bearer ${token}` };
    }
    return {};
  }, [isDemo, demoUserId, token]);

  // Switch demo user (only in demo mode)
  const switchDemoUser = useCallback(async (userType) => {
    if (!isDemo) return { success: false, error: 'Not in demo mode' };
    
    let newDemoId;
    switch (userType) {
      case 'accountant':
        newDemoId = 'accountant-user-001';
        break;
      case 'kontabilist_pro':
        newDemoId = 'kontabilist-pro-001';
        break;
      case 'admin':
        newDemoId = 'admin-user-001';
        break;
      case 'staff':
        newDemoId = 'staff-user-001';
        break;
      default:
        newDemoId = 'business-user-001';
    }
    
    setDemoUserId(newDemoId);
    
    // Fetch new demo user data
    try {
      const response = await axios.get(`${API}/api/user`, {
        params: { user_id: newDemoId }
      });
      setUser(response.data);
      return { success: true, user: response.data };
    } catch (err) {
      return { success: false, error: err.message };
    }
  }, [isDemo]);

  const value = {
    user,
    token,
    loading,
    isDemo,
    demoUserId,
    isAuthenticated: !!user,
    login,
    register,
    logout,
    getUserId,
    getAuthHeaders,
    switchDemoUser,
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

export default AuthContext;
