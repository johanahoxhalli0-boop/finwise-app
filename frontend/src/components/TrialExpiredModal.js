import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Clock, XCircle, Sparkles, Check } from 'lucide-react';
import { useTrialContext } from '@/context/TrialContext';
import { PRICING_CONFIG } from '@/config/pricing';

const TrialExpiredModal = ({ isOpen, onClose }) => {
  const navigate = useNavigate();
  const { currentPlan, activatePlan } = useTrialContext();

  // Get plan details - UNIFIED PRICING: 15€/month
  const getPlanDetails = () => {
    const unifiedPrice = `${PRICING_CONFIG.UNIFIED_PRICE_MONTHLY}€`;
    
    switch (currentPlan) {
      case 'fillestar':
      case 'biznes':
      case 'business':
        return { name: 'Biznes', price: unifiedPrice, color: 'from-blue-500 to-blue-600' };
      case 'kontabilist':
      case 'accountant':
        return { name: 'Kontabilist', price: unifiedPrice, color: 'from-emerald-500 to-emerald-600' };
      case 'kontabilist_pro':
        return { name: 'Kontabilist PRO', price: unifiedPrice, color: 'from-violet-500 to-violet-600' };
      default:
        return { name: 'Biznes', price: unifiedPrice, color: 'from-blue-500 to-blue-600' };
    }
  };

  const planDetails = getPlanDetails();

  const handleActivatePlan = async () => {
    // In real app, this would open payment flow
    // For now, navigate to pricing page
    onClose();
    navigate('/pricing');
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-md" data-testid="trial-expired-modal">
        <DialogHeader>
          <div className="mx-auto w-16 h-16 rounded-full bg-gradient-to-br from-red-100 to-orange-100 dark:from-red-900/30 dark:to-orange-900/30 flex items-center justify-center mb-4">
            <XCircle className="w-8 h-8 text-red-500" />
          </div>
          <DialogTitle className="text-center text-2xl">Trial përfundoi</DialogTitle>
          <DialogDescription className="text-center text-base mt-2">
            Trial-i juaj falas ka përfunduar.
            <br />
            Aktivizoni planin për të vazhduar përdorimin.
          </DialogDescription>
        </DialogHeader>

        <div className="py-4">
          {/* Current Plan Info */}
          <div className={`bg-gradient-to-br ${planDetails.color} rounded-xl p-4 text-white mb-4`}>
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <Sparkles className="w-5 h-5" />
                <span className="font-semibold">{planDetails.name}</span>
              </div>
              <div className="text-right">
                <span className="text-2xl font-bold">{planDetails.price}</span>
                <span className="text-white/80 text-sm">/muaj</span>
              </div>
            </div>
            <div className="space-y-1.5 text-sm text-white/90">
              <div className="flex items-center gap-2">
                <Check className="w-4 h-4" />
                <span>Akses i plotë në funksionet</span>
              </div>
              <div className="flex items-center gap-2">
                <Check className="w-4 h-4" />
                <span>Suport prioritar</span>
              </div>
              <div className="flex items-center gap-2">
                <Check className="w-4 h-4" />
                <span>Eksport Excel pa kufizime</span>
              </div>
            </div>
          </div>

          {/* Info note */}
          <div className="flex items-start gap-3 p-3 bg-muted rounded-lg">
            <Clock className="w-5 h-5 text-muted-foreground mt-0.5" />
            <div className="text-sm text-muted-foreground">
              <p>Të dhënat tuaja do të ruhen për 30 ditë. Aktivizoni planin për të rikuperuar aksesin e plotë.</p>
            </div>
          </div>
        </div>

        <DialogFooter className="flex-col sm:flex-col gap-2">
          <Button 
            className={`w-full bg-gradient-to-r ${planDetails.color} hover:opacity-90 text-white`}
            size="lg"
            onClick={handleActivatePlan}
            data-testid="activate-plan-btn"
          >
            <Sparkles className="w-4 h-4 mr-2" />
            Aktivizo Planin
          </Button>
          <Button 
            variant="ghost" 
            onClick={onClose} 
            className="w-full"
            data-testid="close-expired-modal-btn"
          >
            Mbyll
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default TrialExpiredModal;
