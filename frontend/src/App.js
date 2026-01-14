import React, { useState, useEffect } from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route, Link, useNavigate, useSearchParams, Navigate } from "react-router-dom";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Switch } from "@/components/ui/switch";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Check, X, Zap, Shield, FileSpreadsheet, Receipt, Users, Clock, Crown, Lock, Sparkles, ArrowRight, Building2, Calculator, ChevronRight, AlertCircle, Loader2 } from "lucide-react";
import { TrialProvider, useTrialContext } from "@/context/TrialContext";
import { NotificationProvider } from "@/context/NotificationContext";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import TrialBanner from "@/components/TrialBanner";
import TrialExpiredModal from "@/components/TrialExpiredModal";
import { useToast } from "@/hooks/use-toast";
import { Toaster } from "@/components/ui/toaster";
import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Import unified pricing config
import { PRICING_CONFIG, PLANS, getPlanById } from '@/config/pricing';

// Trial duration constant (7 days for all plans)
const TRIAL_DAYS = PRICING_CONFIG.TRIAL_DAYS;

// Accountant free eligibility threshold
const ACCOUNTANT_FREE_THRESHOLD = 10;

// Pricing data - UNIFIED: 15€/month for all plans
const pricingPlans = [
  {
    id: "business",
    name: "Biznes",
    subtitle: "Për pronarë biznesi",
    description: "Perfekt për bizneset e vogla dhe mesme që duan të menaxhojnë faturat e tyre",
    monthlyPrice: PRICING_CONFIG.UNIFIED_PRICE_MONTHLY,
    yearlyPrice: PRICING_CONFIG.UNIFIED_PRICE_YEARLY,
    icon: Building2,
    popular: false,
    color: "from-blue-500 to-blue-600",
    trialDays: TRIAL_DAYS,
    targetAudience: "business_owner",
    features: [
      { name: "200 fatura/muaj skanim OCR", included: true },
      { name: "Eksport Excel i plotë", included: true },
      { name: "5 përdorues", included: true },
      { name: "Ruajtje 2 vjet historik", included: true },
      { name: "Email & chat suport", included: true },
      { name: "Raporte bazike", included: true },
      { name: "API akses", included: false, locked: true },
      { name: "Multi-Biznes", included: false, locked: true },
    ],
    cta: "Fillo Provën Falas",
    ctaActive: "Plani Aktual",
    trial: `${TRIAL_DAYS} ditë provë falas`
  },
  {
    id: "accountant",
    name: "Kontabilist",
    subtitle: "Për kontabilistë individualë",
    description: "Për kontabilistët që menaxhojnë faturat e klientëve të tyre — FALAS me 10+ biznese aktive",
    monthlyPrice: PRICING_CONFIG.UNIFIED_PRICE_MONTHLY,
    yearlyPrice: PRICING_CONFIG.UNIFIED_PRICE_YEARLY,
    icon: Calculator,
    popular: true,
    color: "from-emerald-500 to-emerald-600",
    trialDays: TRIAL_DAYS,
    freeEligible: true,  // Can be FREE with >=10 active businesses
    freeThreshold: ACCOUNTANT_FREE_THRESHOLD,
    targetAudience: "individual_accountant",
    features: [
      { name: "Fatura të pakufizuara skanim OCR", included: true },
      { name: "Eksport Excel profesional", included: true },
      { name: "Përdorues të pakufizuar", included: true },
      { name: "Ruajtje e përjetshme historik", included: true },
      { name: "Suport 24/7 me prioritet", included: true },
      { name: "Raporte të avancuara", included: true },
      { name: "Integrimi me kontabilitet", included: true },
      { name: "Regjistrim & menaxhim biznesesh", included: true },
    ],
    cta: "Fillo Provën Falas",
    ctaActive: "Plani Aktual",
    trial: `${TRIAL_DAYS} ditë provë falas`
  },
  {
    id: "kontabilist_pro",
    name: "Kontabilist PRO",
    subtitle: "Për zyra kontabiliteti",
    description: "Menaxhoni stafin tuaj kontabël, shihni kush ka bërë çfarë dhe kur, dhe siguroni kontroll e transparencë të plotë.",
    monthlyPrice: PRICING_CONFIG.UNIFIED_PRICE_MONTHLY,
    yearlyPrice: PRICING_CONFIG.UNIFIED_PRICE_YEARLY,
    icon: Crown,
    trialDays: TRIAL_DAYS,
    popular: false,
    color: "from-violet-500 to-violet-600",
    targetAudience: "accounting_office",
    isOfficeLevel: true,  // Flag to indicate this is an office-level plan
    features: [
      { name: "Gjithçka në Kontabilist", included: true },
      { name: "Menaxhim i kontabilistëve (punëtorëve)", included: true, highlight: true },
      { name: "Audit i brendshëm (kush bëri çfarë)", included: true, highlight: true },
      { name: "Raporte për punën e stafit", included: true, highlight: true },
      { name: "Transparencë & përgjegjësi", included: true, highlight: true },
      { name: "Kontroll menaxherial (Owner/Admin)", included: true, highlight: true },
      { name: "Export i kombinuar për shumë biznese", included: true },
      { name: "API akses i plotë", included: true },
    ],
    // What PRO does NOT include (for clarity)
    clarifications: [
      { text: "Kontabilistët vazhdojnë të përdorin funksionalitetin normal", type: "info" },
      { text: "Bizneset regjistrohen nga kontabilistët, jo nga PRO Admin", type: "info" },
      { text: "PRO është shtesë menaxheriale, jo plan individual pune", type: "info" },
    ],
    cta: "Fillo Provën Falas",
    ctaActive: "Plani Aktual",
    trial: `${TRIAL_DAYS} ditë provë falas`
  }
];

