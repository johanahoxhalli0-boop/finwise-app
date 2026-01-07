import React, { useState, useEffect, useCallback } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Textarea } from '@/components/ui/textarea';
import { useToast } from '@/hooks/use-toast';
import { 
  ClipboardCheck, Clock, CheckCircle2, XCircle, 
  Send, Eye, Loader2, FileText, Calendar, Building2,
  ChevronRight, AlertCircle, RefreshCw
} from 'lucide-react';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Status badge component
const StatusBadge = ({ status }) => {
  const statusConfig = {
    DRAFT: { label: 'Draft', variant: 'secondary', icon: FileText },
    SUBMITTED: { label: 'Për Kontroll', variant: 'warning', icon: Clock },
    APPROVED: { label: 'Aprovuar', variant: 'success', icon: CheckCircle2 },
    REJECTED: { label: 'Refuzuar', variant: 'destructive', icon: XCircle },
  };
  
  const config = statusConfig[status] || statusConfig.DRAFT;
  const Icon = config.icon;
  
  const variantClasses = {
    secondary: 'bg-slate-100 text-slate-700 border-slate-200',
    warning: 'bg-amber-100 text-amber-700 border-amber-200',
    success: 'bg-emerald-100 text-emerald-700 border-emerald-200',
    destructive: 'bg-red-100 text-red-700 border-red-200',
  };
  
  return (
    <Badge variant="outline" className={`${variantClasses[config.variant]} flex items-center gap-1`}>
      <Icon className="w-3 h-3" />
      {config.label}
    </Badge>
  );
};

// Work Item Card component
const WorkItemCard = ({ item, onView, onSubmit, onReview, isStaff, loading }) => {
  return (
    <div className="bg-white border rounded-lg p-3 hover:shadow-sm transition-shadow">
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="font-medium text-sm truncate">{item.business_name || 'Pa emër'}</span>
            <StatusBadge status={item.status} />
          </div>
          <div className="flex items-center gap-3 mt-1 text-xs text-muted-foreground">
            <span className="flex items-center gap-1">
              <Calendar className="w-3 h-3" />
              {item.period}
            </span>
            {item.summary?.invoices_count && (
              <span>{item.summary.invoices_count} fatura</span>
            )}
          </div>
          {item.description && (
            <p className="text-xs text-muted-foreground mt-1 line-clamp-1">{item.description}</p>
          )}
          {item.rejection_comment && (
            <p className="text-xs text-red-600 mt-1 flex items-start gap-1">
              <AlertCircle className="w-3 h-3 mt-0.5 flex-shrink-0" />
              {item.rejection_comment}
            </p>
          )}
        </div>
        
        <div className="flex items-center gap-1 flex-shrink-0">
          {/* Staff actions */}
          {isStaff && item.status === 'DRAFT' && (
            <Button 
              size="sm" 
              variant="default"
              className="bg-violet-600 hover:bg-violet-700 h-8"
              onClick={() => onSubmit(item)}
              disabled={loading}
            >
              {loading ? <Loader2 className="w-3 h-3 animate-spin" /> : <Send className="w-3 h-3 mr-1" />}
              Dorëzo
            </Button>
          )}
          
          {/* PRO review actions */}
          {!isStaff && item.status === 'SUBMITTED' && (
            <Button 
              size="sm" 
              variant="outline"
              className="h-8"
              onClick={() => onReview(item)}
            >
              <Eye className="w-3 h-3 mr-1" />
              Kontrollo
            </Button>
          )}
          
          {/* View button for non-actionable items */}
          {((isStaff && item.status !== 'DRAFT') || (!isStaff && item.status !== 'SUBMITTED')) && (
            <Button 
              size="sm" 
              variant="ghost"
              className="h-8"
              onClick={() => onView(item)}
            >
              <Eye className="w-3 h-3" />
            </Button>
          )}
        </div>
      </div>
    </div>
  );
};

