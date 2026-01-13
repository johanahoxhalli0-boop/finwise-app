import React, { useState, useEffect, useCallback } from 'react';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { useToast } from '@/hooks/use-toast';
import { 
  Building2, 
  CheckCircle2, 
  Clock, 
  AlertTriangle, 
  Shield, 
  Loader2,
  FileText,
  Save,
  RefreshCw,
  Info,
  X,
  Sparkles
} from 'lucide-react';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// NIPT format: Albanian NIPT is Letter + 8 digits + Letter (e.g., K12345678A)
const NIPT_REGEX = /^[A-Z]\d{8}[A-Z]$/;

const NIPTManagementModal = ({ 
  isOpen, 
  onClose, 
  userId, 
  userRole,
  onUpdate 
}) => {
  const { toast } = useToast();
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [businesses, setBusinesses] = useState([]);
  const [eligibilityData, setEligibilityData] = useState(null);
  const [editingBusinessId, setEditingBusinessId] = useState(null);
  const [editNipt, setEditNipt] = useState('');
  const [niptError, setNiptError] = useState('');
  
  const isAccountant = userRole === 'accountant';

  // Fetch linked businesses and eligibility
  const fetchData = useCallback(async () => {
    if (!userId) return;
    
    setLoading(true);
    try {
      if (isAccountant) {
        // For accountants, get linked businesses and NEW status endpoint
        const [bizResponse, statusResponse] = await Promise.all([
          axios.get(`${API}/accountant/linked-businesses`, { params: { user_id: userId } }),
          axios.get(`${API}/accountant/status`, { params: { user_id: userId } })
        ]);
        setBusinesses(bizResponse.data.businesses || []);
        
        // Map new status format to eligibility data
        const statusData = statusResponse.data;
        setEligibilityData({
          qualifying_business_count: statusData.qualified_business_count,
          total_linked_count: bizResponse.data.businesses?.length || 0,
          required_for_free: statusData.threshold,
          is_free_eligible: statusData.free_eligible,
          grace_active: statusData.grace_active,
          grace_until: statusData.grace_until,
          days_left_in_grace: statusData.days_left_in_grace,
          businesses_needed: statusData.businesses_needed,
          free_since: statusData.free_since
        });
      } else {
        // For business users, get their own business
        const bizResponse = await axios.get(`${API}/businesses/current`, { params: { user_id: userId } });
        if (bizResponse.data && bizResponse.data.id) {
          // Get full NIPT status
          const statusResponse = await axios.get(`${API}/businesses/${bizResponse.data.id}/nipt-status`);
          setBusinesses([statusResponse.data]);
        } else {
          setBusinesses([]);
        }
      }
    } catch (err) {
      console.error('Error fetching data:', err);
      toast({
        title: "Gabim",
        description: "Nuk u ngarkuan të dhënat e bizneseve",
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  }, [userId, isAccountant, toast]);

  useEffect(() => {
    if (isOpen) {
      fetchData();
    }
  }, [isOpen, fetchData]);

  // Validate NIPT format
  const validateNipt = (nipt) => {
    const cleaned = nipt.trim().toUpperCase();
    if (!cleaned) {
      return { valid: false, error: 'NIPT nuk mund të jetë bosh' };
    }
    if (!NIPT_REGEX.test(cleaned)) {
      return { valid: false, error: 'Formati: Shkronjë + 8 shifra + Shkronjë (p.sh. K12345678A)' };
    }
    return { valid: true, error: '' };
  };

  // Handle NIPT change in edit mode
  const handleNiptChange = (value) => {
    const cleaned = value.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 10);
    setEditNipt(cleaned);
    
    if (cleaned.length > 0) {
      const validation = validateNipt(cleaned);
      setNiptError(validation.valid ? '' : validation.error);
    } else {
      setNiptError('');
    }
  };

  // Save NIPT for a business
  const handleSaveNipt = async (businessId) => {
    const validation = validateNipt(editNipt);
    if (!validation.valid) {
      setNiptError(validation.error);
      return;
    }

    setSaving(true);
    try {
      await axios.post(`${API}/businesses/${businessId}/set-nipt`, {
        nipt: editNipt.toUpperCase()
      }, {
        params: { user_id: userId }
      });

      toast({
        title: "✅ NIPT u ruajt",
        description: "NIPT-i u vendos me sukses. Tani duhet të verifikohet.",
      });

      setEditingBusinessId(null);
      setEditNipt('');
      fetchData();
      onUpdate?.();
    } catch (err) {
      const errorMsg = err.response?.data?.detail || 'Gabim në ruajtjen e NIPT-it';
      toast({
        title: "Gabim",
        description: errorMsg,
        variant: "destructive",
      });
      setNiptError(errorMsg);
    } finally {
      setSaving(false);
    }
  };

  // Request NIPT verification
  const handleRequestVerification = async (businessId) => {
    setSaving(true);
    try {
      await axios.post(`${API}/businesses/${businessId}/request-verification`, null, {
        params: { user_id: userId }
      });

      toast({
        title: "✅ Kërkesa u dërgua",
        description: "Kërkesa për verifikim u regjistrua. Administratori do ta shqyrtojë.",
      });

      fetchData();
    } catch (err) {
      toast({
        title: "Gabim",
        description: err.response?.data?.detail || 'Gabim në dërgimin e kërkesës',
        variant: "destructive",
      });
    } finally {
      setSaving(false);
    }
  };

  // Get status badge for a business
  const getStatusBadge = (business) => {
    if (business.nipt_verified) {
      return (
        <Badge className="bg-emerald-100 text-emerald-700 border-emerald-200">
          <CheckCircle2 className="w-3 h-3 mr-1" />
          I Verifikuar
        </Badge>
      );
    }
    if (business.nipt_verification_requested) {
      return (
        <Badge className="bg-amber-100 text-amber-700 border-amber-200">
          <Clock className="w-3 h-3 mr-1" />
          Në Pritje
        </Badge>
      );
    }
    if (business.nipt) {
      return (
        <Badge className="bg-blue-100 text-blue-700 border-blue-200">
          <FileText className="w-3 h-3 mr-1" />
          I Paverifikuar
        </Badge>
      );
    }
    return (
      <Badge className="bg-gray-100 text-gray-600 border-gray-200">
        <AlertTriangle className="w-3 h-3 mr-1" />
        Pa NIPT
      </Badge>
    );
  };

  // Get qualifying status for accountant view
  const getQualifyingBadge = (business) => {
    if (!isAccountant) return null;
    
    if (business.is_qualifying) {
      return (
        <Badge className="bg-emerald-50 text-emerald-600 border-emerald-200 ml-2">
          <Sparkles className="w-3 h-3 mr-1" />
          I Kualifikuar
        </Badge>
      );
    }
    
    // Show why not qualifying
    const reasons = [];
    if (!business.nipt_verified) reasons.push("NIPT i paverifikuar");
    if (!business.is_paid_active) reasons.push("Pa abonim aktiv");
    
    return (
      <TooltipProvider>
        <Tooltip>
          <TooltipTrigger>
            <Badge className="bg-gray-50 text-gray-500 border-gray-200 ml-2">
              <X className="w-3 h-3 mr-1" />
              Jo i kualifikuar
            </Badge>
          </TooltipTrigger>
          <TooltipContent>
            <p className="text-xs">{reasons.join(', ')}</p>
          </TooltipContent>
        </Tooltip>
      </TooltipProvider>
    );
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-[700px] max-h-[85vh] overflow-y-auto" data-testid="nipt-management-modal">
        <DialogHeader>
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-violet-500 to-purple-600 flex items-center justify-center">
              <Shield className="w-6 h-6 text-white" />
            </div>
            <div>
              <DialogTitle className="text-xl">Menaxhimi i NIPT</DialogTitle>
              <DialogDescription>
                {isAccountant 
                  ? 'Shiko statusin e NIPT-it për bizneset e lidhura'
                  : 'Vendos dhe verifiko NIPT-in e biznesit tuaj'
                }
              </DialogDescription>
            </div>
          </div>
        </DialogHeader>

        {/* Eligibility Counter for Accountants */}
        {isAccountant && eligibilityData && (
          <>
            {/* Hide banner completely when >= 10 qualified AND not in grace */}
            {(!eligibilityData.is_free_eligible || eligibilityData.grace_active || eligibilityData.qualifying_business_count < eligibilityData.required_for_free) && (
              <div className={`p-4 rounded-lg border ${
                eligibilityData.is_free_eligible && !eligibilityData.grace_active
                  ? 'bg-emerald-50 border-emerald-200' 
                  : eligibilityData.grace_active
                    ? 'bg-orange-50 border-orange-200'
                    : 'bg-amber-50 border-amber-200'
              }`}>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Sparkles className={`w-5 h-5 ${
                      eligibilityData.is_free_eligible && !eligibilityData.grace_active
                        ? 'text-emerald-600' 
                        : eligibilityData.grace_active
                          ? 'text-orange-600'
                          : 'text-amber-600'
                    }`} />
                    <span className={`font-semibold ${
                      eligibilityData.is_free_eligible && !eligibilityData.grace_active
                        ? 'text-emerald-700' 
                        : eligibilityData.grace_active
                          ? 'text-orange-700'
                          : 'text-amber-700'
                    }`}>
                      {eligibilityData.grace_active 
                        ? 'Statusi Falas është në Grace Period'
                        : 'Statusi i Planit Falas'
                      }
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className={`text-2xl font-bold ${
                      eligibilityData.is_free_eligible && !eligibilityData.grace_active
                        ? 'text-emerald-600' 
                        : eligibilityData.grace_active
                          ? 'text-orange-600'
                          : 'text-amber-600'
                    }`}>
                      {eligibilityData.qualifying_business_count}/{eligibilityData.required_for_free}
                    </span>
                    <span className="text-sm text-muted-foreground">biznese të kualifikuara</span>
                  </div>
                </div>
                
                <p className={`text-sm mt-2 ${
                  eligibilityData.is_free_eligible && !eligibilityData.grace_active
                    ? 'text-emerald-600' 
                    : eligibilityData.grace_active
                      ? 'text-orange-600'
                      : 'text-amber-600'
                }`}>
                  {eligibilityData.grace_active 
                    ? `⏰ Ju kanë mbetur ${eligibilityData.days_left_in_grace} ditë për të rikthyer ${eligibilityData.required_for_free} biznese të kualifikuara. Përndryshe, kaloni në regjim prove.`
                    : eligibilityData.is_free_eligible 
                      ? '✅ Keni mjaftueshëm biznese - Plani Kontabilist është FALAS!'
                      : `⚠️ Keni nevojë për ${eligibilityData.businesses_needed} biznese të tjera të kualifikuara për planin falas`
                  }
                </p>
                <p className="text-xs text-muted-foreground mt-1">
                  Biznes i kualifikuar = NIPT i verifikuar + Abonim Business aktiv (jo trial)
                </p>
              </div>
            )}
            
            {/* Show green success badge when >= 10 and NOT in grace */}
            {eligibilityData.is_free_eligible && !eligibilityData.grace_active && eligibilityData.qualifying_business_count >= eligibilityData.required_for_free && (
              <div className="p-4 rounded-lg border bg-emerald-50 border-emerald-200">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                    <span className="font-semibold text-emerald-700">FREE aktiv</span>
                  </div>
                  <Badge className="bg-emerald-100 text-emerald-700 border-emerald-300">
                    {eligibilityData.qualifying_business_count}/{eligibilityData.required_for_free}
                  </Badge>
                </div>
                <p className="text-sm text-emerald-600 mt-1">
                  ✅ Plani Kontabilist është FALAS për shkak të {eligibilityData.qualifying_business_count} bizneseve të kualifikuara!
                </p>
              </div>
            )}
          </>
        )}

        {/* Business List */}
        <div className="py-4">
          {loading ? (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
            </div>
          ) : businesses.length === 0 ? (
            <div className="text-center py-8 text-muted-foreground">
              <Building2 className="w-12 h-12 mx-auto mb-3 opacity-50" />
              <p>Nuk ka biznese të regjistruara</p>
            </div>
          ) : (
            <div className="space-y-3">
              {businesses.map((business) => (
                <div 
                  key={business.id || business.business_id} 
                  className={`p-4 rounded-lg border ${
                    business.is_qualifying ? 'bg-emerald-50/50 border-emerald-200' : 'bg-muted/30'
                  }`}
                  data-testid={`business-row-${business.id || business.business_id}`}
                >
                  <div className="flex items-start justify-between">
                    <div className="flex-1">
                      <div className="flex items-center gap-2">
                        <Building2 className="w-4 h-4 text-muted-foreground" />
                        <span className="font-medium">{business.name || 'Pa emër'}</span>
                        {getStatusBadge(business)}
                        {getQualifyingBadge(business)}
                      </div>
                      
                      {/* NIPT Display/Edit */}
                      <div className="mt-3">
                        {editingBusinessId === (business.id || business.business_id) ? (
                          <div className="space-y-2">
                            <div className="flex items-center gap-2">
                              <Input
                                value={editNipt}
                                onChange={(e) => handleNiptChange(e.target.value)}
                                placeholder="K12345678A"
                                className="w-40 font-mono uppercase"
                                maxLength={10}
                                data-testid="nipt-input"
                              />
                              <Button 
                                size="sm" 
                                onClick={() => handleSaveNipt(business.id || business.business_id)}
                                disabled={saving || !editNipt}
                                className="bg-emerald-600 hover:bg-emerald-700"
                              >
                                {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
                              </Button>
                              <Button 
                                size="sm" 
                                variant="outline"
                                onClick={() => {
                                  setEditingBusinessId(null);
                                  setEditNipt('');
                                  setNiptError('');
                                }}
                              >
                                <X className="w-4 h-4" />
                              </Button>
                            </div>
                            {niptError && (
                              <p className="text-xs text-red-500 flex items-center gap-1">
                                <AlertTriangle className="w-3 h-3" />
                                {niptError}
                              </p>
                            )}
                            <p className="text-xs text-muted-foreground">
                              Formati: Shkronjë + 8 shifra + Shkronjë (p.sh. K12345678A)
                            </p>
                          </div>
                        ) : (
                          <div className="flex items-center gap-3">
                            <Label className="text-sm text-muted-foreground">NIPT:</Label>
                            {business.nipt ? (
                              <span className="font-mono text-sm bg-muted px-2 py-1 rounded">
                                {business.nipt}
                              </span>
                            ) : (
                              <span className="text-sm text-muted-foreground italic">Pa vendosur</span>
                            )}
                            
                            {/* Edit button - only for business owner or if no NIPT */}
                            {(!isAccountant || !business.nipt) && !business.nipt_verified && (
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={() => {
                                  setEditingBusinessId(business.id || business.business_id);
                                  setEditNipt(business.nipt || '');
                                  setNiptError('');
                                }}
                                data-testid="edit-nipt-btn"
                              >
                                {business.nipt ? 'Ndrysho' : 'Vendos NIPT'}
                              </Button>
                            )}
                            
                            {/* Request Verification button */}
                            {business.nipt && !business.nipt_verified && !business.nipt_verification_requested && (
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={() => handleRequestVerification(business.id || business.business_id)}
                                disabled={saving}
                                className="text-amber-600 border-amber-200 hover:bg-amber-50"
                                data-testid="request-verification-btn"
                              >
                                {saving ? <Loader2 className="w-4 h-4 animate-spin mr-1" /> : <Clock className="w-4 h-4 mr-1" />}
                                Kërko Verifikim
                              </Button>
                            )}
                          </div>
                        )}
                      </div>
                      
                      {/* Subscription status for accountant view */}
                      {isAccountant && (
                        <div className="mt-2 flex items-center gap-2 text-xs text-muted-foreground">
                          <span>Abonimi:</span>
                          {business.is_paid_active ? (
                            <Badge variant="outline" className="text-xs bg-emerald-50 text-emerald-600 border-emerald-200">
                              <CheckCircle2 className="w-3 h-3 mr-1" />
                              Business Aktiv
                            </Badge>
                          ) : (
                            <Badge variant="outline" className="text-xs bg-gray-50 text-gray-500">
                              {business.owner_subscription_status === 'trial' ? 'Trial' : 
                               business.owner_subscription_status === 'none' ? 'Pa abonim' : 
                               business.owner_subscription_status}
                            </Badge>
                          )}
                        </div>
                      )}
                      
                      {/* Verification info */}
                      {business.nipt_verified && business.nipt_verified_at && (
                        <p className="text-xs text-emerald-600 mt-2">
                          ✅ Verifikuar më {new Date(business.nipt_verified_at).toLocaleDateString('sq-AL')}
                        </p>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Info Box */}
        <div className="flex items-start gap-2 p-3 bg-blue-50 rounded-lg border border-blue-100">
          <Info className="w-4 h-4 text-blue-600 flex-shrink-0 mt-0.5" />
          <div className="text-xs text-blue-700">
            <p className="font-medium mb-1">Çfarë është NIPT?</p>
            <p>NIPT (Numri i Identifikimit të Personit të Tatueshëm) është numri unik i regjistrimit të biznesit në Shqipëri. Verifikimi i NIPT-it siguron që biznesi është i ligjshëm dhe kontabilisti mund të marrë planin falas me 10+ biznese të verifikuara.</p>
          </div>
        </div>

        <DialogFooter className="flex gap-2">
          <Button variant="outline" onClick={fetchData} disabled={loading}>
            <RefreshCw className={`w-4 h-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
            Rifresko
          </Button>
          <Button onClick={onClose}>
            Mbyll
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default NIPTManagementModal;
