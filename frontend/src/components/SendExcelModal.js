import React from 'react';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { FileSpreadsheet, Send, Calendar, Receipt, Calculator, Loader2, AlertTriangle, UserCircle, Table2, CheckCircle2, Clock } from 'lucide-react';
import { ScrollArea } from '@/components/ui/scroll-area';

const SendExcelModal = ({ 
  isOpen, 
  onClose, 
  onConfirm, 
  loading = false,
  invoices = [],
  businessName = "Demo Biznes SH.P.K"
}) => {
  // Get current month info
  const now = new Date();
  const monthNames = [
    'Janar', 'Shkurt', 'Mars', 'Prill', 'Maj', 'Qershor',
    'Korrik', 'Gusht', 'Shtator', 'Tetor', 'Nëntor', 'Dhjetor'
  ];
  const currentMonth = monthNames[now.getMonth()];
  const currentYear = now.getFullYear();
  
  // Calculate totals from invoices
  const parseAmount = (amountStr) => {
    const num = parseFloat(amountStr?.replace('€', '').replace(',', '.').trim() || '0');
    return isNaN(num) ? 0 : num;
  };
  
  const totalAmount = invoices.reduce((sum, inv) => sum + parseAmount(inv.amount), 0);
  const problemCount = invoices.filter(inv => inv.status === 'Me Probleme').length;
  const problematicInvoices = invoices.filter(inv => inv.status === 'Me Probleme');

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

  // Truncate text with tooltip
  const TruncatedText = ({ text, maxLength = 20 }) => {
    if (!text) return <span className="text-muted-foreground">—</span>;
    
    if (text.length <= maxLength) {
      return <span>{text}</span>;
    }
    
    return (
      <TooltipProvider>
        <Tooltip>
          <TooltipTrigger asChild>
            <span className="cursor-help">{text.slice(0, maxLength)}...</span>
          </TooltipTrigger>
          <TooltipContent side="top" className="max-w-xs">
            <p>{text}</p>
          </TooltipContent>
        </Tooltip>
      </TooltipProvider>
    );
  };

  // Invoice row component
  const InvoiceRow = ({ invoice, isProblematic = false }) => (
    <div 
      className={`grid grid-cols-12 gap-3 py-2.5 px-3 border-b last:border-0 items-center ${
        invoice.status === 'Me Probleme' ? 'bg-red-50/50' : 'hover:bg-muted/30'
      }`}
    >
      {/* Data - 2 cols */}
      <div className="col-span-2 text-sm text-muted-foreground">
        {invoice.date}
      </div>
      
      {/* Furnitori - 3 cols */}
      <div className="col-span-3 font-medium text-sm">
        <TruncatedText text={invoice.furnitori} maxLength={15} />
      </div>
      
      {/* Përshkrimi - 3 cols */}
      <div className="col-span-3 text-sm text-muted-foreground">
        <TruncatedText text={invoice.pershkrimi} maxLength={18} />
      </div>
      
      {/* Shuma - 2 cols */}
      <div className="col-span-2 text-sm font-semibold text-right">
        {invoice.amount}
      </div>
      
      {/* Status - 2 cols */}
      <div className="col-span-2 flex justify-end">
        {getStatusBadge(invoice.status)}
      </div>
    </div>
  );

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent 
        className="sm:max-w-[850px] max-h-[90vh] p-0 gap-0 overflow-hidden" 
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
          {/* Summary Cards Row */}
          <div className="flex items-center gap-4">
            {/* Period */}
            <div className="flex items-center gap-3 flex-1 bg-muted/50 rounded-lg p-3">
              <div className="w-10 h-10 rounded-lg bg-emerald-100 flex items-center justify-center">
                <Calendar className="w-5 h-5 text-emerald-600" />
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Periudha</p>
                <p className="font-semibold">{currentMonth} {currentYear}</p>
              </div>
            </div>
            
            {/* Invoice Count */}
            <div className="flex items-center gap-3 bg-muted/50 rounded-lg p-3">
              <Receipt className="w-5 h-5 text-muted-foreground" />
              <div>
                <p className="text-xs text-muted-foreground">Fatura</p>
                <p className="font-semibold">{invoices.length}</p>
              </div>
            </div>
            
            {/* Total Amount */}
            <div className="flex items-center gap-3 bg-muted/50 rounded-lg p-3">
              <Calculator className="w-5 h-5 text-muted-foreground" />
              <div>
                <p className="text-xs text-muted-foreground">Totali</p>
                <p className="font-semibold">{totalAmount.toFixed(2)}€</p>
              </div>
            </div>
            
            {/* Problems */}
            <div className={`flex items-center gap-3 rounded-lg p-3 ${
              problemCount > 0 ? 'bg-red-50 border border-red-200' : 'bg-muted/50'
            }`}>
              <AlertTriangle className={`w-5 h-5 ${problemCount > 0 ? 'text-red-500' : 'text-muted-foreground'}`} />
              <div>
                <p className="text-xs text-muted-foreground">Probleme</p>
                <p className={`font-semibold ${problemCount > 0 ? 'text-red-600' : ''}`}>{problemCount}</p>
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
                <div className="grid grid-cols-12 gap-3 py-2 px-3 bg-muted/50 border-b text-xs font-medium text-muted-foreground">
                  <div className="col-span-2">Data</div>
                  <div className="col-span-3">Furnitori</div>
                  <div className="col-span-3">Përshkrimi</div>
                  <div className="col-span-2 text-right">Shuma</div>
                  <div className="col-span-2 text-right">Status</div>
                </div>
                
                {/* Table Body */}
                <ScrollArea className="max-h-[200px]">
                  <div>
                    {invoices.map((invoice, i) => (
                      <InvoiceRow key={i} invoice={invoice} />
                    ))}
                  </div>
                </ScrollArea>
              </TabsContent>
              
              {/* Sheet 2: Problematikat */}
              <TabsContent value="problems" className="mt-0">
                {/* Table Header */}
                <div className="grid grid-cols-12 gap-3 py-2 px-3 bg-red-50 border-b text-xs font-medium text-red-700">
                  <div className="col-span-2">Data</div>
                  <div className="col-span-3">Furnitori</div>
                  <div className="col-span-3">Përshkrimi</div>
                  <div className="col-span-2 text-right">Shuma</div>
                  <div className="col-span-2 text-right">Status</div>
                </div>
                
                {/* Table Body */}
                {problematicInvoices.length > 0 ? (
                  <ScrollArea className="max-h-[200px]">
                    <div>
                      {problematicInvoices.map((invoice, i) => (
                        <InvoiceRow key={i} invoice={invoice} isProblematic />
                      ))}
                    </div>
                  </ScrollArea>
                ) : (
                  <div className="py-8 text-center text-muted-foreground">
                    <CheckCircle2 className="w-8 h-8 mx-auto mb-2 text-emerald-500" />
                    <p className="text-sm">Asnjë faturë me probleme</p>
                    <p className="text-xs text-muted-foreground mt-1">Sheet-i ekziston por është bosh</p>
                  </div>
                )}
              </TabsContent>
            </Tabs>
          </div>

          {/* Info Note */}
          <p className="text-xs text-muted-foreground text-center">
            Excel-i final përfshin të gjitha kolonat: Nr/ID, Data, Furnitori, Përshkrimi, Shuma, TVSH, Status, IssueHint, Shënim Kontabilisti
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
        </div>

        {/* Footer */}
        <DialogFooter className="p-4 border-t bg-muted/30">
          <div className="flex items-center justify-end gap-3 w-full">
            <Button 
              variant="outline" 
              onClick={onClose}
              disabled={loading}
              className="px-6"
            >
              Anulo
            </Button>
            <Button 
              onClick={onConfirm}
              disabled={loading}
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
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default SendExcelModal;