// Upgrade Modal Component
const UpgradeModal = ({ isOpen, onClose, featureName, currentPlan }) => {
  const navigate = useNavigate();
  
  const getRecommendedPlan = () => {
    if (currentPlan === "fillestar") return "biznes";
    if (currentPlan === "biznes") return "kontabilist";
    return "kontabilist";
  };

  const recommendedPlan = pricingPlans.find(p => p.id === getRecommendedPlan());

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-md" data-testid="upgrade-modal">
        <DialogHeader>
          <div className="mx-auto w-12 h-12 rounded-full bg-gradient-to-br from-violet-500 to-purple-600 flex items-center justify-center mb-4">
            <Lock className="w-6 h-6 text-white" />
          </div>
          <DialogTitle className="text-center text-xl">Funksion Premium</DialogTitle>
          <DialogDescription className="text-center">
            <span className="font-semibold text-foreground">{featureName}</span> është i disponueshëm vetëm në planet e larta.
          </DialogDescription>
        </DialogHeader>
        <div className="py-4">
          <div className="bg-gradient-to-br from-violet-50 to-purple-50 dark:from-violet-950/30 dark:to-purple-950/30 rounded-lg p-4 border border-violet-200 dark:border-violet-800">
            <div className="flex items-center gap-3 mb-3">
              <div className={`w-10 h-10 rounded-lg bg-gradient-to-br ${recommendedPlan?.color} flex items-center justify-center`}>
                {recommendedPlan && <recommendedPlan.icon className="w-5 h-5 text-white" />}
              </div>
              <div>
                <p className="font-semibold">{recommendedPlan?.name}</p>
                <p className="text-sm text-muted-foreground">Rekomanduar për ju</p>
              </div>
            </div>
            <ul className="space-y-2 text-sm">
              {recommendedPlan?.features.filter(f => f.included).slice(0, 4).map((feature, idx) => (
                <li key={idx} className="flex items-center gap-2">
                  <Check className="w-4 h-4 text-emerald-500" />
                  <span>{feature.name}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
        <DialogFooter className="flex-col sm:flex-col gap-2">
          <Button 
            className="w-full bg-gradient-to-r from-violet-500 to-purple-600 hover:from-violet-600 hover:to-purple-700"
            onClick={() => {
              onClose();
              navigate('/pricing');
            }}
            data-testid="upgrade-now-btn"
          >
            <Crown className="w-4 h-4 mr-2" />
            Përmirëso Tani
          </Button>
          <Button variant="ghost" onClick={onClose} className="w-full" data-testid="maybe-later-btn">
            Ndoshta më vonë
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

// Trial Start Success Modal
const TrialStartedModal = ({ isOpen, onClose, planName, daysRemaining }) => {
  const navigate = useNavigate();
  
  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-md" data-testid="trial-started-modal">
        <DialogHeader>
          <div className="mx-auto w-16 h-16 rounded-full bg-gradient-to-br from-emerald-100 to-green-100 dark:from-emerald-900/30 dark:to-green-900/30 flex items-center justify-center mb-4">
            <Check className="w-8 h-8 text-emerald-500" />
          </div>
          <DialogTitle className="text-center text-2xl">Trial filloi me sukses!</DialogTitle>
          <DialogDescription className="text-center text-base mt-2">
            Keni filluar trial-in 14-ditor për planin <strong>{planName}</strong>.
            <br />
            Gëzoni akses të plotë në të gjitha funksionet!
          </DialogDescription>
        </DialogHeader>

        <div className="py-4">
          <div className="bg-gradient-to-br from-emerald-50 to-green-50 dark:from-emerald-950/30 dark:to-green-950/30 rounded-xl p-4 border border-emerald-200 dark:border-emerald-800">
            <div className="flex items-center justify-center gap-2 mb-3">
              <Clock className="w-5 h-5 text-emerald-600" />
              <span className="font-semibold text-emerald-700 dark:text-emerald-400">
                {daysRemaining} ditë të mbetura
              </span>
            </div>
            <ul className="space-y-2 text-sm">
              <li className="flex items-center gap-2">
                <Check className="w-4 h-4 text-emerald-500" />
                <span>Nuk kërkohet kartë krediti</span>
              </li>
              <li className="flex items-center gap-2">
                <Check className="w-4 h-4 text-emerald-500" />
                <span>Akses i plotë në funksione</span>
              </li>
              <li className="flex items-center gap-2">
                <Check className="w-4 h-4 text-emerald-500" />
                <span>Anulo në çdo kohë</span>
              </li>
            </ul>
          </div>
        </div>

        <DialogFooter className="flex-col sm:flex-col gap-2">
          <Button 
            className="w-full bg-gradient-to-r from-emerald-500 to-green-600 hover:from-emerald-600 hover:to-green-700"
            onClick={() => {
              onClose();
              navigate('/');
            }}
            data-testid="start-using-btn"
          >
            <Sparkles className="w-4 h-4 mr-2" />
            Fillo Përdorimin
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

// Pricing Card Component with Trial Logic and Demo Switch
const PricingCard = ({ plan, isYearly, onLockedFeatureClick, onStartTrial, onDemoSwitch, isDemoMode }) => {
  const navigate = useNavigate();
  const { currentPlan, isTrialActive, hasFullAccess, trialStatus, loading } = useTrialContext();
  const [startingTrial, setStartingTrial] = useState(false);
  const [switching, setSwitching] = useState(false);
  
  const price = isYearly ? plan.yearlyPrice : plan.monthlyPrice;
  const monthlyEquivalent = isYearly ? Math.round(plan.yearlyPrice / 12) : plan.monthlyPrice;
  const savings = isYearly ? (plan.monthlyPrice * 12) - plan.yearlyPrice : 0;
  const Icon = plan.icon;
  
  const isCurrentPlan = currentPlan?.toLowerCase() === plan.id?.toLowerCase();
  const isTrialUsed = trialStatus.is_trial_used;
  
  const handleClick = async () => {
    // If in demo mode (user is logged in / inside app), use demo switch
    if (isDemoMode && onDemoSwitch) {
      setSwitching(true);
      await onDemoSwitch(plan.id);
      setSwitching(false);
      return;
    }
    
    // If trial already used, go to checkout
    if (isTrialUsed && !hasFullAccess) {
      navigate(`/checkout?plan=${plan.id}&billing=${isYearly ? 'yearly' : 'monthly'}`);
      return;
    }
    // Otherwise start trial
    setStartingTrial(true);
    await onStartTrial(plan.id);
    setStartingTrial(false);
  };

  const getButtonText = () => {
    if (startingTrial || switching) return "Duke ndryshuar...";
    if (isDemoMode) {
      if (isCurrentPlan) return "Plani Aktual";
      return "Shiko si Demo";
    }
    if (isCurrentPlan && isTrialActive) return `Trial Aktiv (${trialStatus.days_remaining} ditë)`;
    if (isCurrentPlan && hasFullAccess) return plan.ctaActive;
    if (isTrialUsed && !hasFullAccess) return "Aktivizo Planin";
    return plan.cta;
  };

  const isButtonDisabled = () => {
    if (isDemoMode) return switching || isCurrentPlan;
    return startingTrial || (isCurrentPlan && (isTrialActive || hasFullAccess));
  };

  return (
    <Card 
      className={`relative flex flex-col h-full transition-all duration-300 hover:shadow-xl ${
        plan.popular 
          ? 'border-2 border-emerald-500 shadow-lg shadow-emerald-500/10 scale-[1.02]' 
          : isCurrentPlan && isTrialActive
            ? 'border-2 border-blue-500 shadow-lg shadow-blue-500/10'
            : 'border border-border hover:border-muted-foreground/30'
      }`}
      data-testid={`pricing-card-${plan.id}`}
    >
      {plan.popular && !isCurrentPlan && (
        <div className="absolute -top-3 left-1/2 -translate-x-1/2">
          <Badge className="bg-gradient-to-r from-emerald-500 to-emerald-600 text-white border-0 px-4 py-1">
            <Sparkles className="w-3 h-3 mr-1" />
            Më Popullorja
          </Badge>
        </div>
      )}
      
      {isCurrentPlan && isTrialActive && (
        <div className="absolute -top-3 left-1/2 -translate-x-1/2">
          <Badge className="bg-gradient-to-r from-blue-500 to-blue-600 text-white border-0 px-4 py-1">
            <Clock className="w-3 h-3 mr-1" />
            Trial Aktiv
          </Badge>
        </div>
      )}
      
      <CardHeader className="pb-4">
        <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${plan.color} flex items-center justify-center mb-4`}>
          <Icon className="w-6 h-6 text-white" />
        </div>
        <CardTitle className="text-2xl">{plan.name}</CardTitle>
        {plan.subtitle && (
          <p className="text-sm font-medium text-muted-foreground">{plan.subtitle}</p>
        )}
        <CardDescription className="min-h-[48px] mt-1">{plan.description}</CardDescription>
      </CardHeader>
      
      <CardContent className="flex-1">
        <div className="mb-6">
          <div className="flex items-baseline gap-1">
            <span className="text-4xl font-bold">{price}€</span>
            <span className="text-muted-foreground">/{isYearly ? 'vit' : 'muaj'}</span>
          </div>
          {isYearly && (
            <div className="flex items-center gap-2 mt-1">
              <span className="text-sm text-muted-foreground">
                ~{monthlyEquivalent}€/muaj
              </span>
              <Badge variant="secondary" className="bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400">
                Kurseni {savings}€
              </Badge>
            </div>
          )}
          {/* Trial info - shown under price */}
          {plan.trialDays && !isDemoMode && (
            <div className="mt-3 flex items-center gap-2 text-sm text-emerald-600 dark:text-emerald-400">
              <Clock className="w-4 h-4" />
              <span className="font-medium">Provë falas: {plan.trialDays} ditë (pa kartë krediti)</span>
            </div>
          )}
          {/* Free eligibility for accountant plan */}
          {plan.freeEligible && (
            <div className="mt-2 px-3 py-1.5 bg-violet-50 dark:bg-violet-950/30 rounded-lg border border-violet-200 dark:border-violet-800">
              <p className="text-xs font-medium text-violet-700 dark:text-violet-400 flex items-center gap-1">
                <Sparkles className="w-3 h-3" />
                FALAS mbi {plan.freeThreshold} biznese aktive
              </p>
            </div>
          )}
        </div>

        <div className="space-y-3">
          {plan.features.map((feature, idx) => (
            <div 
              key={idx} 
              className={`flex items-start gap-3 ${
                feature.locked ? 'opacity-60 cursor-pointer hover:opacity-80 transition-opacity' : ''
              } ${feature.highlight ? 'font-medium' : ''}`}
              onClick={() => feature.locked && onLockedFeatureClick(feature.name, plan.id)}
              data-testid={feature.locked ? `locked-feature-${plan.id}-${idx}` : undefined}
            >
              {feature.included ? (
                <div className={`w-5 h-5 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5 ${
                  feature.highlight 
                    ? 'bg-violet-100 dark:bg-violet-900/30' 
                    : 'bg-emerald-100 dark:bg-emerald-900/30'
                }`}>
                  <Check className={`w-3 h-3 ${
                    feature.highlight 
                      ? 'text-violet-600 dark:text-violet-400' 
                      : 'text-emerald-600 dark:text-emerald-400'
                  }`} />
                </div>
              ) : feature.locked ? (
                <div className="w-5 h-5 rounded-full bg-muted flex items-center justify-center flex-shrink-0 mt-0.5">
                  <Lock className="w-3 h-3 text-muted-foreground" />
                </div>
              ) : (
                <div className="w-5 h-5 rounded-full bg-muted flex items-center justify-center flex-shrink-0 mt-0.5">
                  <X className="w-3 h-3 text-muted-foreground" />
                </div>
              )}
              <span className={`text-sm ${feature.included ? '' : 'text-muted-foreground'} ${feature.highlight ? 'text-violet-700 dark:text-violet-300' : ''}`}>
                {feature.name}
                {feature.locked && (
                  <span className="ml-1 text-xs text-violet-500">(Përmirëso)</span>
                )}
              </span>
            </div>
          ))}
        </div>
        
        {/* Clarifications for office-level plans */}
        {plan.clarifications && (
          <div className="mt-4 pt-4 border-t border-dashed border-violet-200 dark:border-violet-800">
            <p className="text-xs font-semibold text-violet-600 dark:text-violet-400 mb-2 flex items-center gap-1">
              <AlertCircle className="w-3 h-3" />
              E RËNDËSISHME:
            </p>
            <div className="space-y-1.5">
              {plan.clarifications.map((clarification, idx) => (
                <p key={idx} className="text-xs text-muted-foreground flex items-start gap-2">
                  <span className="text-violet-500 mt-0.5">ℹ</span>
                  {clarification.text}
                </p>
              ))}
            </div>
          </div>
        )}
      </CardContent>
      
      <CardFooter className="flex flex-col gap-3 pt-6">
        <Button 
          className={`w-full ${
            isCurrentPlan && isTrialActive
              ? 'bg-gradient-to-r from-blue-500 to-blue-600 hover:from-blue-600 hover:to-blue-700 text-white'
              : plan.popular 
                ? 'bg-gradient-to-r from-emerald-500 to-emerald-600 hover:from-emerald-600 hover:to-emerald-700 text-white' 
                : ''
          }`}
          variant={plan.popular || (isCurrentPlan && isTrialActive) ? 'default' : 'outline'}
          size="lg"
          onClick={handleClick}
          disabled={isButtonDisabled()}
          data-testid={`cta-btn-${plan.id}`}
        >
          {(startingTrial || switching) && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
          {getButtonText()}
          {!isButtonDisabled() && !startingTrial && !switching && <ArrowRight className="w-4 h-4 ml-2" />}
        </Button>
        <p className="text-xs text-muted-foreground text-center flex items-center justify-center gap-1">
          <Clock className="w-3 h-3" />
          {isDemoMode ? "Ndrysho planin menjëherë" : (isTrialUsed ? "Pa kartë krediti" : plan.trial)}
        </p>
      </CardFooter>
    </Card>
  );
};

// Main Pricing Page Component
const PricingPageContent = () => {
  const [isYearly, setIsYearly] = useState(false);
  const [upgradeModal, setUpgradeModal] = useState({ isOpen: false, featureName: '', currentPlan: '' });
  const [trialStartedModal, setTrialStartedModal] = useState({ isOpen: false, planName: '', daysRemaining: 0 });
  const [showExpiredModal, setShowExpiredModal] = useState(false);
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { toast } = useToast();
  
  const { startTrial, isTrialExpired, fetchTrialStatus, trialStatus, currentPlan } = useTrialContext();

  // Check if user is in demo mode (coming from dashboard or has user param)
  const isDemoMode = searchParams.get('demo') === 'true' || searchParams.get('user') !== null;
  
  // Get demo user ID based on URL params
  const getDemoUserId = () => {
    const userType = searchParams.get('user');
    if (userType === 'accountant') return 'accountant-user-001';
    if (userType === 'kontabilist_pro') return 'kontabilist-pro-user-001';
    return 'demo-user-123';
  };

  // Check for expired trial on mount
  useEffect(() => {
    if (isTrialExpired) {
      setShowExpiredModal(true);
    }
  }, [isTrialExpired]);

  const handleLockedFeatureClick = (featureName, planId) => {
    setUpgradeModal({ isOpen: true, featureName, currentPlan: planId });
  };

  const handleStartTrial = async (planId) => {
    try {
      const result = await startTrial(planId);
      if (result.success) {
        const planName = pricingPlans.find(p => p.id === planId)?.name || planId;
        
        // Show success toast
        toast({
          title: "✅ Prova falas filloi!",
          description: `Keni ${result.data.days_remaining} ditë provë falas për planin ${planName}.`,
        });
        
        // Navigate to dashboard after a short delay for toast to show
        setTimeout(() => {
          navigate('/dashboard');
        }, 500);
      } else {
        // Show error toast
        toast({
          title: "Gabim",
          description: result.error || "Nuk mund të fillonte trial-i. Provo përsëri.",
          variant: "destructive",
        });
      }
    } catch (err) {
      console.error('Start trial error:', err);
      toast({
        title: "Gabim",
        description: "Ndodhi një gabim. Provo përsëri.",
        variant: "destructive",
      });
    }
  };

  // Handle demo switch from pricing cards
  const handleDemoSwitch = async (planId) => {
    const userId = getDemoUserId();
    
    // Map plan ID to role and plan
    const planConfig = {
      business: { role: 'business', plan: 'BUSINESS' },
      accountant: { role: 'accountant', plan: 'ACCOUNTANT' },
      kontabilist_pro: { role: 'accountant', plan: 'KONTABILIST_PRO' },
    };
    
    const config = planConfig[planId] || planConfig.business;
    
    try {
      const response = await axios.post(`${API}/demo/switch`, {
        user_id: userId,
        role: config.role,
        plan: config.plan,
      });
      
      if (response.data.ok) {
        toast({
          title: "✅ Plani u ndryshua",
          description: response.data.message,
        });
        
        // Redirect to dashboard with appropriate user param
        let dashboardUrl = '/dashboard';
        if (config.role === 'accountant' && config.plan === 'KONTABILIST_PRO') {
          dashboardUrl = '/dashboard?user=kontabilist_pro';
        } else if (config.role === 'accountant') {
          dashboardUrl = '/dashboard?user=accountant';
        }
        
        // Small delay before navigation for toast to show
        setTimeout(() => {
          navigate(dashboardUrl);
        }, 500);
      }
    } catch (err) {
      console.error('Demo switch error:', err);
      toast({
        title: "Gabim",
        description: err.response?.data?.detail || "Ndodhi një gabim. Provo përsëri.",
        variant: "destructive",
      });
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-b from-background to-muted/30">
      {/* Toast notifications */}
      <Toaster />
      
      {/* Trial Banner (for non-dashboard pages) */}
      <TrialBanner onUpgradeClick={() => navigate('/pricing')} />
      
      {/* Navigation */}
      <nav className="border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60 sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <Link to="/" className="flex items-center gap-2" data-testid="logo-link">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-emerald-500 to-emerald-600 flex items-center justify-center">
                <Receipt className="w-5 h-5 text-white" />
              </div>
              <span className="font-bold text-xl">FinWise</span>
            </Link>
            <div className="flex items-center gap-4">
              <Link to="/" className="text-sm text-muted-foreground hover:text-foreground transition-colors">
                Kryefaqja
              </Link>
              {isDemoMode && (
                <Link to="/dashboard" className="text-sm text-muted-foreground hover:text-foreground transition-colors">
                  Dashboard
                </Link>
              )}
              <Link to="/pricing" className="text-sm font-medium">
                Çmimet
              </Link>
              {isDemoMode ? (
                <Badge variant="outline" className="bg-blue-50 text-blue-700">
                  <Users className="w-3 h-3 mr-1" />
                  Demo
                </Badge>
              ) : (
                <Button size="sm" data-testid="login-btn">Hyr</Button>
              )}
            </div>
          </div>
        </div>
      </nav>

      {/* Hero Section */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-16 pb-12">
        <div className="text-center max-w-3xl mx-auto">
          <Badge variant="secondary" className="mb-4 px-4 py-1">
            <Sparkles className="w-3 h-3 mr-1" />
            Provë 14-ditore falas për të gjitha planet
          </Badge>
          <h1 className="text-4xl sm:text-5xl font-bold tracking-tight mb-4">
            Zgjidhni planin që i përshtatet
            <span className="bg-gradient-to-r from-emerald-500 to-emerald-600 bg-clip-text text-transparent"> biznesit tuaj</span>
          </h1>
          <p className="text-lg text-muted-foreground mb-8">
            Automatizoni procesimin e faturave me teknologjinë OCR dhe eksportoni të dhënat në Excel me një klik. 
            Kurseni kohë, reduktoni gabimet, rrisni efikasitetin.
          </p>

          {/* Billing Toggle */}
          <div className="flex items-center justify-center gap-4 mb-12" data-testid="billing-toggle">
            <span className={`text-sm font-medium transition-colors ${!isYearly ? 'text-foreground' : 'text-muted-foreground'}`}>
              Mujor
            </span>
            <Switch
              checked={isYearly}
              onCheckedChange={setIsYearly}
              data-testid="billing-switch"
            />
            <span className={`text-sm font-medium transition-colors ${isYearly ? 'text-foreground' : 'text-muted-foreground'}`}>
              Vjetor
            </span>
            {isYearly && (
              <Badge className="bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400 border-0">
                Kurseni deri 20%
              </Badge>
            )}
          </div>
        </div>

        {/* Pricing Cards */}
        <div className="grid md:grid-cols-3 gap-6 lg:gap-8 max-w-6xl mx-auto" data-testid="pricing-cards-grid">
          {pricingPlans.map((plan) => (
            <PricingCard 
              key={plan.id} 
              plan={plan} 
              isYearly={isYearly}
              onLockedFeatureClick={handleLockedFeatureClick}
              onStartTrial={handleStartTrial}
              onDemoSwitch={handleDemoSwitch}
              isDemoMode={isDemoMode}
            />
          ))}
        </div>

        {/* Demo Mode Notice */}
        {isDemoMode && (
          <div className="mt-8 text-center">
            <div className="inline-flex items-center gap-2 px-4 py-2 bg-blue-50 dark:bg-blue-950/30 rounded-full">
              <Users className="w-4 h-4 text-blue-600" />
              <span className="text-sm text-blue-700 dark:text-blue-400 font-medium">
                Modaliteti Demo: Klikoni në çdo plan për ta provuar menjëherë
              </span>
            </div>
          </div>
        )}

        {/* No Credit Card Notice */}
        {!isDemoMode && (
          <div className="mt-8 text-center">
            <div className="inline-flex items-center gap-2 px-4 py-2 bg-emerald-50 dark:bg-emerald-950/30 rounded-full">
              <AlertCircle className="w-4 h-4 text-emerald-600" />
              <span className="text-sm text-emerald-700 dark:text-emerald-400 font-medium">
                Nuk kërkohet kartë krediti për të filluar trial-in
              </span>
            </div>
          </div>
        )}

        {/* Plan Comparison - Who is each plan for? */}
        <div className="mt-16 max-w-5xl mx-auto" data-testid="plan-comparison-section">
          <h2 className="text-2xl font-bold text-center mb-3">Cili plan është për mua?</h2>
          <p className="text-center text-muted-foreground mb-8">
            Kuptoni diferencën mes planeve për të zgjedhur atë që i përshtatet nevojave tuaja
          </p>
          
          <div className="grid md:grid-cols-3 gap-6">
            {/* Business Plan Explanation */}
            <div className="bg-gradient-to-br from-blue-50 to-blue-100/50 dark:from-blue-950/30 dark:to-blue-900/20 rounded-xl p-6 border border-blue-200 dark:border-blue-800">
              <div className="flex items-center gap-3 mb-4">
                <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-blue-500 to-blue-600 flex items-center justify-center">
                  <Building2 className="w-5 h-5 text-white" />
                </div>
                <div>
                  <h3 className="font-bold">Biznes</h3>
                  <p className="text-xs text-blue-600 dark:text-blue-400">Për pronarë biznesi</p>
                </div>
              </div>
              <p className="text-sm text-muted-foreground mb-4">
                Jeni pronar biznesi që dëshironi të menaxhoni faturat tuaja dhe t'i dërgoni kontabilistit në format Excel?
              </p>
              <div className="space-y-2">
                <div className="flex items-center gap-2 text-sm">
                  <Check className="w-4 h-4 text-blue-600" />
                  <span>Menaxhoni faturat e biznesit tuaj</span>
                </div>
                <div className="flex items-center gap-2 text-sm">
                  <Check className="w-4 h-4 text-blue-600" />
                  <span>Eksportoni Excel për kontabilistin</span>
                </div>
                <div className="flex items-center gap-2 text-sm">
                  <Check className="w-4 h-4 text-blue-600" />
                  <span>Lidhuni me kontabilistin tuaj</span>
                </div>
              </div>
            </div>

            {/* Accountant Plan Explanation */}
            <div className="bg-gradient-to-br from-emerald-50 to-emerald-100/50 dark:from-emerald-950/30 dark:to-emerald-900/20 rounded-xl p-6 border border-emerald-200 dark:border-emerald-800 ring-2 ring-emerald-500/20">
              <div className="flex items-center gap-3 mb-4">
                <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-emerald-500 to-emerald-600 flex items-center justify-center">
                  <Calculator className="w-5 h-5 text-white" />
                </div>
                <div>
                  <h3 className="font-bold">Kontabilist</h3>
                  <p className="text-xs text-emerald-600 dark:text-emerald-400">Për kontabilistë individualë</p>
                </div>
              </div>
              <p className="text-sm text-muted-foreground mb-4">
                Jeni kontabilist që punoni me shumë biznese? Regjistroni dhe menaxhoni klientët tuaj në një vend.
              </p>
              <div className="space-y-2">
                <div className="flex items-center gap-2 text-sm">
                  <Check className="w-4 h-4 text-emerald-600" />
                  <span>Regjistroni biznese të reja</span>
                </div>
                <div className="flex items-center gap-2 text-sm">
                  <Check className="w-4 h-4 text-emerald-600" />
                  <span>Menaxhoni faturat e klientëve</span>
                </div>
                <div className="flex items-center gap-2 text-sm">
                  <Check className="w-4 h-4 text-emerald-600" />
                  <span>Aprovoni dhe eksportoni</span>
                </div>
                <div className="flex items-center gap-2 text-sm text-emerald-700 font-medium">
                  <Sparkles className="w-4 h-4" />
                  <span>FALAS me 10+ biznese aktive!</span>
                </div>
              </div>
            </div>

            {/* Kontabilist PRO Plan Explanation */}
            <div className="bg-gradient-to-br from-violet-50 to-violet-100/50 dark:from-violet-950/30 dark:to-violet-900/20 rounded-xl p-6 border border-violet-200 dark:border-violet-800">
              <div className="flex items-center gap-3 mb-4">
                <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-violet-500 to-violet-600 flex items-center justify-center">
                  <Crown className="w-5 h-5 text-white" />
                </div>
                <div>
                  <h3 className="font-bold">Kontabilist PRO</h3>
                  <p className="text-xs text-violet-600 dark:text-violet-400">Për zyra kontabiliteti</p>
                </div>
              </div>
              <p className="text-sm text-muted-foreground mb-4">
                Keni zyrë kontabiliteti me staf? Menaxhoni ekipin dhe siguroni transparencë të plotë.
              </p>
              <div className="space-y-2">
                <div className="flex items-center gap-2 text-sm">
                  <Check className="w-4 h-4 text-violet-600" />
                  <span>Menaxhoni stafin e kontabilistëve</span>
                </div>
                <div className="flex items-center gap-2 text-sm">
                  <Check className="w-4 h-4 text-violet-600" />
                  <span>Audit: kush bëri çfarë dhe kur</span>
                </div>
                <div className="flex items-center gap-2 text-sm">
                  <Check className="w-4 h-4 text-violet-600" />
                  <span>Raporte për produktivitetin</span>
                </div>
              </div>
              <div className="mt-4 pt-3 border-t border-violet-200 dark:border-violet-700">
                <p className="text-xs text-violet-600 dark:text-violet-400 italic">
                  ℹ Kontabilistët e zyrës vazhdojnë të punojnë normalisht — PRO shton vetëm kontroll menaxherial.
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* FAQ Section */}
        <div className="mt-20 max-w-3xl mx-auto">
          <h2 className="text-2xl font-bold text-center mb-8">Pyetje të Shpeshta</h2>
          <div className="space-y-4">
            <div className="bg-card rounded-lg p-6 border" data-testid="faq-item-1">
              <h3 className="font-semibold mb-2">Si funksionon prova falas?</h3>
              <p className="text-sm text-muted-foreground">
                Regjistrohuni dhe merrni akses të plotë në planin e zgjedhur për 14 ditë. Nuk kërkohet kartë krediti. 
                Pas provës, mund të vazhdoni me pagesë ose të ktheheni në planin falas bazik.
              </p>
            </div>
            <div className="bg-card rounded-lg p-6 border" data-testid="faq-item-2">
              <h3 className="font-semibold mb-2">A mund të ndryshoj planin në çdo kohë?</h3>
              <p className="text-sm text-muted-foreground">
                Po, mund të përmirësoni ose të ulni planin tuaj në çdo kohë. Ndryshimet aplikohen menjëherë 
                dhe diferenca e çmimit llogaritet proporcionalisht.
              </p>
            </div>
            <div className="bg-card rounded-lg p-6 border" data-testid="faq-item-3">
              <h3 className="font-semibold mb-2">Çfarë ndodh me të dhënat e mia nëse anuloj?</h3>
              <p className="text-sm text-muted-foreground">
                Të dhënat tuaja ruhen për 30 ditë pas anulimit. Mund t'i eksportoni në Excel para se të fshihen 
                ose të riaktivizoni llogarinë tuaj për t'i rikuperuar.
              </p>
            </div>
            
            {/* New FAQ for Kontabilist PRO */}
            <div className="bg-gradient-to-r from-violet-50 to-violet-100/50 dark:from-violet-950/30 dark:to-violet-900/20 rounded-lg p-6 border border-violet-200 dark:border-violet-800" data-testid="faq-item-4">
              <h3 className="font-semibold mb-2 flex items-center gap-2">
                <Crown className="w-4 h-4 text-violet-600" />
                Cila është diferenca mes Kontabilist dhe Kontabilist PRO?
              </h3>
              <p className="text-sm text-muted-foreground mb-3">
                <strong>Kontabilist</strong> është për kontabilistë individualë që punojnë me shumë biznese dhe duan të menaxhojnë faturat e klientëve.
              </p>
              <p className="text-sm text-muted-foreground mb-3">
                <strong>Kontabilist PRO</strong> është për zyra kontabiliteti me shumë punëtorë. Përfshin gjithçka në Kontabilist, plus:
              </p>
              <ul className="text-sm text-muted-foreground space-y-1 ml-4">
                <li>• Menaxhim i stafit (kontabilistëve)</li>
                <li>• Audit i brendshëm — kush bëri çfarë dhe kur</li>
                <li>• Raporte për produktivitetin e ekipit</li>
                <li>• Kontroll menaxherial pa ndërhyrë në punën ditore</li>
              </ul>
              <p className="text-xs text-violet-600 dark:text-violet-400 mt-3 italic">
                Shënim: PRO paguhet nga zyra, kontabilistët (punëtorët) punojnë brenda kësaj zyre.
              </p>
            </div>
            
            <div className="bg-card rounded-lg p-6 border" data-testid="faq-item-5">
              <h3 className="font-semibold mb-2">Si funksionon plani FALAS për kontabilistët?</h3>
              <p className="text-sm text-muted-foreground">
                Kontabilistët që menaxhojnë 10 ose më shumë biznese aktive (me NIPT të verifikuar dhe abonim aktiv) 
                e marrin planin Kontabilist FALAS automatikisht. Sa më shumë biznese aktive, aq më shumë përfitime.
              </p>
            </div>
          </div>
        </div>

        {/* Trust Section */}
        <div className="mt-16 text-center">
          <div className="flex items-center justify-center gap-8 flex-wrap">
            <div className="flex items-center gap-2 text-muted-foreground">
              <Shield className="w-5 h-5" />
              <span className="text-sm">SSL i sigurt</span>
            </div>
            <div className="flex items-center gap-2 text-muted-foreground">
              <FileSpreadsheet className="w-5 h-5" />
              <span className="text-sm">Eksport i thjeshtë Excel</span>
            </div>
            <div className="flex items-center gap-2 text-muted-foreground">
              <Users className="w-5 h-5" />
              <span className="text-sm">500+ biznese të besuara</span>
            </div>
          </div>
        </div>
      </div>

      {/* Footer */}
      <footer className="border-t mt-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="w-6 h-6 rounded-md bg-gradient-to-br from-emerald-500 to-emerald-600 flex items-center justify-center">
                <Receipt className="w-4 h-4 text-white" />
              </div>
              <span className="font-semibold">FinWise</span>
            </div>
            <p className="text-sm text-muted-foreground">
              © 2025 FinWise. Të gjitha të drejtat e rezervuara.
            </p>
          </div>
        </div>
      </footer>

      {/* Modals */}
      <UpgradeModal 
        isOpen={upgradeModal.isOpen}
        onClose={() => setUpgradeModal({ isOpen: false, featureName: '', currentPlan: '' })}
        featureName={upgradeModal.featureName}
        currentPlan={upgradeModal.currentPlan}
      />
      
      <TrialStartedModal
        isOpen={trialStartedModal.isOpen}
        onClose={() => setTrialStartedModal({ isOpen: false, planName: '', daysRemaining: 0 })}
        planName={trialStartedModal.planName}
        daysRemaining={trialStartedModal.daysRemaining}
      />
      
      <TrialExpiredModal
        isOpen={showExpiredModal}
        onClose={() => setShowExpiredModal(false)}
      />
    </div>
  );
};

// Wrapper for PricingPage with context
const PricingPage = () => (
  <PricingPageContent />
);

// Home Page Component
const HomeContent = () => {
  const { isTrialActive, isTrialExpired } = useTrialContext();
  const [showExpiredModal, setShowExpiredModal] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    if (isTrialExpired) {
      setShowExpiredModal(true);
    }
  }, [isTrialExpired]);

  return (
    <div className="min-h-screen bg-gradient-to-b from-background to-muted/30">
      {/* Trial Banner */}
      <TrialBanner onUpgradeClick={() => navigate('/pricing')} />
      
      {/* Navigation */}
      <nav className="border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60 sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <Link to="/" className="flex items-center gap-2" data-testid="home-logo-link">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-emerald-500 to-emerald-600 flex items-center justify-center">
                <Receipt className="w-5 h-5 text-white" />
              </div>
              <span className="font-bold text-xl">FinWise</span>
            </Link>
            <div className="flex items-center gap-4">
              <Link to="/" className="text-sm font-medium">
                Kryefaqja
              </Link>
              <Link to="/dashboard" className="text-sm text-muted-foreground hover:text-foreground transition-colors">
                Dashboard
              </Link>
              <Link to="/pricing" className="text-sm text-muted-foreground hover:text-foreground transition-colors">
                Çmimet
              </Link>
              <Button size="sm" data-testid="home-login-btn">Hyr</Button>
            </div>
          </div>
        </div>
      </nav>

      {/* Hero */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-24">
        <div className="text-center max-w-3xl mx-auto">
          <Badge variant="secondary" className="mb-4 px-4 py-1">
            <Sparkles className="w-3 h-3 mr-1" />
            OCR i avancuar për fatura
          </Badge>
          <h1 className="text-5xl sm:text-6xl font-bold tracking-tight mb-6">
            Skanimi i faturave
            <span className="bg-gradient-to-r from-emerald-500 to-emerald-600 bg-clip-text text-transparent"> i automatizuar</span>
          </h1>
          <p className="text-xl text-muted-foreground mb-8">
            Ngarkoni faturat tuaja, le FinWise t'i lexojë automatikisht me OCR, 
            dhe eksportoni të dhënat direkt në Excel. Kurseni orë pune çdo javë.
          </p>
          <div className="flex items-center justify-center gap-4">
            <Link to="/login">
              <Button size="lg" className="bg-gradient-to-r from-emerald-500 to-emerald-600 hover:from-emerald-600 hover:to-emerald-700" data-testid="hero-cta-btn">
                Hyr / Regjistrohu
                <ChevronRight className="w-4 h-4 ml-1" />
              </Button>
            </Link>
            <Link to="/dashboard?demo=true&user=business">
              <Button size="lg" variant="outline" data-testid="demo-btn">
                Provo Demo
              </Button>
            </Link>
          </div>
        </div>

        {/* Features Grid */}
        <div className="grid md:grid-cols-3 gap-8 mt-24">
          <Card className="text-center p-6" data-testid="feature-card-1">
            <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-blue-500 to-blue-600 flex items-center justify-center mx-auto mb-4">
              <Receipt className="w-6 h-6 text-white" />
            </div>
            <h3 className="font-semibold text-lg mb-2">Skanim OCR</h3>
            <p className="text-sm text-muted-foreground">
              Teknologji AI që lexon automatikisht të dhënat nga faturat tuaja skanuar ose fotografuar.
            </p>
          </Card>
          <Card className="text-center p-6" data-testid="feature-card-2">
            <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-emerald-500 to-emerald-600 flex items-center justify-center mx-auto mb-4">
              <FileSpreadsheet className="w-6 h-6 text-white" />
            </div>
            <h3 className="font-semibold text-lg mb-2">Eksport Excel</h3>
            <p className="text-sm text-muted-foreground">
              Eksportoni të gjitha faturat në format Excel të gatshëm për kontabilitetin tuaj.
            </p>
          </Card>
          <Card className="text-center p-6" data-testid="feature-card-3">
            <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-violet-500 to-violet-600 flex items-center justify-center mx-auto mb-4">
              <Shield className="w-6 h-6 text-white" />
            </div>
            <h3 className="font-semibold text-lg mb-2">Siguri e Lartë</h3>
            <p className="text-sm text-muted-foreground">
              Të dhënat tuaja financiare ruhen të sigurta me enkriptim të nivelit bankar.
            </p>
          </Card>
        </div>
      </div>

      {/* Footer */}
      <footer className="border-t mt-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="w-6 h-6 rounded-md bg-gradient-to-br from-emerald-500 to-emerald-600 flex items-center justify-center">
                <Receipt className="w-4 h-4 text-white" />
              </div>
              <span className="font-semibold">FinWise</span>
            </div>
            <p className="text-sm text-muted-foreground">
              © 2025 FinWise. Të gjitha të drejtat e rezervuara.
            </p>
          </div>
        </div>
      </footer>

      {/* Trial Expired Modal */}
      <TrialExpiredModal
        isOpen={showExpiredModal}
        onClose={() => setShowExpiredModal(false)}
      />
    </div>
  );
};

// Wrapper for Home with context
const Home = () => (
  <HomeContent />
);

// Import pages lazily
const DashboardPage = React.lazy(() => import('@/pages/DashboardPage'));
const CheckoutPage = React.lazy(() => import('@/pages/CheckoutPage'));
const CheckoutSuccessPage = React.lazy(() => import('@/pages/CheckoutSuccessPage'));
const CheckoutCancelPage = React.lazy(() => import('@/pages/CheckoutCancelPage'));
const ReportsPage = React.lazy(() => import('@/pages/ReportsPage'));
const AdminVerificationsPage = React.lazy(() => import('@/pages/AdminVerificationsPage'));
const InvitePage = React.lazy(() => import('@/pages/InvitePage'));
const LoginPage = React.lazy(() => import('@/pages/LoginPage'));

/**
 * ProtectedRoute - Requires authentication or demo mode
 * Redirects to /login if not authenticated and not in demo mode
 */
function ProtectedRoute({ children }) {
  const { isAuthenticated, loading, isDemo } = useAuth();
  
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-emerald-600" />
      </div>
    );
  }
  
  // Allow access if authenticated OR in demo mode
  if (isAuthenticated || isDemo) {
    return children;
  }
  
  // Check URL params for demo
  const params = new URLSearchParams(window.location.search);
  if (params.get('demo') === 'true' || params.get('user') !== null) {
    return children;
  }
  
  // Not authenticated and not demo - redirect to login
  return <Navigate to="/login" replace />;
}

/**
 * NotificationWrapper - Provides notifications based on auth state
 */
function NotificationWrapper({ children }) {
  const { getUserId, isDemo } = useAuth();
  const userId = getUserId() || 'guest';
  
  return (
    <NotificationProvider userId={userId}>
      {children}
    </NotificationProvider>
  );
}

function App() {
  return (
    <div className="App">
      <BrowserRouter>
        <AuthProvider>
          <TrialProvider>
            <NotificationWrapper>
              <React.Suspense fallback={<div className="min-h-screen flex items-center justify-center">Duke u ngarkuar...</div>}>
                <Routes>
                  {/* Public routes */}
                  <Route path="/" element={<Home />} />
                  <Route path="/pricing" element={<PricingPage />} />
                  <Route path="/login" element={<LoginPage />} />
                  <Route path="/invite" element={<InvitePage />} />
                  
                  {/* Protected routes - require auth or demo */}
                  <Route path="/dashboard" element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  } />
                  <Route path="/reports" element={
                    <ProtectedRoute>
                      <ReportsPage />
                    </ProtectedRoute>
                  } />
                  <Route path="/checkout" element={
                    <ProtectedRoute>
                      <CheckoutPage />
                    </ProtectedRoute>
                  } />
                  <Route path="/checkout/success" element={
                    <ProtectedRoute>
                      <CheckoutSuccessPage />
                    </ProtectedRoute>
                  } />
                  <Route path="/checkout/cancel" element={
                    <ProtectedRoute>
                      <CheckoutCancelPage />
                    </ProtectedRoute>
                  } />
                  <Route path="/admin/verifikime" element={
                    <ProtectedRoute>
                      <AdminVerificationsPage />
                    </ProtectedRoute>
                  } />
                </Routes>
              </React.Suspense>
            </NotificationWrapper>
          </TrialProvider>
        </AuthProvider>
      </BrowserRouter>
    </div>
  );
}

export default App;
