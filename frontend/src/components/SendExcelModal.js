import React, { useState, useEffect, useCallback } from 'react';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { Sheet, SheetContent, SheetDescription, SheetFooter, SheetHeader, SheetTitle } from '@/components/ui/sheet';
import { 
  FileSpreadsheet, Send, Calendar, Receipt, Calculator, Loader2, 
  AlertTriangle, UserCircle, Table2, CheckCircle2, Clock, Check,
  Flag, Edit3, X, Save, Lock, Crown, Building2
} from 'lucide-react';
import { ScrollArea } from '@/components/ui/scroll-area';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const SendExcelModal = ({ 
  isOpen, 
  onClose, 
  onConfirm, 
  loading = false,
  invoices: initialInvoices = [],
  onInvoicesChange,
  onInvoiceAction,
  businessName = "Demo Biznes SH.P.K",
  businessId = "demo-business-001",
  businessUserId = "demo-user-123",
  userRole = "business",
  userId = null,
  excelPreview = null,
  onSubmitToPro = null  // Callback for submitting to Kontabilist PRO
}) => {
  const [invoices, setInvoices] = useState(initialInvoices);
  const [editingInvoice, setEditingInvoice] = useState(null);
  const [editSheetOpen, setEditSheetOpen] = useState(false);
  const [actionLoading, setActionLoading] = useState(null);
  const [editForm, setEditForm] = useState({});
  const [flagComment, setFlagComment] = useState('');
  
  // Firm membership state
  const [firmMembership, setFirmMembership] = useState(null);
  const [loadingMembership, setLoadingMembership] = useState(false);
  const [submittingToPro, setSubmittingToPro] = useState(false);
  const [submittedToPro, setSubmittedToPro] = useState(false);

  const isAccountant = userRole === 'accountant';
  const actualUserId = userId || businessUserId;

  // Check firm membership when modal opens (only for accountants)
  const checkFirmMembership = useCallback(async () => {
    if (!isAccountant || !actualUserId) return;
    
    setLoadingMembership(true);
    try {
      const response = await axios.get(`${API}/firm/membership`, {
        params: { user_id: actualUserId }
      });
      setFirmMembership(response.data);
    } catch (err) {
      console.error('Error checking firm membership:', err);
      setFirmMembership(null);
    } finally {
      setLoadingMembership(false);
    }
  }, [isAccountant, actualUserId]);

  useEffect(() => {
    if (isOpen && isAccountant) {
      checkFirmMembership();
      setSubmittedToPro(false); // Reset on modal open
    }
  }, [isOpen, isAccountant, checkFirmMembership]);

  // Can show "Dërgo te Kontabilist PRO" button
  const canSubmitToPro = firmMembership?.is_firm_member && firmMembership?.can_submit_for_review;

  // Handle submit to Kontabilist PRO
  const handleSubmitToPro = async () => {
    if (!canSubmitToPro || submittingToPro) return;
    
    setSubmittingToPro(true);
    try {
      // Get period from preview or generate current
      const now = new Date();
      const period = excelPreview?.period?.raw || `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
      
      // Step 1: Create work item
      const createResponse = await axios.post(`${API}/firm/work-items`, {
        business_id: businessId,
        business_name: businessName,
        period: period,
        export_job_id: excelPreview?.export_job_id || null,
        summary: {
          total: stats.total_amount,
          tvsh: stats.total_tvsh,
          invoices_count: stats.total
        },
        description: `Eksport ${excelPreview?.period?.display || period}`
      }, {
        params: { user_id: actualUserId }
      });
      
      if (!createResponse.data.ok) {
        throw new Error('Failed to create work item');
      }
      
      const workItemId = createResponse.data.work_item_id;
      
      // Step 2: Submit for review
      const submitResponse = await axios.post(`${API}/firm/work-items/${workItemId}/submit`, null, {
        params: { user_id: actualUserId }
      });
      
      if (submitResponse.data.ok) {
        setSubmittedToPro(true);
        
        // Callback to parent if provided
        if (onSubmitToPro) {
          onSubmitToPro({
            workItemId,
            firmName: firmMembership.firm_name,
            period
          });
        }
      }
    } catch (err) {
      console.error('Error submitting to PRO:', err);
      // Show error via callback or alert
      if (onSubmitToPro) {
        onSubmitToPro({ error: err.response?.data?.detail || 'Gabim në dërgim' });
      }
    } finally {
      setSubmittingToPro(false);
    }
  };

  // Sync invoices when prop changes
  React.useEffect(() => {
    setInvoices(initialInvoices);
  }, [initialInvoices]);

  // Get period info from preview or calculate
  const periodDisplay = excelPreview?.period?.display || (() => {
    const now = new Date();
    const monthNames = [
      'Janar', 'Shkurt', 'Mars', 'Prill', 'Maj', 'Qershor',
      'Korrik', 'Gusht', 'Shtator', 'Tetor', 'Nëntor', 'Dhjetor'
    ];
    return `${monthNames[now.getMonth()]} ${now.getFullYear()}`;
  })();

  // Stats from preview or calculate
  const stats = excelPreview?.stats || {
    total: invoices.length,
    approved: invoices.filter(inv => inv.status === 'Aprovuar').length,
    pending: invoices.filter(inv => inv.status === 'Në Pritje').length,
    problems: invoices.filter(inv => inv.status === 'Me Probleme').length,
    total_amount: invoices.reduce((sum, inv) => sum + (typeof inv.amount === 'number' ? inv.amount : 0), 0),
    total_tvsh: invoices.reduce((sum, inv) => sum + (typeof inv.tvsh === 'number' ? inv.tvsh : 0), 0),
  };
  
  // Calculate totals
  const parseAmount = (amountStr) => {
    if (typeof amountStr === 'number') return amountStr;
    const num = parseFloat(amountStr?.replace('€', '').replace(',', '.').trim() || '0');
    return isNaN(num) ? 0 : num;
  };
  
  const formatAmount = (amount) => {
    if (typeof amount === 'number') return `${amount.toFixed(2)}€`;
    return amount;
  };
  
  const totalAmount = stats.total_amount;
  const problemCount = stats.problems;
  const problematicInvoices = invoices.filter(inv => inv.status === 'Me Probleme');

  // Handle approve action - only accountant can approve
  const handleApprove = async (invoice) => {
    if (!isAccountant) return;
    
    setActionLoading(invoice.id);
    
    try {
      if (onInvoiceAction) {
        await onInvoiceAction(invoice.id, 'approve');
      } else {
        await axios.post(`${API}/invoices/action`, {
          user_id: businessUserId,
          invoice_id: invoice.id,
          action: "approve"
        });
      }
      
      // Update local state
      const updatedInvoices = invoices.map(inv => 
        inv.id === invoice.id 
          ? { ...inv, status: 'Aprovuar', issue_hint: '', problem_comment: null }
          : inv
      );
      setInvoices(updatedInvoices);
      
      // Notify parent
      if (onInvoicesChange) {
        onInvoicesChange(updatedInvoices);
      }
    } catch (err) {
      console.error('Error approving invoice:', err);
    } finally {
      setActionLoading(null);
    }
  };

  // Open edit sheet - check edit permissions
  const handleOpenEdit = (invoice) => {
    // Business cannot edit approved invoices
    if (!isAccountant && invoice.status === 'Aprovuar') {
      return;
    }
    
    setEditingInvoice(invoice);
    setEditForm({
      date: invoice.date,
      furnitori: invoice.furnitori,
      pershkrimi: invoice.pershkrimi,
      amount: typeof invoice.amount === 'number' ? invoice.amount.toString() : invoice.amount.replace('€', '').trim(),
      tvsh: typeof invoice.tvsh === 'number' ? invoice.tvsh.toString() : invoice.tvsh.replace('€', '').trim(),
      status: invoice.status === 'Me Probleme' ? 'Në Pritje' : invoice.status,
      comment: '',
      notifyBusiness: false,
    });
    setFlagComment('');
    setEditSheetOpen(true);
  };

  // Handle flag as problematic - only accountant
  const handleFlag = async (invoice) => {
    if (!isAccountant || !flagComment.trim()) return;
    
    setActionLoading(invoice.id);
    
    try {
      if (onInvoiceAction) {
        await onInvoiceAction(invoice.id, 'flag', { comment: flagComment });
      } else {
        await axios.post(`${API}/invoices/action`, {
          user_id: businessUserId,
          invoice_id: invoice.id,
          action: "flag",
          comment: flagComment
        });
      }
      
      // Update local state
      const updatedInvoices = invoices.map(inv => 
        inv.id === invoice.id 
          ? { ...inv, status: 'Me Probleme', issue_hint: 'Kërkon korrigjim', problem_comment: flagComment }
          : inv
      );
      setInvoices(updatedInvoices);
      
      // Notify parent
      if (onInvoicesChange) {
        onInvoicesChange(updatedInvoices);
      }
      
      setFlagComment('');
    } catch (err) {
      console.error('Error flagging invoice:', err);
    } finally {
      setActionLoading(null);
    }
  };

  // Handle save edit
  const handleSaveEdit = async () => {
    if (!editingInvoice) return;
    
    setActionLoading(editingInvoice.id);
    
    try {
      const updateData = {
        date: editForm.date,
        furnitori: editForm.furnitori,
        pershkrimi: editForm.pershkrimi,
      };
      
      // Only accountant can edit amount/tvsh on approved invoices
      if (isAccountant || editingInvoice.status !== 'Aprovuar') {
        updateData.amount = parseFloat(editForm.amount);
        updateData.tvsh = parseFloat(editForm.tvsh);
      }
      
      if (onInvoiceAction) {
        await onInvoiceAction(editingInvoice.id, 'update', {
          updated_data: updateData,
          new_status: isAccountant ? editForm.status : undefined,
          comment: editForm.comment
        });
      } else {
        await axios.post(`${API}/invoices/action`, {
          user_id: businessUserId,
          invoice_id: editingInvoice.id,
          action: "update",
          new_status: isAccountant ? editForm.status : undefined,
          comment: editForm.comment,
          updated_data: updateData
        });
      }
      
      // If notify business is checked, send notification
      if (editForm.notifyBusiness && editForm.comment && isAccountant) {
        await axios.post(`${API}/invoices/flag-notify`, {
          user_id: businessUserId,
          business_user_id: businessUserId,
          invoice_id: editingInvoice.id,
          message: `Fatura #${editingInvoice.id} kërkon korrigjim: ${editForm.comment}`
        });
      }
      
      // Update local state
      const updatedInvoices = invoices.map(inv => 
        inv.id === editingInvoice.id 
          ? { 
              ...inv, 
              date: editForm.date,
              furnitori: editForm.furnitori,
              pershkrimi: editForm.pershkrimi,
              amount: parseFloat(editForm.amount),
              tvsh: parseFloat(editForm.tvsh),
              status: isAccountant ? editForm.status : inv.status,
              issue_hint: editForm.comment || inv.issue_hint,
            }
          : inv
      );
      setInvoices(updatedInvoices);
      
      // Notify parent
      if (onInvoicesChange) {
        onInvoicesChange(updatedInvoices);
      }
      
      setEditSheetOpen(false);
      setEditingInvoice(null);
    } catch (err) {
      console.error('Error saving edit:', err);
    } finally {
      setActionLoading(null);
    }
  };

  // Status badge styling
  const getStatusBadge = (status) => {
    switch (status) {
      case 'Aprovuar':
        return (
          <Badge className="bg-emerald-100 text-emerald-700 hover:bg-emerald-100 text-xs px-2">
            <CheckCircle2 className="w-3 h-3 mr-1" />
            Aprovuar
          </Badge>
        );
      case 'Në Pritje':
        return (
          <Badge className="bg-amber-100 text-amber-700 hover:bg-amber-100 text-xs px-2">
            <Clock className="w-3 h-3 mr-1" />
            Në Pritje
          </Badge>
        );
      case 'Me Probleme':
        return (
          <Badge className="bg-red-100 text-red-700 hover:bg-red-100 text-xs px-2">
            <AlertTriangle className="w-3 h-3 mr-1" />
            Me Probleme
          </Badge>
        );
      default:
        return <Badge variant="secondary" className="text-xs">{status}</Badge>;
    }
  };

  // Truncate text helper (inline, not a component)
  const truncateText = (text, maxLength = 18) => {
    if (!text) return '—';
    if (text.length <= maxLength) return text;
    return text.slice(0, maxLength) + '...';
  };

  // Render invoice row (not a component, just a helper function)
  const renderInvoiceRow = (invoice) => {
    const isProblematic = invoice.status === 'Me Probleme';
    const isLoading = actionLoading === invoice.id;
    
    return (
      <div 
        key={invoice.id}
        className={`grid grid-cols-12 gap-2 py-2.5 px-3 border-b last:border-0 items-center ${
          isProblematic ? 'bg-red-50/50' : 'hover:bg-muted/30'
        }`}
      >
        {/* Data - 2 cols */}
        <div className="col-span-2 text-sm text-muted-foreground">
          {invoice.date}
        </div>
        
        {/* Furnitori - 2 cols */}
        <div className="col-span-2 font-medium text-sm" title={invoice.furnitori}>
          {truncateText(invoice.furnitori, 12)}
        </div>
        
        {/* Përshkrimi - 2 cols */}
        <div className="col-span-2 text-sm text-muted-foreground" title={invoice.pershkrimi}>
          {truncateText(invoice.pershkrimi, 14)}
        </div>
        
        {/* Shuma - 1 col */}
        <div className="col-span-1 text-sm font-semibold text-right">
          {formatAmount(invoice.amount)}
        </div>
        
        {/* Status - 2 cols */}
        <div className="col-span-2 flex justify-center">
          {getStatusBadge(invoice.status)}
        </div>
        
        {/* Actions - 3 cols */}
        <div className="col-span-3 flex justify-end gap-1">
          {/* Business user: can only edit non-approved invoices */}
          {!isAccountant && invoice.status !== 'Aprovuar' && (
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="h-7 px-2 text-blue-600 hover:text-blue-700 hover:bg-blue-50"
                    onClick={() => handleOpenEdit(invoice)}
                    disabled={isLoading}
                  >
                    <Edit3 className="w-4 h-4 mr-1" />
                    <span className="text-xs">Edito</span>
                  </Button>
                </TooltipTrigger>
                <TooltipContent>Edito faturën</TooltipContent>
              </Tooltip>
            </TooltipProvider>
          )}
          
          {/* Business user: show lock for approved invoices */}
          {!isAccountant && invoice.status === 'Aprovuar' && (
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger asChild>
                  <span className="flex items-center gap-1 text-xs text-muted-foreground">
                    <Lock className="w-3 h-3" />
                    E kyçur
                  </span>
                </TooltipTrigger>
                <TooltipContent>Fatura është aprovuar - nuk mund të editohet</TooltipContent>
              </Tooltip>
            </TooltipProvider>
          )}
          
          {/* Accountant: full actions */}
          {isAccountant && (
            <>
              {/* Approve button - for pending/problem invoices */}
              {invoice.status !== 'Aprovuar' && (
                <TooltipProvider>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <Button
                        size="sm"
                        variant="ghost"
                        className="h-7 px-2 text-emerald-600 hover:text-emerald-700 hover:bg-emerald-50"
                        onClick={() => handleApprove(invoice)}
                        disabled={isLoading}
                      >
                        {isLoading ? (
                          <Loader2 className="w-4 h-4 animate-spin" />
                        ) : (
                          <>
                            <Check className="w-4 h-4 mr-1" />
                            <span className="text-xs">Aprovo</span>
                          </>
                        )}
                      </Button>
                    </TooltipTrigger>
                    <TooltipContent>Aprovo faturën</TooltipContent>
                  </Tooltip>
                </TooltipProvider>
              )}
              
              {/* Edit button - accountant can always edit */}
              <TooltipProvider>
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Button
                      size="sm"
                      variant="ghost"
                      className="h-7 px-2 text-amber-600 hover:text-amber-700 hover:bg-amber-50"
                      onClick={() => handleOpenEdit(invoice)}
                      disabled={isLoading}
                    >
                      <Edit3 className="w-4 h-4 mr-1" />
                      <span className="text-xs">Edito</span>
                    </Button>
                  </TooltipTrigger>
                  <TooltipContent>Edito faturën</TooltipContent>
                </Tooltip>
              </TooltipProvider>
            </>
          )}
          
          {/* Show problem comment if exists */}
          {invoice.problem_comment && (
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger asChild>
                  <span className="ml-1">
                    <AlertTriangle className="w-4 h-4 text-red-500" />
                  </span>
                </TooltipTrigger>
                <TooltipContent className="max-w-xs">
                  <p className="text-xs">💬 {invoice.problem_comment}</p>
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
          )}
        </div>
      </div>
    );
  };

  return (
    <>
      <Dialog open={isOpen} onOpenChange={onClose}>
        <DialogContent 
          className="sm:max-w-[900px] max-h-[90vh] p-0 gap-0 overflow-hidden" 
          data-testid="send-excel-modal"
        >
          {/* Header */}
          <DialogHeader className="p-6 pb-4 border-b">
            <div className="flex items-center gap-4">
              <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-emerald-100 to-emerald-200 flex items-center justify-center flex-shrink-0">
                <Send className="w-6 h-6 text-emerald-600" />
              </div>
              <div className="flex-1">
                <DialogTitle className="text-xl">Po dërgoni Excel-in e muajit aktual</DialogTitle>
                <DialogDescription className="mt-1">
                  Kontabilisti do të njoftohet dhe Excel-i do të shfaqet në dashboard-in e tij.
                </DialogDescription>
              </div>
            </div>
          </DialogHeader>

          {/* Content */}
          <div className="p-6 space-y-5 overflow-y-auto max-h-[calc(90vh-200px)]">
            {/* Summary Cards Row - Compact */}
            <div className="grid grid-cols-5 gap-2">
              {/* Period */}
              <div className="flex items-center gap-2 bg-muted/50 rounded-lg p-2">
                <Calendar className="w-4 h-4 text-emerald-600" />
                <div>
                  <p className="text-xs text-muted-foreground">Periudha</p>
                  <p className="font-semibold text-xs">{periodDisplay}</p>
                </div>
              </div>
              
              {/* Invoice Count */}
              <div className="flex items-center gap-2 bg-muted/50 rounded-lg p-2">
                <Receipt className="w-4 h-4 text-muted-foreground" />
                <div>
                  <p className="text-xs text-muted-foreground">Fatura</p>
                  <p className="font-semibold text-xs">{stats.total}</p>
                </div>
              </div>
              
              {/* Total Amount */}
              <div className="flex items-center gap-2 bg-emerald-50 rounded-lg p-2">
                <Calculator className="w-4 h-4 text-emerald-600" />
                <div>
                  <p className="text-xs text-emerald-600">Totali</p>
                  <p className="font-semibold text-xs text-emerald-700">{formatAmount(totalAmount)}</p>
                </div>
              </div>
              
              {/* Approved */}
              <div className="flex items-center gap-2 bg-muted/50 rounded-lg p-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                <div>
                  <p className="text-xs text-muted-foreground">Aprovuara</p>
                  <p className="font-semibold text-xs">{stats.approved}</p>
                </div>
              </div>
              
              {/* Problems */}
              <div className={`flex items-center gap-2 rounded-lg p-2 ${
                problemCount > 0 ? 'bg-red-50 border border-red-200' : 'bg-muted/50'
              }`}>
                <AlertTriangle className={`w-4 h-4 ${problemCount > 0 ? 'text-red-500' : 'text-muted-foreground'}`} />
                <div>
                  <p className="text-xs text-muted-foreground">Probleme</p>
                  <p className={`font-semibold text-xs ${problemCount > 0 ? 'text-red-600' : ''}`}>{problemCount}</p>
                </div>
              </div>
            </div>

            {/* Excel Preview with Tabs */}
            <div className="border rounded-xl overflow-hidden">
              {/* Header */}
              <div className="bg-emerald-600 text-white px-4 py-2.5 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <FileSpreadsheet className="w-4 h-4" />
                  <span className="font-medium">Pamja e Excel-it</span>
                </div>
                <Badge variant="secondary" className="bg-emerald-700/50 text-white border-0">
                  <Table2 className="w-3 h-3 mr-1" />
                  2 Sheets
                </Badge>
              </div>
              
              <Tabs defaultValue="all" className="w-full">
                <TabsList className="w-full justify-start rounded-none border-b bg-muted/30 p-0 h-auto">
                  <TabsTrigger 
                    value="all" 
                    className="rounded-none border-b-2 border-transparent data-[state=active]:border-emerald-600 data-[state=active]:bg-transparent data-[state=active]:shadow-none px-5 py-2.5 font-medium"
                  >
                    Të gjitha
                    <Badge variant="secondary" className="ml-2 bg-emerald-100 text-emerald-700">
                      {invoices.length}
                    </Badge>
                  </TabsTrigger>
                  <TabsTrigger 
                    value="problems" 
                    className="rounded-none border-b-2 border-transparent data-[state=active]:border-red-500 data-[state=active]:bg-transparent data-[state=active]:shadow-none px-5 py-2.5 font-medium"
                  >
                    Problematikat
                    <Badge 
                      variant="secondary" 
                      className={`ml-2 ${problemCount > 0 ? 'bg-red-100 text-red-700' : 'bg-muted text-muted-foreground'}`}
                    >
                      {problemCount}
                    </Badge>
                  </TabsTrigger>
                </TabsList>
                
                {/* Sheet 1: Të gjitha */}
                <TabsContent value="all" className="mt-0">
                  {/* Table Header */}
                  <div className="grid grid-cols-12 gap-2 py-2 px-3 bg-muted/50 border-b text-xs font-medium text-muted-foreground">
                    <div className="col-span-2">Data</div>
                    <div className="col-span-2">Furnitori</div>
                    <div className="col-span-2">Përshkrimi</div>
                    <div className="col-span-1 text-right">Shuma</div>
                    <div className="col-span-2 text-center">Status</div>
                    <div className="col-span-3 text-right">Veprime</div>
                  </div>
                  
                  {/* Table Body */}
                  <ScrollArea className="max-h-[220px]">
                    <div>
                      {invoices.map((invoice) => renderInvoiceRow(invoice))}
                    </div>
                  </ScrollArea>
                </TabsContent>
                
                {/* Sheet 2: Problematikat */}
                <TabsContent value="problems" className="mt-0">
                  {/* Table Header */}
                  <div className="grid grid-cols-12 gap-2 py-2 px-3 bg-red-50 border-b text-xs font-medium text-red-700">
                    <div className="col-span-2">Data</div>
                    <div className="col-span-2">Furnitori</div>
                    <div className="col-span-2">Përshkrimi</div>
                    <div className="col-span-1 text-right">Shuma</div>
                    <div className="col-span-2 text-center">Status</div>
                    <div className="col-span-3 text-right">Veprime</div>
                  </div>
                  
                  {/* Table Body */}
                  {problematicInvoices.length > 0 ? (
                    <ScrollArea className="max-h-[220px]">
                      <div>
                        {problematicInvoices.map((invoice) => renderInvoiceRow(invoice))}
                      </div>
                    </ScrollArea>
                  ) : (
                    <div className="py-8 text-center text-muted-foreground">
                      <CheckCircle2 className="w-8 h-8 mx-auto mb-2 text-emerald-500" />
                      <p className="text-sm font-medium">Të gjitha faturat janë në rregull!</p>
                      <p className="text-xs text-muted-foreground mt-1">Asnjë faturë me probleme</p>
                    </div>
                  )}
                </TabsContent>
              </Tabs>
            </div>

            {/* Info Note */}
            <p className="text-xs text-muted-foreground text-center">
              Excel-i final përfshin të gjitha kolonat. Veprimet ndryshojnë statusin në kohë reale.
            </p>

            {/* Recipient Info */}
            <div className="flex items-center gap-3 p-4 bg-blue-50 rounded-xl border border-blue-100">
              <div className="w-10 h-10 rounded-full bg-blue-100 flex items-center justify-center">
                <UserCircle className="w-5 h-5 text-blue-600" />
              </div>
              <div className="flex-1">
                <p className="font-medium text-blue-900">Kontabilisti juaj</p>
                <p className="text-sm text-blue-600">Do të marrë njoftim brenda app-it</p>
              </div>
            </div>

            {/* PRO Firm Submission Option - ONLY for firm members (STAFF role) */}
            {isAccountant && canSubmitToPro && !submittedToPro && (
              <div className="p-4 bg-gradient-to-r from-violet-50 to-indigo-50 rounded-xl border border-violet-200">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-full bg-violet-100 flex items-center justify-center">
                    <Crown className="w-5 h-5 text-violet-600" />
                  </div>
                  <div className="flex-1">
                    <p className="font-medium text-violet-900">Dërgo për Kontroll</p>
                    <p className="text-sm text-violet-600">
                      {firmMembership?.firm_name || 'Zyra juaj PRO'} do të kontrollojë punën
                    </p>
                  </div>
                  <Button
                    onClick={handleSubmitToPro}
                    disabled={submittingToPro || loading}
                    className="bg-violet-600 hover:bg-violet-700"
                    data-testid="submit-to-pro-btn"
                  >
                    {submittingToPro ? (
                      <>
                        <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                        Duke dërguar...
                      </>
                    ) : (
                      <>
                        <Building2 className="w-4 h-4 mr-2" />
                        Dorëzo për Kontroll
                      </>
                    )}
                  </Button>
                </div>
              </div>
            )}

            {/* Success message after PRO submission */}
            {isAccountant && submittedToPro && (
              <div className="p-4 bg-emerald-50 rounded-xl border border-emerald-200">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-full bg-emerald-100 flex items-center justify-center">
                    <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                  </div>
                  <div className="flex-1">
                    <p className="font-medium text-emerald-900">U dorëzua për kontroll</p>
                    <p className="text-sm text-emerald-600">
                      Menaxheri i {firmMembership?.firm_name || 'zyrës PRO'} do ta kontrollojë punën tuaj
                    </p>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Footer */}
          <DialogFooter className="p-4 border-t bg-muted/30">
            <div className="flex items-center justify-between w-full">
              <div className="text-sm text-muted-foreground">
                {problemCount > 0 && (
                  <span className="text-amber-600">
                    <AlertTriangle className="w-4 h-4 inline mr-1" />
                    {problemCount} fatura me probleme
                  </span>
                )}
              </div>
              <div className="flex items-center gap-3">
                <Button 
                  variant="outline" 
                  onClick={onClose}
                  disabled={loading || submittingToPro}
                  className="px-6"
                >
                  {submittedToPro ? 'Mbyll' : 'Anulo'}
                </Button>
                {!submittedToPro && (
                  <Button 
                    onClick={() => onConfirm(invoices)}
                    disabled={loading || submittingToPro}
                    className="px-6 bg-emerald-600 hover:bg-emerald-700"
                    data-testid="confirm-send-excel"
                  >
                    {loading ? (
                      <>
                        <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                        Duke dërguar...
                      </>
                    ) : (
                      <>
                        <Send className="w-4 h-4 mr-2" />
                        Dërgo te Kontabilisti
                      </>
                    )}
                  </Button>
                )}
              </div>
            </div>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Edit/Flag Side Sheet */}
      <Sheet open={editSheetOpen} onOpenChange={setEditSheetOpen}>
        <SheetContent className="sm:max-w-md" data-testid="edit-invoice-sheet">
          <SheetHeader>
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-lg bg-amber-100 flex items-center justify-center">
                <Edit3 className="w-5 h-5 text-amber-600" />
              </div>
              <div>
                <SheetTitle>Edito Faturën #{editingInvoice?.id}</SheetTitle>
                <SheetDescription>
                  {isAccountant 
                    ? 'Ndrysho të dhënat ose sinjalizoje për korrigjim'
                    : 'Ndrysho të dhënat e faturës'}
                </SheetDescription>
              </div>
            </div>
          </SheetHeader>

          <div className="py-6 space-y-4">
            {/* Show lock warning for business on approved */}
            {!isAccountant && editingInvoice?.status === 'Aprovuar' && (
              <div className="flex items-center gap-2 p-3 bg-red-50 rounded-lg border border-red-100 text-red-700 text-sm">
                <Lock className="w-4 h-4" />
                Fatura është aprovuar - shumat nuk mund të ndryshohen
              </div>
            )}

            {/* Date */}
            <div className="space-y-2">
              <Label htmlFor="date">Data</Label>
              <Input
                id="date"
                type="date"
                value={editForm.date || ''}
                onChange={(e) => setEditForm({ ...editForm, date: e.target.value })}
              />
            </div>

            {/* Supplier */}
            <div className="space-y-2">
              <Label htmlFor="furnitori">Furnitori</Label>
              <Input
                id="furnitori"
                value={editForm.furnitori || ''}
                onChange={(e) => setEditForm({ ...editForm, furnitori: e.target.value })}
              />
            </div>

            {/* Description */}
            <div className="space-y-2">
              <Label htmlFor="pershkrimi">Përshkrimi</Label>
              <Input
                id="pershkrimi"
                value={editForm.pershkrimi || ''}
                onChange={(e) => setEditForm({ ...editForm, pershkrimi: e.target.value })}
              />
            </div>

            {/* Amount & VAT - locked for business on approved invoices */}
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="amount" className="flex items-center gap-1">
                  Shuma (€)
                  {!isAccountant && editingInvoice?.status === 'Aprovuar' && (
                    <Lock className="w-3 h-3 text-red-500" />
                  )}
                </Label>
                <Input
                  id="amount"
                  type="number"
                  step="0.01"
                  value={editForm.amount || ''}
                  onChange={(e) => setEditForm({ ...editForm, amount: e.target.value })}
                  disabled={!isAccountant && editingInvoice?.status === 'Aprovuar'}
                  className={!isAccountant && editingInvoice?.status === 'Aprovuar' ? 'bg-muted' : ''}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="tvsh" className="flex items-center gap-1">
                  TVSH (€)
                  {!isAccountant && editingInvoice?.status === 'Aprovuar' && (
                    <Lock className="w-3 h-3 text-red-500" />
                  )}
                </Label>
                <Input
                  id="tvsh"
                  type="number"
                  step="0.01"
                  value={editForm.tvsh || ''}
                  onChange={(e) => setEditForm({ ...editForm, tvsh: e.target.value })}
                  disabled={!isAccountant && editingInvoice?.status === 'Aprovuar'}
                  className={!isAccountant && editingInvoice?.status === 'Aprovuar' ? 'bg-muted' : ''}
                />
              </div>
            </div>

            {/* Status - only accountant can change */}
            {isAccountant && (
              <div className="space-y-2">
                <Label>Statusi i ri</Label>
                <Select 
                  value={editForm.status} 
                  onValueChange={(value) => setEditForm({ ...editForm, status: value })}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="Aprovuar">
                      <div className="flex items-center gap-2">
                        <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                        Aprovuar
                      </div>
                    </SelectItem>
                    <SelectItem value="Në Pritje">
                      <div className="flex items-center gap-2">
                        <Clock className="w-4 h-4 text-amber-500" />
                        Në Pritje
                      </div>
                    </SelectItem>
                  </SelectContent>
                </Select>
              </div>
            )}

            {/* Comment */}
            <div className="space-y-2">
              <Label htmlFor="comment">Koment / Shënim</Label>
              <Textarea
                id="comment"
                placeholder="Shënime shtesë ose arsye për ndryshimin..."
                value={editForm.comment || ''}
                onChange={(e) => setEditForm({ ...editForm, comment: e.target.value })}
                rows={3}
              />
            </div>

            {/* Notify Business Checkbox - only for accountant */}
            {isAccountant && (
              <div className="flex items-center gap-3 p-3 bg-amber-50 rounded-lg border border-amber-100">
                <input
                  type="checkbox"
                  id="notifyBusiness"
                  checked={editForm.notifyBusiness || false}
                  onChange={(e) => setEditForm({ ...editForm, notifyBusiness: e.target.checked })}
                  className="w-4 h-4 rounded border-amber-300 text-amber-600 focus:ring-amber-500"
                />
                <label htmlFor="notifyBusiness" className="text-sm">
                  <span className="font-medium text-amber-900">Njofto biznesin</span>
                  <p className="text-xs text-amber-600">Biznesi do të marrë njoftim për korrigjimin e kërkuar</p>
                </label>
              </div>
            )}
          </div>

          <SheetFooter className="flex-row gap-3">
            <Button 
              variant="outline" 
              onClick={() => setEditSheetOpen(false)}
              className="flex-1"
            >
              Anulo
            </Button>
            <Button 
              onClick={handleSaveEdit}
              disabled={actionLoading === editingInvoice?.id}
              className="flex-1 bg-amber-600 hover:bg-amber-700"
            >
              {actionLoading === editingInvoice?.id ? (
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
              ) : (
                <Save className="w-4 h-4 mr-2" />
              )}
              Ruaj Ndryshimet
            </Button>
          </SheetFooter>
        </SheetContent>
      </Sheet>
    </>
  );
};

export default SendExcelModal;
