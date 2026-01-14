import React, { useState, useEffect, useCallback } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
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
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { useToast } from '@/hooks/use-toast';
import { Toaster } from '@/components/ui/toaster';
import { 
  Shield, CheckCircle, XCircle, Clock, Building2, User, Calendar, 
  Search, RefreshCw, Loader2, AlertTriangle, FileCheck, Ban
} from 'lucide-react';
import axios from 'axios';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

/**
 * AdminVerificationPage - Admin UI for verifying business identifiers
 * 
 * Features:
 * - List all pending verification requests
 * - Approve or reject with reason
 * - Search/filter by business name or NIPT
 * - Real-time refresh
 */
export default function AdminVerificationPage() {
  const { toast } = useToast();
  const [pendingVerifications, setPendingVerifications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  
  // Dialog state
  const [selectedBusiness, setSelectedBusiness] = useState(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [actionType, setActionType] = useState(null); // 'approve' or 'reject'
  const [reason, setReason] = useState('');
  const [actionLoading, setActionLoading] = useState(false);
  
  // Admin user ID (from URL params or default)
  const urlParams = new URLSearchParams(window.location.search);
  const userId = urlParams.get('user') === 'admin' ? 'admin-user-001' : urlParams.get('user_id') || 'admin-user-001';
  
  const fetchPendingVerifications = useCallback(async () => {
    setLoading(true);
    try {
      const response = await axios.get(`${API}/admin/pending-verifications`, {
        params: { user_id: userId }
      });
      setPendingVerifications(response.data.pending_verifications || []);
    } catch (err) {
      console.error('Error fetching verifications:', err);
      
      // Check if it's a permission error
      if (err.response?.status === 403) {
        toast({
          title: "⛔ Akses i ndaluar",
          description: "Vetëm administratorët mund të shohin këtë faqe.",
          variant: "destructive",
        });
      } else {
        toast({
          title: "❌ Gabim",
          description: err.response?.data?.detail || "Gabim në marrjen e të dhënave",
          variant: "destructive",
        });
      }
    } finally {
      setLoading(false);
    }
  }, [userId, toast]);
  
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
        params: { user_id: userId }
      });
      
      toast({
        title: actionType === 'approve' ? "✅ U verifikua" : "❌ U refuzua",
        description: actionType === 'approve' 
          ? `Biznesi "${selectedBusiness.business_name}" u verifikua me sukses.`
          : `Biznesi "${selectedBusiness.business_name}" u refuzua.`,
      });
      
      setDialogOpen(false);
      setSelectedBusiness(null);
      
      // Refresh list
      fetchPendingVerifications();
      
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
    if (!dateStr) return 'N/A';
    try {
      return new Date(dateStr).toLocaleDateString('sq-AL', {
        day: '2-digit',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
      });
    } catch {
      return dateStr;
    }
  };
  
  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900">
      <Toaster />
      
      {/* Header */}
      <div className="bg-white dark:bg-gray-800 border-b">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Shield className="h-8 w-8 text-emerald-600" />
              <div>
                <h1 className="text-2xl font-bold text-gray-900 dark:text-white">
                  Verifikimet në Pritje
                </h1>
                <p className="text-sm text-gray-500 dark:text-gray-400">
                  Menaxho kërkesat për verifikimin e NIPT/ID të bizneseve
                </p>
              </div>
            </div>
            
            <Button
              variant="outline"
              onClick={fetchPendingVerifications}
              disabled={loading}
              data-testid="refresh-verifications-btn"
            >
              <RefreshCw className={`h-4 w-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
              Rifresko
            </Button>
          </div>
        </div>
      </div>
      
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
        {/* Stats Card */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
          <Card>
            <CardContent className="pt-6">
              <div className="flex items-center gap-4">
                <div className="p-3 bg-yellow-100 dark:bg-yellow-900/30 rounded-full">
                  <Clock className="h-6 w-6 text-yellow-600" />
                </div>
                <div>
                  <p className="text-sm text-gray-500">Në Pritje</p>
                  <p className="text-2xl font-bold">{pendingVerifications.length}</p>
                </div>
              </div>
            </CardContent>
          </Card>
          
          <Card>
            <CardContent className="pt-6">
              <div className="flex items-center gap-4">
                <div className="p-3 bg-emerald-100 dark:bg-emerald-900/30 rounded-full">
                  <Building2 className="h-6 w-6 text-emerald-600" />
                </div>
                <div>
                  <p className="text-sm text-gray-500">Biznese Total</p>
                  <p className="text-2xl font-bold">{pendingVerifications.length}</p>
                </div>
              </div>
            </CardContent>
          </Card>
          
          <Card>
            <CardContent className="pt-6">
              <div className="flex items-center gap-4">
                <div className="p-3 bg-blue-100 dark:bg-blue-900/30 rounded-full">
                  <User className="h-6 w-6 text-blue-600" />
                </div>
                <div>
                  <p className="text-sm text-gray-500">Kërkesa Unike</p>
                  <p className="text-2xl font-bold">
                    {new Set(pendingVerifications.map(v => v.requested_by?.id)).size}
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
        
        {/* Main Card */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle>Kërkesat për Verifikim</CardTitle>
                <CardDescription>
                  Bizneset që presin verifikimin e NIPT/Business ID
                </CardDescription>
              </div>
              
              {/* Search */}
              <div className="relative w-72">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                <Input
                  placeholder="Kërko biznes, NIPT..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="pl-10"
                  data-testid="search-verifications"
                />
              </div>
            </div>
          </CardHeader>
          
          <CardContent>
            {loading ? (
              <div className="flex items-center justify-center py-12">
                <Loader2 className="h-8 w-8 animate-spin text-emerald-600" />
              </div>
            ) : filteredVerifications.length === 0 ? (
              <div className="text-center py-12">
                <CheckCircle className="h-12 w-12 text-emerald-500 mx-auto mb-4" />
                <h3 className="text-lg font-medium text-gray-900 dark:text-white mb-2">
                  {searchQuery ? 'Asnjë rezultat' : 'Asnjë kërkesë në pritje'}
                </h3>
                <p className="text-gray-500">
                  {searchQuery 
                    ? 'Provoni një kërkim tjetër.' 
                    : 'Të gjitha kërkesat për verifikim janë procesuar.'}
                </p>
              </div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Biznesi</TableHead>
                    <TableHead>NIPT / Business ID</TableHead>
                    <TableHead>Kërkuar nga</TableHead>
                    <TableHead>Data</TableHead>
                    <TableHead className="text-right">Veprime</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {filteredVerifications.map((verification) => (
                    <TableRow key={verification.business_id} data-testid={`verification-row-${verification.business_id}`}>
                      <TableCell>
                        <div className="flex items-center gap-3">
                          <div className="p-2 bg-gray-100 dark:bg-gray-700 rounded-lg">
                            <Building2 className="h-5 w-5 text-gray-600 dark:text-gray-300" />
                          </div>
                          <div>
                            <p className="font-medium">{verification.business_name || 'Pa emër'}</p>
                            <p className="text-sm text-gray-500">ID: {verification.business_id?.slice(0, 8)}...</p>
                          </div>
                        </div>
                      </TableCell>
                      <TableCell>
                        <Badge variant="outline" className="font-mono">
                          {verification.nipt || 'N/A'}
                        </Badge>
                      </TableCell>
                      <TableCell>
                        {verification.requested_by ? (
                          <div>
                            <p className="text-sm font-medium">{verification.requested_by.name || 'N/A'}</p>
                            <p className="text-xs text-gray-500">{verification.requested_by.email}</p>
                          </div>
                        ) : (
                          <span className="text-gray-400">N/A</span>
                        )}
                      </TableCell>
                      <TableCell>
                        <div className="flex items-center gap-1 text-sm text-gray-500">
                          <Calendar className="h-4 w-4" />
                          {formatDate(verification.requested_at)}
                        </div>
                      </TableCell>
                      <TableCell className="text-right">
                        <div className="flex items-center justify-end gap-2">
                          <Button
                            size="sm"
                            variant="outline"
                            className="text-emerald-600 border-emerald-300 hover:bg-emerald-50"
                            onClick={() => handleOpenDialog(verification, 'approve')}
                            data-testid={`approve-btn-${verification.business_id}`}
                          >
                            <CheckCircle className="h-4 w-4 mr-1" />
                            Aprovo
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            className="text-red-600 border-red-300 hover:bg-red-50"
                            onClick={() => handleOpenDialog(verification, 'reject')}
                            data-testid={`reject-btn-${verification.business_id}`}
                          >
                            <XCircle className="h-4 w-4 mr-1" />
                            Refuzo
                          </Button>
                        </div>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </div>
      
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
                    <span className="text-sm">{selectedBusiness.requested_by.email}</span>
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
                  data-testid="verification-reason-input"
                />
              </div>
              
              {/* Warning for rejection */}
              {actionType === 'reject' && (
                <div className="flex items-start gap-2 text-amber-600 bg-amber-50 dark:bg-amber-900/20 p-3 rounded-lg">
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
              data-testid="confirm-verification-action"
            >
              {actionLoading ? (
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              ) : actionType === 'approve' ? (
                <CheckCircle className="h-4 w-4 mr-2" />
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
}
