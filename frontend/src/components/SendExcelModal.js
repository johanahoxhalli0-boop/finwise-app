import React from 'react';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { FileSpreadsheet, Send, Calendar, Receipt, Calculator, Loader2, Check } from 'lucide-react';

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
    // Remove € and parse
    const num = parseFloat(amountStr.replace('€', '').replace(',', '.').trim());
    return isNaN(num) ? 0 : num;
  };
  
  const totalAmount = invoices.reduce((sum, inv) => sum + parseAmount(inv.amount), 0);
  const approvedCount = invoices.filter(inv => inv.status === 'Aprovuar').length;
  const pendingCount = invoices.filter(inv => inv.status === 'Në Pritje').length;
  const problemCount = invoices.filter(inv => inv.status === 'Me Probleme').length;
  
  // Excel columns that will be exported
  const excelColumns = ['Nr', 'Emri', 'Shuma', 'Statusi', 'Data'];

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-lg" data-testid="send-excel-modal">
        <DialogHeader>
          <div className="mx-auto w-14 h-14 rounded-full bg-gradient-to-br from-emerald-100 to-emerald-200 flex items-center justify-center mb-3">
            <Send className="w-7 h-7 text-emerald-600" />
          </div>
          <DialogTitle className="text-center text-xl">Dërgo Excel te kontabilisti</DialogTitle>
          <DialogDescription className="text-center">
            Konfirmoni dërgimin e Excel-it për muajin aktual
          </DialogDescription>
        </DialogHeader>

        <div className="py-4 space-y-4">
          {/* Date Range Info */}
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
            
            {/* Invoice Summary */}
            <div className="grid grid-cols-2 gap-3 mt-4">
              <div className="bg-background rounded-md p-3 border">
                <div className="flex items-center gap-2">
                  <Receipt className="w-4 h-4 text-muted-foreground" />
                  <span className="text-sm text-muted-foreground">Fatura</span>
                </div>
                <p className="text-2xl font-bold mt-1">{invoices.length}</p>
              </div>
              <div className="bg-background rounded-md p-3 border">
                <div className="flex items-center gap-2">
                  <Calculator className="w-4 h-4 text-muted-foreground" />
                  <span className="text-sm text-muted-foreground">Totali</span>
                </div>
                <p className="text-2xl font-bold mt-1">{totalAmount.toFixed(2)}€</p>
              </div>
            </div>
            
            {/* Status breakdown */}
            <div className="flex items-center gap-4 mt-3 text-sm">
              <span className="flex items-center gap-1">
                <span className="w-2 h-2 rounded-full bg-emerald-500"></span>
                {approvedCount} aprovuar
              </span>
              <span className="flex items-center gap-1">
                <span className="w-2 h-2 rounded-full bg-amber-500"></span>
                {pendingCount} në pritje
              </span>
              <span className="flex items-center gap-1">
                <span className="w-2 h-2 rounded-full bg-red-500"></span>
                {problemCount} me probleme
              </span>
            </div>
          </div>

          {/* Excel Preview */}
          <div className="border rounded-lg overflow-hidden">
            <div className="bg-emerald-600 text-white px-3 py-2 flex items-center gap-2">
              <FileSpreadsheet className="w-4 h-4" />
              <span className="text-sm font-medium">Pamja e Excel</span>
            </div>
            <div className="p-3">
              {/* Column headers */}
              <div className="grid grid-cols-5 gap-2 text-xs font-medium text-muted-foreground border-b pb-2 mb-2">
                {excelColumns.map((col, i) => (
                  <div key={i} className="truncate">{col}</div>
                ))}
              </div>
              {/* Sample rows */}
              {invoices.slice(0, 3).map((inv, i) => (
                <div key={i} className="grid grid-cols-5 gap-2 text-xs py-1">
                  <div>{i + 1}</div>
                  <div className="truncate">{inv.name}</div>
                  <div>{inv.amount}</div>
                  <div className="truncate">{inv.status}</div>
                  <div>{inv.date}</div>
                </div>
              ))}
              {invoices.length > 3 && (
                <div className="text-xs text-muted-foreground mt-1">
                  ... dhe {invoices.length - 3} rreshta të tjera
                </div>
              )}
            </div>
          </div>

          {/* Recipient Info */}
          <div className="flex items-center gap-3 p-3 bg-blue-50 rounded-lg border border-blue-100">
            <div className="w-8 h-8 rounded-full bg-blue-100 flex items-center justify-center">
              <Send className="w-4 h-4 text-blue-600" />
            </div>
            <div className="text-sm">
              <p className="text-blue-900">Do të dërgohet te kontabilisti i lidhur</p>
              <p className="text-blue-600 text-xs">Njoftimi do të shfaqet në panelin e tyre</p>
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
                <Check className="w-4 h-4 mr-2" />
                Konfirmo Dërgimin
              </>
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default SendExcelModal;