// Review Modal component
const ReviewModal = ({ item, isOpen, onClose, onApprove, onReject, loading }) => {
  const [comment, setComment] = useState('');
  
  if (!item) return null;
  
  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-[500px]">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <ClipboardCheck className="w-5 h-5 text-violet-600" />
            Kontrollo Punën
          </DialogTitle>
          <DialogDescription>
            Rishikoni dhe aprovoni ose refuzoni punën e dorëzuar
          </DialogDescription>
        </DialogHeader>
        
        <div className="py-4 space-y-4">
          {/* Work item details */}
          <div className="bg-slate-50 rounded-lg p-4 space-y-2">
            <div className="flex items-center justify-between">
              <span className="font-medium">{item.business_name}</span>
              <StatusBadge status={item.status} />
            </div>
            <div className="grid grid-cols-2 gap-2 text-sm">
              <div>
                <span className="text-muted-foreground">Periudha:</span>
                <span className="ml-2 font-medium">{item.period}</span>
              </div>
              <div>
                <span className="text-muted-foreground">Tipi:</span>
                <span className="ml-2">{item.type === 'MONTHLY_EXPORT' ? 'Eksport Mujor' : item.type}</span>
              </div>
            </div>
            {item.summary && (
              <div className="grid grid-cols-3 gap-2 text-sm mt-2 pt-2 border-t">
                <div>
                  <span className="text-muted-foreground block">Total</span>
                  <span className="font-medium">{item.summary.total?.toLocaleString('sq-AL')} €</span>
                </div>
                <div>
                  <span className="text-muted-foreground block">TVSH</span>
                  <span className="font-medium">{item.summary.tvsh?.toLocaleString('sq-AL')} €</span>
                </div>
                <div>
                  <span className="text-muted-foreground block">Fatura</span>
                  <span className="font-medium">{item.summary.invoices_count}</span>
                </div>
              </div>
            )}
            {item.description && (
              <p className="text-sm text-muted-foreground mt-2 pt-2 border-t">
                {item.description}
              </p>
            )}
            <div className="text-xs text-muted-foreground mt-2 pt-2 border-t">
              Krijuar nga: {item.created_by_name || 'N/A'} • {new Date(item.created_at).toLocaleDateString('sq-AL')}
            </div>
          </div>
          
          {/* Comment for rejection */}
          <div className="space-y-2">
            <label className="text-sm font-medium">Koment (opsional për aprovim, i nevojshëm për refuzim)</label>
            <Textarea
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder="Shtoni koment nëse keni vërejtje..."
              rows={3}
            />
          </div>
        </div>
        
        <DialogFooter className="flex gap-2">
          <Button variant="outline" onClick={onClose} disabled={loading}>
            Anulo
          </Button>
          <Button 
            variant="destructive" 
            onClick={() => onReject(item.id, comment)}
            disabled={loading || !comment.trim()}
          >
            {loading ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <XCircle className="w-4 h-4 mr-2" />}
            Refuzo
          </Button>
          <Button 
            className="bg-emerald-600 hover:bg-emerald-700"
            onClick={() => onApprove(item.id, comment)}
            disabled={loading}
          >
            {loading ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <CheckCircle2 className="w-4 h-4 mr-2" />}
            Aprovo
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

// View Details Modal
const ViewDetailsModal = ({ item, isOpen, onClose }) => {
  if (!item) return null;
  
  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-[500px]">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <FileText className="w-5 h-5 text-violet-600" />
            Detajet e Punës
          </DialogTitle>
        </DialogHeader>
        
        <div className="py-4 space-y-4">
          <div className="bg-slate-50 rounded-lg p-4 space-y-3">
            <div className="flex items-center justify-between">
              <span className="font-medium text-lg">{item.business_name}</span>
              <StatusBadge status={item.status} />
            </div>
            
            <div className="grid grid-cols-2 gap-3 text-sm">
              <div>
                <span className="text-muted-foreground block">Periudha</span>
                <span className="font-medium">{item.period}</span>
              </div>
              <div>
                <span className="text-muted-foreground block">Tipi</span>
                <span className="font-medium">{item.type === 'MONTHLY_EXPORT' ? 'Eksport Mujor' : item.type}</span>
              </div>
            </div>
            
            {item.summary && (
              <div className="grid grid-cols-3 gap-3 text-sm pt-3 border-t">
                <div>
                  <span className="text-muted-foreground block">Total</span>
                  <span className="font-medium">{item.summary.total?.toLocaleString('sq-AL')} €</span>
                </div>
                <div>
                  <span className="text-muted-foreground block">TVSH</span>
                  <span className="font-medium">{item.summary.tvsh?.toLocaleString('sq-AL')} €</span>
                </div>
                <div>
                  <span className="text-muted-foreground block">Fatura</span>
                  <span className="font-medium">{item.summary.invoices_count}</span>
                </div>
              </div>
            )}
            
            {item.description && (
              <div className="pt-3 border-t">
                <span className="text-muted-foreground block text-sm">Përshkrimi</span>
                <p className="text-sm mt-1">{item.description}</p>
              </div>
            )}
            
            {item.rejection_comment && (
              <div className="pt-3 border-t bg-red-50 -mx-4 px-4 py-3 rounded-b-lg">
                <span className="text-red-700 font-medium block text-sm flex items-center gap-1">
                  <AlertCircle className="w-4 h-4" />
                  Arsyeja e refuzimit
                </span>
                <p className="text-sm text-red-600 mt-1">{item.rejection_comment}</p>
              </div>
            )}
            
            {item.reviewed_by_user_id && (
              <div className="text-xs text-muted-foreground pt-3 border-t">
                {item.status === 'APPROVED' ? 'Aprovuar' : 'Refuzuar'} më: {item.reviewed_at ? new Date(item.reviewed_at).toLocaleDateString('sq-AL') : 'N/A'}
              </div>
            )}
          </div>
        </div>
        
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Mbyll
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

// Main WorkHandoffPanel component
const WorkHandoffPanel = ({ userId, userRole, firmId }) => {
  const { toast } = useToast();
  const [workItems, setWorkItems] = useState([]);
  const [pendingReviewItems, setPendingReviewItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [roleInFirm, setRoleInFirm] = useState(null);
  
  // Modal states
  const [reviewModalOpen, setReviewModalOpen] = useState(false);
  const [viewModalOpen, setViewModalOpen] = useState(false);
  const [selectedItem, setSelectedItem] = useState(null);
  
  const isStaff = roleInFirm === 'STAFF';
  const isReviewer = ['OWNER', 'ADMIN', 'PARTNER'].includes(roleInFirm);
  
  // Fetch work items
  const fetchWorkItems = useCallback(async () => {
    if (!userId) return;
    setLoading(true);
    
    try {
      const response = await axios.get(`${API}/work-items`, {
        params: { user_id: userId }
      });
      setWorkItems(response.data.work_items || []);
      setRoleInFirm(response.data.role_in_firm);
    } catch (err) {
      console.error('Error fetching work items:', err);
    } finally {
      setLoading(false);
    }
  }, [userId]);
  
  // Fetch pending review items (for PRO users)
  const fetchPendingReview = useCallback(async () => {
    if (!userId) return;
    
    try {
      const response = await axios.get(`${API}/work-items/pending-review`, {
        params: { user_id: userId }
      });
      setPendingReviewItems(response.data.work_items || []);
    } catch (err) {
      // Expected 403 for STAFF users - don't log as error
      if (err.response?.status !== 403) {
        console.error('Error fetching pending review items:', err);
      }
    }
  }, [userId]);
  
  useEffect(() => {
    fetchWorkItems();
  }, [fetchWorkItems]);
  
  useEffect(() => {
    if (roleInFirm && roleInFirm !== 'STAFF') {
      fetchPendingReview();
    }
  }, [roleInFirm, fetchPendingReview]);
  
  // Submit work item for review
  const handleSubmit = async (item) => {
    setActionLoading(true);
    try {
      await axios.post(`${API}/work-items/${item.id}/submit`, null, {
        params: { user_id: userId }
      });
      
      toast({
        title: "✅ U dërgua",
        description: "Puna u dërgua për kontroll",
      });
      
      fetchWorkItems();
    } catch (err) {
      toast({
        title: "Gabim",
        description: err.response?.data?.detail || "Nuk u dërgua puna",
        variant: "destructive",
      });
    } finally {
      setActionLoading(false);
    }
  };
  
  // Approve work item
  const handleApprove = async (workItemId, comment) => {
    setActionLoading(true);
    try {
      await axios.post(`${API}/work-items/${workItemId}/review`, 
        { approved: true, comment },
        { params: { user_id: userId } }
      );
      
      toast({
        title: "✅ U aprovua",
        description: "Puna u aprovua me sukses",
      });
      
      setReviewModalOpen(false);
      setSelectedItem(null);
      fetchPendingReview();
      fetchWorkItems();
    } catch (err) {
      toast({
        title: "Gabim",
        description: err.response?.data?.detail || "Nuk u aprovua puna",
        variant: "destructive",
      });
    } finally {
      setActionLoading(false);
    }
  };
  
  // Reject work item
  const handleReject = async (workItemId, comment) => {
    if (!comment.trim()) {
      toast({
        title: "Kërkohet koment",
        description: "Ju lutem shtoni arsyen e refuzimit",
        variant: "destructive",
      });
      return;
    }
    
    setActionLoading(true);
    try {
      await axios.post(`${API}/work-items/${workItemId}/review`, 
        { approved: false, comment },
        { params: { user_id: userId } }
      );
      
      toast({
        title: "❌ U refuzua",
        description: "Puna u refuzua",
      });
      
      setReviewModalOpen(false);
      setSelectedItem(null);
      fetchPendingReview();
      fetchWorkItems();
    } catch (err) {
      toast({
        title: "Gabim",
        description: err.response?.data?.detail || "Nuk u refuzua puna",
        variant: "destructive",
      });
    } finally {
      setActionLoading(false);
    }
  };
  
  // Open review modal
  const handleReview = (item) => {
    setSelectedItem(item);
    setReviewModalOpen(true);
  };
  
  // Open view modal
  const handleView = (item) => {
    setSelectedItem(item);
    setViewModalOpen(true);
  };
  
  // Don't show panel if no firm membership
  if (!roleInFirm && !loading) {
    return null;
  }
  
  // Filter items for display
  const draftItems = workItems.filter(i => i.status === 'DRAFT');
  const submittedItems = workItems.filter(i => i.status === 'SUBMITTED');
  const completedItems = workItems.filter(i => ['APPROVED', 'REJECTED'].includes(i.status));
  
  return (
    <>
      {/* PRO User: Pending Review Panel */}
      {isReviewer && pendingReviewItems.length > 0 && (
        <Card className="border-violet-200 bg-gradient-to-br from-violet-50 to-indigo-50" data-testid="pending-review-panel">
          <CardHeader className="pb-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ClipboardCheck className="w-5 h-5 text-violet-600" />
                <CardTitle className="text-base">Puna për Kontroll</CardTitle>
              </div>
              <Badge className="bg-amber-500 text-white">
                {pendingReviewItems.length} për kontroll
              </Badge>
            </div>
            <CardDescription>
              Kontrolloni punën e stafit para se të dërgohet tek klienti
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {pendingReviewItems.slice(0, 5).map((item) => (
              <WorkItemCard
                key={item.id}
                item={item}
                onView={handleView}
                onReview={handleReview}
                isStaff={false}
                loading={actionLoading}
              />
            ))}
            {pendingReviewItems.length > 5 && (
              <Button variant="ghost" className="w-full text-violet-600">
                Shiko të gjitha ({pendingReviewItems.length})
                <ChevronRight className="w-4 h-4 ml-1" />
              </Button>
            )}
          </CardContent>
        </Card>
      )}
      
      {/* STAFF User: My Work Items Panel */}
      {isStaff && (
        <Card className="border-slate-200" data-testid="staff-work-panel">
          <CardHeader className="pb-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <FileText className="w-5 h-5 text-slate-600" />
                <CardTitle className="text-base">Punët e Mia</CardTitle>
              </div>
              <Button variant="ghost" size="sm" onClick={() => fetchWorkItems()}>
                <RefreshCw className="w-4 h-4" />
              </Button>
            </div>
            <CardDescription>
              Menaxhoni dhe dërgoni punët tuaja për kontroll
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {loading ? (
              <div className="flex items-center justify-center py-4">
                <Loader2 className="w-5 h-5 animate-spin text-muted-foreground" />
              </div>
            ) : workItems.length === 0 ? (
              <p className="text-sm text-muted-foreground text-center py-4">
                Nuk keni punë ende. Krijoni një eksport për të filluar.
              </p>
            ) : (
              <>
                {/* Draft items - can be submitted */}
                {draftItems.length > 0 && (
                  <div className="space-y-2">
                    <h4 className="text-xs font-medium text-muted-foreground uppercase">Draft ({draftItems.length})</h4>
                    {draftItems.map((item) => (
                      <WorkItemCard
                        key={item.id}
                        item={item}
                        onView={handleView}
                        onSubmit={handleSubmit}
                        isStaff={true}
                        loading={actionLoading}
                      />
                    ))}
                  </div>
                )}
                
                {/* Submitted items - waiting for review */}
                {submittedItems.length > 0 && (
                  <div className="space-y-2">
                    <h4 className="text-xs font-medium text-amber-600 uppercase">Për Kontroll ({submittedItems.length})</h4>
                    {submittedItems.map((item) => (
                      <WorkItemCard
                        key={item.id}
                        item={item}
                        onView={handleView}
                        isStaff={true}
                        loading={actionLoading}
                      />
                    ))}
                  </div>
                )}
                
                {/* Completed items */}
                {completedItems.length > 0 && (
                  <div className="space-y-2">
                    <h4 className="text-xs font-medium text-muted-foreground uppercase">Të përfunduara ({completedItems.length})</h4>
                    {completedItems.slice(0, 3).map((item) => (
                      <WorkItemCard
                        key={item.id}
                        item={item}
                        onView={handleView}
                        isStaff={true}
                        loading={actionLoading}
                      />
                    ))}
                  </div>
                )}
              </>
            )}
          </CardContent>
        </Card>
      )}
      
      {/* All Users: Recent Activity Panel (for PRO showing all firm items) */}
      {isReviewer && workItems.length > 0 && (
        <Card className="border-slate-200 mt-4">
          <CardHeader className="pb-2">
            <div className="flex items-center gap-2">
              <Building2 className="w-5 h-5 text-slate-600" />
              <CardTitle className="text-base">Aktiviteti i Zyrës</CardTitle>
            </div>
            <CardDescription>
              Të gjitha punët e zyrës
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {workItems.slice(0, 5).map((item) => (
              <WorkItemCard
                key={item.id}
                item={item}
                onView={handleView}
                onReview={item.status === 'SUBMITTED' ? handleReview : undefined}
                isStaff={false}
                loading={actionLoading}
              />
            ))}
          </CardContent>
        </Card>
      )}
      
      {/* Review Modal */}
      <ReviewModal
        item={selectedItem}
        isOpen={reviewModalOpen}
        onClose={() => {
          setReviewModalOpen(false);
          setSelectedItem(null);
        }}
        onApprove={handleApprove}
        onReject={handleReject}
        loading={actionLoading}
      />
      
      {/* View Details Modal */}
      <ViewDetailsModal
        item={selectedItem}
        isOpen={viewModalOpen}
        onClose={() => {
          setViewModalOpen(false);
          setSelectedItem(null);
        }}
      />
    </>
  );
};

export default WorkHandoffPanel;
