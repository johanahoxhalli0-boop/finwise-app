import React from 'react';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { FileSpreadsheet, Send, Calendar, Receipt, Calculator, Loader2, Check, UserCircle } from 'lucide-react';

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
    const num = parseFloat(amountStr.replace('€', '').replace(',', '.').trim());
    return isNaN(num) ? 0 : num;
  };
  
  const totalAmount = invoices.reduce((sum, inv) => sum + parseAmount(inv.amount), 0);

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-md" data-testid="send-excel-modal">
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
          {/* Period Info */}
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
