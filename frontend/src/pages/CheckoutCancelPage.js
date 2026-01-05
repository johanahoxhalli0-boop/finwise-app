import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Receipt, XCircle, ArrowLeft, RefreshCw } from 'lucide-react';

const CheckoutCancelPage = () => {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-gradient-to-b from-background to-muted/30">
      {/* Navigation */}
      <nav className="border-b bg-background/95 backdrop-blur">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <Link to="/" className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-emerald-500 to-emerald-600 flex items-center justify-center">
                <Receipt className="w-5 h-5 text-white" />
              </div>
              <span className="font-bold text-xl">FinWise</span>
            </Link>
          </div>
        </div>
      </nav>

      <div className="max-w-lg mx-auto px-4 py-16">
        <Card className="text-center" data-testid="cancel-card">
          <CardContent className="pt-8 pb-6">
            {/* Cancel Icon */}
            <div className="w-20 h-20 rounded-full bg-amber-100 dark:bg-amber-900/30 flex items-center justify-center mx-auto mb-6">
              <XCircle className="w-10 h-10 text-amber-600" />
            </div>
            
            <h2 className="text-2xl font-bold mb-2">Pagesa u anulua</h2>
            <p className="text-muted-foreground mb-6">
              Procesi i pagesës u anulua. Nuk u bë asnjë pagesë nga llogaria juaj.
            </p>

            {/* Info Box */}
            <div className="bg-muted/50 rounded-lg p-4 text-left mb-6">
              <h3 className="font-medium mb-2">Pse ndodhi kjo?</h3>
              <ul className="space-y-1 text-sm text-muted-foreground">
                <li>• Klikuat butonin "Kthehu" në faqen e pagesës</li>
                <li>• Sesioni i pagesës skadoi</li>
                <li>• Vendosët të mos vazhdoni me pagesën</li>
              </ul>
            </div>

            {/* Reassurance */}
            <div className="bg-emerald-50 dark:bg-emerald-950/30 rounded-lg p-4 text-left mb-6">
              <p className="text-sm text-emerald-700 dark:text-emerald-400">
                <strong>Mos u shqetësoni!</strong> Plani juaj aktual dhe të dhënat tuaja janë të sigurta. 
                Mund të provoni përsëri kur të jeni gati.
              </p>
            </div>

            {/* Action Buttons */}
            <div className="space-y-3">
              <Button 
                className="w-full"
                size="lg"
                onClick={() => navigate('/pricing')}
                data-testid="try-again-btn"
              >
                <RefreshCw className="w-4 h-4 mr-2" />
                Provo Përsëri
              </Button>
              
              <Button 
                variant="outline"
                className="w-full"
                onClick={() => navigate('/dashboard')}
              >
                <ArrowLeft className="w-4 h-4 mr-2" />
                Kthehu te Dashboard
              </Button>
            </div>

            {/* Help Text */}
            <p className="text-xs text-muted-foreground mt-6">
              Keni probleme me pagesën?{' '}
              <a href="mailto:support@finwise.app" className="text-emerald-600 hover:underline">
                Na kontaktoni
              </a>
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Footer */}
      <footer className="border-t mt-auto">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
          <div className="flex items-center justify-between text-sm text-muted-foreground">
            <div className="flex items-center gap-2">
              <div className="w-5 h-5 rounded bg-gradient-to-br from-emerald-500 to-emerald-600 flex items-center justify-center">
                <Receipt className="w-3 h-3 text-white" />
              </div>
              <span>FinWise</span>
            </div>
            <span>© 2025 FinWise. Të gjitha të drejtat e rezervuara.</span>
          </div>
        </div>
      </footer>
    </div>
  );
};

export default CheckoutCancelPage;
