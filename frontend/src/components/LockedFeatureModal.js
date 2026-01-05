import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Lock, Sparkles, Check, ArrowRight } from 'lucide-react';
import { getPlanDisplayName, getPlanPrice } from '@/context/TrialContext';

const LockedFeatureModal = ({ 
  isOpen, 
  onClose, 
  featureName,
  requiredPlan,
  currentPlan 
}) => {
  const navigate = useNavigate();

  const handleViewPlans = () => {
    onClose();
    navigate('/pricing');
  };

  // Get features for the required plan
  const getPlanFeatures = (planId) => {
    switch (planId) {
      case 'fillestar':
        return [
          '50 fatura/muaj skanim OCR',
          'Eksport Excel manual',
          '1 përdorues',
          'Email suport',
        ];
      case 'biznes':
        return [
          '200 fatura/muaj skanim OCR',
          'Dërgo Excel te kontabilisti',
          '5 përdorues',
          'Raporte të avancuara',
        ];
      case 'kontabilist':
        return [
          'Fatura të pakufizuara',
          'Dërgim automatik Excel',
          'Multi-biznes',
          'Suport 24/7 prioritar',
        ];
      default:
        return [];
    }
  };

  const getPlanColor = (planId) => {
    switch (planId) {
      case 'fillestar': return 'from-blue-500 to-blue-600';
      case 'biznes': return 'from-emerald-500 to-emerald-600';
      case 'kontabilist': return 'from-violet-500 to-violet-600';
      default: return 'from-gray-500 to-gray-600';
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-md" data-testid="locked-feature-modal">
        <DialogHeader>
          <div className="mx-auto w-14 h-14 rounded-full bg-gradient-to-br from-amber-100 to-orange-100 dark:from-amber-900/30 dark:to-orange-900/30 flex items-center justify-center mb-4">
            <Lock className="w-7 h-7 text-amber-600 dark:text-amber-400" />
          </div>
          <DialogTitle className="text-center text-xl">
            Kjo veçori nuk është e përfshirë në planin tuaj
          </DialogTitle>
          <DialogDescription className="text-center text-base mt-2">
            Për të përdorur këtë veçori, ju lutemi kaloni në planin përkatës.
          </DialogDescription>
        </DialogHeader>

        <div className="py-4">
          {/* Feature being requested */}
          <div className="bg-muted/50 rounded-lg p-3 mb-4 flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-amber-100 dark:bg-amber-900/30 flex items-center justify-center">
              <Lock className="w-5 h-5 text-amber-600 dark:text-amber-400" />
            </div>
            <div>
              <p className="font-medium text-sm">{featureName}</p>
              <p className="text-xs text-muted-foreground">
                E disponueshme në planin {getPlanDisplayName(requiredPlan)}
              </p>
            </div>
          </div>

          {/* Required Plan Card */}
          <div className={`bg-gradient-to-br ${getPlanColor(requiredPlan)} rounded-xl p-4 text-white`}>
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <Sparkles className="w-5 h-5" />
                <span className="font-semibold">{getPlanDisplayName(requiredPlan)}</span>
              </div>
              <div className="text-right">
                <span className="text-2xl font-bold">{getPlanPrice(requiredPlan)}€</span>
                <span className="text-white/80 text-sm">/muaj</span>
              </div>
            </div>
            <div className="space-y-1.5 text-sm text-white/90">
              {getPlanFeatures(requiredPlan).map((feature, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <Check className="w-4 h-4 flex-shrink-0" />
                  <span>{feature}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Current plan info */}
          {currentPlan && currentPlan !== 'free' && (
            <p className="text-xs text-muted-foreground text-center mt-3">
              Plani juaj aktual: <span className="font-medium">{getPlanDisplayName(currentPlan)}</span>
            </p>
          )}
        </div>

        <DialogFooter className="flex-col sm:flex-col gap-2">
          <Button 
            className="w-full bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-600 hover:to-orange-600 text-white"
            size="lg"
            onClick={handleViewPlans}
            data-testid="view-plans-btn"
          >
            Shiko planet
            <ArrowRight className="w-4 h-4 ml-2" />
          </Button>
          <Button 
            variant="ghost" 
            onClick={onClose} 
            className="w-full"
            data-testid="cancel-locked-modal-btn"
          >
            Anulo
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default LockedFeatureModal;
