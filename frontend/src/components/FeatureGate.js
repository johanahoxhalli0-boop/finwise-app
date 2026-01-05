import React, { useState } from 'react';
import { useTrialContext, getPlanDisplayName } from '@/context/TrialContext';
import LockedFeatureModal from '@/components/LockedFeatureModal';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { Lock } from 'lucide-react';

/**
 * FeatureGate - Wraps a feature and controls access based on user's plan
 * 
 * Usage:
 * <FeatureGate feature={FEATURES.SEND_EXCEL_TO_ACCOUNTANT}>
 *   <Button onClick={handleSendExcel}>Dërgo Excel</Button>
 * </FeatureGate>
 * 
 * Or with render prop:
 * <FeatureGate feature={FEATURES.AUTO_EXCEL_SENDING} renderLocked={(onClick) => (
 *   <Button onClick={onClick} disabled>Dërgim Automatik</Button>
 * )}>
 *   <Button onClick={handleAutoSend}>Dërgim Automatik</Button>
 * </FeatureGate>
 */
const FeatureGate = ({ 
  feature, 
  children, 
  renderLocked,
  showTooltip = true,
  tooltipText = "🔒 E disponueshme vetëm në planin {plan}"
}) => {
  const { canAccessFeature, currentPlan } = useTrialContext();
  const [showModal, setShowModal] = useState(false);

  const hasAccess = canAccessFeature(feature);

  const handleLockedClick = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setShowModal(true);
  };

  // If user has access, render children normally
  if (hasAccess) {
    return <>{children}</>;
  }

  // Format tooltip text with plan name
  const formattedTooltip = tooltipText.replace('{plan}', getPlanDisplayName(feature.requiredPlan));

  // If custom renderLocked is provided, use it
  if (renderLocked) {
    return (
      <>
        <TooltipProvider>
          <Tooltip>
            <TooltipTrigger asChild>
              {renderLocked(handleLockedClick)}
            </TooltipTrigger>
            {showTooltip && (
              <TooltipContent side="top" className="flex items-center gap-1.5">
                <Lock className="w-3 h-3" />
                <span>{formattedTooltip}</span>
              </TooltipContent>
            )}
          </Tooltip>
        </TooltipProvider>
        
        <LockedFeatureModal
          isOpen={showModal}
          onClose={() => setShowModal(false)}
          featureName={feature.name}
          requiredPlan={feature.requiredPlan}
          currentPlan={currentPlan}
        />
      </>
    );
  }

  // Default locked state - wrap children and intercept clicks
  return (
    <>
      <TooltipProvider>
        <Tooltip>
          <TooltipTrigger asChild>
            <div 
              onClick={handleLockedClick}
              className="relative cursor-not-allowed"
            >
              <div className="opacity-60 pointer-events-none">
                {children}
              </div>
              <div className="absolute inset-0 flex items-center justify-center">
                <div className="bg-background/80 backdrop-blur-sm rounded-md px-2 py-1 flex items-center gap-1 text-xs text-muted-foreground">
                  <Lock className="w-3 h-3" />
                  <span>Bllokuar</span>
                </div>
              </div>
            </div>
          </TooltipTrigger>
          {showTooltip && (
            <TooltipContent side="top" className="flex items-center gap-1.5">
              <Lock className="w-3 h-3" />
              <span>{formattedTooltip}</span>
            </TooltipContent>
          )}
        </Tooltip>
      </TooltipProvider>
      
      <LockedFeatureModal
        isOpen={showModal}
        onClose={() => setShowModal(false)}
        featureName={feature.name}
        requiredPlan={feature.requiredPlan}
        currentPlan={currentPlan}
      />
    </>
  );
};

/**
 * LockedButton - A button that shows locked state when feature is not available
 */
export const LockedButton = ({ 
  feature, 
  children, 
  className = '',
  lockedClassName = '',
  onClick,
  ...props 
}) => {
  const { canAccessFeature, currentPlan } = useTrialContext();
  const [showModal, setShowModal] = useState(false);

  const hasAccess = canAccessFeature(feature);
  const tooltipText = `🔒 E disponueshme vetëm në planin ${getPlanDisplayName(feature.requiredPlan)}`;

  const handleClick = (e) => {
    if (!hasAccess) {
      e.preventDefault();
      e.stopPropagation();
      setShowModal(true);
    } else if (onClick) {
      onClick(e);
    }
  };

  return (
    <>
      <TooltipProvider>
        <Tooltip>
          <TooltipTrigger asChild>
            <button
              {...props}
              onClick={handleClick}
              className={`${className} ${!hasAccess ? `opacity-70 ${lockedClassName}` : ''}`}
              data-locked={!hasAccess}
            >
              {!hasAccess && <Lock className="w-4 h-4 mr-2" />}
              {children}
            </button>
          </TooltipTrigger>
          {!hasAccess && (
            <TooltipContent side="top" className="flex items-center gap-1.5">
              <Lock className="w-3 h-3" />
              <span>{tooltipText}</span>
            </TooltipContent>
          )}
        </Tooltip>
      </TooltipProvider>
      
      <LockedFeatureModal
        isOpen={showModal}
        onClose={() => setShowModal(false)}
        featureName={feature.name}
        requiredPlan={feature.requiredPlan}
        currentPlan={currentPlan}
      />
    </>
  );
};

/**
 * useFeatureAccess - Hook to check feature access and show modal
 */
export const useFeatureAccess = () => {
  const { canAccessFeature, currentPlan } = useTrialContext();
  const [modalState, setModalState] = useState({ 
    isOpen: false, 
    feature: null 
  });

  const checkAccess = (feature) => {
    if (canAccessFeature(feature)) {
      return true;
    }
    setModalState({ isOpen: true, feature });
    return false;
  };

  const closeModal = () => {
    setModalState({ isOpen: false, feature: null });
  };

  const FeatureModal = () => {
    if (!modalState.feature) return null;
    
    return (
      <LockedFeatureModal
        isOpen={modalState.isOpen}
        onClose={closeModal}
        featureName={modalState.feature.name}
        requiredPlan={modalState.feature.requiredPlan}
        currentPlan={currentPlan}
      />
    );
  };

  return {
    checkAccess,
    canAccessFeature,
    FeatureModal,
  };
};

export default FeatureGate;
