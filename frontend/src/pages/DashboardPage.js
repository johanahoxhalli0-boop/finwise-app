import React, { useState, useEffect, useCallback } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { useToast } from '@/hooks/use-toast';
import { Toaster } from '@/components/ui/toaster';
import { 
  Receipt, FileSpreadsheet, Send, Download, Building2, 
  BarChart3, Code, Lock, Sparkles, Upload, CheckCircle2,
  Clock, AlertTriangle, CreditCard, Settings, ExternalLink, Loader2, Plug, Mail, User, Users,
  Eye, Edit3, Save, X, Calendar, MessageSquare, ChevronRight, Shield, TrendingUp, PieChart, Plus, Calculator, History, UserCircle, LogOut
} from 'lucide-react';
import { useTrialContext, FEATURES, getPlanDisplayName } from '@/context/TrialContext';
import { useAuth } from '@/context/AuthContext';
import FeatureGate, { useFeatureAccess } from '@/components/FeatureGate';
import TrialBanner from '@/components/TrialBanner';
import AccountantStatusBanner from '@/components/AccountantStatusBanner';
import TrialExpiredModal from '@/components/TrialExpiredModal';
import TrialExpiredBlocker from '@/components/TrialExpiredBlocker';
import SendExcelModal from '@/components/SendExcelModal';
import NotificationBell from '@/components/NotificationBell';
import DemoSwitcher from '@/components/DemoSwitcher';
import NIPTManagementModal from '@/components/NIPTManagementModal';
import WorkHandoffPanel from '@/components/WorkHandoffPanel';
import ProInvoiceForm from '@/components/ProInvoiceForm';
import StaffWorkDrawer from '@/components/StaffWorkDrawer';
import AsyncExportButton from '@/components/AsyncExportButton';
import BusinessInviteManager from '@/components/BusinessInviteManager';
import { useNotifications } from '@/context/NotificationContext';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Feature button with lock state - moved outside component to avoid recreation on every render
const FeatureButton = ({ feature, icon: Icon, children, onClick, variant = 'outline', loading = false, className = '', hidden = false, canAccessFeature, ...props }) => {
  if (hidden) return null;
  
  const hasAccess = canAccessFeature ? canAccessFeature(feature) : true;
  const tooltipText = `🔒 E disponueshme vetëm në planin ${getPlanDisplayName(feature.requiredPlan)}`;

  return (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            variant={variant}
            onClick={onClick}
            disabled={loading}
            className={`relative w-full justify-start ${!hasAccess ? 'opacity-70' : ''} ${className}`}
            data-testid={`feature-btn-${feature.id}`}
            {...props}
          >
            {loading ? (
              <Loader2 className="w-4 h-4 mr-2 animate-spin" />
            ) : !hasAccess ? (
              <Lock className="w-4 h-4 mr-2 text-amber-500" />
            ) : Icon ? (
              <Icon className="w-4 h-4 mr-2" />
            ) : null}
            {children}
          </Button>
        </TooltipTrigger>
        {!hasAccess && (
          <TooltipContent side="top" className="flex items-center gap-1.5 max-w-xs">
            <Lock className="w-3 h-3 flex-shrink-0" />
            <span>{tooltipText}</span>
          </TooltipContent>
        )}
      </Tooltip>
    </TooltipProvider>
  );
};

