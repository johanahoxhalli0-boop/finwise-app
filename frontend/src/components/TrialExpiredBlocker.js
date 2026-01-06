import React from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, CreditCard, Clock, ArrowRight } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';

/**
 * Full-screen blocker shown when trial has expired
 * Blocks main dashboard actions until user upgrades
 */
const TrialExpiredBlocker = ({ daysExpired = 0, planName = '', onClose }) => {
  const navigate = useNavigate();

  const handleUpgrade = () => {
    navigate('/pricing?demo=true');
  };

  return (
    <div className="fixed inset-0 z-50 bg-background/95 backdrop-blur-sm flex items-center justify-center p-4">
      <Card className="max-w-lg w-full shadow-2xl border-2 border-red-200">
        <CardHeader className="text-center pb-4">
          <div className="w-16 h-16 rounded-full bg-red-100 flex items-center justify-center mx-auto mb-4">
            <AlertTriangle className="w-8 h-8 text-red-600" />
          </div>
          <CardTitle className="text-2xl text-red-700">
            Prova falas ka përfunduar
          </CardTitle>
          <CardDescription className="text-base mt-2">
            {planName && `Prova juaj ${planName} `}
            {daysExpired > 0 
              ? `ka përfunduar para ${daysExpired} ditësh.`
              : 'ka përfunduar.'}
          </CardDescription>
        </CardHeader>
        
        <CardContent className="space-y-6">
          {/* What's blocked */}
          <div className="bg-red-50 rounded-lg p-4 space-y-2">
            <h4 className="font-medium text-red-800 flex items-center gap-2">
              <Clock className="w-4 h-4" />
              Funksionet e bllokuara:
            </h4>
            <ul className="text-sm text-red-700 space-y-1 ml-6">
              <li>• Ngarkimi i faturave të reja</li>
              <li>• Shkarkimi i Excel-it</li>
              <li>• Dërgimi tek kontabilisti</li>
              <li>• Raporte të avancuara</li>
            </ul>
          </div>
          
          {/* Benefits of upgrading */}
          <div className="bg-emerald-50 rounded-lg p-4 space-y-2">
            <h4 className="font-medium text-emerald-800 flex items-center gap-2">
              <CreditCard className="w-4 h-4" />
              Me upgrade, ju merrni:
            </h4>
            <ul className="text-sm text-emerald-700 space-y-1 ml-6">
              <li>• Akses të plotë në të gjitha funksionet</li>
              <li>• Faturat tuaja mbeten të sigurta</li>
              <li>• Suport prioritar 24/7</li>
              <li>• Anuloni kurdo pa penalitet</li>
            </ul>
          </div>
          
          {/* CTA Buttons */}
          <div className="flex flex-col gap-3">
            <Button 
              size="lg" 
              className="w-full bg-gradient-to-r from-emerald-500 to-emerald-600 hover:from-emerald-600 hover:to-emerald-700"
              onClick={handleUpgrade}
            >
              Zgjidhni një Plan
              <ArrowRight className="w-4 h-4 ml-2" />
            </Button>
            
            {onClose && (
              <Button 
                variant="ghost" 
                size="sm"
                className="text-muted-foreground"
                onClick={onClose}
              >
                Shiko vetëm (pa veprime)
              </Button>
            )}
          </div>
          
          <p className="text-xs text-center text-muted-foreground">
            Keni pyetje? Na kontaktoni në support@finwise.app
          </p>
        </CardContent>
      </Card>
    </div>
  );
};

export default TrialExpiredBlocker;
