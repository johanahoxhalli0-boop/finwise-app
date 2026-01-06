import React from 'react';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { FileSpreadsheet, Send, Calendar, Receipt, Calculator, Loader2, AlertTriangle, UserCircle, Table2 } from 'lucide-react';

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
  const totalTvsh = invoices.reduce((sum, inv) => sum + parseAmount(inv.tvsh), 0);
  const problemCount = invoices.filter(inv => inv.status === 'Me Probleme').length;
  const problematicInvoices = invoices.filter(inv => inv.status === 'Me Probleme');

  // Excel columns for preview
  const columnsAll = ['Nr/ID', 'Data', 'Furnitori', 'Përshkrimi', 'Shuma', 'TVSH', 'Status', 'IssueHint', 'Shënim'];
  const columnsProblem = ['Nr/ID', 'Data', 'Furnitori', 'Përshkrimi', 'Shuma', 'TVSH', 'Status', 'IssueHint', 'Shënim', 'Prioritet'];

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-lg max-h-[90vh] overflow-y-auto" data-testid="send-excel-modal">
        <DialogHeader>
          <div className="mx-auto w-14 h-14 rounded-full bg-gradient-to-br from-emerald-100 to-emerald-200 flex items-center justify-center mb-3">
            <Send className="w-7 h-7 text-emerald-600" />
          </div>
          <DialogTitle className="text-center text-xl">Po dërgoni Excel-in e muajit aktual</DialogTitle>
          <DialogDescription className="text-center">
            Kontabilisti do të njoftohet dhe Excel-i do të shfaqet në dashboard-in e tij.
          </DialogDescription>
        </DialogHeader>

        <div className="py-4 space-y-4">
          {/* Period & Summary Info */}
          <div className="bg-muted/50 rounded-lg p-4">
            <div className="flex items-center gap-3 mb-3">
              <div className="w-10 h-10 rounded-lg bg-emerald-100 flex items-center justify-center">
                <Calendar className="w-5 h-5 text-emerald-600" />
              </div>
              <div>
                <p className="font-medium">Periudha</p>
                <p className="text-sm text-muted-foreground">{currentMonth} {currentYear}</p>
              </div>
            </div>
            
            {/* Summary */}
            <div className="grid grid-cols-3 gap-2 mt-4">
              <div className="bg-background rounded-md p-2 border text-center">
                <Receipt className="w-4 h-4 mx-auto text-muted-foreground" />
                <p className="text-lg font-bold mt-1">{invoices.length}</p>
                <p className="text-xs text-muted-foreground">Fatura</p>
              </div>
              <div className="bg-background rounded-md p-2 border text-center">
                <Calculator className="w-4 h-4 mx-auto text-muted-foreground" />
                <p className="text-lg font-bold mt-1">{totalAmount.toFixed(0)}€</p>
                <p className="text-xs text-muted-foreground">Totali</p>
              </div>
              <div className={`rounded-md p-2 border text-center ${problemCount > 0 ? 'bg-red-50 border-red-200' : 'bg-background'}`}>
                <AlertTriangle className={`w-4 h-4 mx-auto ${problemCount > 0 ? 'text-red-500' : 'text-muted-foreground'}`} />
                <p className={`text-lg font-bold mt-1 ${problemCount > 0 ? 'text-red-600' : ''}`}>{problemCount}</p>
                <p className="text-xs text-muted-foreground">Probleme</p>
              </div>
            </div>
          </div>

          {/* Excel Preview with 2 Sheets */}
          <div className="border rounded-lg overflow-hidden">
            <div className="bg-emerald-600 text-white px-3 py-2 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <FileSpreadsheet className="w-4 h-4" />
                <span className="text-sm font-medium">Pamja e Excel-it</span>
              </div>
              <Badge variant="secondary" className="bg-emerald-700 text-white">
                <Table2 className="w-3 h-3 mr-1" />
                2 Sheets
              </Badge>
            </div>
            
            <Tabs defaultValue="all" className="w-full">
              <TabsList className="w-full justify-start rounded-none border-b bg-muted/30 p-0 h-auto">
                <TabsTrigger 
                  value="all" 
                  className="rounded-none border-b-2 border-transparent data-[state=active]:border-emerald-600 data-[state=active]:bg-transparent px-4 py-2"
                >
                  TeGjitha ({invoices.length})
                </TabsTrigger>
                <TabsTrigger 
                  value="problems" 
                  className={`rounded-none border-b-2 border-transparent data-[state=active]:border-red-500 data-[state=active]:bg-transparent px-4 py-2 ${problemCount > 0 ? 'text-red-600' : ''}`}
                >
                  Problematikat ({problemCount})
                </TabsTrigger>
              </TabsList>
              
              {/* Sheet 1: TeGjitha */}
              <TabsContent value="all" className="p-3 mt-0">
                <div className="overflow-x-auto">
                  <div className="min-w-max">
                    {/* Headers */}
                    <div className="grid grid-cols-9 gap-1 text-[10px] font-medium text-muted-foreground border-b pb-2 mb-2">
                      {columnsAll.map((col, i) => (
                        <div key={i} className="truncate px-1">{col}</div>
                      ))}
                    </div>
                    {/* Rows */}
                    {invoices.slice(0, 3).map((inv, i) => (
                      <div 
                        key={i} 
                        className={`grid grid-cols-9 gap-1 text-[10px] py-1 ${inv.status === 'Me Probleme' ? 'bg-red-50' : ''}`}
                      >
                        <div className="px-1">{inv.id}</div>
                        <div className="px-1 truncate">{inv.date}</div>
                        <div className="px-1 truncate">{inv.furnitori}</div>
                        <div className="px-1 truncate">{inv.pershkrimi?.slice(0, 10)}...</div>
                        <div className="px-1">{inv.amount}</div>
                        <div className="px-1">{inv.tvsh}</div>
                        <div className={`px-1 truncate ${inv.status === 'Me Probleme' ? 'text-red-600 font-medium' : ''}`}>
                          {inv.status}
                        </div>
                        <div className="px-1 truncate text-amber-600">{inv.issue_hint?.slice(0, 8)}...</div>
                        <div className="px-1 text-muted-foreground italic">—</div>
                      </div>
                    ))}
                    {invoices.length > 3 && (
                      <div className="text-[10px] text-muted-foreground mt-1 px-1">
                        ... dhe {invoices.length - 3} rreshta të tjera
                      </div>
                    )}
                  </div>
                </div>
              </TabsContent>
              
              {/* Sheet 2: Problematikat */}
              <TabsContent value="problems" className="p-3 mt-0">
                <div className="overflow-x-auto">
                  <div className="min-w-max">
                    {/* Headers */}
                    <div className="grid grid-cols-10 gap-1 text-[10px] font-medium text-red-700 border-b border-red-200 pb-2 mb-2">
                      {columnsProblem.map((col, i) => (
                        <div key={i} className="truncate px-1">{col}</div>
                      ))}
                    </div>
                    {/* Rows */}
                    {problematicInvoices.length > 0 ? (
                      problematicInvoices.map((inv, i) => (
                        <div 
                          key={i} 
                          className="grid grid-cols-10 gap-1 text-[10px] py-1 bg-red-50"
                        >
                          <div className="px-1">{inv.id}</div>
                          <div className="px-1 truncate">{inv.date}</div>
                          <div className="px-1 truncate">{inv.furnitori}</div>
                          <div className="px-1 truncate">{inv.pershkrimi?.slice(0, 8)}...</div>
                          <div className="px-1">{inv.amount}</div>
                          <div className="px-1">{inv.tvsh}</div>
                          <div className="px-1 text-red-600 font-medium">{inv.status}</div>
                          <div className="px-1 truncate text-red-600">{inv.issue_hint?.slice(0, 6)}...</div>
                          <div className="px-1 text-muted-foreground italic">—</div>
                          <div className="px-1 text-muted-foreground italic">—</div>
                        </div>
                      ))
                    ) : (
                      <div className="text-[10px] text-muted-foreground text-center py-4">
                        Asnjë faturë me probleme (sheet bosh me header)
                      </div>
                    )}
                  </div>
                </div>
              </TabsContent>
            </Tabs>
          </div>

          {/* Recipient Info */}
          <div className="flex items-center gap-3 p-3 bg-blue-50 rounded-lg border border-blue-100">
            <div className="w-10 h-10 rounded-full bg-blue-100 flex items-center justify-center">
              <UserCircle className="w-5 h-5 text-blue-600" />
            </div>
            <div className="flex-1">
              <p className="font-medium text-blue-900">Kontabilisti juaj</p>
              <p className="text-sm text-blue-600">Do të marrë njoftim brenda app-it</p>
            </div>
          </div>
        </div>

        <DialogFooter className="flex-col sm:flex-row gap-2">
          <Button 
            variant="outline" 
            onClick={onClose}
            disabled={loading}
            className="w-full sm:w-auto"
          >
            Anulo
          </Button>
          <Button 
            onClick={onConfirm}
            disabled={loading}
            className="w-full sm:w-auto bg-emerald-600 hover:bg-emerald-700"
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
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default SendExcelModal;