const DashboardPage = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { toast } = useToast();
  const { 
    currentPlan, 
    hasFullAccess, 
    isTrialActive, 
    daysRemaining,
    isTrialExpired,
    canAccessFeature,
    trialStatus
  } = useTrialContext();
  const { checkAccess, FeatureModal } = useFeatureAccess();
  const { createExcelExport } = useNotifications();
  const { user: authUser, isDemo, getUserId, logout } = useAuth();
  const [showExpiredModal, setShowExpiredModal] = useState(false);
  const [showExpiredBlocker, setShowExpiredBlocker] = useState(false);
  const [showSendExcelModal, setShowSendExcelModal] = useState(false);
  const [showApiModal, setShowApiModal] = useState(false);
  const [showDownloadModal, setShowDownloadModal] = useState(false);
  const [portalLoading, setPortalLoading] = useState(false);
  const [sendLoading, setSendLoading] = useState(false);
  const [downloadLoading, setDownloadLoading] = useState(false);
  
  // User and role state - now uses AuthContext
  const userType = searchParams.get('user');
  
  // Determine CURRENT_USER_ID based on auth state
  const CURRENT_USER_ID = (() => {
    // If in demo mode with URL param, use demo user
    if (isDemo || searchParams.get('demo') === 'true' || userType) {
      if (userType === 'accountant') return 'accountant-user-001';
      if (userType === 'kontabilist_pro') return 'kontabilist-pro-001';
      if (userType === 'staff') return 'staff-user-001';
      if (userType === 'expired') return 'test-expired-user';
      if (userType === 'business') return 'business-user-001';
      return 'demo-user-123';
    }
    // Otherwise use real auth user
    return authUser?.id || getUserId() || null;
  })();
  
  const [currentUser, setCurrentUser] = useState(null);
  const [userRole, setUserRole] = useState('business');
  const [isInternalUser, setIsInternalUser] = useState(false); // Internal users bypass demo/trial
  const isAccountant = userRole === 'accountant';
  const isKontabilistPro = userRole === 'kontabilist_pro';
  const isAccountantOrPro = isAccountant || isKontabilistPro;
  const isStaff = userType === 'staff';
  
  // Check if user is in demo mode
  const isDemoMode = isDemo || searchParams.get('demo') === 'true' || userType !== null;
  
  // STAFF: Rejected work items state
  const [rejectedWorkItems, setRejectedWorkItems] = useState([]);
  const [rejectedWorkLoading, setRejectedWorkLoading] = useState(false);
  const [selectedRejectedItem, setSelectedRejectedItem] = useState(null);
  const [rejectedItemModalOpen, setRejectedItemModalOpen] = useState(false);
  const [resubmitLoading, setResubmitLoading] = useState(false);
  
  // Subscription state for trial expiration
  const [subscription, setSubscription] = useState(null);
  
  // Invoices from MongoDB
  const [invoices, setInvoices] = useState([]);
  const [invoicesLoading, setInvoicesLoading] = useState(true);
  const [invoiceStats, setInvoiceStats] = useState({ total: 0, approved: 0, pending: 0, problems: 0, total_amount: 0 });
  const [statusFilter, setStatusFilter] = useState('all'); // 'all', 'problematike', 'aprovuara', 'ne_pritje'
  
  // Invoice Upload state
  const [uploadLoading, setUploadLoading] = useState(false);
  
  // Excel preview data
  const [excelPreview, setExcelPreview] = useState(null);

  // Invoice Details Modal state
  const [selectedInvoice, setSelectedInvoice] = useState(null);
  const [invoiceModalOpen, setInvoiceModalOpen] = useState(false);
  const [editMode, setEditMode] = useState(false);
  const [editForm, setEditForm] = useState({});
  const [saveLoading, setSaveLoading] = useState(false);
  
  // Invoice Audit Log state (Historia tab)
  const [invoiceAuditLogs, setInvoiceAuditLogs] = useState([]);
  const [auditLogsLoading, setAuditLogsLoading] = useState(false);
  const [invoiceModalTab, setInvoiceModalTab] = useState('details');

  // PRO Invoice Form state
  const [proInvoiceFormOpen, setProInvoiceFormOpen] = useState(false);
  const [editingInvoice, setEditingInvoice] = useState(null);

  // NIPT Management Modal state
  const [showNIPTModal, setShowNIPTModal] = useState(false);
  const [eligibilityData, setEligibilityData] = useState(null);

  // Business selector state for accountants
  const [selectedBusinessId, setSelectedBusinessId] = useState(null);
  const [availableBusinesses, setAvailableBusinesses] = useState([]);
  const [currentBusinessInfo, setCurrentBusinessInfo] = useState(null);

  // Accountant "Bizneset e mia" state
  const [myBusinesses, setMyBusinesses] = useState([]);
  const [myBusinessesLoading, setMyBusinessesLoading] = useState(false);
  const [businessSearch, setBusinessSearch] = useState('');
  const [showMyBusinessesPanel, setShowMyBusinessesPanel] = useState(false);
  
  // Business Stats and Progress Tier
  const [businessStats, setBusinessStats] = useState(null);
  
  // Add Business Modal state
  const [showAddBusinessModal, setShowAddBusinessModal] = useState(false);
  const [addBusinessForm, setAddBusinessForm] = useState({
    businessName: '',
    country: '',
    businessIdentifier: '',
    email: ''
  });
  const [addBusinessLoading, setAddBusinessLoading] = useState(false);

  // User permissions state
  const [userPermissions, setUserPermissions] = useState(null);
  
  // Kontabilist PRO cross-company report state
  const [crossCompanyReport, setCrossCompanyReport] = useState(null);
  const [showCrossCompanyModal, setShowCrossCompanyModal] = useState(false);

  // Kontabilist PRO Staff Management state
  const [firmStaff, setFirmStaff] = useState([]);
  const [firmStaffLoading, setFirmStaffLoading] = useState(false);
  const [selectedStaffId, setSelectedStaffId] = useState(null);
  const [staffWorkItems, setStaffWorkItems] = useState([]);
  const [staffWorkItemsLoading, setStaffWorkItemsLoading] = useState(false);
  const [staffDrawerOpen, setStaffDrawerOpen] = useState(false);
  
  // Aktiviteti i Zyrës state (for PRO)
  const [firmActivityItems, setFirmActivityItems] = useState([]);
  const [selectedActivityItem, setSelectedActivityItem] = useState(null);
  const [activityDrawerOpen, setActivityDrawerOpen] = useState(false);

  // Staff Invite Modal state
  const [staffInviteModalOpen, setStaffInviteModalOpen] = useState(false);
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteName, setInviteName] = useState('');
  const [inviteLoading, setInviteLoading] = useState(false);

  // Fetch current user info
  const fetchUserInfo = useCallback(async () => {
    try {
      const response = await axios.get(`${API}/users/me`, {
        params: { user_id: CURRENT_USER_ID }
      });
      setCurrentUser(response.data);
      setUserRole(response.data.role || 'business');
      
      // Fetch access level to check if internal user
      const accessResponse = await axios.get(`${API}/user/access-level`, {
        params: { user_id: CURRENT_USER_ID }
      });
      if (accessResponse.data.ok) {
        setIsInternalUser(accessResponse.data.access?.is_internal || false);
      }
    } catch (err) {
      console.error('Error fetching user:', err);
    }
  }, [CURRENT_USER_ID]);

  // Fetch user permissions
  const fetchPermissions = useCallback(async () => {
    try {
      const response = await axios.get(`${API}/user/permissions`, {
        params: { user_id: CURRENT_USER_ID }
      });
      setUserPermissions(response.data);
    } catch (err) {
      console.error('Error fetching permissions:', err);
    }
  }, [CURRENT_USER_ID]);

  // Fetch cross-company report for kontabilist_pro users
  const fetchCrossCompanyReport = useCallback(async () => {
    if (!userPermissions?.feature_flags?.can_view_cross_company_reports) return;
    
    try {
      const response = await axios.get(`${API}/kontabilist_pro/cross-company-report`, {
        params: { user_id: CURRENT_USER_ID }
      });
      setCrossCompanyReport(response.data);
    } catch (err) {
      console.error('Error fetching cross-company report:', err);
    }
  }, [CURRENT_USER_ID, userPermissions]);

  // Fetch firm staff members (for PRO users only)
  const fetchFirmStaff = useCallback(async () => {
    if (!isKontabilistPro) return;
    
    setFirmStaffLoading(true);
    try {
      const response = await axios.get(`${API}/firm/members`, {
        params: { user_id: CURRENT_USER_ID }
      });
      setFirmStaff(response.data.members || []);
    } catch (err) {
      console.error('Error fetching firm staff:', err);
      // Don't show error - PRO user might not be in a firm
    } finally {
      setFirmStaffLoading(false);
    }
  }, [CURRENT_USER_ID, isKontabilistPro]);

  // Fetch work items for a specific staff member
  const fetchStaffWorkItems = useCallback(async (staffUserId) => {
    if (!staffUserId) {
      setStaffWorkItems([]);
      return;
    }
    
    setStaffWorkItemsLoading(true);
    try {
      const response = await axios.get(`${API}/firm/work-items/submitted`, {
        params: { 
          user_id: CURRENT_USER_ID,
          assignee_id: staffUserId
        }
      });
      setStaffWorkItems(response.data.work_items || []);
    } catch (err) {
      console.error('Error fetching staff work items:', err);
      setStaffWorkItems([]);
    } finally {
      setStaffWorkItemsLoading(false);
    }
  }, [CURRENT_USER_ID]);

  // Fetch all firm activity items (for PRO "Aktiviteti i Zyrës" section)
  const fetchFirmActivity = useCallback(async () => {
    if (!isKontabilistPro) return;
    
    try {
      const response = await axios.get(`${API}/work-items`, {
        params: { user_id: CURRENT_USER_ID }
      });
      setFirmActivityItems(response.data.work_items || []);
    } catch (err) {
      console.error('Error fetching firm activity:', err);
    }
  }, [CURRENT_USER_ID, isKontabilistPro]);

  // STAFF: Fetch rejected work items
  const fetchRejectedWorkItems = useCallback(async () => {
    if (!isStaff) return;
    
    setRejectedWorkLoading(true);
    try {
      const response = await axios.get(`${API}/work-items`, {
        params: { 
          user_id: CURRENT_USER_ID,
          status: 'REJECTED'
        }
      });
      setRejectedWorkItems(response.data.work_items || []);
    } catch (err) {
      console.error('Error fetching rejected work items:', err);
      setRejectedWorkItems([]);
    } finally {
      setRejectedWorkLoading(false);
    }
  }, [CURRENT_USER_ID, isStaff]);

  // STAFF: Resubmit rejected work item
  const handleResubmitWorkItem = async (workItemId, description) => {
    setResubmitLoading(true);
    try {
      const response = await axios.post(`${API}/firm/work-items/${workItemId}/edit`, {
        description: description || undefined
      }, {
        params: { user_id: CURRENT_USER_ID }
      });

      toast({
        title: "✅ Puna u ridërgua",
        description: response.data.message || "Puna u kthye në 'Për Kontroll'",
      });

      // Close modal and refresh list
      setRejectedItemModalOpen(false);
      setSelectedRejectedItem(null);
      fetchRejectedWorkItems();
    } catch (err) {
      console.error('Error resubmitting work item:', err);
      toast({
        title: "❌ Gabim",
        description: err.response?.data?.detail || "Nuk u arrit të ridërgohet puna",
        variant: "destructive",
      });
    } finally {
      setResubmitLoading(false);
    }
  };

  // Create staff invite
  const handleCreateStaffInvite = async () => {
    if (!inviteEmail.trim()) {
      toast({
        title: "Gabim",
        description: "Ju lutem shkruani email-in e punëtorit",
        variant: "destructive",
      });
      return;
    }

    setInviteLoading(true);
    try {
      const response = await axios.post(`${API}/firm/invites`, {
        email: inviteEmail.trim(),
        name: inviteName.trim() || null,
      }, {
        params: { user_id: CURRENT_USER_ID }
      });

      toast({
        title: "✅ Ftesa u dërgua me sukses",
        description: `Ftesa u dërgua te ${inviteEmail}`,
      });

      // Reset form and close modal
      setInviteEmail('');
      setInviteName('');
      setStaffInviteModalOpen(false);
      
      // Refresh staff list
      fetchFirmStaff();
    } catch (err) {
      toast({
        title: "Gabim",
        description: err.response?.data?.detail || "Nuk u dërgua ftesa",
        variant: "destructive",
      });
    } finally {
      setInviteLoading(false);
    }
  };

  // Export approved work item as Excel
  const handleExportWorkItem = async (workItemId) => {
    try {
      const response = await axios.post(`${API}/firm/work-items/${workItemId}/export`, null, {
        params: { user_id: CURRENT_USER_ID }
      });

      // Trigger download
      if (response.data.download_url) {
        window.open(response.data.download_url, '_blank');
      }

      toast({
        title: "✅ Eksporti u krijua",
        description: "Excel-i po shkarkohet...",
      });
    } catch (err) {
      toast({
        title: "Gabim",
        description: err.response?.data?.detail || "Nuk u krijua eksporti",
        variant: "destructive",
      });
    }
  };

  // Fetch subscription status to check trial expiration
  const fetchSubscription = useCallback(async () => {
    try {
      const response = await axios.get(`${API}/subscription/me`, {
        params: { user_id: CURRENT_USER_ID }
      });
      setSubscription(response.data);
      
      // Show blocker if trial expired
      if (response.data.status === 'expired' && response.data.is_trial_used) {
        setShowExpiredBlocker(true);
      }
    } catch (err) {
      console.error('Error fetching subscription:', err);
    }
  }, [CURRENT_USER_ID]);

  // Fetch invoices from MongoDB with optional filter
  const fetchInvoices = useCallback(async (filter = null) => {
    setInvoicesLoading(true);
    try {
      const params = { user_id: CURRENT_USER_ID };
      if (filter && filter !== 'all') {
        params.status_filter = filter;
      }
      const response = await axios.get(`${API}/invoices`, { params });
      setInvoices(response.data.invoices || []);
      // Note: userRole is set from /api/users/me (source of truth), not from this endpoint
      if (response.data.stats) {
        setInvoiceStats(response.data.stats);
      }
    } catch (err) {
      console.error('Error fetching invoices:', err);
      toast({
        title: "Gabim",
        description: "Nuk u ngarkuan faturat",
        variant: "destructive",
      });
    } finally {
      setInvoicesLoading(false);
    }
  }, [CURRENT_USER_ID, toast]);

  // Fetch Excel preview data
  const fetchExcelPreview = useCallback(async (businessId = null) => {
    try {
      const params = { user_id: CURRENT_USER_ID };
      if (businessId) {
        params.business_id = businessId;
      }
      const response = await axios.get(`${API}/excel/preview`, { params });
      setExcelPreview(response.data);
      
      // Set business info for display
      if (response.data.business) {
        setCurrentBusinessInfo(response.data.business);
      }
      
      // Set available businesses for accountant selector
      if (response.data.available_businesses && response.data.available_businesses.length > 0) {
        setAvailableBusinesses(response.data.available_businesses);
        // Set first business as default if not already selected
        if (!selectedBusinessId) {
          setSelectedBusinessId(response.data.business?.id);
        }
      }
    } catch (err) {
      console.error('Error fetching excel preview:', err);
    }
  }, [CURRENT_USER_ID, selectedBusinessId]);

  // Fetch eligibility data for accountants
  const fetchEligibility = useCallback(async () => {
    if (userRole !== 'accountant') return;
    
    try {
      const response = await axios.get(`${API}/accountant/eligibility`, {
        params: { user_id: CURRENT_USER_ID }
      });
      setEligibilityData(response.data);
    } catch (err) {
      console.error('Error fetching eligibility:', err);
    }
  }, [CURRENT_USER_ID, userRole]);

  // Fetch accountant's linked businesses ("Bizneset e mia")
  const fetchMyBusinesses = useCallback(async (searchTerm = '') => {
    if (userRole !== 'accountant') return;
    
    setMyBusinessesLoading(true);
    try {
      const params = { user_id: CURRENT_USER_ID };
      if (searchTerm.trim()) {
        params.search = searchTerm.trim();
      }
      const response = await axios.get(`${API}/accountant/businesses`, { params });
      setMyBusinesses(response.data.businesses || []);
      
      // Store business stats for progress tier
      setBusinessStats({
        verifiedCount: response.data.verified_count || 0,
        pendingCount: response.data.pending_count || 0,
        rejectedCount: response.data.rejected_count || 0,
        totalCount: response.data.total_count || 0,
        progressTier: response.data.progress_tier || null
      });
      
      // Auto-select first business if none selected
      if (!selectedBusinessId && response.data.businesses?.length > 0) {
        const firstBiz = response.data.businesses[0];
        setSelectedBusinessId(firstBiz.id);
        setCurrentBusinessInfo({
          id: firstBiz.id,
          name: firstBiz.name,
          identifier: firstBiz.nipt,
          country: firstBiz.country,
          country_label: firstBiz.country_label
        });
      }
    } catch (err) {
      console.error('Error fetching my businesses:', err);
    } finally {
      setMyBusinessesLoading(false);
    }
  }, [CURRENT_USER_ID, userRole, selectedBusinessId]);

  // Handle business selection from "Bizneset e mia"
  const handleSelectBusiness = useCallback((business) => {
    setSelectedBusinessId(business.id);
    setCurrentBusinessInfo({
      id: business.id,
      name: business.name,
      identifier: business.nipt,
      country: business.country,
      country_label: business.country_label
    });
    // Refresh invoices and excel preview for this business
    fetchInvoices();
    fetchExcelPreview(business.id);
    toast({
      title: "Biznes i zgjedhur",
      description: `Tani po punoni me: ${business.name}`,
    });
  }, [fetchInvoices, fetchExcelPreview, toast]);

  // Handle Add Business Submit
  const handleAddBusiness = useCallback(async () => {
    if (!addBusinessForm.businessName.trim() || !addBusinessForm.country || !addBusinessForm.businessIdentifier.trim()) {
      toast({
        title: "Gabim",
        description: "Plotësoni të gjitha fushat e detyrueshme",
        variant: "destructive"
      });
      return;
    }
    
    setAddBusinessLoading(true);
    try {
      const response = await axios.post(`${API}/accountant/business-invites`, {
        business_name: addBusinessForm.businessName.trim(),
        country: addBusinessForm.country,
        business_identifier: addBusinessForm.businessIdentifier.trim().toUpperCase(),
        email: addBusinessForm.email.trim() || null
      }, {
        params: { user_id: CURRENT_USER_ID }
      });
      
      toast({
        title: "Sukses!",
        description: response.data.message || "Biznesi u shtua me sukses",
      });
      
      // Reset form and close modal
      setAddBusinessForm({ businessName: '', country: '', businessIdentifier: '', email: '' });
      setShowAddBusinessModal(false);
      
      // Refresh businesses list
      fetchMyBusinesses();
      
    } catch (err) {
      console.error('Error adding business:', err);
      toast({
        title: "Gabim",
        description: err.response?.data?.detail || "Nuk u shtua biznesi",
        variant: "destructive"
      });
    } finally {
      setAddBusinessLoading(false);
    }
  }, [addBusinessForm, CURRENT_USER_ID, fetchMyBusinesses, toast]);

  // Initial data fetch
  useEffect(() => {
    fetchUserInfo();
    fetchInvoices();
    fetchExcelPreview();
    fetchSubscription();
    fetchPermissions();
  }, [fetchUserInfo, fetchInvoices, fetchExcelPreview, fetchSubscription, fetchPermissions]);

  // Fetch eligibility when role changes to accountant
  useEffect(() => {
    if (userRole === 'accountant') {
      fetchEligibility();
      fetchMyBusinesses();
    }
  }, [userRole, fetchEligibility, fetchMyBusinesses]);

  // Debounced search for businesses
  useEffect(() => {
    if (userRole !== 'accountant') return;
    
    const debounceTimer = setTimeout(() => {
      fetchMyBusinesses(businessSearch);
    }, 300);
    
    return () => clearTimeout(debounceTimer);
  }, [businessSearch, userRole, fetchMyBusinesses]);

  // Fetch cross-company report for kontabilist_pro users
  useEffect(() => {
    if (userPermissions?.feature_flags?.can_view_cross_company_reports) {
      fetchCrossCompanyReport();
    }
  }, [userPermissions, fetchCrossCompanyReport]);

  // Fetch firm staff for kontabilist_pro users
  useEffect(() => {
    if (isKontabilistPro) {
      fetchFirmStaff();
      fetchFirmActivity();
    }
  }, [isKontabilistPro, fetchFirmStaff, fetchFirmActivity]);

  // Fetch work items when staff member is selected
  useEffect(() => {
    if (selectedStaffId) {
      fetchStaffWorkItems(selectedStaffId);
    }
  }, [selectedStaffId, fetchStaffWorkItems]);

  // STAFF: Fetch rejected work items on load
  useEffect(() => {
    if (isStaff) {
      fetchRejectedWorkItems();
    }
  }, [isStaff, fetchRejectedWorkItems]);

  // Re-fetch when filter changes
  useEffect(() => {
    fetchInvoices(statusFilter);
  }, [statusFilter, fetchInvoices]);

  // Handle openInvoice query param from notifications
  useEffect(() => {
    const openInvoiceId = searchParams.get('openInvoice');
    const statusParam = searchParams.get('status');
    
    if (openInvoiceId && invoices.length > 0) {
      // Find the invoice and open modal
      const invoiceToOpen = invoices.find(inv => inv.id === openInvoiceId);
      if (invoiceToOpen) {
        setSelectedInvoice(invoiceToOpen);
        setInvoiceModalOpen(true);
        // Clear the query param to prevent re-opening on refresh
        const newParams = new URLSearchParams(searchParams);
        newParams.delete('openInvoice');
        navigate(`/dashboard?${newParams.toString()}`, { replace: true });
      }
    }
    
    // Handle status filter param
    if (statusParam === 'Me Probleme' && statusFilter !== 'problematike') {
      setStatusFilter('problematike');
    }
  }, [searchParams, invoices, navigate, statusFilter]);

  // Open Stripe Customer Portal
  const handleOpenCustomerPortal = async () => {
    setPortalLoading(true);
    try {
      const response = await axios.post(`${API}/stripe/customer-portal`, {
        user_id: CURRENT_USER_ID,
        return_url: window.location.href,
      });
      
      if (response.data.portal_url) {
        window.location.href = response.data.portal_url;
      }
    } catch (err) {
      console.error('Error opening customer portal:', err);
      alert(err.response?.data?.detail || 'Gabim në hapjen e portalit të faturimit.');
    } finally {
      setPortalLoading(false);
    }
  };

  // Handle demo plan/role switch
  const handleDemoSwitch = async (switchResult) => {
    // Refresh all data after switch
    await fetchUserInfo();
    await fetchInvoices();
    await fetchExcelPreview();
    
    // Update URL to match new role (for clean navigation)
    const newRole = switchResult.role;
    if (newRole === 'accountant') {
      navigate('/dashboard?user=accountant', { replace: true });
    } else if (switchResult.plan === 'KONTABILIST_PRO') {
      navigate('/dashboard?user=kontabilist_pro', { replace: true });
    } else {
      navigate('/dashboard', { replace: true });
    }
  };

  // Handle business selection change for accountants
  const handleBusinessChange = async (businessId) => {
    setSelectedBusinessId(businessId);
    await fetchExcelPreview(businessId);
  };

  // Handle invoice file upload (mobile-safe)
  const handleInvoiceUpload = async (event) => {
    console.log("[UPLOAD] file input changed");
    
    const file = event.target.files?.[0];
    if (!file) {
      console.log("[UPLOAD] no file selected");
      return;
    }
    
    console.log("[UPLOAD] file selected:", file.name, "type:", file.type, "size:", file.size);
    
    // Validate file type
    const validTypes = ['image/jpeg', 'image/png', 'image/gif', 'image/webp', 'application/pdf'];
    if (!validTypes.includes(file.type)) {
      toast({
        title: "❌ Tip i pavlefshëm",
        description: "Ju lutem ngarkoni një imazh (JPG, PNG, GIF) ose PDF.",
        variant: "destructive",
      });
      event.target.value = ''; // Reset input
      return;
    }
    
    // Validate file size (max 10MB)
    const maxSize = 10 * 1024 * 1024; // 10MB
    if (file.size > maxSize) {
      toast({
        title: "❌ Skedari shumë i madh",
        description: "Madhësia maksimale është 10MB.",
        variant: "destructive",
      });
      event.target.value = ''; // Reset input
      return;
    }
    
    setUploadLoading(true);
    
    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('user_id', CURRENT_USER_ID);
      
      const response = await axios.post(`${API}/invoices/upload`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });
      
      console.log("[UPLOAD] success:", response.data);
      
      toast({
        title: "✅ Fatura u ngarkua",
        description: response.data.message || `Fatura "${file.name}" u ngarkua me sukses.`,
      });
      
      // Refresh invoices list
      await fetchInvoices();
      await fetchExcelPreview();
      
    } catch (err) {
      console.error("[UPLOAD] error:", err);
      toast({
        title: "❌ Gabim në ngarkim",
        description: err.response?.data?.detail || "Ndodhi një gabim gjatë ngarkimit të faturës.",
        variant: "destructive",
      });
    } finally {
      setUploadLoading(false);
      event.target.value = ''; // Reset input for next upload
    }
  };

  // Handle PRO Invoice Form save
  const handleProInvoiceSave = async (payload, existingInvoiceId) => {
    try {
      if (existingInvoiceId) {
        // Update existing invoice
        await axios.post(`${API}/invoices/action`, {
          user_id: CURRENT_USER_ID,
          invoice_id: existingInvoiceId,
          action: 'update',
          updated_data: payload
        });
        toast({
          title: "✅ Fatura u përditësua",
          description: "Ndryshimet u ruajtën me sukses"
        });
      } else {
        // Create new invoice
        await axios.post(`${API}/invoices`, payload);
        toast({
          title: "✅ Fatura u krijua",
          description: "Fatura u shtua me sukses në listë"
        });
      }
      
      // Refresh data
      await fetchInvoices();
      await fetchExcelPreview();
      setProInvoiceFormOpen(false);
      setEditingInvoice(null);
    } catch (err) {
      toast({
        title: "❌ Gabim",
        description: err.response?.data?.detail || "Ndodhi një gabim",
        variant: "destructive"
      });
      throw err;
    }
  };

  // Open PRO Invoice Form for creating new invoice
  const handleOpenNewInvoice = () => {
    setEditingInvoice(null);
    setProInvoiceFormOpen(true);
  };

  // Open PRO Invoice Form for editing existing invoice
  const handleEditInvoicePro = (invoice) => {
    setEditingInvoice(invoice);
    setProInvoiceFormOpen(true);
  };

  // Handle "Shkarko Excel" button click - opens preview modal first
  const handleDownloadExcel = async () => {
    // Guard: Check if accountant has selected a business
    if (isAccountantOrPro && !currentBusinessInfo?.id) {
      toast({
        title: "⚠️ Zgjidhni një biznes",
        description: "Ju lutem zgjidhni një biznes përpara eksportimit.",
        variant: "destructive",
      });
      return;
    }
    
    if (checkAccess(FEATURES.DOWNLOAD_EXCEL)) {
      // Refresh preview data before showing modal
      await fetchExcelPreview(selectedBusinessId);
      setShowDownloadModal(true);
    }
  };

  // Actually download the Excel file
  const handleConfirmDownload = async () => {
    // Guard: Check if accountant has selected a business
    if (isAccountantOrPro && !currentBusinessInfo?.id) {
      toast({
        title: "⚠️ Zgjidhni një biznes",
        description: "Ju lutem zgjidhni një biznes përpara eksportimit.",
        variant: "destructive",
      });
      return;
    }
    
    setDownloadLoading(true);
    
    try {
      const params = { user_id: CURRENT_USER_ID };
      if (selectedBusinessId) {
        params.business_id = selectedBusinessId;
      }
      
      const response = await axios.get(`${API}/excel/download`, {
        params,
        responseType: 'blob'
      });
      
      // Get filename from header or use default
      const contentDisposition = response.headers['content-disposition'];
      let filename = currentBusinessInfo?.name 
        ? `${currentBusinessInfo.name.replace(/\s+/g, '_')}_FinWise.xlsx`
        : 'faturat.xlsx';
      if (contentDisposition) {
        const match = contentDisposition.match(/filename="?([^"]+)"?/);
        if (match) filename = match[1];
      }
      
      // Create download link
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      
      setShowDownloadModal(false);
      toast({
        title: "✅ Excel u shkarkua",
        description: `Skedari "${filename}" u ruajt në pajisjen tuaj.`,
      });
    } catch (err) {
      toast({
        title: "❌ Gabim",
        description: err.response?.data?.detail || "Gabim në shkarkimin e Excel-it",
        variant: "destructive",
      });
    } finally {
      setDownloadLoading(false);
    }
  };

  // Handle "Dërgo te Kontabilisti" button click - opens confirmation modal
  const handleSendToAccountant = async () => {
    if (checkAccess(FEATURES.SEND_EXCEL_TO_ACCOUNTANT)) {
      // Refresh preview data before showing modal
      await fetchExcelPreview();
      setShowSendExcelModal(true);
    }
  };

  // Handle confirmation from modal - sends the Excel to accountant
  const handleConfirmSendExcel = async () => {
    setSendLoading(true);
    
    try {
      const response = await axios.post(`${API}/excel/send`, {
        user_id: CURRENT_USER_ID
      });
      
      setShowSendExcelModal(false);
      // Refresh data
      await fetchInvoices();
      await fetchExcelPreview();
      
      toast({
        title: "✅ Excel u dërgua",
        description: response.data.message || "Kontabilisti u njoftua.",
        variant: "default",
      });
    } catch (err) {
      toast({
        title: "❌ Gabim",
        description: err.response?.data?.detail || "Gabim në dërgimin e Excel-it",
        variant: "destructive",
      });
    } finally {
      setSendLoading(false);
    }
  };

  // Handle invoice action (approve/flag) - callback from SendExcelModal
  const handleInvoiceAction = async (invoiceId, action, data = {}) => {
    try {
      const response = await axios.post(`${API}/invoices/action`, {
        user_id: CURRENT_USER_ID,
        invoice_id: invoiceId,
        action: action,
        ...data
      });
      
      // Refresh invoices after action
      await fetchInvoices();
      await fetchExcelPreview();
      
      toast({
        title: action === 'approve' ? "✅ Fatura u aprovua" : "📝 Fatura u përditësua",
        description: response.data.message,
      });
      
      return response.data;
    } catch (err) {
      toast({
        title: "❌ Gabim",
        description: err.response?.data?.detail || "Gabim në veprimin e faturës",
        variant: "destructive",
      });
      throw err;
    }
  };

  // Open invoice details modal
  const handleInvoiceClick = (invoice) => {
    setSelectedInvoice(invoice);
    setEditForm({
      date: invoice.date || '',
      furnitori: invoice.furnitori || '',
      pershkrimi: invoice.pershkrimi || '',
      amount: invoice.amount?.toString() || '0',
      tvsh: invoice.tvsh?.toString() || '0',
      // NEW: Declaration-critical fields
      supplier_tax_id: invoice.supplier_tax_id || '',
      supplier_invoice_number: invoice.supplier_invoice_number || '',
      businessNote: invoice.business_note || '',
      // ACCOUNTANT-only fields
      invoice_type: invoice.invoice_type || '',
      vat_rate: invoice.vat_rate?.toString() || '',
    });
    setEditMode(false);
    setInvoiceModalOpen(true);
  };

  // Close invoice modal
  const handleCloseInvoiceModal = () => {
    setInvoiceModalOpen(false);
    setSelectedInvoice(null);
    setEditMode(false);
    setInvoiceModalTab('details');
    setInvoiceAuditLogs([]);
  };

  // Fetch audit logs for invoice (Historia tab)
  const fetchInvoiceAuditLogs = useCallback(async (invoiceId) => {
    if (!invoiceId) return;
    setAuditLogsLoading(true);
    try {
      const res = await axios.get(`${API}/invoices/${invoiceId}/audit-log`, {
        params: { user_id: CURRENT_USER_ID }
      });
      setInvoiceAuditLogs(res.data.audit_logs || []);
    } catch (err) {
      console.error('Error fetching audit logs:', err);
      setInvoiceAuditLogs([]);
    } finally {
      setAuditLogsLoading(false);
    }
  }, [CURRENT_USER_ID]);

  // Fetch audit logs when Historia tab is selected
  useEffect(() => {
    if (invoiceModalTab === 'historia' && selectedInvoice?.id) {
      fetchInvoiceAuditLogs(selectedInvoice.id);
    }
  }, [invoiceModalTab, selectedInvoice?.id, fetchInvoiceAuditLogs]);

  // Check if Business can edit this invoice
  const canBusinessEdit = (invoice) => {
    if (isAccountantOrPro) return true; // Accountant can always edit
    return invoice?.status !== 'Aprovuar'; // Business can edit if not approved
  };

  // Save invoice changes
  const handleSaveInvoice = async () => {
    if (!selectedInvoice) return;
    
    setSaveLoading(true);
    try {
      const updateData = {
        date: editForm.date,
        furnitori: editForm.furnitori,
        pershkrimi: editForm.pershkrimi,
      };
      
      // Only include amount/tvsh if user can edit them
      if (canBusinessEdit(selectedInvoice)) {
        updateData.amount = parseFloat(editForm.amount);
        updateData.tvsh = parseFloat(editForm.tvsh);
      }
      
      // Business-specific fields
      if (!isAccountantOrPro) {
        updateData.supplier_tax_id = editForm.supplier_tax_id;
        updateData.supplier_invoice_number = editForm.supplier_invoice_number;
        updateData.business_note = editForm.businessNote;
      }
      
      // Accountant-specific fields
      if (isAccountantOrPro) {
        updateData.supplier_tax_id = editForm.supplier_tax_id;
        updateData.supplier_invoice_number = editForm.supplier_invoice_number;
        if (editForm.invoice_type) updateData.invoice_type = editForm.invoice_type;
        if (editForm.vat_rate) updateData.vat_rate = parseInt(editForm.vat_rate);
      }
      
      await handleInvoiceAction(selectedInvoice.id, 'update', {
        updated_data: updateData,
        comment: editForm.businessNote || undefined,
      });
      
      setEditMode(false);
      handleCloseInvoiceModal();
      
      toast({
        title: "✅ Fatura u ruajt",
        description: "Ndryshimet u ruajtën me sukses",
      });
    } catch (err) {
      // Error already handled in handleInvoiceAction
    } finally {
      setSaveLoading(false);
    }
  };

  // Navigate to Reports page
  const handleViewReports = () => {
    if (checkAccess(FEATURES.ADVANCED_REPORTS)) {
      navigate('/reports');
    }
  };

  // Check if user has Kontabilist PRO plan
  const hasKontabilistProPlan = () => {
    const plan = currentUser?.plan || '';
    return plan.toUpperCase() === 'KONTABILIST_PRO';
  };

  // Open API Access info modal - only for Kontabilist PRO plan
  const handleApiAccess = () => {
    if (hasKontabilistProPlan() && checkAccess(FEATURES.API_ACCESS)) {
      setShowApiModal(true);
    } else {
      toast({
        title: "🔒 Kjo veçori është vetëm për Kontabilist PRO",
        description: "Përmirësoni në planin Kontabilist PRO për të marrë akses në API.",
        variant: "destructive",
      });
    }
  };

  const handleMultiBusiness = () => {
    if (hasKontabilistProPlan() && checkAccess(FEATURES.MULTI_BUSINESS)) {
      toast({
        title: "Multi-Biznes",
        description: "Duke hapur menaxhimin multi-biznes...",
      });
    } else {
      toast({
        title: "🔒 Kjo veçori është vetëm për Kontabilist PRO",
        description: "Përmirësoni në planin Kontabilist PRO për të menaxhuar shumë biznese.",
        variant: "destructive",
      });
    }
  };

  // Check if expired on mount - but NOT for active paid subscriptions
  React.useEffect(() => {
    // Only show expired modal if trial is truly expired AND user doesn't have an active subscription
    if (isTrialExpired && trialStatus.status !== 'active' && trialStatus.status !== 'past_due') {
      setShowExpiredModal(true);
    }
  }, [isTrialExpired, trialStatus.status]);

  const getStatusColor = (status) => {
    switch (status) {
      case 'Aprovuar': return 'bg-emerald-100 text-emerald-700';
      case 'Në Pritje': return 'bg-amber-100 text-amber-700';
      case 'Me Probleme': return 'bg-red-100 text-red-700';
      default: return 'bg-gray-100 text-gray-700';
    }
  };

  // Format amount for display
  const formatAmount = (amount) => {
    if (typeof amount === 'number') return `${amount.toFixed(2)}€`;
    return amount;
  };

  return (
    <div className="min-h-screen bg-gradient-to-b from-background to-muted/30">
      {/* Trial Expired Full-Screen Blocker */}
      {showExpiredBlocker && (
        <TrialExpiredBlocker 
          planName={subscription?.plan || currentPlan}
          onClose={() => setShowExpiredBlocker(false)}
        />
      )}

      {/* Accountant Status Banner (shows for accountant role only, hidden for internal users) */}
      {userRole === 'accountant' && !isInternalUser && (
        <AccountantStatusBanner 
          userId={CURRENT_USER_ID}
          userRole={userRole}
          onAddBusinessClick={() => setShowNIPTModal(true)}
        />
      )}
      
      {/* Trial Banner (shows for non-accountant roles, hidden for internal users) */}
      {userRole !== 'accountant' && !isInternalUser && (
        <TrialBanner onUpgradeClick={() => navigate('/pricing')} />
      )}
      
      {/* Internal User Indicator (subtle badge for internal users only) */}
      {isInternalUser && (
        <div className="bg-purple-600 py-1 px-4 text-center">
          <span className="text-white text-xs font-medium">
            🔐 Internal Mode - Demo/Trial limits bypassed
          </span>
        </div>
      )}

      {/* Navigation */}
      <nav className="border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60 sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <Link to="/" className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-emerald-500 to-emerald-600 flex items-center justify-center">
                <Receipt className="w-5 h-5 text-white" />
              </div>
              <span className="font-bold text-xl">FinWise</span>
            </Link>
            <div className="flex items-center gap-4">
              <Link to="/" className="text-sm text-muted-foreground hover:text-foreground">
                Kryefaqja
              </Link>
              <Link to="/dashboard" className="text-sm font-medium">
                Dashboard
              </Link>
              <Link to={isDemoMode ? "/pricing?demo=true" : "/pricing"} className="text-sm text-muted-foreground hover:text-foreground">
                Çmimet
              </Link>
              <NotificationBell />
              {/* Demo Switcher - Only show in demo mode */}
              {isDemoMode && (
                <DemoSwitcher 
                  userId={CURRENT_USER_ID}
                  currentRole={userRole}
                  currentPlan={currentUser?.plan}
                  onSwitch={handleDemoSwitch}
                />
              )}
              {/* Logout Button - Only show for real users */}
              {!isDemoMode && authUser && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    logout();
                    navigate('/login');
                  }}
                  className="text-gray-600 hover:text-red-600"
                  data-testid="logout-btn"
                >
                  <LogOut className="w-4 h-4 mr-1" />
                  Dil
                </Button>
              )}
              {/* Demo Badge - Only in demo mode */}
              {isDemoMode && (
                <Badge variant="secondary" className="bg-amber-100 text-amber-800 border-amber-300">
                  DEMO
                </Badge>
              )}
              {/* Role Badge */}
              <Badge 
                variant="outline" 
                className={
                  isKontabilistPro 
                    ? 'bg-purple-50 text-purple-700 border-purple-200' 
                    : isAccountantOrPro 
                      ? 'bg-violet-50 text-violet-700 border-violet-200' 
                      : 'bg-blue-50 text-blue-700 border-blue-200'
                }
              >
                <User className="w-3 h-3 mr-1" />
                {isKontabilistPro ? 'Kontabilist PRO' : isAccountantOrPro ? 'Kontabilist' : 'Biznes'}
              </Badge>
            </div>
          </div>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-3xl font-bold">Dashboard</h1>
            <p className="text-muted-foreground mt-1">
              {isKontabilistPro 
                ? 'Menaxhoni të gjithë bizneset dhe stafin tuaj'
                : isAccountantOrPro 
                  ? 'Rishikoni dhe aprovoni faturat' 
                  : 'Menaxhoni faturat tuaja'
              }
            </p>
          </div>
          <div className="flex items-center gap-3">
            {/* Customer Portal Button - Only show if user has Stripe subscription */}
            {hasFullAccess && trialStatus.stripe_customer_id && (
              <Button
                variant="outline"
                size="sm"
                onClick={handleOpenCustomerPortal}
                disabled={portalLoading}
                data-testid="customer-portal-btn"
              >
                {portalLoading ? (
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                ) : (
                  <CreditCard className="w-4 h-4 mr-2" />
                )}
                Menaxho Faturimin
              </Button>
            )}
            
            {/* Plan Badge */}
            <Badge 
              variant="secondary" 
              className={`px-3 py-1 ${
                currentPlan === 'kontabilist' ? 'bg-violet-100 text-violet-700' :
                currentPlan === 'biznes' ? 'bg-emerald-100 text-emerald-700' :
                currentPlan === 'fillestar' ? 'bg-blue-100 text-blue-700' :
                'bg-gray-100 text-gray-700'
              }`}
              data-testid="current-plan-badge"
            >
              <Sparkles className="w-3 h-3 mr-1" />
              {hasFullAccess ? getPlanDisplayName(currentPlan) : 'Pa Plan'}
              {isTrialActive && ` (Trial: ${daysRemaining} ditë)`}
              {trialStatus.status === 'trialing' && ' (Stripe Trial)'}
            </Badge>
          </div>
        </div>

        {/* Quick Stats - Now from MongoDB */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
          <Card>
            <CardContent className="p-4">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-lg bg-blue-100 flex items-center justify-center">
                  <Receipt className="w-5 h-5 text-blue-600" />
                </div>
                <div>
                  <p className="text-2xl font-bold">{invoicesLoading ? '-' : invoiceStats.total}</p>
                  <p className="text-xs text-muted-foreground">Fatura Totale</p>
                </div>
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-lg bg-emerald-100 flex items-center justify-center">
                  <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                </div>
                <div>
                  <p className="text-2xl font-bold">{invoicesLoading ? '-' : invoiceStats.approved}</p>
                  <p className="text-xs text-muted-foreground">Aprovuara</p>
                </div>
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-lg bg-amber-100 flex items-center justify-center">
                  <Clock className="w-5 h-5 text-amber-600" />
                </div>
                <div>
                  <p className="text-2xl font-bold">{invoicesLoading ? '-' : invoiceStats.pending}</p>
                  <p className="text-xs text-muted-foreground">Në Pritje</p>
                </div>
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-lg bg-red-100 flex items-center justify-center">
                  <AlertTriangle className="w-5 h-5 text-red-600" />
                </div>
                <div>
                  <p className="text-2xl font-bold">{invoicesLoading ? '-' : invoiceStats.problems}</p>
                  <p className="text-xs text-muted-foreground">Me Probleme</p>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>

        {/* =========================================== */}
        {/* STAFF: Punë të Refuzuara Section */}
        {/* =========================================== */}
        {isStaff && (
          <Card className="mb-6 border-red-200 bg-red-50/30">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-red-700">
                <AlertTriangle className="w-5 h-5" />
                Punë të Refuzuara
                {rejectedWorkItems.length > 0 && (
                  <Badge variant="destructive" className="ml-2">{rejectedWorkItems.length}</Badge>
                )}
              </CardTitle>
              <CardDescription className="text-red-600/80">
                Punët e kthyera nga pronari për korrigjim
              </CardDescription>
            </CardHeader>
            <CardContent>
              {rejectedWorkLoading ? (
                <div className="flex items-center justify-center py-8">
                  <Loader2 className="w-6 h-6 animate-spin text-red-400" />
                </div>
              ) : rejectedWorkItems.length === 0 ? (
                <div className="text-center py-8">
                  <CheckCircle2 className="w-12 h-12 mx-auto text-emerald-400 mb-3" />
                  <p className="text-muted-foreground">Nuk keni punë të refuzuara</p>
                  <p className="text-xs text-muted-foreground mt-1">Të gjitha punët janë në rregull</p>
                </div>
              ) : (
                <div className="space-y-3">
                  {rejectedWorkItems.map((item) => (
                    <div 
                      key={item.id}
                      onClick={() => {
                        setSelectedRejectedItem(item);
                        setRejectedItemModalOpen(true);
                      }}
                      className="p-4 rounded-lg bg-white border border-red-200 hover:border-red-300 hover:shadow-md cursor-pointer transition-all"
                      data-testid={`rejected-item-${item.id}`}
                    >
                      <div className="flex items-start justify-between">
                        <div className="flex-1">
                          <div className="flex items-center gap-2 mb-1">
                            <Badge variant="destructive" className="text-xs">
                              Refuzuar nga Owner
                            </Badge>
                            <span className="text-xs text-muted-foreground">
                              {item.rejected_at ? new Date(item.rejected_at).toLocaleDateString('sq-AL') : ''}
                            </span>
                          </div>
                          <h4 className="font-medium text-sm">{item.title || item.description || 'Punë pa titull'}</h4>
                          {item.rejection_comment && (
                            <p className="text-xs text-red-600 mt-1 line-clamp-2 italic">
                              &ldquo;{item.rejection_comment}&rdquo;
                            </p>
                          )}
                        </div>
                        <ChevronRight className="w-5 h-5 text-muted-foreground flex-shrink-0" />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Invoices List */}
          <div className="lg:col-span-2">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <div>
                  <CardTitle className="flex items-center gap-2">
                    Faturat e Fundit
                    {statusFilter !== 'all' && (
                      <Badge variant="outline" className="text-xs">
                        {statusFilter === 'problematike' ? 'Vetëm Problematike' : 
                         statusFilter === 'aprovuara' ? 'Vetëm Aprovuara' : 'Në Pritje'}
                      </Badge>
                    )}
                  </CardTitle>
                  <CardDescription>
                    {isAccountantOrPro ? 'Rishikoni dhe aprovoni faturat' : 'Lista e faturave të skanuara'}
                  </CardDescription>
                </div>
                <div className="flex items-center gap-2">
                  {/* Filter for Accountant: "Vetëm problematike" */}
                  {isAccountantOrPro && invoiceStats.problems > 0 && (
                    <Button 
                      size="sm" 
                      variant={statusFilter === 'problematike' ? 'default' : 'outline'}
                      onClick={() => setStatusFilter(statusFilter === 'problematike' ? 'all' : 'problematike')}
                      className={statusFilter === 'problematike' ? 'bg-red-600 hover:bg-red-700' : ''}
                    >
                      <AlertTriangle className="w-4 h-4 mr-1" />
                      Vetëm Problematike ({invoiceStats.problems})
                    </Button>
                  )}
                  {/* Only business can create invoices */}
                  {!isAccountantOrPro && (
                    <>
                      {/* PRO Invoice Form Button */}
                      <Button
                        size="sm"
                        onClick={handleOpenNewInvoice}
                        className="bg-emerald-600 hover:bg-emerald-700 text-white"
                        data-testid="new-invoice-btn"
                      >
                        <Plus className="w-4 h-4 mr-1" />
                        Faturë e Re
                      </Button>
                    </>
                  )}
                </div>
              </CardHeader>
              <CardContent>
                {invoicesLoading ? (
                  <div className="flex items-center justify-center py-8">
                    <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
                  </div>
                ) : (
                  <div className="space-y-3">
                    {invoices.map((invoice) => (
                      <div 
                        key={invoice.id}
                        onClick={() => handleInvoiceClick(invoice)}
                        className={`flex items-center justify-between p-3 rounded-lg cursor-pointer transition-all duration-150 hover:shadow-md hover:scale-[1.01] ${
                          invoice.status === 'Me Probleme' 
                            ? 'bg-red-50 border border-red-100 hover:bg-red-100/70 hover:border-red-200' 
                            : 'bg-muted/50 hover:bg-muted/80'
                        }`}
                        role="button"
                        tabIndex={0}
                        onKeyDown={(e) => e.key === 'Enter' && handleInvoiceClick(invoice)}
                        data-testid={`invoice-row-${invoice.id}`}
                      >
                        <div className="flex items-center gap-3">
                          <div className={`w-10 h-10 rounded-lg flex items-center justify-center border ${
                            invoice.status === 'Me Probleme' ? 'bg-red-100 border-red-200' : 'bg-background'
                          }`}>
                            <Receipt className={`w-5 h-5 ${
                              invoice.status === 'Me Probleme' ? 'text-red-500' : 'text-muted-foreground'
                            }`} />
                          </div>
                          <div>
                            <p className="font-medium">{invoice.furnitori}</p>
                            <p className="text-xs text-muted-foreground">{invoice.pershkrimi} • {invoice.date}</p>
                            {invoice.issue_hint && (
                              <p className="text-xs text-red-600 mt-0.5">{invoice.issue_hint}</p>
                            )}
                            {/* Show problem comment for flagged invoices */}
                            {invoice.status === 'Me Probleme' && invoice.problem_comment && (
                              <p className="text-xs text-red-700 mt-1 bg-red-100 px-2 py-0.5 rounded inline-block">
                                💬 {invoice.problem_comment}
                              </p>
                            )}
                          </div>
                        </div>
                        <div className="flex items-center gap-3">
                          <div className="text-right">
                            <span className="font-semibold">{formatAmount(invoice.amount)}</span>
                            <p className="text-xs text-muted-foreground">TVSH: {formatAmount(invoice.tvsh)}</p>
                          </div>
                          <Badge className={getStatusColor(invoice.status)}>
                            {invoice.status}
                          </Badge>
                          <ChevronRight className="w-4 h-4 text-muted-foreground" />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          {/* Actions Panel */}
          <div className="space-y-6">
            {/* Export Actions - Hide for PRO (they use Work Handoff instead) */}
            {!isKontabilistPro && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-lg">Eksport & Dërgim</CardTitle>
                  <CardDescription>Veprime për faturat</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  {/* Shkarko Excel */}
                  <div className="space-y-1">
                    {/* Accountant without selected business - disabled with tooltip */}
                    {isAccountant && !selectedBusinessId ? (
                      <TooltipProvider>
                        <Tooltip>
                          <TooltipTrigger asChild>
                            <div>
                              <Button
                                variant="outline"
                                disabled
                                className="w-full justify-start opacity-60 cursor-not-allowed"
                                data-testid="btn-download-excel-disabled"
                              >
                                <Download className="w-4 h-4 mr-2" />
                                Shkarko Excel
                              </Button>
                            </div>
                          </TooltipTrigger>
                          <TooltipContent side="top" className="max-w-xs">
                            <p>⚠️ Zgjidhni një biznes nga lista &ldquo;Bizneset e mia&rdquo; për të shkarkuar Excel</p>
                          </TooltipContent>
                        </Tooltip>
                      </TooltipProvider>
                    ) : canAccessFeature(FEATURES.DOWNLOAD_EXCEL) ? (
                      <AsyncExportButton
                        userId={CURRENT_USER_ID}
                        businessId={selectedBusinessId || currentUser?.business_id}
                        businessName={currentBusinessInfo?.name}
                        buttonText={isAccountant && currentBusinessInfo?.name 
                          ? `Shkarko Excel – ${currentBusinessInfo.name}`
                          : 'Shkarko Excel'
                        }
                        buttonVariant="outline"
                        className="w-full justify-start"
                        dataTestId="btn-download-excel"
                        onExportComplete={() => {
                          toast({
                            title: "✅ Excel u shkarkua",
                            description: "Eksporti përfundoi me sukses.",
                          });
                          fetchExcelPreview(selectedBusinessId);
                        }}
                        onExportError={(error) => {
                          toast({
                            title: "❌ Gabim",
                            description: error || "Gabim në eksportimin e Excel-it",
                            variant: "destructive",
                          });
                        }}
                      />
                    ) : (
                      <FeatureButton
                        feature={FEATURES.DOWNLOAD_EXCEL}
                        icon={Download}
                        onClick={handleDownloadExcel}
                        variant="outline"
                        loading={downloadLoading}
                        canAccessFeature={canAccessFeature}
                        data-testid="btn-download-excel-locked"
                      >
                        {isAccountant && currentBusinessInfo?.name 
                          ? `Shkarko Excel – ${currentBusinessInfo.name}`
                          : 'Shkarko Excel'
                        }
                      </FeatureButton>
                    )}
                    <p className="text-xs text-muted-foreground px-1">
                      {isAccountant 
                        ? (selectedBusinessId 
                            ? `Shkarko Excel-in për ${currentBusinessInfo?.name || 'biznesin e zgjedhur'}.`
                            : 'Zgjidhni një biznes nga lista më sipër.')
                        : 'Shkarko Excel-in për përdorim personal/arkivim. Nuk dërgohet te kontabilisti.'
                      }
                    </p>
                  </div>

                  {/* Dërgo te Kontabilisti - Only for Business role */}
                  {!isAccountant && (
                    <div className="space-y-1">
                      <FeatureButton
                        feature={FEATURES.SEND_EXCEL_TO_ACCOUNTANT}
                        icon={Send}
                        onClick={handleSendToAccountant}
                        variant="default"
                        className="bg-emerald-600 hover:bg-emerald-700 text-white"
                        canAccessFeature={canAccessFeature}
                        data-testid="btn-send-to-accountant"
                      >
                        Dërgo te Kontabilisti
                      </FeatureButton>
                      <p className="text-xs text-muted-foreground px-1">
                        Gjenero dhe dërgo Excel-in e muajit aktual te kontabilisti brenda app-it.
                      </p>
                    </div>
                  )}
                </CardContent>
              </Card>
            )}

            {/* Bizneset e mia Card - for Accountants ONLY (not PRO) */}
            {isAccountant && (
              <Card className="border-violet-200 bg-violet-50/30">
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between">
                    <div>
                      <CardTitle className="text-lg flex items-center gap-2">
                        <Building2 className="w-5 h-5 text-violet-600" />
                        Bizneset e mia
                      </CardTitle>
                      <CardDescription className="mt-0.5">
                        {myBusinesses.length} biznese të lidhura
                      </CardDescription>
                    </div>
                    <Button
                      size="sm"
                      onClick={() => setShowAddBusinessModal(true)}
                      className="bg-violet-600 hover:bg-violet-700"
                      data-testid="btn-add-business"
                    >
                      <Plus className="w-4 h-4 mr-1" />
                      Shto Biznes
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  {/* Progress Tier Counter */}
                  {businessStats?.progressTier && (
                    <div className={`p-2.5 rounded-lg border ${
                      businessStats.progressTier.is_free_eligible 
                        ? 'bg-emerald-50 border-emerald-200' 
                        : 'bg-slate-50 border-slate-200'
                    }`}>
                      <div className="flex items-center justify-between mb-1">
                        <span className={`text-xs font-medium ${
                          businessStats.progressTier.is_free_eligible ? 'text-emerald-700' : 'text-slate-600'
                        }`}>
                          {businessStats.progressTier.label}
                        </span>
                        <span className={`text-sm font-bold ${
                          businessStats.progressTier.is_free_eligible ? 'text-emerald-600' : 'text-violet-600'
                        }`}>
                          {businessStats.progressTier.target 
                            ? `${businessStats.verifiedCount}/${businessStats.progressTier.target}`
                            : `${businessStats.verifiedCount}+`
                          }
                        </span>
                      </div>
                      {/* Progress Bar */}
                      {businessStats.progressTier.target && (
                        <div className="w-full bg-white/70 rounded-full h-1.5 overflow-hidden">
                          <div 
                            className={`h-full rounded-full transition-all ${
                              businessStats.progressTier.is_free_eligible ? 'bg-emerald-500' : 'bg-violet-500'
                            }`}
                            style={{ width: `${Math.min(100, (businessStats.verifiedCount / businessStats.progressTier.target) * 100)}%` }}
                          />
                        </div>
                      )}
                      <p className={`text-xs mt-1.5 ${
                        businessStats.progressTier.is_free_eligible ? 'text-emerald-600' : 'text-slate-500'
                      }`}>
                        {businessStats.progressTier.is_free_eligible 
                          ? '🎉 Plani Falas aktivizuar!'
                          : `${businessStats.progressTier.target - businessStats.verifiedCount} biznese të tjera për nivelin tjetër`
                        }
                      </p>
                      {/* Status badges */}
                      <div className="flex items-center gap-2 mt-2">
                        <Badge className="text-xs py-0 px-1.5 bg-emerald-100 text-emerald-700 border-0">
                          ✓ {businessStats.verifiedCount} verifikuar
                        </Badge>
                        {businessStats.pendingCount > 0 && (
                          <Badge className="text-xs py-0 px-1.5 bg-amber-100 text-amber-700 border-0">
                            ⏳ {businessStats.pendingCount} në pritje
                          </Badge>
                        )}
                      </div>
                    </div>
                  )}
                  
                  {/* Search Box */}
                  <div className="relative">
                    <Input
                      type="text"
                      placeholder="Kërko sipas emrit ose ID..."
                      value={businessSearch}
                      onChange={(e) => setBusinessSearch(e.target.value)}
                      className="pl-3 pr-8 h-9 text-sm border-violet-200 focus:border-violet-400"
                      data-testid="business-search-input"
                    />
                    {myBusinessesLoading && (
                      <Loader2 className="absolute right-2 top-2 w-4 h-4 animate-spin text-violet-500" />
                    )}
                  </div>
                  
                  {/* Business List with Vertical Scroll */}
                  <div className="max-h-[200px] overflow-y-auto space-y-1.5 pr-1" data-testid="my-businesses-list">
                    {myBusinesses.length === 0 && !myBusinessesLoading ? (
                      <div className="text-center py-6">
                        <Building2 className="w-10 h-10 mx-auto text-slate-300 mb-2" />
                        <p className="text-sm text-muted-foreground">
                          {businessSearch ? 'Asnjë biznes nuk u gjet' : 'Shtoni biznesin e parë'}
                        </p>
                        {!businessSearch && (
                          <Button
                            size="sm"
                            variant="outline"
                            className="mt-2"
                            onClick={() => setShowAddBusinessModal(true)}
                          >
                            <Plus className="w-3 h-3 mr-1" />
                            Shto Biznes të Ri
                          </Button>
                        )}
                      </div>
                    ) : (
                      myBusinesses.map((biz) => (
                        <div
                          key={biz.id}
                          onClick={() => handleSelectBusiness(biz)}
                          className={`p-2.5 rounded-lg border cursor-pointer transition-all ${
                            selectedBusinessId === biz.id
                              ? 'bg-violet-100 border-violet-400 ring-1 ring-violet-300'
                              : 'bg-white hover:bg-violet-50 border-slate-200 hover:border-violet-300'
                          }`}
                          data-testid={`business-item-${biz.id}`}
                        >
                          <div className="flex items-start justify-between">
                            <div className="flex-1 min-w-0">
                              <p className={`font-medium text-sm truncate ${selectedBusinessId === biz.id ? 'text-violet-900' : 'text-slate-800'}`}>
                                {biz.name}
                              </p>
                              <div className="flex items-center gap-2 mt-0.5 flex-wrap">
                                <code className="text-xs font-mono bg-slate-100 text-slate-600 px-1 py-0.5 rounded">
                                  {biz.business_identifier || biz.nipt}
                                </code>
                                <span className="text-xs text-slate-500">{biz.country_label}</span>
                                {/* Status Badge */}
                                {biz.status === 'PENDING_VERIFICATION' && (
                                  <Badge className="text-xs py-0 px-1 bg-amber-100 text-amber-700 border-0">
                                    ⏳ Pritje
                                  </Badge>
                                )}
                                {biz.status === 'REJECTED' && (
                                  <Badge className="text-xs py-0 px-1 bg-red-100 text-red-700 border-0">
                                    ✗ Refuzuar
                                  </Badge>
                                )}
                              </div>
                            </div>
                            {selectedBusinessId === biz.id && (
                              <CheckCircle2 className="w-4 h-4 text-violet-600 flex-shrink-0 mt-0.5" />
                            )}
                          </div>
                          {/* Invoice Stats Mini */}
                          <div className="flex items-center gap-3 mt-2 text-xs">
                            <span className="text-slate-500">
                              {biz.invoice_count} fat.
                            </span>
                            <span className="text-slate-600 font-medium">
                              €{biz.total_amount?.toLocaleString('sq-AL', { minimumFractionDigits: 0, maximumFractionDigits: 0 }) || '0'}
                            </span>
                            {biz.nipt_verified && (
                              <Badge className="text-xs py-0 px-1.5 bg-emerald-100 text-emerald-700 border-0">
                                ✓ Verifikuar
                              </Badge>
                            )}
                          </div>
                        </div>
                      ))
                    )}
                  </div>

                  {/* Selected Business Info Bar */}
                  {selectedBusinessId && currentBusinessInfo && (
                    <div className="bg-violet-100 border border-violet-200 rounded-lg p-2.5">
                      <div className="flex items-center gap-2">
                        <Building2 className="w-4 h-4 text-violet-600" />
                        <span className="text-sm font-medium text-violet-900 truncate">
                          {currentBusinessInfo.name}
                        </span>
                      </div>
                      <p className="text-xs text-violet-600 mt-1">
                        Biznes aktiv për export
                      </p>
                    </div>
                  )}
                  
                  {/* No selection warning */}
                  {!selectedBusinessId && myBusinesses.length > 0 && (
                    <div className="bg-amber-50 border border-amber-200 rounded-lg p-2.5">
                      <p className="text-xs text-amber-700">
                        ⚠️ Zgjidhni një biznes për të shkarkuar Excel
                      </p>
                    </div>
                  )}
                </CardContent>
              </Card>
            )}

            {/* Business Invites Section - for Accountants and PRO */}
            {isAccountantOrPro && (
              <Card className="border-emerald-200 bg-emerald-50/30">
                <CardHeader className="pb-2">
                  <CardTitle className="text-lg flex items-center gap-2">
                    <Mail className="w-5 h-5 text-emerald-600" />
                    Ftesa me Email
                  </CardTitle>
                  <CardDescription className="mt-0.5">
                    Ftoni biznese të reja me email
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <BusinessInviteManager userId={CURRENT_USER_ID} />
                </CardContent>
              </Card>
            )}

            {/* NIPT Verification Card - for Accountants ONLY (not PRO) */}
            {isAccountant && (
              <Card className={eligibilityData?.is_free_eligible ? 'border-emerald-200 bg-emerald-50/30' : 'border-slate-200'}>
                <CardHeader className="pb-2">
                  <CardTitle className="text-base flex items-center gap-2">
                    <Shield className="w-4 h-4 text-violet-600" />
                    Verifikimi NIPT
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-2">
                  {/* Eligibility Counter - Compact */}
                  {eligibilityData && (
                    <div className={`p-2 rounded-lg ${eligibilityData.is_free_eligible ? 'bg-emerald-100' : 'bg-slate-100'}`}>
                      <div className="flex items-center justify-between">
                        <span className={`text-xs ${eligibilityData.is_free_eligible ? 'text-emerald-700' : 'text-slate-600'}`}>
                          Biznese të kualifikuara
                        </span>
                        <span className={`text-sm font-bold ${eligibilityData.is_free_eligible ? 'text-emerald-600' : 'text-slate-700'}`}>
                          {eligibilityData.qualifying_business_count}/{eligibilityData.required_for_free}
                        </span>
                      </div>
                      <p className={`text-xs mt-1 ${eligibilityData.is_free_eligible ? 'text-emerald-600' : 'text-slate-500'}`}>
                        {eligibilityData.is_free_eligible 
                          ? '✅ Plani FALAS aktiv!'
                          : `${eligibilityData.required_for_free - eligibilityData.qualifying_business_count} biznese të tjera për planin falas`
                        }
                      </p>
                    </div>
                  )}
                  
                  <Button
                    variant="outline"
                    size="sm"
                    className="w-full justify-start border-violet-200 hover:bg-violet-50 text-sm"
                    onClick={() => setShowNIPTModal(true)}
                    data-testid="btn-nipt-management"
                  >
                    <Shield className="w-3.5 h-3.5 mr-2 text-violet-600" />
                    Menaxho NIPT
                  </Button>
                </CardContent>
              </Card>
            )}

            {/* Kontabilist PRO Cross-Company Overview */}
            {userPermissions?.feature_flags?.can_view_cross_company_reports && crossCompanyReport && (
              <Card className="border-indigo-200 bg-gradient-to-br from-indigo-50 to-purple-50">
                <CardHeader className="pb-3">
                  <CardTitle className="text-lg flex items-center gap-2">
                    <TrendingUp className="w-5 h-5 text-indigo-600" />
                    Cross-Company Overview
                  </CardTitle>
                  <CardDescription>Përmbledhje e të gjitha bizneseve</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  {/* Summary Stats */}
                  <div className="grid grid-cols-2 gap-3">
                    <div className="bg-white/70 rounded-lg p-3 border border-indigo-100">
                      <p className="text-xs text-indigo-600 font-medium">Të ardhura totale</p>
                      <p className="text-xl font-bold text-indigo-900">{formatAmount(crossCompanyReport.summary?.total_revenue || 0)}</p>
                    </div>
                    <div className="bg-white/70 rounded-lg p-3 border border-indigo-100">
                      <p className="text-xs text-indigo-600 font-medium">TVSH total</p>
                      <p className="text-xl font-bold text-indigo-900">{formatAmount(crossCompanyReport.summary?.total_vat || 0)}</p>
                    </div>
                    <div className="bg-white/70 rounded-lg p-3 border border-indigo-100">
                      <p className="text-xs text-indigo-600 font-medium">Fatura totale</p>
                      <p className="text-xl font-bold text-indigo-900">{crossCompanyReport.summary?.total_invoices || 0}</p>
                    </div>
                    <div className="bg-white/70 rounded-lg p-3 border border-indigo-100">
                      <p className="text-xs text-indigo-600 font-medium">Biznese</p>
                      <p className="text-xl font-bold text-indigo-900">{crossCompanyReport.summary?.business_count || 0}</p>
                    </div>
                  </div>
                  
                  {/* Per-Business Breakdown */}
                  {crossCompanyReport.businesses && crossCompanyReport.businesses.length > 0 && (
                    <div className="space-y-2">
                      <p className="text-xs text-indigo-600 font-medium">Sipas biznesit:</p>
                      <div className="max-h-[200px] overflow-y-auto space-y-1">
                        {crossCompanyReport.businesses.map((biz) => (
                          <div key={biz.id} className="flex items-center justify-between bg-white/50 rounded p-2 text-xs">
                            <div className="flex-1 truncate">
                              <span className="font-medium">{biz.name}</span>
                              {biz.nipt && <span className="text-muted-foreground ml-1">({biz.nipt})</span>}
                            </div>
                            <div className="text-right">
                              <span className="font-medium text-indigo-700">{formatAmount(biz.revenue)}</span>
                              <span className="text-muted-foreground ml-2">({biz.invoice_count} fat.)</span>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                  
                  <p className="text-xs text-indigo-600 flex items-center gap-1">
                    <Sparkles className="w-3 h-3" />
                    Vetëm për Kontabilist PRO
                  </p>
                </CardContent>
              </Card>
            )}

            {/* Stafi (Zyrë) - PRO Staff Management Section with Side Drawer */}
            {isKontabilistPro && (
              <Card className="border-purple-200 bg-gradient-to-br from-purple-50 to-violet-50">
                <CardHeader className="pb-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <CardTitle className="text-lg flex items-center gap-2">
                        <Users className="w-5 h-5 text-purple-600" />
                        Stafi (Zyrë)
                      </CardTitle>
                      <CardDescription>
                        {firmStaff.length} anëtarë • Kliko për të hapur panelin e punëve
                      </CardDescription>
                    </div>
                    <Button
                      variant="outline"
                      size="sm"
                      className="border-purple-300 text-purple-700 hover:bg-purple-100"
                      onClick={() => setStaffInviteModalOpen(true)}
                      data-testid="btn-add-staff"
                    >
                      <Plus className="w-4 h-4 mr-1" />
                      Shto Staf
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  {firmStaffLoading ? (
                    <div className="flex items-center justify-center py-4">
                      <Loader2 className="w-5 h-5 animate-spin text-purple-500" />
                    </div>
                  ) : firmStaff.length === 0 ? (
                    <div className="text-center py-6">
                      <Users className="w-10 h-10 mx-auto text-purple-300 mb-2" />
                      <p className="text-sm text-muted-foreground">Nuk keni staf ende.</p>
                      <p className="text-xs text-muted-foreground">Klikoni &ldquo;Shto Staf&rdquo; për të ftuar dikë.</p>
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {firmStaff.map((member) => {
                        // Calculate stats for this member from their work items
                        const memberWorkItems = staffWorkItems.filter(w => w.created_by_user_id === member.user_id) || [];
                        const memberStats = {
                          total: member.work_item_count || 0,
                          pending: memberWorkItems.filter(w => w.status === 'SUBMITTED').length,
                          problems: memberWorkItems.filter(w => w.status === 'REJECTED').length,
                          approved: memberWorkItems.filter(w => w.status === 'APPROVED').length,
                        };
                        
                        return (
                          <div
                            key={member.user_id}
                            onClick={() => {
                              setSelectedStaffId(member.user_id);
                              setStaffDrawerOpen(true);
                            }}
                            className="p-3 rounded-lg border cursor-pointer transition-all bg-white hover:bg-purple-50 border-slate-200 hover:border-purple-300 hover:shadow-sm"
                            data-testid={`staff-member-${member.user_id}`}
                          >
                            <div className="flex items-center justify-between">
                              <div className="flex items-center gap-3">
                                <div className="w-10 h-10 rounded-full flex items-center justify-center bg-purple-100">
                                  <User className="w-5 h-5 text-purple-600" />
                                </div>
                                <div>
                                  <p className="font-medium text-sm text-slate-800">{member.name}</p>
                                  <p className="text-xs text-slate-500">{member.email}</p>
                                </div>
                              </div>
                              <div className="flex items-center gap-2">
                                <Badge variant="outline" className="text-xs">
                                  {member.role_in_firm}
                                </Badge>
                                <Badge className="text-xs bg-purple-100 text-purple-700 border-0">
                                  {member.work_item_count || 0} punë
                                </Badge>
                              </div>
                            </div>
                            
                            {/* Stats row */}
                            <div className="mt-2 pt-2 border-t border-slate-100 grid grid-cols-4 gap-2 text-center">
                              <div>
                                <p className="text-sm font-semibold text-slate-700">{memberStats.total}</p>
                                <p className="text-xs text-slate-400">Totale</p>
                              </div>
                              <div>
                                <p className="text-sm font-semibold text-amber-600">{memberStats.pending}</p>
                                <p className="text-xs text-amber-500">Për kontroll</p>
                              </div>
                              <div>
                                <p className="text-sm font-semibold text-red-600">{memberStats.problems}</p>
                                <p className="text-xs text-red-500">Probleme</p>
                              </div>
                              <div>
                                <p className="text-sm font-semibold text-emerald-600">{memberStats.approved}</p>
                                <p className="text-xs text-emerald-500">Aprovuar</p>
                              </div>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </CardContent>
              </Card>
            )}

            {/* Work Handoff Panel - For STAFF users only, PRO uses the drawer */}
            {isAccountant && (
              <WorkHandoffPanel
                userId={CURRENT_USER_ID}
                userRole={userRole}
              />
            )}

            {/* Aktiviteti i Zyrës - For PRO users only */}
            {isKontabilistPro && (
              <Card className="border-slate-200">
                <CardHeader className="pb-3">
                  <CardTitle className="text-lg flex items-center gap-2">
                    <FileSpreadsheet className="w-5 h-5 text-slate-600" />
                    Aktiviteti i Zyrës
                  </CardTitle>
                  <CardDescription>
                    Kontrolli i punëve - aprovime dhe probleme
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  {/* Punë me sukses (Approved) */}
                  <div>
                    <h4 className="text-sm font-medium text-emerald-700 flex items-center gap-2 mb-2">
                      <CheckCircle2 className="w-4 h-4" />
                      Punë me sukses
                    </h4>
                    {firmActivityItems.filter(w => w.status === 'APPROVED').length === 0 ? (
                      <p className="text-xs text-slate-400 py-2">Nuk ka punë të aprovuara</p>
                    ) : (
                      <div className="space-y-2">
                        {firmActivityItems.filter(w => w.status === 'APPROVED').slice(0, 5).map((item) => (
                          <div 
                            key={item.id} 
                            className="p-3 bg-emerald-50 rounded-lg border border-emerald-100"
                          >
                            <div className="flex items-center justify-between">
                              <div 
                                className="flex-1 cursor-pointer hover:opacity-80"
                                onClick={() => {
                                  setSelectedActivityItem(item);
                                  setActivityDrawerOpen(true);
                                }}
                              >
                                <p className="text-sm font-medium text-slate-800">{item.staff_name || item.created_by_name || 'Punëtori'}</p>
                                <p className="text-xs text-slate-500">{item.period} • {item.summary?.invoices_count || 0} fatura • {item.business_name || 'Biznes'}</p>
                              </div>
                              <div className="flex items-center gap-2">
                                <Badge className="bg-emerald-100 text-emerald-700">Aprovuar</Badge>
                                <Button
                                  size="sm"
                                  variant="outline"
                                  className="h-7 text-xs border-emerald-300 text-emerald-700 hover:bg-emerald-100"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    handleExportWorkItem(item.id);
                                  }}
                                  data-testid={`btn-export-${item.id}`}
                                >
                                  <Download className="w-3 h-3 mr-1" />
                                  Shkarko Excel
                                </Button>
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Punë me probleme (Rejected + Submitted for review) */}
                  <div>
                    <h4 className="text-sm font-medium text-red-700 flex items-center gap-2 mb-2">
                      <AlertTriangle className="w-4 h-4" />
                      Punë me probleme / Për kontroll
                    </h4>
                    {firmActivityItems.filter(w => w.status === 'REJECTED' || w.status === 'SUBMITTED').length === 0 ? (
                      <p className="text-xs text-slate-400 py-2">Nuk ka punë me probleme ose për kontroll</p>
                    ) : (
                      <div className="space-y-2">
                        {firmActivityItems.filter(w => w.status === 'REJECTED' || w.status === 'SUBMITTED').slice(0, 5).map((item) => (
                          <div 
                            key={item.id} 
                            className={`p-2 rounded-lg border cursor-pointer transition-colors ${
                              item.status === 'REJECTED' 
                                ? 'bg-red-50 border-red-100 hover:bg-red-100' 
                                : 'bg-amber-50 border-amber-100 hover:bg-amber-100'
                            }`}
                            onClick={() => {
                              setSelectedActivityItem(item);
                              setActivityDrawerOpen(true);
                            }}
                          >
                            <div className="flex items-center justify-between">
                              <div className="flex-1 min-w-0">
                                <p className="text-sm font-medium text-slate-800">{item.staff_name || item.created_by_name || 'Punëtori'}</p>
                                {item.rejection_comment && (
                                  <p className="text-xs text-red-600 truncate">{item.rejection_comment}</p>
                                )}
                                {item.status === 'SUBMITTED' && (
                                  <p className="text-xs text-amber-600">Pret kontroll</p>
                                )}
                              </div>
                              <div className="flex items-center gap-2 flex-shrink-0">
                                <Badge className={item.status === 'REJECTED' ? 'bg-red-100 text-red-700' : 'bg-amber-100 text-amber-700'}>
                                  {item.status === 'REJECTED' ? 'Refuzuar' : 'Për Kontroll'}
                                </Badge>
                                {item.status === 'REJECTED' ? (
                                  <Button 
                                    size="sm" 
                                    variant="outline" 
                                    className="h-7 text-xs border-amber-300 text-amber-700 hover:bg-amber-100"
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      setSelectedActivityItem(item);
                                      setActivityDrawerOpen(true);
                                    }}
                                  >
                                    <Edit3 className="w-3 h-3 mr-1" />
                                    Edit / Rregullo
                                  </Button>
                                ) : (
                                  <Button 
                                    size="sm" 
                                    variant="outline" 
                                    className="h-7 text-xs"
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      setSelectedActivityItem(item);
                                      setActivityDrawerOpen(true);
                                    }}
                                  >
                                    Kontrollo
                                  </Button>
                                )}
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>
            )}

            {/* Advanced Features */}
            <Card>
              <CardHeader>
                <CardTitle className="text-lg">Veçori të Avancuara</CardTitle>
                <CardDescription>Funksione shtesë</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {/* Raporte të Avancuara */}
                <div className="space-y-1">
                  <FeatureButton
                    feature={FEATURES.ADVANCED_REPORTS}
                    icon={BarChart3}
                    onClick={handleViewReports}
                    variant="outline"
                    canAccessFeature={canAccessFeature}
                    data-testid="btn-advanced-reports"
                  >
                    Raporte të Avancuara
                  </FeatureButton>
                  <p className="text-xs text-muted-foreground px-1">
                    Analiza dhe raporte vizuale. Nuk është eksport dhe nuk dërgohet te kontabilisti.
                  </p>
                </div>

                {/* API Akses - ONLY visible for Kontabilist PRO plan */}
                {hasKontabilistProPlan() && (
                  <div className="space-y-1">
                    <FeatureButton
                      feature={FEATURES.API_ACCESS}
                      icon={Plug}
                      onClick={handleApiAccess}
                      variant="outline"
                      canAccessFeature={canAccessFeature}
                      data-testid="btn-api-access"
                    >
                      API Akses
                    </FeatureButton>
                    <p className="text-xs text-muted-foreground px-1">
                      Lidhje teknike për integrim direkt me sisteme të jashtme. Vetëm për Kontabilist PRO.
                    </p>
                  </div>
                )}

                {/* Multi-Biznes - REMOVED: No longer needed for any role */}
              </CardContent>
            </Card>

            {/* Plan Info */}
            {!hasFullAccess && (
              <Card className="border-amber-200 bg-amber-50/50">
                <CardContent className="p-4">
                  <div className="flex items-start gap-3">
                    <Lock className="w-5 h-5 text-amber-600 mt-0.5" />
                    <div>
                      <p className="font-medium text-amber-900">Disa veçori janë të bllokuara</p>
                      <p className="text-sm text-amber-700 mt-1">
                        Filloni një trial falas për të zhbllokuar të gjitha funksionet.
                      </p>
                      <Button 
                        size="sm" 
                        className="mt-3 bg-amber-600 hover:bg-amber-700"
                        onClick={() => navigate('/pricing')}
                      >
                        Shiko Planet
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            )}
          </div>
        </div>
      </div>

      {/* Feature Modal */}
      <FeatureModal />

      {/* Trial Expired Modal */}
      <TrialExpiredModal
        isOpen={showExpiredModal}
        onClose={() => setShowExpiredModal(false)}
      />
      
      {/* Send Excel Confirmation Modal */}
      <SendExcelModal
        isOpen={showSendExcelModal}
        onClose={() => setShowSendExcelModal(false)}
        onConfirm={handleConfirmSendExcel}
        loading={sendLoading}
        invoices={excelPreview?.invoices || invoices}
        onInvoicesChange={setInvoices}
        onInvoiceAction={handleInvoiceAction}
        businessName={currentBusinessInfo?.name || "Demo Biznes SH.P.K"}
        businessId={selectedBusinessId || currentBusinessInfo?.id || "demo-business-001"}
        businessUserId={CURRENT_USER_ID}
        userRole={userRole}
        userId={CURRENT_USER_ID}
        excelPreview={excelPreview}
        onSubmitToPro={(result) => {
          if (result.error) {
            toast({
              title: "❌ Gabim",
              description: result.error,
              variant: "destructive",
            });
          } else {
            toast({
              title: "✅ U dorëzua për kontroll",
              description: `Puna u dërgua te ${result.firmName || 'Kontabilist PRO'}`,
            });
          }
        }}
      />
      
      {/* Download Excel Preview Modal */}
      <Dialog open={showDownloadModal} onOpenChange={setShowDownloadModal}>
        <DialogContent 
          className={isAccountantOrPro ? "sm:max-w-[520px]" : "sm:max-w-[560px]"} 
          data-testid="download-excel-modal"
        >
          {/* Compact Header for Accountant */}
          {isAccountantOrPro ? (
            <DialogHeader className="pb-2">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-violet-500 to-violet-600 flex items-center justify-center flex-shrink-0">
                  <Download className="w-5 h-5 text-white" />
                </div>
                <div className="flex-1 min-w-0">
                  <DialogTitle className="text-base text-left truncate">
                    {currentBusinessInfo?.name || 'Biznes'}
                  </DialogTitle>
                  <div className="flex items-center gap-2 mt-0.5 flex-wrap">
                    <code className="text-xs font-mono bg-violet-100 text-violet-700 px-1.5 py-0.5 rounded">
                      {currentBusinessInfo?.identifier || 'N/A'}
                    </code>
                    {currentBusinessInfo?.country_label && (
                      <>
                        <span className="text-xs text-muted-foreground">•</span>
                        <span className="text-xs text-slate-500">
                          {currentBusinessInfo.country_label}
                        </span>
                      </>
                    )}
                  </div>
                </div>
              </div>
            </DialogHeader>
          ) : (
            <DialogHeader>
              <div className="mx-auto w-12 h-12 rounded-full bg-gradient-to-br from-blue-100 to-blue-200 flex items-center justify-center mb-2">
                <Download className="w-6 h-6 text-blue-600" />
              </div>
              <DialogTitle className="text-center text-lg">Shkarko Excel</DialogTitle>
              <DialogDescription className="text-center text-sm">
                Po shkarkoni Excel-in e muajit aktual
              </DialogDescription>
            </DialogHeader>
          )}

          <div className={isAccountantOrPro ? "py-1 space-y-2" : "py-3 space-y-3"}>
            {/* Business Selector - Only for Accountants with multiple businesses */}
            {isAccountantOrPro && myBusinesses.length > 1 && (
              <div className="bg-violet-50/70 border border-violet-100 rounded-lg p-2">
                <div className="flex items-center gap-2">
                  <Building2 className="w-4 h-4 text-violet-600 flex-shrink-0" />
                  <select 
                    className="flex-1 p-1.5 rounded border border-violet-200 bg-white text-sm focus:ring-2 focus:ring-violet-300 focus:border-violet-400"
                    value={selectedBusinessId || ''}
                    onChange={(e) => {
                      const biz = myBusinesses.find(b => b.id === e.target.value);
                      if (biz) {
                        setSelectedBusinessId(biz.id);
                        setCurrentBusinessInfo({
                          id: biz.id,
                          name: biz.name,
                          identifier: biz.nipt,
                          country: biz.country,
                          country_label: biz.country_label
                        });
                        fetchExcelPreview(biz.id);
                      }
                    }}
                    data-testid="modal-business-selector"
                  >
                    {myBusinesses.map((biz) => (
                      <option key={biz.id} value={biz.id}>
                        {biz.name} ({biz.nipt})
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            )}

            {/* Period & Total Info - Compact inline for Accountant */}
            {isAccountantOrPro ? (
              <div className="flex items-center justify-between bg-slate-50 border border-slate-100 rounded-lg px-3 py-2">
                <div className="flex items-center gap-4">
                  <div>
                    <span className="text-xs text-slate-500">Periudha</span>
                    <p className="text-sm font-medium text-slate-800">
                      {excelPreview?.period?.display || 'Janar 2026'}
                    </p>
                  </div>
                  <div className="w-px h-8 bg-slate-200" />
                  <div>
                    <span className="text-xs text-slate-500">Totali</span>
                    <p className="text-sm font-bold text-slate-800">
                      {formatAmount(excelPreview?.stats?.total_amount || 0)}
                    </p>
                  </div>
                </div>
                <div className="text-right">
                  <span className="text-xs text-slate-500">TVSH</span>
                  <p className="text-sm font-medium text-slate-600">
                    {formatAmount(excelPreview?.stats?.total_tvsh || 0)}
                  </p>
                </div>
              </div>
            ) : (
              <div className="bg-blue-50 border border-blue-100 rounded-lg p-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm text-blue-700">Periudha:</span>
                  <span className="font-medium text-blue-900">
                    {excelPreview?.period?.display || new Date().toLocaleDateString('sq-AL', { month: 'long', year: 'numeric' })}
                  </span>
                </div>
                <div className="flex items-center justify-between mt-1.5">
                  <span className="text-sm text-blue-700">Totali:</span>
                  <span className="font-medium text-blue-900">
                    {formatAmount(excelPreview?.stats?.total_amount || 0)}
                  </span>
                </div>
              </div>
            )}

            {/* Summary Stats - Compact inline for Accountant */}
            {isAccountantOrPro ? (
              <div className="flex items-center justify-between gap-1">
                <div className="flex-1 text-center py-1.5 px-2 bg-slate-100 rounded">
                  <span className="text-base font-bold text-slate-700">{excelPreview?.stats?.total || invoiceStats.total}</span>
                  <span className="text-xs text-slate-500 ml-1">Fatura</span>
                </div>
                <div className="flex-1 text-center py-1.5 px-2 bg-emerald-50 rounded">
                  <span className="text-base font-bold text-emerald-600">{excelPreview?.stats?.approved || invoiceStats.approved}</span>
                  <span className="text-xs text-emerald-600 ml-1">OK</span>
                </div>
                <div className="flex-1 text-center py-1.5 px-2 bg-amber-50 rounded">
                  <span className="text-base font-bold text-amber-600">{excelPreview?.stats?.pending || invoiceStats.pending}</span>
                  <span className="text-xs text-amber-600 ml-1">Pritje</span>
                </div>
                <div className="flex-1 text-center py-1.5 px-2 bg-red-50 rounded">
                  <span className="text-base font-bold text-red-600">{excelPreview?.stats?.problems || invoiceStats.problems}</span>
                  <span className="text-xs text-red-600 ml-1">⚠️</span>
                </div>
              </div>
            ) : (
              <div className="grid grid-cols-4 gap-2">
                <div className="text-center p-2 bg-muted/50 rounded-lg">
                  <p className="text-lg font-bold">{excelPreview?.stats?.total || invoiceStats.total}</p>
                  <p className="text-xs text-muted-foreground">Fatura</p>
                </div>
                <div className="text-center p-2 bg-emerald-50 rounded-lg">
                  <p className="text-lg font-bold text-emerald-600">{excelPreview?.stats?.approved || invoiceStats.approved}</p>
                  <p className="text-xs text-emerald-600">Aprovuara</p>
                </div>
                <div className="text-center p-2 bg-amber-50 rounded-lg">
                  <p className="text-lg font-bold text-amber-600">{excelPreview?.stats?.pending || invoiceStats.pending}</p>
                  <p className="text-xs text-amber-600">Në Pritje</p>
                </div>
                <div className="text-center p-2 bg-red-50 rounded-lg">
                  <p className="text-lg font-bold text-red-600">{excelPreview?.stats?.problems || invoiceStats.problems}</p>
                  <p className="text-xs text-red-600">Me Probleme</p>
                </div>
              </div>
            )}

            {/* Invoice Preview - Compact Table */}
            <div className="border rounded-lg overflow-hidden">
              <div className="bg-muted/50 px-2.5 py-1.5 text-xs font-medium text-muted-foreground border-b flex justify-between">
                <span>Faturat që do të përfshihen:</span>
                <span className="font-semibold">({excelPreview?.invoices?.length || invoices.length})</span>
              </div>
              <div className={isAccountantOrPro ? "max-h-[140px] overflow-y-auto" : "max-h-[160px] overflow-y-auto"}>
                {/* Compact table header */}
                <div className="grid grid-cols-12 gap-1 px-2.5 py-1 bg-muted/30 text-xs font-medium text-muted-foreground border-b">
                  <div className="col-span-2">Data</div>
                  <div className="col-span-3">Furnitori</div>
                  <div className="col-span-2 text-right">Shuma</div>
                  <div className="col-span-2 text-right">TVSH</div>
                  <div className="col-span-3 text-center">Status</div>
                </div>
                {(excelPreview?.invoices || invoices).slice(0, isAccountantOrPro ? 10 : 15).map((inv) => (
                  <div key={inv.id} className={`grid grid-cols-12 gap-1 px-2.5 py-1 border-b last:border-0 text-xs ${inv.status === 'Me Probleme' ? 'bg-red-50/50' : ''}`}>
                    <div className="col-span-2 text-muted-foreground">{inv.date}</div>
                    <div className="col-span-3 truncate" title={inv.furnitori}>{inv.furnitori?.slice(0,12)}{inv.furnitori?.length > 12 ? '…' : ''}</div>
                    <div className="col-span-2 text-right font-medium">{formatAmount(inv.amount)}</div>
                    <div className="col-span-2 text-right text-muted-foreground">{formatAmount(inv.tvsh)}</div>
                    <div className="col-span-3 flex justify-center">
                      <Badge className={`text-xs py-0 ${getStatusColor(inv.status)}`}>
                        {inv.status === 'Me Probleme' ? '⚠️' : inv.status === 'Aprovuar' ? '✓' : '○'}
                      </Badge>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Footer message - ONLY for Business users, NOT for Accountant */}
            {!isAccountantOrPro && (
              <p className="text-xs text-muted-foreground text-center">
                Ky Excel ruhet në pajisjen tuaj. Nuk dërgohet te kontabilisti.
              </p>
            )}
          </div>

          <DialogFooter className={isAccountantOrPro ? "flex gap-2 pt-2" : "flex gap-3"}>
            <Button 
              variant="outline"
              size={isAccountantOrPro ? "sm" : "default"}
              onClick={() => setShowDownloadModal(false)}
              className="flex-1"
            >
              Anulo
            </Button>
            <Button 
              onClick={handleConfirmDownload}
              disabled={downloadLoading}
              size={isAccountantOrPro ? "sm" : "default"}
              className={isAccountantOrPro 
                ? "flex-1 bg-violet-600 hover:bg-violet-700" 
                : "flex-1 bg-blue-600 hover:bg-blue-700"
              }
            >
              {downloadLoading ? (
                <Loader2 className="w-4 h-4 mr-1.5 animate-spin" />
              ) : (
                <Download className="w-4 h-4 mr-1.5" />
              )}
              Shkarko Excel
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      
      {/* API Access Info Modal */}
      <Dialog open={showApiModal} onOpenChange={setShowApiModal}>
        <DialogContent className="sm:max-w-md" data-testid="api-access-modal">
          <DialogHeader>
            <div className="mx-auto w-14 h-14 rounded-full bg-gradient-to-br from-violet-100 to-violet-200 flex items-center justify-center mb-3">
              <Plug className="w-7 h-7 text-violet-600" />
            </div>
            <DialogTitle className="text-center text-xl">API Akses (Soon)</DialogTitle>
            <DialogDescription className="text-center">
              Integrim teknik për sisteme të jashtme
            </DialogDescription>
          </DialogHeader>

          <div className="py-4 space-y-4">
            <div className="bg-violet-50 border border-violet-100 rounded-lg p-4">
              <p className="text-sm text-violet-900 leading-relaxed">
                Ky funksion mundëson integrim direkt të FinWise me sisteme të tjera përmes API.
              </p>
              <p className="text-sm text-violet-700 mt-3 leading-relaxed">
                I dedikuar për kompani dhe kontabilistë me nevoja teknike.
              </p>
            </div>

            <div className="bg-muted/50 rounded-lg p-4">
              <h4 className="font-medium text-sm mb-2">Përdorime të mundshme:</h4>
              <ul className="text-sm text-muted-foreground space-y-1">
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                  Integrim me ERP
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                  Programe kontabiliteti
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                  Sisteme financiare
                </li>
              </ul>
            </div>

            <div className="flex items-center gap-3 p-3 bg-blue-50 rounded-lg border border-blue-100">
              <Mail className="w-5 h-5 text-blue-600" />
              <div>
                <p className="text-sm font-medium text-blue-900">Kontakto support-in për aktivizim</p>
                <p className="text-xs text-blue-600">support@finwise.al</p>
              </div>
            </div>
          </div>

          <DialogFooter>
            <Button 
              onClick={() => setShowApiModal(false)}
              className="w-full bg-violet-600 hover:bg-violet-700"
            >
              E kuptova
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      
      {/* Invoice Details Modal */}
      <Dialog open={invoiceModalOpen} onOpenChange={setInvoiceModalOpen}>
        <DialogContent className="sm:max-w-[600px]" data-testid="invoice-details-modal">
          <DialogHeader>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className={`w-12 h-12 rounded-lg flex items-center justify-center ${
                  selectedInvoice?.status === 'Me Probleme' 
                    ? 'bg-red-100' 
                    : selectedInvoice?.status === 'Aprovuar'
                    ? 'bg-emerald-100'
                    : 'bg-amber-100'
                }`}>
                  <Receipt className={`w-6 h-6 ${
                    selectedInvoice?.status === 'Me Probleme' 
                      ? 'text-red-600' 
                      : selectedInvoice?.status === 'Aprovuar'
                      ? 'text-emerald-600'
                      : 'text-amber-600'
                  }`} />
                </div>
                <div>
                  <DialogTitle>Detajet e Faturës</DialogTitle>
                  <DialogDescription className="flex items-center gap-2 mt-1">
                    <span>ID: {selectedInvoice?.id}</span>
                    <Badge className={getStatusColor(selectedInvoice?.status || '')}>
                      {selectedInvoice?.status}
                    </Badge>
                  </DialogDescription>
                </div>
              </div>
              
              {/* Edit button - only if user can edit */}
              {!editMode && canBusinessEdit(selectedInvoice) && (
                <Button 
                  variant="outline" 
                  size="sm"
                  onClick={() => setEditMode(true)}
                >
                  <Edit3 className="w-4 h-4 mr-1" />
                  Edito
                </Button>
              )}
            </div>
          </DialogHeader>

          {/* Tabs: Detajet | Historia */}
          <Tabs value={invoiceModalTab} onValueChange={setInvoiceModalTab} className="w-full">
            <TabsList className="grid w-full grid-cols-2">
              <TabsTrigger value="details" className="flex items-center gap-1.5" data-testid="tab-details">
                <Receipt className="w-4 h-4" />
                Detajet
              </TabsTrigger>
              <TabsTrigger value="historia" className="flex items-center gap-1.5" data-testid="tab-historia">
                <History className="w-4 h-4" />
                Historia
              </TabsTrigger>
            </TabsList>

            {/* DETAJET TAB */}
            <TabsContent value="details" className="py-4 space-y-4">
            {/* Locked Warning for Approved Invoices (Business only) */}
            {!isAccountantOrPro && selectedInvoice?.status === 'Aprovuar' && (
              <div className="flex items-center gap-2 p-3 bg-amber-50 rounded-lg border border-amber-200 text-amber-800 text-sm">
                <Lock className="w-4 h-4 flex-shrink-0" />
                <span>E aprovuar — vetëm kontabilisti mund të ndryshojë të dhënat financiare.</span>
              </div>
            )}
            
            {/* Problem Comment Alert */}
            {selectedInvoice?.status === 'Me Probleme' && selectedInvoice?.problem_comment && (
              <div className="flex items-start gap-2 p-3 bg-red-50 rounded-lg border border-red-200 text-red-800">
                <AlertTriangle className="w-4 h-4 flex-shrink-0 mt-0.5" />
                <div>
                  <p className="text-sm font-medium">Koment nga Kontabilisti:</p>
                  <p className="text-sm mt-1">{selectedInvoice.problem_comment}</p>
                </div>
              </div>
            )}

            {/* Invoice Fields */}
            <div className="grid grid-cols-2 gap-4">
              {/* Date */}
              <div className="space-y-2">
                <Label htmlFor="detail-date" className="flex items-center gap-1">
                  <Calendar className="w-3 h-3" />
                  Data
                </Label>
                {editMode ? (
                  <Input
                    id="detail-date"
                    type="date"
                    value={editForm.date}
                    onChange={(e) => setEditForm({...editForm, date: e.target.value})}
                  />
                ) : (
                  <p className="text-sm font-medium p-2 bg-muted/50 rounded">{selectedInvoice?.date}</p>
                )}
              </div>

              {/* Supplier */}
              <div className="space-y-2">
                <Label htmlFor="detail-furnitori">Furnitori</Label>
                {editMode ? (
                  <Input
                    id="detail-furnitori"
                    value={editForm.furnitori}
                    onChange={(e) => setEditForm({...editForm, furnitori: e.target.value})}
                    placeholder="Emri i furnitorit"
                  />
                ) : (
                  <p className="text-sm font-medium p-2 bg-muted/50 rounded">{selectedInvoice?.furnitori}</p>
                )}
              </div>
            </div>

            {/* NEW: Supplier Tax ID and Invoice Number - Required fields */}
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="detail-nipt" className="flex items-center gap-1">
                  NIPT i Furnitorit
                  {editMode && <span className="text-red-500">*</span>}
                </Label>
                {editMode ? (
                  <Input
                    id="detail-nipt"
                    value={editForm.supplier_tax_id}
                    onChange={(e) => setEditForm({...editForm, supplier_tax_id: e.target.value})}
                    placeholder="L12345678A"
                  />
                ) : (
                  <p className="text-sm font-medium p-2 bg-muted/50 rounded">
                    {selectedInvoice?.supplier_tax_id || <span className="text-muted-foreground italic">Pa përcaktuar</span>}
                  </p>
                )}
              </div>
              <div className="space-y-2">
                <Label htmlFor="detail-inv-num" className="flex items-center gap-1">
                  Nr. Faturës së Furnitorit
                  {editMode && <span className="text-red-500">*</span>}
                </Label>
                {editMode ? (
                  <Input
                    id="detail-inv-num"
                    value={editForm.supplier_invoice_number}
                    onChange={(e) => setEditForm({...editForm, supplier_invoice_number: e.target.value})}
                    placeholder="F-00123"
                  />
                ) : (
                  <p className="text-sm font-medium p-2 bg-muted/50 rounded">
                    {selectedInvoice?.supplier_invoice_number || <span className="text-muted-foreground italic">Pa përcaktuar</span>}
                  </p>
                )}
              </div>
            </div>

            {/* Description */}
            <div className="space-y-2">
              <Label htmlFor="detail-pershkrimi">Përshkrimi / Aktiviteti</Label>
              {editMode ? (
                <Input
                  id="detail-pershkrimi"
                  value={editForm.pershkrimi}
                  onChange={(e) => setEditForm({...editForm, pershkrimi: e.target.value})}
                  placeholder="Për çfarë është kjo faturë?"
                />
              ) : (
                <p className="text-sm font-medium p-2 bg-muted/50 rounded">{selectedInvoice?.pershkrimi}</p>
              )}
            </div>

            {/* Amount & VAT */}
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="detail-amount" className="flex items-center gap-1">
                  Shuma (€)
                  {!isAccountantOrPro && selectedInvoice?.status === 'Aprovuar' && (
                    <Lock className="w-3 h-3 text-amber-500" />
                  )}
                </Label>
                {editMode && canBusinessEdit(selectedInvoice) ? (
                  <Input
                    id="detail-amount"
                    type="number"
                    step="0.01"
                    value={editForm.amount}
                    onChange={(e) => setEditForm({...editForm, amount: e.target.value})}
                  />
                ) : (
                  <p className="text-sm font-medium p-2 bg-muted/50 rounded">
                    {formatAmount(selectedInvoice?.amount)}
                  </p>
                )}
              </div>
              <div className="space-y-2">
                <Label htmlFor="detail-tvsh" className="flex items-center gap-1">
                  TVSH (€)
                  {!isAccountantOrPro && selectedInvoice?.status === 'Aprovuar' && (
                    <Lock className="w-3 h-3 text-amber-500" />
                  )}
                </Label>
                {editMode && canBusinessEdit(selectedInvoice) ? (
                  <Input
                    id="detail-tvsh"
                    type="number"
                    step="0.01"
                    value={editForm.tvsh}
                    onChange={(e) => setEditForm({...editForm, tvsh: e.target.value})}
                  />
                ) : (
                  <p className="text-sm font-medium p-2 bg-muted/50 rounded">
                    {formatAmount(selectedInvoice?.tvsh)}
                  </p>
                )}
              </div>
            </div>

            {/* Business Note (when editing) - BUSINESS ONLY */}
            {editMode && !isAccountantOrPro && (
              <div className="space-y-2">
                <Label htmlFor="detail-note" className="flex items-center gap-1">
                  <MessageSquare className="w-3 h-3" />
                  Shënim për Kontabilistin (opsional)
                </Label>
                <Textarea
                  id="detail-note"
                  placeholder="Shtoni një shënim nëse dëshironi..."
                  value={editForm.businessNote}
                  onChange={(e) => setEditForm({...editForm, businessNote: e.target.value})}
                  rows={2}
                />
              </div>
            )}

            {/* Business Note - ACCOUNTANT sees as read-only */}
            {isAccountantOrPro && selectedInvoice?.business_note && (
              <div className="space-y-2 p-3 bg-blue-50 rounded-lg border border-blue-100">
                <Label className="flex items-center gap-1 text-blue-700">
                  <MessageSquare className="w-3 h-3" />
                  Shënim nga Biznesi
                </Label>
                <p className="text-sm text-blue-900">{selectedInvoice.business_note}</p>
              </div>
            )}

            {/* ACCOUNTANT-ONLY Fields: Invoice Type & VAT Rate */}
            {isAccountantOrPro && (
              <div className="space-y-4 pt-3 border-t">
                <h4 className="text-sm font-medium text-violet-700 flex items-center gap-1">
                  <Calculator className="w-4 h-4" />
                  Kategorizimi (Vetëm Kontabilisti)
                </h4>
                
                <div className="grid grid-cols-2 gap-4">
                  {/* Invoice Type */}
                  <div className="space-y-2">
                    <Label htmlFor="detail-type">Tipi i Faturës</Label>
                    {editMode ? (
                      <select
                        id="detail-type"
                        value={editForm.invoice_type}
                        onChange={(e) => setEditForm({...editForm, invoice_type: e.target.value})}
                        className="w-full p-2 border rounded-md text-sm"
                      >
                        <option value="">Zgjidhni...</option>
                        <option value="EXPENSE">Shpenzim</option>
                        <option value="SERVICE">Shërbim</option>
                        <option value="GOODS">Mall</option>
                        <option value="INVESTMENT">Investim</option>
                      </select>
                    ) : (
                      <p className="text-sm font-medium p-2 bg-violet-50 rounded">
                        {selectedInvoice?.invoice_type === 'EXPENSE' ? 'Shpenzim' :
                         selectedInvoice?.invoice_type === 'SERVICE' ? 'Shërbim' :
                         selectedInvoice?.invoice_type === 'GOODS' ? 'Mall' :
                         selectedInvoice?.invoice_type === 'INVESTMENT' ? 'Investim' :
                         <span className="text-muted-foreground italic">Pa përcaktuar</span>}
                      </p>
                    )}
                  </div>

                  {/* VAT Rate */}
                  <div className="space-y-2">
                    <Label htmlFor="detail-vat-rate">Norma TVSH</Label>
                    {editMode ? (
                      <select
                        id="detail-vat-rate"
                        value={editForm.vat_rate}
                        onChange={(e) => setEditForm({...editForm, vat_rate: e.target.value})}
                        className="w-full p-2 border rounded-md text-sm"
                      >
                        <option value="">Zgjidhni...</option>
                        <option value="18">18%</option>
                        <option value="8">8%</option>
                        <option value="0">0% (Pa TVSH)</option>
                      </select>
                    ) : (
                      <p className="text-sm font-medium p-2 bg-violet-50 rounded">
                        {selectedInvoice?.vat_rate !== undefined && selectedInvoice?.vat_rate !== null 
                          ? `${selectedInvoice.vat_rate}%` 
                          : <span className="text-muted-foreground italic">Pa përcaktuar</span>}
                      </p>
                    )}
                  </div>
                </div>

                {/* Net Amount (calculated, read-only) */}
                {(selectedInvoice?.net_amount !== undefined || (selectedInvoice?.amount && selectedInvoice?.tvsh !== undefined)) && (
                  <div className="space-y-2">
                    <Label className="flex items-center gap-1">
                      Shuma Neto (pa TVSH)
                    </Label>
                    <p className="text-sm font-medium p-2 bg-violet-50 rounded">
                      {formatAmount(selectedInvoice?.net_amount || (selectedInvoice?.amount - selectedInvoice?.tvsh))}
                    </p>
                  </div>
                )}
              </div>
            )}

            {/* Audit Info */}
            {selectedInvoice?.approved_by && (
              <div className="text-xs text-muted-foreground border-t pt-3">
                <span>Aprovuar nga: {selectedInvoice.approved_by}</span>
                {selectedInvoice.approved_at && (
                  <span> • {new Date(selectedInvoice.approved_at).toLocaleDateString('sq-AL')}</span>
                )}
              </div>
            )}
            </TabsContent>

            {/* HISTORIA TAB */}
            <TabsContent value="historia" className="py-4 space-y-4" data-testid="historia-tab-content">
              {auditLogsLoading ? (
                <div className="flex items-center justify-center py-8">
                  <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
                  <span className="ml-2 text-sm text-muted-foreground">Duke ngarkuar historinë...</span>
                </div>
              ) : invoiceAuditLogs.length === 0 ? (
                <div className="text-center py-8">
                  <History className="w-12 h-12 mx-auto text-muted-foreground/50 mb-3" />
                  <p className="text-muted-foreground">Asnjë histori e disponueshme</p>
                  <p className="text-xs text-muted-foreground mt-1">Ndryshimet do të shfaqen këtu</p>
                </div>
              ) : (
                <div className="relative">
                  {/* Timeline line */}
                  <div className="absolute left-4 top-0 bottom-0 w-0.5 bg-gradient-to-b from-blue-200 via-slate-200 to-transparent" />
                  
                  {/* Audit log entries */}
                  <div className="space-y-4">
                    {invoiceAuditLogs.map((log, index) => {
                      // Determine icon and color based on action type
                      const getActionStyle = (actionType) => {
                        const type = actionType?.toLowerCase() || '';
                        if (type.includes('create') || type.includes('krijua')) {
                          return { bg: 'bg-emerald-100', icon: 'text-emerald-600', label: 'U krijua' };
                        }
                        if (type.includes('approve') || type.includes('aprovua')) {
                          return { bg: 'bg-green-100', icon: 'text-green-600', label: 'U aprovua' };
                        }
                        if (type.includes('reject') || type.includes('problem')) {
                          return { bg: 'bg-red-100', icon: 'text-red-600', label: 'Me probleme' };
                        }
                        if (type.includes('update') || type.includes('edit') || type.includes('ndrysh')) {
                          return { bg: 'bg-blue-100', icon: 'text-blue-600', label: 'U modifikua' };
                        }
                        if (type.includes('submit') || type.includes('dorëzo')) {
                          return { bg: 'bg-amber-100', icon: 'text-amber-600', label: 'U dorëzua' };
                        }
                        return { bg: 'bg-slate-100', icon: 'text-slate-600', label: actionType };
                      };
                      
                      const style = getActionStyle(log.action_type);
                      const timestamp = log.created_at || log.timestamp;
                      
                      return (
                        <div key={log.id || index} className="relative pl-10" data-testid={`audit-log-${index}`}>
                          {/* Timeline dot */}
                          <div className={`absolute left-2 w-5 h-5 rounded-full ${style.bg} flex items-center justify-center ring-4 ring-white`}>
                            <div className={`w-2 h-2 rounded-full ${style.icon.replace('text-', 'bg-')}`} />
                          </div>
                          
                          {/* Log card */}
                          <div className="bg-muted/30 rounded-lg p-3 border border-muted/50">
                            <div className="flex items-center justify-between mb-2">
                              <div className="flex items-center gap-2">
                                <Badge variant="secondary" className={`text-xs ${style.bg} ${style.icon} border-0`}>
                                  {style.label}
                                </Badge>
                                {log.actor_role && (
                                  <span className="text-xs text-muted-foreground flex items-center gap-1">
                                    <UserCircle className="w-3 h-3" />
                                    {log.actor_name || log.actor_role}
                                  </span>
                                )}
                              </div>
                              <span className="text-xs text-muted-foreground">
                                {timestamp ? new Date(timestamp).toLocaleString('sq-AL', {
                                  day: '2-digit',
                                  month: 'short',
                                  year: 'numeric',
                                  hour: '2-digit',
                                  minute: '2-digit'
                                }) : '-'}
                              </span>
                            </div>
                            
                            {/* Summary or changes */}
                            {log.summary && (
                              <p className="text-sm text-foreground">{log.summary}</p>
                            )}
                            
                            {/* Field changes - filter out undefined/null values */}
                            {log.changes && log.changes.length > 0 && (() => {
                              // Filter changes that have meaningful values
                              const validChanges = log.changes.filter(change => {
                                const newVal = change.new_value;
                                const oldVal = change.old_value;
                                // Skip if both are undefined/null/empty
                                const hasNewValue = newVal !== undefined && newVal !== null && newVal !== '' && newVal !== 'undefined';
                                const hasOldValue = oldVal !== undefined && oldVal !== null && oldVal !== '' && oldVal !== 'undefined';
                                return hasNewValue || hasOldValue;
                              });
                              
                              if (validChanges.length === 0) return null;
                              
                              return (
                                <div className="mt-2 space-y-1">
                                  {validChanges.map((change, cIndex) => {
                                    const formatValue = (val) => {
                                      if (val === undefined || val === null || val === '' || val === 'undefined') {
                                        return '(bosh)';
                                      }
                                      return String(val);
                                    };
                                    
                                    return (
                                      <div key={cIndex} className="text-xs bg-white/50 rounded px-2 py-1 flex items-center gap-2">
                                        <span className="font-medium text-slate-600">{change.field}:</span>
                                        {change.old_value && change.old_value !== 'undefined' && (
                                          <span className="line-through text-red-500/70">{formatValue(change.old_value)}</span>
                                        )}
                                        <span className="text-emerald-600">→ {formatValue(change.new_value)}</span>
                                      </div>
                                    );
                                  })}
                                </div>
                              );
                            })()}
                            
                            {/* Metadata comment */}
                            {(log.metadata?.comment || log.metadata?.reason) && (
                              <div className="mt-2 p-2 bg-blue-50 rounded border-l-2 border-blue-300 text-sm">
                                <span className="text-blue-700">{log.metadata.comment || log.metadata.reason}</span>
                              </div>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </TabsContent>
          </Tabs>

          <DialogFooter className="flex gap-2">
            {editMode ? (
              <>
                <Button 
                  variant="outline"
                  onClick={() => setEditMode(false)}
                  className="flex-1"
                >
                  <X className="w-4 h-4 mr-1" />
                  Anulo
                </Button>
                <Button 
                  onClick={handleSaveInvoice}
                  disabled={saveLoading}
                  className="flex-1 bg-emerald-600 hover:bg-emerald-700"
                >
                  {saveLoading ? (
                    <Loader2 className="w-4 h-4 mr-1 animate-spin" />
                  ) : (
                    <Save className="w-4 h-4 mr-1" />
                  )}
                  Ruaj
                </Button>
              </>
            ) : (
              <Button 
                variant="outline"
                onClick={handleCloseInvoiceModal}
                className="w-full"
              >
                Mbyll
              </Button>
            )}
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* NIPT Management Modal - Only for Accountants */}
      {isAccountantOrPro && (
        <NIPTManagementModal
          isOpen={showNIPTModal}
          onClose={() => setShowNIPTModal(false)}
          userId={CURRENT_USER_ID}
          userRole={userRole}
          onUpdate={() => {
            fetchEligibility();
            fetchUserInfo();
          }}
        />
      )}

      {/* Add Business Modal - For Accountants/Kontabilist PRO */}
      <Dialog open={showAddBusinessModal} onOpenChange={setShowAddBusinessModal}>
        <DialogContent className="sm:max-w-[480px]" data-testid="add-business-modal">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-violet-500 to-violet-600 flex items-center justify-center">
                <Plus className="w-5 h-5 text-white" />
              </div>
              Shto Biznes të Ri
            </DialogTitle>
            <DialogDescription>
              Shtoni një biznes të ri për ta menaxhuar. Pasi të verifikohet nga administratori, biznesi do të llogaritet drejt planit falas.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-4 py-4">
            {/* Business Name */}
            <div className="space-y-2">
              <Label htmlFor="add-biz-name">
                Emri i Biznesit <span className="text-red-500">*</span>
              </Label>
              <Input
                id="add-biz-name"
                placeholder="p.sh. ABC Trading SH.P.K"
                value={addBusinessForm.businessName}
                onChange={(e) => setAddBusinessForm({...addBusinessForm, businessName: e.target.value})}
                data-testid="add-biz-name-input"
              />
            </div>

            {/* Country */}
            <div className="space-y-2">
              <Label htmlFor="add-biz-country">
                Vendi <span className="text-red-500">*</span>
              </Label>
              <Select 
                value={addBusinessForm.country} 
                onValueChange={(val) => setAddBusinessForm({...addBusinessForm, country: val})}
              >
                <SelectTrigger id="add-biz-country" data-testid="add-biz-country-select">
                  <SelectValue placeholder="Zgjidhni vendin" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="KOSOVO">Kosovë (NUI)</SelectItem>
                  <SelectItem value="ALBANIA">Shqipëri (NIPT)</SelectItem>
                  <SelectItem value="NORTH_MACEDONIA">Maqedoni e Veriut (EDB)</SelectItem>
                  <SelectItem value="MONTENEGRO">Mali i Zi (PIB)</SelectItem>
                </SelectContent>
              </Select>
            </div>

            {/* Business Identifier */}
            <div className="space-y-2">
              <Label htmlFor="add-biz-id">
                {addBusinessForm.country === 'KOSOVO' ? 'NUI' : 
                 addBusinessForm.country === 'ALBANIA' ? 'NIPT' :
                 addBusinessForm.country === 'NORTH_MACEDONIA' ? 'EDB' :
                 addBusinessForm.country === 'MONTENEGRO' ? 'PIB' : 'Identifikuesi'} <span className="text-red-500">*</span>
              </Label>
              <Input
                id="add-biz-id"
                placeholder={
                  addBusinessForm.country === 'KOSOVO' ? 'p.sh. 810123456' :
                  addBusinessForm.country === 'ALBANIA' ? 'p.sh. K12345678A' :
                  addBusinessForm.country === 'NORTH_MACEDONIA' ? 'p.sh. MK1234567890123' :
                  addBusinessForm.country === 'MONTENEGRO' ? 'p.sh. 12345678' : 'Vendosni identifikuesin'
                }
                value={addBusinessForm.businessIdentifier}
                onChange={(e) => setAddBusinessForm({...addBusinessForm, businessIdentifier: e.target.value.toUpperCase()})}
                className="font-mono"
                data-testid="add-biz-id-input"
              />
              <p className="text-xs text-muted-foreground">
                Ky identifikues nuk mund të ndryshohet pas verifikimit.
              </p>
            </div>

            {/* Email (Optional) */}
            <div className="space-y-2">
              <Label htmlFor="add-biz-email">
                Email i Biznesit (opsional)
              </Label>
              <Input
                id="add-biz-email"
                type="email"
                placeholder="p.sh. info@biznesi.com"
                value={addBusinessForm.email}
                onChange={(e) => setAddBusinessForm({...addBusinessForm, email: e.target.value})}
                data-testid="add-biz-email-input"
              />
              <p className="text-xs text-muted-foreground">
                Biznesi do të marrë një ftesë për tu regjistruar në FinWise.
              </p>
            </div>
          </div>

          <DialogFooter className="gap-2">
            <Button
              variant="outline"
              onClick={() => {
                setShowAddBusinessModal(false);
                setAddBusinessForm({ businessName: '', country: '', businessIdentifier: '', email: '' });
              }}
            >
              Anulo
            </Button>
            <Button
              onClick={handleAddBusiness}
              disabled={addBusinessLoading || !addBusinessForm.businessName || !addBusinessForm.country || !addBusinessForm.businessIdentifier}
              className="bg-violet-600 hover:bg-violet-700"
              data-testid="btn-submit-add-business"
            >
              {addBusinessLoading ? (
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
              ) : (
                <Plus className="w-4 h-4 mr-2" />
              )}
              Shto Biznes
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* PRO Invoice Form Modal */}
      <ProInvoiceForm
        isOpen={proInvoiceFormOpen}
        onClose={() => {
          setProInvoiceFormOpen(false);
          setEditingInvoice(null);
        }}
        onSave={handleProInvoiceSave}
        invoice={editingInvoice}
        userId={CURRENT_USER_ID}
        userRole={userRole}
      />

      {/* Staff Work Drawer - Opens when clicking on a staff member */}
      <StaffWorkDrawer
        isOpen={staffDrawerOpen}
        onClose={() => {
          setStaffDrawerOpen(false);
          setSelectedStaffId(null);
        }}
        staffMember={firmStaff.find(m => m.user_id === selectedStaffId)}
        workItems={staffWorkItems}
        userId={CURRENT_USER_ID}
        userRole={userRole}
        isOwner={isKontabilistPro}
        onRefresh={() => {
          fetchStaffWorkItems(selectedStaffId);
          fetchFirmActivity();
        }}
      />

      {/* Activity Work Drawer - Opens when clicking on activity item */}
      <StaffWorkDrawer
        isOpen={activityDrawerOpen}
        onClose={() => {
          setActivityDrawerOpen(false);
          setSelectedActivityItem(null);
        }}
        staffMember={selectedActivityItem ? {
          name: selectedActivityItem.staff_name || selectedActivityItem.created_by_name || 'Punëtori',
          email: ''
        } : null}
        workItems={selectedActivityItem ? [selectedActivityItem] : []}
        userId={CURRENT_USER_ID}
        userRole={userRole}
        isOwner={isKontabilistPro}
        onRefresh={() => {
          fetchFirmActivity();
        }}
      />

      {/* Staff Invite Modal */}
      <Dialog open={staffInviteModalOpen} onOpenChange={setStaffInviteModalOpen}>
        <DialogContent className="sm:max-w-[400px]">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Users className="w-5 h-5 text-purple-600" />
              Shto Staf të Ri
            </DialogTitle>
            <DialogDescription>
              Ftoni një punëtor të ri në zyrën tuaj. Ata do të marrin email me link regjistrimi.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div className="space-y-2">
              <Label htmlFor="invite-email">Email *</Label>
              <Input
                id="invite-email"
                type="email"
                placeholder="email@shembull.com"
                value={inviteEmail}
                onChange={(e) => setInviteEmail(e.target.value)}
                disabled={inviteLoading}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="invite-name">Emri (opsional)</Label>
              <Input
                id="invite-name"
                type="text"
                placeholder="p.sh. Arta Berisha"
                value={inviteName}
                onChange={(e) => setInviteName(e.target.value)}
                disabled={inviteLoading}
              />
            </div>
            <p className="text-xs text-muted-foreground">
              Punëtori do të regjistrohet si STAF dhe nuk do të paguajë - 
              llogaria mbulohet nga plani juaj PRO.
            </p>
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => {
                setStaffInviteModalOpen(false);
                setInviteEmail('');
                setInviteName('');
              }}
              disabled={inviteLoading}
            >
              Anulo
            </Button>
            <Button
              className="bg-purple-600 hover:bg-purple-700"
              onClick={handleCreateStaffInvite}
              disabled={inviteLoading || !inviteEmail.trim()}
            >
              {inviteLoading ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  Duke dërguar...
                </>
              ) : (
                <>
                  <Send className="w-4 h-4 mr-2" />
                  Dërgo Ftesë
                </>
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* =========================================== */}
      {/* STAFF: Rejected Work Item Modal */}
      {/* =========================================== */}
      <Dialog open={rejectedItemModalOpen} onOpenChange={setRejectedItemModalOpen}>
        <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <AlertTriangle className="w-5 h-5 text-red-500" />
              Punë e Refuzuar
            </DialogTitle>
            <DialogDescription>
              Korrigjoni të dhënat dhe ridërgoni për aprovim
            </DialogDescription>
          </DialogHeader>

          {selectedRejectedItem && (
            <div className="space-y-4">
              {/* Rejection Info - Read Only */}
              <div className="p-4 rounded-lg bg-red-50 border border-red-200">
                <h4 className="font-medium text-red-700 mb-2 flex items-center gap-2">
                  <X className="w-4 h-4" />
                  Arsyeja e Refuzimit
                </h4>
                <p className="text-sm text-red-600 italic">
                  &ldquo;{selectedRejectedItem.rejection_comment || 'Pa koment'}&rdquo;
                </p>
                <div className="flex items-center gap-4 mt-3 text-xs text-red-500">
                  <span className="flex items-center gap-1">
                    <UserCircle className="w-3 h-3" />
                    {selectedRejectedItem.rejected_by || 'Owner'}
                  </span>
                  <span className="flex items-center gap-1">
                    <Calendar className="w-3 h-3" />
                    {selectedRejectedItem.rejected_at 
                      ? new Date(selectedRejectedItem.rejected_at).toLocaleString('sq-AL')
                      : '-'}
                  </span>
                </div>
              </div>

              {/* Work Item Details */}
              <div className="space-y-3">
                <div>
                  <Label className="text-xs text-muted-foreground">Titulli / Përshkrimi</Label>
                  <p className="text-sm font-medium">{selectedRejectedItem.title || selectedRejectedItem.description || '-'}</p>
                </div>
                
                <div>
                  <Label className="text-xs text-muted-foreground">Lloji i Punës</Label>
                  <p className="text-sm">{selectedRejectedItem.work_type || '-'}</p>
                </div>

                {/* Files/Documents */}
                {selectedRejectedItem.files && selectedRejectedItem.files.length > 0 && (
                  <div>
                    <Label className="text-xs text-muted-foreground">Dokumentet</Label>
                    <div className="flex flex-wrap gap-2 mt-1">
                      {selectedRejectedItem.files.map((file, idx) => (
                        <Badge key={idx} variant="secondary" className="text-xs">
                          {file.filename || file.name || `Dokument ${idx + 1}`}
                        </Badge>
                      ))}
                    </div>
                  </div>
                )}

                {/* Associated Invoices */}
                {selectedRejectedItem.invoice_ids && selectedRejectedItem.invoice_ids.length > 0 && (
                  <div>
                    <Label className="text-xs text-muted-foreground">Faturat e Lidhura</Label>
                    <p className="text-sm">{selectedRejectedItem.invoice_ids.length} fatura</p>
                  </div>
                )}
              </div>

              {/* Edit Section */}
              <div className="pt-4 border-t">
                <Label className="text-xs text-muted-foreground mb-2 block">
                  Koment për Ridërgesën (opsionale)
                </Label>
                <Textarea
                  id="resubmit-comment"
                  placeholder="Shpjegoni çfarë keni korrigjuar..."
                  className="min-h-[80px]"
                  defaultValue=""
                />
              </div>
            </div>
          )}

          <DialogFooter className="flex gap-2 pt-4">
            <Button
              variant="outline"
              onClick={() => {
                setRejectedItemModalOpen(false);
                setSelectedRejectedItem(null);
              }}
            >
              Mbyll
            </Button>
            <Button
              onClick={() => {
                const comment = document.getElementById('resubmit-comment')?.value || '';
                handleResubmitWorkItem(selectedRejectedItem.id, comment);
              }}
              disabled={resubmitLoading}
              className="bg-emerald-600 hover:bg-emerald-700"
              data-testid="btn-resubmit-work"
            >
              {resubmitLoading ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  Duke ridërguar...
                </>
              ) : (
                <>
                  <Send className="w-4 h-4 mr-2" />
                  Ruaj & Ridërgo
                </>
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      
      {/* Toast notifications */}
      <Toaster />
    </div>
  );
};

export default DashboardPage;
