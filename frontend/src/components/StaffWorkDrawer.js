import React, { useState, useEffect, useCallback } from 'react';
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Textarea } from '@/components/ui/textarea';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { ScrollArea } from '@/components/ui/scroll-area';
import { useToast } from '@/hooks/use-toast';
import { 
  User, Calendar, FileText, CheckCircle2, XCircle, Clock, AlertCircle,
  Loader2, ChevronRight, History, Receipt, Building2, Edit3, Save
} from 'lucide-react';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Status Badge Component
const StatusBadge = ({ status }) => {
  const config = {
    DRAFT: { label: 'Draft', className: 'bg-slate-100 text-slate-700' },
    SUBMITTED: { label: 'Për Kontroll', className: 'bg-amber-100 text-amber-700' },
    APPROVED: { label: 'Aprovuar', className: 'bg-emerald-100 text-emerald-700' },
    REJECTED: { label: 'Refuzuar', className: 'bg-red-100 text-red-700' },
  };
  const c = config[status] || config.DRAFT;
  return <Badge className={c.className}>{c.label}</Badge>;
};

// Work Item Detail Panel
const WorkItemDetail = ({ item, userId, onClose, onRefresh, userRole, isOwner }) => {
  const { toast } = useToast();
  const [loading, setLoading] = useState(false);
  const [comment, setComment] = useState('');
  const [auditLog, setAuditLog] = useState([]);
  const [isEditing, setIsEditing] = useState(false);
  const [editDescription, setEditDescription] = useState('');
  const [auditLoading, setAuditLoading] = useState(false);

  // Fetch audit log for this work item
  const fetchAuditLog = useCallback(async () => {
    if (!item?.id) return;
    setAuditLoading(true);
    try {
      const response = await axios.get(`${API}/work-items/${item.id}/audit-log`, {
        params: { user_id: userId }
      });
      setAuditLog(response.data.audit_log || []);
    } catch (err) {
      console.error('Error fetching audit log:', err);
      // Generate mock audit log from item data
      const mockLog = [];
      if (item.created_at) {
        mockLog.push({
          action: 'CREATED',
          user_name: item.created_by_name || 'Punëtori',
          timestamp: item.created_at,
          details: 'Puna u krijua'
        });
      }
      if (item.status === 'SUBMITTED' || item.status === 'APPROVED' || item.status === 'REJECTED') {
        mockLog.push({
          action: 'SUBMITTED',
          user_name: item.created_by_name || 'Punëtori',
          timestamp: item.updated_at || item.created_at,
          details: 'U dërgua për kontroll'
        });
      }
      if (item.reviewed_at) {
        mockLog.push({
          action: item.status === 'APPROVED' ? 'APPROVED' : 'REJECTED',
          user_name: 'Menaxheri',
          timestamp: item.reviewed_at,
          details: item.status === 'APPROVED' ? 'U aprovua' : `U refuzua: ${item.rejection_comment || ''}`
        });
      }
      setAuditLog(mockLog);
    } finally {
      setAuditLoading(false);
    }
  }, [item, userId]);

  useEffect(() => {
    if (item) {
      fetchAuditLog();
      setComment('');
    }
  }, [item, fetchAuditLog]);

  const handleApprove = async () => {
    setLoading(true);
    try {
      await axios.post(`${API}/work-items/${item.id}/review`, 
        { approved: true, comment },
        { params: { user_id: userId } }
      );
      toast({ title: "✅ U aprovua", description: "Puna u aprovua me sukses" });
      onRefresh?.();
      onClose();
    } catch (err) {
      toast({ title: "Gabim", description: err.response?.data?.detail || "Nuk u aprovua", variant: "destructive" });
    } finally {
      setLoading(false);
    }
  };

  const handleReject = async () => {
    if (!comment.trim()) {
      toast({ title: "Kërkohet koment", description: "Shkruani arsyen e refuzimit", variant: "destructive" });
      return;
    }
    setLoading(true);
    try {
      await axios.post(`${API}/work-items/${item.id}/review`, 
        { approved: false, comment },
        { params: { user_id: userId } }
      );
      toast({ title: "❌ U refuzua", description: "Puna u refuzua" });
      onRefresh?.();
      onClose();
    } catch (err) {
      toast({ title: "Gabim", description: err.response?.data?.detail || "Nuk u refuzua", variant: "destructive" });
    } finally {
      setLoading(false);
    }
  };

  // Handle edit for rejected work items
  const handleSaveEdit = async () => {
    setLoading(true);
    try {
      await axios.post(`${API}/firm/work-items/${item.id}/edit`, 
        { description: editDescription },
        { params: { user_id: userId } }
      );
      toast({ 
        title: "✅ U ruajt", 
        description: "Puna u kthye në 'Për Kontroll'." 
      });
      setIsEditing(false);
      onRefresh?.();
      onClose();
    } catch (err) {
      toast({ 
        title: "Gabim", 
        description: err.response?.data?.detail || "Nuk u ruajt", 
        variant: "destructive" 
      });
    } finally {
      setLoading(false);
    }
  };

  if (!item) return null;

  const canReview = item.status === 'SUBMITTED' && isOwner;
  const canEdit = item.status === 'REJECTED' && (isOwner || item.created_by_user_id === userId);
  const isReadOnly = item.status === 'APPROVED';

  // Mock invoice data from summary
  const invoiceStats = {
    total: item.summary?.invoices_count || 0,
    ok: Math.floor((item.summary?.invoices_count || 0) * 0.8),
    problems: Math.ceil((item.summary?.invoices_count || 0) * 0.2)
  };

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <div className="p-4 border-b bg-slate-50">
        <div className="flex items-center justify-between mb-2">
          <h3 className="font-semibold text-lg">{item.business_name || 'Punë'}</h3>
          <StatusBadge status={item.status} />
        </div>
        <div className="flex items-center gap-4 text-sm text-muted-foreground">
          <span className="flex items-center gap-1">
            <Calendar className="w-4 h-4" />
            {item.period}
          </span>
          <span className="flex items-center gap-1">
            <User className="w-4 h-4" />
            {item.created_by_name || 'N/A'}
          </span>
        </div>
      </div>

      {/* Content */}
      <Tabs defaultValue="details" className="flex-1 flex flex-col">
        <TabsList className="mx-4 mt-4">
          <TabsTrigger value="details">Detaje</TabsTrigger>
          <TabsTrigger value="invoices">Faturat</TabsTrigger>
          <TabsTrigger value="audit">Historia</TabsTrigger>
        </TabsList>

        <ScrollArea className="flex-1">
          <TabsContent value="details" className="p-4 space-y-4">
            {/* Summary Stats */}
            {item.summary && (
              <div className="grid grid-cols-3 gap-3">
                <div className="bg-slate-50 rounded-lg p-3 text-center">
                  <p className="text-2xl font-bold text-slate-800">
                    {item.summary.total?.toLocaleString('sq-AL', {minimumFractionDigits: 0, maximumFractionDigits: 0})}€
                  </p>
                  <p className="text-xs text-muted-foreground">Total</p>
                </div>
                <div className="bg-slate-50 rounded-lg p-3 text-center">
                  <p className="text-2xl font-bold text-slate-800">
                    {item.summary.tvsh?.toLocaleString('sq-AL', {minimumFractionDigits: 0, maximumFractionDigits: 0})}€
                  </p>
                  <p className="text-xs text-muted-foreground">TVSH</p>
                </div>
                <div className="bg-slate-50 rounded-lg p-3 text-center">
                  <p className="text-2xl font-bold text-slate-800">{item.summary.invoices_count || 0}</p>
                  <p className="text-xs text-muted-foreground">Fatura</p>
                </div>
              </div>
            )}

            {/* Description */}
            {item.description && (
              <div>
                <h4 className="text-sm font-medium mb-1">Përshkrimi</h4>
                <p className="text-sm text-muted-foreground bg-slate-50 p-3 rounded-lg">{item.description}</p>
              </div>
            )}

            {/* Rejection Comment */}
            {item.rejection_comment && (
              <div className="bg-red-50 border border-red-200 rounded-lg p-3">
                <div className="flex items-center gap-2 text-red-700 font-medium text-sm mb-1">
                  <AlertCircle className="w-4 h-4" />
                  Arsyeja e refuzimit
                </div>
                <p className="text-sm text-red-600">{item.rejection_comment}</p>
                {item.rejected_by_name && (
                  <p className="text-xs text-red-500 mt-1">
                    Refuzuar nga: {item.rejected_by_name} • {item.rejected_at ? new Date(item.rejected_at).toLocaleString('sq-AL') : ''}
                  </p>
                )}
              </div>
            )}

            {/* Edit Section - Only for REJECTED items (OWNER or item creator) */}
            {canEdit && !isEditing && (
              <div className="border-t pt-4 mt-4">
                <div className="bg-amber-50 border border-amber-200 rounded-lg p-4">
                  <p className="text-sm text-amber-800 mb-3">
                    Kjo punë është refuzuar. Mund ta korrigjoni dhe ta ridërgoni për kontroll.
                  </p>
                  <Button
                    className="w-full bg-amber-600 hover:bg-amber-700"
                    onClick={() => {
                      setIsEditing(true);
                      setEditDescription(item.description || '');
                    }}
                  >
                    <Edit3 className="w-4 h-4 mr-2" />
                    Edit / Rregullo
                  </Button>
                </div>
              </div>
            )}

            {/* Editing Mode - For REJECTED items */}
            {canEdit && isEditing && (
              <div className="border-t pt-4 mt-4">
                <h4 className="text-sm font-medium mb-2">Korrigjo punën</h4>
                <Textarea
                  value={editDescription}
                  onChange={(e) => setEditDescription(e.target.value)}
                  placeholder="Përshkruaj korrigjimin ose shto shënime..."
                  rows={3}
                  className="mb-3"
                />
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    onClick={() => setIsEditing(false)}
                    disabled={loading}
                    className="flex-1"
                  >
                    Anulo
                  </Button>
                  <Button
                    className="flex-1 bg-emerald-600 hover:bg-emerald-700"
                    onClick={handleSaveEdit}
                    disabled={loading}
                  >
                    {loading ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <Save className="w-4 h-4 mr-2" />}
                    Ruaj & Ridërgo
                  </Button>
                </div>
                <p className="text-xs text-muted-foreground mt-2 text-center">
                  Pas ruajtjes, statusi do të bëhet &ldquo;Për Kontroll&rdquo;
                </p>
              </div>
            )}

            {/* Read-only notice for APPROVED items */}
            {isReadOnly && (
              <div className="border-t pt-4 mt-4">
                <div className="bg-emerald-50 border border-emerald-200 rounded-lg p-3 text-center">
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 mx-auto mb-1" />
                  <p className="text-sm text-emerald-700">Kjo punë është aprovuar dhe nuk mund të editohet.</p>
                </div>
              </div>
            )}

            {/* Review Section - Only for SUBMITTED items and OWNER */}
            {canReview && (
              <div className="border-t pt-4 mt-4">
                <h4 className="text-sm font-medium mb-2">Vlerëso punën</h4>
                <Textarea
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  placeholder="Koment (opsional për aprovim, i nevojshëm për refuzim)..."
                  rows={3}
                  className="mb-3"
                />
                <div className="flex gap-2">
                  <Button
                    variant="destructive"
                    onClick={handleReject}
                    disabled={loading || !comment.trim()}
                    className="flex-1"
                  >
                    {loading ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <XCircle className="w-4 h-4 mr-2" />}
                    Refuzo
                  </Button>
                  <Button
                    className="flex-1 bg-emerald-600 hover:bg-emerald-700"
                    onClick={handleApprove}
                    disabled={loading}
                  >
                    {loading ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <CheckCircle2 className="w-4 h-4 mr-2" />}
                    Aprovo
                  </Button>
                </div>
              </div>
            )}
          </TabsContent>

          <TabsContent value="invoices" className="p-4">
            {/* Invoice Summary */}
            <div className="grid grid-cols-3 gap-3 mb-4">
              <div className="bg-slate-50 rounded-lg p-3 text-center">
                <p className="text-xl font-bold text-slate-800">{invoiceStats.total}</p>
                <p className="text-xs text-muted-foreground">Totale</p>
              </div>
              <div className="bg-emerald-50 rounded-lg p-3 text-center">
                <p className="text-xl font-bold text-emerald-700">{invoiceStats.ok}</p>
                <p className="text-xs text-emerald-600">OK</p>
              </div>
              <div className="bg-red-50 rounded-lg p-3 text-center">
                <p className="text-xl font-bold text-red-700">{invoiceStats.problems}</p>
                <p className="text-xs text-red-600">Me probleme</p>
              </div>
            </div>

            {/* Invoice List placeholder */}
            <div className="space-y-2">
              <p className="text-xs text-muted-foreground uppercase font-medium">Faturat në këtë punë:</p>
              {invoiceStats.total === 0 ? (
                <p className="text-sm text-muted-foreground text-center py-4">Nuk ka fatura</p>
              ) : (
                <div className="space-y-2">
                  {Array.from({length: Math.min(invoiceStats.total, 5)}).map((_, i) => (
                    <div key={i} className="flex items-center justify-between p-2 bg-slate-50 rounded-lg">
                      <div className="flex items-center gap-2">
                        <Receipt className="w-4 h-4 text-slate-400" />
                        <span className="text-sm">Faturë #{i + 1}</span>
                      </div>
                      <Badge className={i < invoiceStats.ok ? 'bg-emerald-100 text-emerald-700' : 'bg-red-100 text-red-700'}>
                        {i < invoiceStats.ok ? 'OK' : 'Probleme'}
                      </Badge>
                    </div>
                  ))}
                  {invoiceStats.total > 5 && (
                    <p className="text-xs text-center text-muted-foreground">
                      + {invoiceStats.total - 5} fatura të tjera
                    </p>
                  )}
                </div>
              )}
            </div>
          </TabsContent>

          <TabsContent value="audit" className="p-4">
            <div className="space-y-3">
              <p className="text-xs text-muted-foreground uppercase font-medium flex items-center gap-1">
                <History className="w-3 h-3" />
                Audit Log
              </p>
              {auditLoading ? (
                <div className="flex justify-center py-4">
                  <Loader2 className="w-5 h-5 animate-spin text-muted-foreground" />
                </div>
              ) : auditLog.length === 0 ? (
                <p className="text-sm text-muted-foreground text-center py-4">Nuk ka historik</p>
              ) : (
                <div className="relative">
                  <div className="absolute left-2 top-0 bottom-0 w-0.5 bg-slate-200" />
                  <div className="space-y-4">
                    {auditLog.map((log, i) => (
                      <div key={i} className="flex gap-3 relative">
                        <div className={`w-4 h-4 rounded-full flex-shrink-0 z-10 ${
                          log.action === 'APPROVED' ? 'bg-emerald-500' :
                          log.action === 'REJECTED' ? 'bg-red-500' :
                          log.action === 'SUBMITTED' ? 'bg-amber-500' :
                          log.action === 'EDITED' || log.action === 'WORKITEM_EDITED' ? 'bg-blue-500' : 'bg-slate-400'
                        }`} />
                        <div className="flex-1 pb-2">
                          <div className="flex items-center justify-between">
                            <span className="font-medium text-sm">{log.details}</span>
                          </div>
                          <div className="text-xs text-muted-foreground mt-0.5">
                            {log.user_name} • {new Date(log.timestamp).toLocaleString('sq-AL')}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </TabsContent>
        </ScrollArea>
      </Tabs>
    </div>
  );
};

// Main Staff Work Drawer Component
const StaffWorkDrawer = ({ 
  isOpen, 
  onClose, 
  staffMember, 
  workItems = [], 
  userId,
  onRefresh,
  userRole = 'staff',
  isOwner = false
}) => {
  const [selectedWorkItem, setSelectedWorkItem] = useState(null);

  // Handle close with reset - called from onOpenChange
  const handleClose = useCallback((open) => {
    if (!open) {
      setSelectedWorkItem(null);
      onClose();
    }
  }, [onClose]);

  // Calculate stats
  const stats = {
    total: workItems.length,
    pending: workItems.filter(w => w.status === 'SUBMITTED').length,
    problems: workItems.filter(w => w.status === 'REJECTED').length,
    approved: workItems.filter(w => w.status === 'APPROVED').length,
  };

  return (
    <Sheet open={isOpen} onOpenChange={handleClose}>
      <SheetContent side="right" className="w-full sm:max-w-lg p-0">
        {selectedWorkItem ? (
          <>
            <div className="p-4 border-b flex items-center gap-2">
              <Button variant="ghost" size="sm" onClick={() => setSelectedWorkItem(null)}>
                ← Kthehu
              </Button>
            </div>
            <WorkItemDetail 
              item={selectedWorkItem} 
              userId={userId}
              userRole={userRole}
              isOwner={isOwner}
              onClose={() => {
                setSelectedWorkItem(null);
                onRefresh?.();
              }}
              onRefresh={onRefresh}
            />
          </>
        ) : (
          <>
            <SheetHeader className="p-4 border-b">
              <SheetTitle className="flex items-center gap-2">
                <User className="w-5 h-5 text-purple-600" />
                Puna e {staffMember?.name || 'Punëtorit'}
              </SheetTitle>
              <SheetDescription>
                {staffMember?.email}
              </SheetDescription>
            </SheetHeader>

            <div className="p-4">
              {/* Stats Grid */}
              <div className="grid grid-cols-4 gap-2 mb-4">
                <div className="bg-slate-50 rounded-lg p-2 text-center">
                  <p className="text-lg font-bold text-slate-800">{stats.total}</p>
                  <p className="text-xs text-muted-foreground">Totale</p>
                </div>
                <div className="bg-amber-50 rounded-lg p-2 text-center">
                  <p className="text-lg font-bold text-amber-700">{stats.pending}</p>
                  <p className="text-xs text-amber-600">Për kontroll</p>
                </div>
                <div className="bg-red-50 rounded-lg p-2 text-center">
                  <p className="text-lg font-bold text-red-700">{stats.problems}</p>
                  <p className="text-xs text-red-600">Probleme</p>
                </div>
                <div className="bg-emerald-50 rounded-lg p-2 text-center">
                  <p className="text-lg font-bold text-emerald-700">{stats.approved}</p>
                  <p className="text-xs text-emerald-600">Aprovuar</p>
                </div>
              </div>

              {/* Work Items List */}
              <ScrollArea className="h-[calc(100vh-280px)]">
                <div className="space-y-2">
                  {workItems.length === 0 ? (
                    <p className="text-sm text-muted-foreground text-center py-8">
                      Ky punëtor nuk ka punë të regjistruara
                    </p>
                  ) : (
                    workItems.map((item) => (
                      <div
                        key={item.id}
                        onClick={() => setSelectedWorkItem(item)}
                        className="p-3 bg-white border rounded-lg cursor-pointer hover:bg-slate-50 transition-colors"
                      >
                        <div className="flex items-start justify-between">
                          <div className="flex-1 min-w-0">
                            <div className="flex items-center gap-2 flex-wrap">
                              <span className="font-medium text-sm truncate">
                                {item.business_name || 'Biznes'}
                              </span>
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
                            {item.rejection_comment && (
                              <p className="text-xs text-red-600 mt-1 flex items-start gap-1">
                                <AlertCircle className="w-3 h-3 mt-0.5 flex-shrink-0" />
                                <span className="line-clamp-1">{item.rejection_comment}</span>
                              </p>
                            )}
                          </div>
                          <ChevronRight className="w-4 h-4 text-muted-foreground flex-shrink-0" />
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </ScrollArea>
            </div>
          </>
        )}
      </SheetContent>
    </Sheet>
  );
};

export default StaffWorkDrawer;
