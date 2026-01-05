import React from 'react';
import { X, Clock, AlertTriangle } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useTrialContext } from '@/context/TrialContext';

const TrialBanner = ({ onUpgradeClick }) => {
  const { 
    isTrialActive, 
    daysRemaining, 
    currentPlan,
    hasFullAccess,
    trialStatus 
  } = useTrialContext();
  
  const [dismissed, setDismissed] = React.useState(false);

  // Don't show if dismissed, not in trial, or no access info
  if (dismissed || !isTrialActive || !hasFullAccess) {
    return null;
  }

  // Determine urgency level
  const isUrgent = daysRemaining <= 3;
  const isWarning = daysRemaining <= 7 && daysRemaining > 3;

  // Get plan display name
  const getPlanName = () => {
    switch (currentPlan) {
      case 'fillestar': return 'Fillestar';
      case 'biznes': return 'Biznes';
      case 'kontabilist': return 'Kontabilist PRO';
      default: return currentPlan;
    }
  };

  return (
    <div 
      className={`relative py-2.5 px-4 text-center text-sm font-medium transition-colors ${
        isUrgent 
          ? 'bg-gradient-to-r from-red-500 to-orange-500 text-white' 
          : isWarning 
            ? 'bg-gradient-to-r from-amber-400 to-yellow-400 text-amber-900'
            : 'bg-gradient-to-r from-emerald-500 to-teal-500 text-white'
      }`}
      data-testid="trial-banner"
    >
      <div className="max-w-7xl mx-auto flex items-center justify-center gap-3 flex-wrap">
        {isUrgent ? (
          <AlertTriangle className="w-4 h-4 animate-pulse" />
        ) : (
          <Clock className="w-4 h-4" />
        )}
        
        <span>
          {isUrgent ? (
            <>
              <strong>Kujdes!</strong> Trial-i i planit {getPlanName()} po përfundon për{' '}
              <strong>{daysRemaining} {daysRemaining === 1 ? 'ditë' : 'ditë'}</strong>!
            </>
          ) : (
            <>
              Trial-i i planit <strong>{getPlanName()}</strong> po përfundon për{' '}
              <strong>{daysRemaining} ditë</strong>.
            </>
          )}
        </span>

        <Button
          size="sm"
          variant={isUrgent ? "secondary" : "outline"}
          className={`h-7 px-3 text-xs font-semibold ${
            isUrgent 
              ? 'bg-white text-red-600 hover:bg-white/90' 
              : isWarning
                ? 'border-amber-700 text-amber-900 hover:bg-amber-500/20'
                : 'border-white/50 text-white hover:bg-white/20'
          }`}
          onClick={onUpgradeClick}
          data-testid="trial-banner-upgrade-btn"
        >
          Aktivizo Tani
        </Button>

        <button
          onClick={() => setDismissed(true)}
          className={`absolute right-4 top-1/2 -translate-y-1/2 p-1 rounded-full transition-colors ${
            isUrgent || !isWarning
              ? 'hover:bg-white/20 text-white/80 hover:text-white'
              : 'hover:bg-amber-600/20 text-amber-800/80 hover:text-amber-900'
          }`}
          aria-label="Mbyll bannerin"
          data-testid="trial-banner-close"
        >
          <X className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};

export default TrialBanner;
