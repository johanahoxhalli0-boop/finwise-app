import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { useToast } from '@/hooks/use-toast';
import { Toaster } from '@/components/ui/toaster';
import { 
  Shield, 
  CheckCircle2,
  XCircle, 
  Clock, 
  Building2, 
  ArrowLeft,
  Loader2,
  User,
  RefreshCw,
  AlertTriangle,
  Calendar,
  Search,
  FileCheck,
  Ban
} from 'lucide-react';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// For demo, we use admin-user-001 as the admin
const ADMIN_USER_ID = 'admin-user-001';

const AdminVerificationsPage = () => {
  const navigate = useNavigate();
  const { toast } = useToast();
  const [searchParams] = useSearchParams();
  const highlightBusinessId = searchParams.get('business');
  
  const [loading, setLoading] = useState(true);
  const [pendingVerifications, setPendingVerifications] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  
  // Dialog state
  const [selectedBusiness, setSelectedBusiness] = useState(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [actionType, setActionType] = useState(null); // 'approve' or 'reject'
  const [reason, setReason] = useState('');
  const [actionLoading, setActionLoading] = useState(false);

  const fetchPendingVerifications = useCallback(async () => {
    setLoading(true);
    try {
      const response = await axios.get(`${API}/admin/pending-verifications`, {
        params: { user_id: ADMIN_USER_ID }
      });
      setPendingVerifications(response.data.pending_verifications || []);
    } catch (err) {
      console.error('Error fetching pending verifications:', err);
      if (err.response?.status === 403) {
        toast({
          title: "⛔ Akses i ndaluar",
          description: "Vetëm administratorët mund të aksesojnë këtë faqe.",
          variant: "destructive",
        });
      }
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    fetchPendingVerifications();
  }, [fetchPendingVerifications]);

  const handleOpenDialog = (business, action) => {
    setSelectedBusiness(business);
    setActionType(action);
    setReason('');
    setDialogOpen(true);
  };

  const handleAction = async () => {
    if (!selectedBusiness) return;
    
    // Require reason for rejection
    if (actionType === 'reject' && !reason.trim()) {
      toast({
        title: "⚠️ Arsyeja kërkohet",
        description: "Ju lutem shkruani arsyen e refuzimit.",
        variant: "destructive",
      });
      return;
    }
    
    setActionLoading(true);
    try {
      await axios.post(`${API}/admin/verify-business`, {
        business_id: selectedBusiness.business_id,
        approved: actionType === 'approve',
        reason: reason.trim() || null
      }, {
        params: { user_id: ADMIN_USER_ID }
      });
      
      toast({
        title: actionType === 'approve' ? "✅ U verifikua" : "❌ U refuzua",
        description: actionType === 'approve' 
          ? `Biznesi "${selectedBusiness.business_name}" u verifikua me sukses.`
          : `Biznesi "${selectedBusiness.business_name}" u refuzua.`,
      });
      
      setDialogOpen(false);
      setSelectedBusiness(null);
      
      // Remove from list
      setPendingVerifications(prev => 
        prev.filter(v => v.business_id !== selectedBusiness.business_id)
      );
      
    } catch (err) {
      toast({
        title: "❌ Gabim",
        description: err.response?.data?.detail || "Gabim në procesimin e veprimit",
        variant: "destructive",
      });
    } finally {
      setActionLoading(false);
    }
  };

  // Filter by search query
  const filteredVerifications = pendingVerifications.filter(v => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      v.business_name?.toLowerCase().includes(q) ||
      v.nipt?.toLowerCase().includes(q) ||
      v.requested_by?.email?.toLowerCase().includes(q)
    );
  });

  const formatDate = (dateStr) => {
    if (!dateStr) return 'Pa datë';
    const date = new Date(dateStr);
    return date.toLocaleDateString('sq-AL', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-violet-50 via-white to-purple-50">
      <Toaster />
      
      {/* Header */}
      <header className="bg-white/80 backdrop-blur-sm border-b sticky top-0 z-10">
        <div className="container mx-auto px-4 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Button 
                variant="ghost" 
                size="icon"
                onClick={() => navigate('/dashboard?user=admin')}
                data-testid="back-to-dashboard"
              >
                <ArrowLeft className="w-5 h-5" />
              </Button>
              <div className="flex items-center gap-2">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500 to-purple-600 flex items-center justify-center">
                  <Shield className="w-5 h-5 text-white" />
                </div>
                <div>
                  <h1 className="text-xl font-bold text-gray-900">Verifikimet NIPT</h1>
                  <p className="text-sm text-muted-foreground">Paneli i Administratorit</p>
                </div>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Badge variant="outline" className="bg-violet-50 text-violet-700 border-violet-200">
                <User className="w-3 h-3 mr-1" />
                Admin
              </Badge>
              <Button 
                variant="outline" 
                size="sm"
                onClick={fetchPendingVerifications}
                disabled={loading}
                data-testid="refresh-btn"
              >
                <RefreshCw className={`w-4 h-4 mr-1 ${loading ? 'animate-spin' : ''}`} />
                Rifresko
              </Button>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="container mx-auto px-4 py-8">
        {/* Stats Card */}
        <Card className="mb-6 border-violet-200 bg-violet-50/50">
          <CardContent className="p-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-12 h-12 rounded-xl bg-violet-100 flex items-center justify-center">
                  <Clock className="w-6 h-6 text-violet-600" />
                </div>
                <div>
                  <p className="text-sm text-muted-foreground">Kërkesa në pritje</p>
                  <p className="text-2xl font-bold text-violet-700">{pendingVerifications.length}</p>
                </div>
              </div>
              {pendingVerifications.length > 0 && (
                <Badge className="bg-amber-100 text-amber-700 border-amber-200">
                  <AlertTriangle className="w-3 h-3 mr-1" />
                  Kërkon vëmendje
                </Badge>
              )}
            </div>
          </CardContent>
        </Card>

        {/* Search Box */}
        {pendingVerifications.length > 0 && (
          <div className="mb-6">
            <div className="relative max-w-md">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
              <Input
                placeholder="Kërko sipas emrit, NIPT, email..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="pl-10"
                data-testid="search-input"
              />
            </div>
          </div>
        )}

        {/* Pending Verifications List */}
        {loading ? (
          <div className="flex items-center justify-center py-16">
            <Loader2 className="w-8 h-8 animate-spin text-violet-600" />
          </div>
        ) : filteredVerifications.length === 0 ? (
          <Card className="text-center py-16">
            <CardContent>
              <CheckCircle2 className="w-16 h-16 mx-auto text-emerald-500 mb-4" />
              <h3 className="text-lg font-semibold mb-2">
                {searchQuery ? 'Asnjë rezultat' : 'Asnjë kërkesë në pritje'}
              </h3>
              <p className="text-muted-foreground">
                {searchQuery 
                  ? 'Provoni një kërkim tjetër.'
                  : 'Të gjitha kërkesat për verifikim janë përpunuar.'}
              </p>
            </CardContent>
          </Card>
        ) : (
          <div className="space-y-4">
            {filteredVerifications.map((verification) => {
              const isHighlighted = highlightBusinessId === verification.business_id;
              
              return (
                <Card 
                  key={verification.business_id}
                  className={`transition-all ${
                    isHighlighted 
                      ? 'ring-2 ring-violet-500 bg-violet-50/50' 
                      : 'hover:shadow-md'
                  }`}
                  data-testid={`verification-card-${verification.business_id}`}
                >
                  <CardHeader className="pb-3">
                    <div className="flex items-start justify-between">
                      <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-blue-500 to-blue-600 flex items-center justify-center">
                          <Building2 className="w-5 h-5 text-white" />
                        </div>
                        <div>
                          <CardTitle className="text-lg">{verification.business_name}</CardTitle>
                          <CardDescription className="flex items-center gap-2">
                            <span className="font-mono bg-gray-100 px-2 py-0.5 rounded text-sm">
                              {verification.nipt}
                            </span>
                            <Badge className="bg-amber-100 text-amber-700 border-amber-200">
                              <Clock className="w-3 h-3 mr-1" />
                              Në Pritje
                            </Badge>
                          </CardDescription>
                        </div>
                      </div>
                      
                      {/* Action Buttons */}
                      <div className="flex items-center gap-2">
                        <Button
                          variant="outline"
                          size="sm"
                          className="text-red-600 border-red-300 hover:bg-red-50"
                          onClick={() => handleOpenDialog(verification, 'reject')}
                          data-testid={`reject-btn-${verification.business_id}`}
                        >
                          <XCircle className="w-4 h-4 mr-1" />
                          Refuzo
                        </Button>
                        <Button
                          size="sm"
                          className="bg-emerald-600 hover:bg-emerald-700"
                          onClick={() => handleOpenDialog(verification, 'approve')}
                          data-testid={`approve-btn-${verification.business_id}`}
                        >
                          <CheckCircle2 className="w-4 h-4 mr-1" />
                          Aprovo
                        </Button>
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent>
                    <div className="grid grid-cols-2 gap-4 text-sm">
                      <div>
                        <p className="text-muted-foreground mb-1">Kërkuar nga</p>
                        <div className="flex items-center gap-2">
                          <User className="w-4 h-4 text-muted-foreground" />
                          <span>{verification.requested_by?.name || verification.requested_by?.email || 'I panjohur'}</span>
                        </div>
                      </div>
                      <div>
                        <p className="text-muted-foreground mb-1">Data e kërkesës</p>
                        <div className="flex items-center gap-2">
                          <Calendar className="w-4 h-4 text-muted-foreground" />
                          <span>{formatDate(verification.requested_at)}</span>
                        </div>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        )}
      </main>

      {/* Approve/Reject Dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="sm:max-w-md" data-testid="verification-dialog">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              {actionType === 'approve' ? (
                <>
                  <FileCheck className="h-5 w-5 text-emerald-600" />
                  Aprovo Verifikimin
                </>
              ) : (
                <>
                  <Ban className="h-5 w-5 text-red-600" />
                  Refuzo Verifikimin
                </>
              )}
            </DialogTitle>
            <DialogDescription>
              {actionType === 'approve' 
                ? 'Konfirmoni që NIPT/Business ID është i saktë dhe biznesi mund të verifikohet.'
                : 'Shkruani arsyen e refuzimit. Kjo do të njoftohet tek kontabilisti.'}
            </DialogDescription>
          </DialogHeader>
          
          {selectedBusiness && (
            <div className="py-4 space-y-4">
              {/* Business Info */}
              <div className="bg-gray-50 dark:bg-gray-800 rounded-lg p-4 space-y-2">
                <div className="flex justify-between">
                  <span className="text-sm text-gray-500">Biznesi:</span>
                  <span className="font-medium">{selectedBusiness.business_name}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-sm text-gray-500">NIPT/ID:</span>
                  <Badge variant="outline" className="font-mono">{selectedBusiness.nipt}</Badge>
                </div>
                {selectedBusiness.requested_by && (
                  <div className="flex justify-between">
                    <span className="text-sm text-gray-500">Kërkuar nga:</span>
                    <span className="text-sm">{selectedBusiness.requested_by.email || selectedBusiness.requested_by.name}</span>
                  </div>
                )}
              </div>
              
              {/* Reason (required for reject, optional for approve) */}
              <div className="space-y-2">
                <label className="text-sm font-medium">
                  {actionType === 'approve' ? 'Shënim (opsional)' : 'Arsyeja e refuzimit *'}
                </label>
                <Textarea
                  placeholder={actionType === 'approve' 
                    ? 'Shënim opsional...' 
                    : 'Shkruani arsyen pse refuzohet verifikimi...'}
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  rows={3}
                  data-testid="reason-input"
                />
              </div>
              
              {/* Warning for rejection */}
              {actionType === 'reject' && (
                <div className="flex items-start gap-2 text-amber-600 bg-amber-50 p-3 rounded-lg">
                  <AlertTriangle className="h-5 w-5 flex-shrink-0 mt-0.5" />
                  <p className="text-sm">
                    Kontabilisti që kërkoi verifikimin do të njoftohet për refuzimin dhe arsyen.
                  </p>
                </div>
              )}
            </div>
          )}
          
          <DialogFooter>
            <Button variant="ghost" onClick={() => setDialogOpen(false)} disabled={actionLoading}>
              Anulo
            </Button>
            <Button
              variant={actionType === 'approve' ? 'default' : 'destructive'}
              onClick={handleAction}
              disabled={actionLoading}
              data-testid="confirm-action-btn"
            >
              {actionLoading ? (
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              ) : actionType === 'approve' ? (
                <CheckCircle2 className="h-4 w-4 mr-2" />
              ) : (
                <XCircle className="h-4 w-4 mr-2" />
              )}
              {actionType === 'approve' ? 'Aprovo' : 'Refuzo'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default AdminVerificationsPage;
