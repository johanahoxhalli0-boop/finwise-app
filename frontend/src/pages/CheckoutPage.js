import React, { useState, useEffect } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Switch } from '@/components/ui/switch';
import { Separator } from '@/components/ui/separator';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { 
  Receipt, Check, Shield, CreditCard, Lock, Sparkles, 
  ArrowLeft, Zap, Building2, Calculator, Clock, X, AlertCircle, Loader2
} from 'lucide-react';
import { useTrialContext, getPlanDisplayName, getPlanPrice } from '@/context/TrialContext';
import { PRICING_CONFIG } from '@/config/pricing';
import TrialBanner from '@/components/TrialBanner';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;
const STRIPE_PUBLISHABLE_KEY = process.env.REACT_APP_STRIPE_PUBLISHABLE_KEY;

// UNIFIED PRICING: 15€/month for all plans
const UNIFIED_MONTHLY = PRICING_CONFIG.UNIFIED_PRICE_MONTHLY;
const UNIFIED_YEARLY = PRICING_CONFIG.UNIFIED_PRICE_YEARLY;

// Plan details with features - UNIFIED PRICING: 15€/month
const planDetails = {
  business: {
    id: 'business',
    name: 'Biznes',
    icon: Building2,
    color: 'from-blue-500 to-blue-600',
    colorLight: 'bg-blue-50 border-blue-200',
    textColor: 'text-blue-600',
    monthlyPrice: UNIFIED_MONTHLY,
    yearlyPrice: UNIFIED_YEARLY,
    features: [
      '200 fatura/muaj skanim OCR',
      'Eksport Excel i plotë',
      '5 përdorues',
      'Ruajtje 2 vjet historik',
      'Email & chat suport',
      'Raporte bazike',
    ],
    description: 'Perfekt për bizneset e vogla dhe mesme',
  },
  accountant: {
    id: 'accountant',
    name: 'Kontabilist',
    icon: Calculator,
    color: 'from-emerald-500 to-emerald-600',
    colorLight: 'bg-emerald-50 border-emerald-200',
    textColor: 'text-emerald-600',
    monthlyPrice: UNIFIED_MONTHLY,
    yearlyPrice: UNIFIED_YEARLY,
    features: [
      'Fatura të pakufizuara skanim OCR',
      'Eksport Excel profesional',
      'Përdorues të pakufizuar',
      'Ruajtje e përjetshme historik',
      'Suport 24/7 me prioritet',
      'Raporte të avancuara',
      'Integrimi me kontabilitet',
    ],
    description: 'Ideale për kontabilistë profesionalë',
  },
  kontabilist_pro: {
    id: 'kontabilist_pro',
    name: 'Kontabilist PRO',
    icon: Shield,
    color: 'from-violet-500 to-violet-600',
    colorLight: 'bg-violet-50 border-violet-200',
    textColor: 'text-violet-600',
    monthlyPrice: UNIFIED_MONTHLY,
    yearlyPrice: UNIFIED_YEARLY,
    features: [
      'Gjithçka në Kontabilist',
      'API akses i plotë',
      'Multi-Biznes support',
      'Raporte cross-company',
      'Integrimi i dedikuar',
      'Account manager personal',
      'SLA e garantuar',
      'Onboarding i personalizuar',
    ],
    description: 'Zgjidhje e plotë me API Akses dhe Multi-Biznes',
  },
  // Legacy plan mappings for backwards compatibility
  fillestar: {
    id: 'business',
    name: 'Biznes',
    icon: Building2,
    color: 'from-blue-500 to-blue-600',
    colorLight: 'bg-blue-50 border-blue-200',
    textColor: 'text-blue-600',
    monthlyPrice: UNIFIED_MONTHLY,
    yearlyPrice: UNIFIED_YEARLY,
    features: ['200 fatura/muaj skanim OCR', 'Eksport Excel i plotë', '5 përdorues'],
    description: 'Perfekt për bizneset e vogla dhe mesme',
  },
  biznes: {
    id: 'business',
    name: 'Biznes',
    icon: Building2,
    color: 'from-blue-500 to-blue-600',
    colorLight: 'bg-blue-50 border-blue-200',
    textColor: 'text-blue-600',
    monthlyPrice: UNIFIED_MONTHLY,
    yearlyPrice: UNIFIED_YEARLY,
    features: ['200 fatura/muaj skanim OCR', 'Eksport Excel i plotë', '5 përdorues'],
    description: 'Perfekt për bizneset e vogla dhe mesme',
  },
  kontabilist: {
    id: 'accountant',
    name: 'Kontabilist',
    icon: Calculator,
    color: 'from-emerald-500 to-emerald-600',
    colorLight: 'bg-emerald-50 border-emerald-200',
    textColor: 'text-emerald-600',
    monthlyPrice: UNIFIED_MONTHLY,
    yearlyPrice: UNIFIED_YEARLY,
    features: ['Fatura të pakufizuara skanim OCR', 'Eksport Excel profesional'],
    description: 'Ideale për kontabilistë profesionalë',
  },
};

const CheckoutPage = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const planId = searchParams.get('plan') || 'fillestar';
  const initialBilling = searchParams.get('billing') || 'monthly';
  
  const [isYearly, setIsYearly] = useState(initialBilling === 'yearly');
  const [isProcessing, setIsProcessing] = useState(false);
  const [stripeConfigured, setStripeConfigured] = useState(null);
  const [error, setError] = useState(null);
  const { currentPlan, isTrialActive, daysRemaining, trialStatus } = useTrialContext();

  // Demo user ID - in real app this would come from authentication
  const userId = 'demo-user-123';

  const plan = planDetails[planId] || planDetails.fillestar;
  const Icon = plan.icon;
  
  const price = isYearly ? plan.yearlyPrice : plan.monthlyPrice;
  const monthlyEquivalent = isYearly ? Math.round(plan.yearlyPrice / 12) : plan.monthlyPrice;
  const savings = isYearly ? (plan.monthlyPrice * 12) - plan.yearlyPrice : 0;
  const billingPeriod = isYearly ? 'vit' : 'muaj';

  // Check if Stripe is configured on mount
  useEffect(() => {
    const checkStripeConfig = async () => {
      try {
        // First check frontend env variable
        if (STRIPE_PUBLISHABLE_KEY && STRIPE_PUBLISHABLE_KEY !== 'REPLACE_ME') {
          // Then verify backend is also configured
          const response = await axios.get(`${API}/stripe/config`);
          setStripeConfigured(response.data.configured);
        } else {
          setStripeConfigured(false);
        }
      } catch (err) {
        console.error('Error checking Stripe config:', err);
        setStripeConfigured(false);
      }
    };
    checkStripeConfig();
  }, []);

  const handleCheckout = async () => {
    setIsProcessing(true);
    setError(null);

    try {
      // Create Stripe checkout session
      const response = await axios.post(`${API}/stripe/create-checkout-session`, {
        user_id: userId,
        plan_id: planId,
        billing_cycle: isYearly ? 'yearly' : 'monthly',
      });

      // Redirect to Stripe Checkout
      if (response.data.checkout_url) {
        window.location.href = response.data.checkout_url;
      } else {
        throw new Error('Nuk u mor URL-ja e pagesës');
      }
    } catch (err) {
      console.error('Checkout error:', err);
      setError(
        err.response?.data?.detail || 
        'Gabim në krijimin e sesionit të pagesës. Ju lutem provoni përsëri.'
      );
      setIsProcessing(false);
    }
  };

  const handleCancel = () => {
    navigate(-1);
  };

  return (
    <div className="min-h-screen bg-gradient-to-b from-background to-muted/30">
      {/* Trial Banner */}
      <TrialBanner onUpgradeClick={() => {}} />

      {/* Navigation */}
      <nav className="border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <Link to="/" className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-emerald-500 to-emerald-600 flex items-center justify-center">
                <Receipt className="w-5 h-5 text-white" />
              </div>
              <span className="font-bold text-xl">FinWise</span>
            </Link>
            <Button variant="ghost" size="sm" onClick={handleCancel}>
              <X className="w-4 h-4 mr-2" />
              Mbyll
            </Button>
          </div>
        </div>
      </nav>

      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        {/* Back Button */}
        <Button 
          variant="ghost" 
          size="sm" 
          className="mb-6"
          onClick={() => navigate('/pricing')}
        >
          <ArrowLeft className="w-4 h-4 mr-2" />
          Kthehu te planet
        </Button>

        {/* Stripe Not Configured Warning */}
        {stripeConfigured === false && (
          <Alert className="mb-6 border-amber-200 bg-amber-50">
            <AlertCircle className="h-4 w-4 text-amber-600" />
            <AlertDescription className="text-amber-800">
              <strong>Stripe nuk është konfiguruar.</strong> Për të aktivizuar pagesat, shtoni 
              STRIPE_SECRET_KEY dhe STRIPE_PUBLISHABLE_KEY në file-in .env të backend-it.
            </AlertDescription>
          </Alert>
        )}

        {/* Error Display */}
        {error && (
          <Alert className="mb-6 border-red-200 bg-red-50">
            <AlertCircle className="h-4 w-4 text-red-600" />
            <AlertDescription className="text-red-800">{error}</AlertDescription>
          </Alert>
        )}

        <div className="grid lg:grid-cols-5 gap-8">
          {/* Plan Details - Left Side */}
          <div className="lg:col-span-3 space-y-6">
            <div>
              <h1 className="text-3xl font-bold mb-2">Përfundo Porosinë</h1>
              <p className="text-muted-foreground">
                Zgjidhni ciklin e faturimit dhe përfundoni aktivizimin e planit tuaj.
              </p>
            </div>

            {/* Selected Plan Card */}
            <Card className={`border-2 ${plan.colorLight}`} data-testid="selected-plan-card">
              <CardHeader className="pb-4">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-4">
                    <div className={`w-14 h-14 rounded-xl bg-gradient-to-br ${plan.color} flex items-center justify-center`}>
                      <Icon className="w-7 h-7 text-white" />
                    </div>
                    <div>
                      <CardTitle className="text-2xl">{plan.name}</CardTitle>
                      <CardDescription className="mt-1">{plan.description}</CardDescription>
                    </div>
                  </div>
                  <Badge className={`${plan.textColor} bg-white border`}>
                    <Sparkles className="w-3 h-3 mr-1" />
                    Zgjedhur
                  </Badge>
                </div>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  <p className="text-sm font-medium text-muted-foreground mb-3">Përfitimet e planit:</p>
                  {plan.features.map((feature, idx) => (
                    <div key={idx} className="flex items-center gap-3">
                      <div className={`w-5 h-5 rounded-full ${plan.colorLight} flex items-center justify-center`}>
                        <Check className={`w-3 h-3 ${plan.textColor}`} />
                      </div>
                      <span className="text-sm">{feature}</span>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>

            {/* Billing Cycle Toggle */}
            <Card data-testid="billing-cycle-card">
              <CardHeader>
                <CardTitle className="text-lg">Cikli i Faturimit</CardTitle>
                <CardDescription>Zgjidhni sa shpesh dëshironi të faturoheni</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="flex items-center justify-between p-4 bg-muted/50 rounded-lg">
                  <div className="flex items-center gap-4">
                    <span className={`text-sm font-medium ${!isYearly ? 'text-foreground' : 'text-muted-foreground'}`}>
                      Mujor
                    </span>
                    <Switch
                      checked={isYearly}
                      onCheckedChange={setIsYearly}
                      data-testid="billing-toggle"
                    />
                    <span className={`text-sm font-medium ${isYearly ? 'text-foreground' : 'text-muted-foreground'}`}>
                      Vjetor
                    </span>
                  </div>
                  {isYearly && (
                    <Badge className="bg-emerald-100 text-emerald-700 border-0">
                      Kurseni {savings}€/vit
                    </Badge>
                  )}
                </div>

                {/* Billing Options */}
                <div className="grid grid-cols-2 gap-4 mt-4">
                  <div 
                    className={`p-4 rounded-lg border-2 cursor-pointer transition-all ${
                      !isYearly 
                        ? 'border-primary bg-primary/5' 
                        : 'border-border hover:border-muted-foreground/50'
                    }`}
                    onClick={() => setIsYearly(false)}
                    data-testid="monthly-option"
                  >
                    <div className="flex items-center justify-between mb-2">
                      <span className="font-medium">Mujor</span>
                      {!isYearly && <Check className="w-4 h-4 text-primary" />}
                    </div>
                    <p className="text-2xl font-bold">{plan.monthlyPrice}€<span className="text-sm font-normal text-muted-foreground">/muaj</span></p>
                    <p className="text-xs text-muted-foreground mt-1">Faturim çdo muaj</p>
                  </div>

                  <div 
                    className={`p-4 rounded-lg border-2 cursor-pointer transition-all ${
                      isYearly 
                        ? 'border-primary bg-primary/5' 
                        : 'border-border hover:border-muted-foreground/50'
                    }`}
                    onClick={() => setIsYearly(true)}
                    data-testid="yearly-option"
                  >
                    <div className="flex items-center justify-between mb-2">
                      <span className="font-medium">Vjetor</span>
                      {isYearly && <Check className="w-4 h-4 text-primary" />}
                    </div>
                    <p className="text-2xl font-bold">{plan.yearlyPrice}€<span className="text-sm font-normal text-muted-foreground">/vit</span></p>
                    <p className="text-xs text-muted-foreground mt-1">~{monthlyEquivalent}€/muaj • Kurseni {savings}€</p>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Order Summary - Right Side */}
          <div className="lg:col-span-2">
            <Card className="sticky top-24" data-testid="order-summary-card">
              <CardHeader>
                <CardTitle className="text-lg">Përmbledhja e Porosisë</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                {/* Plan Line Item */}
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-medium">{plan.name}</p>
                    <p className="text-sm text-muted-foreground">
                      {isYearly ? 'Faturim vjetor' : 'Faturim mujor'}
                    </p>
                  </div>
                  <p className="font-semibold">{price}€</p>
                </div>

                {/* Savings */}
                {isYearly && (
                  <div className="flex items-center justify-between text-emerald-600">
                    <p className="text-sm">Kursim vjetor</p>
                    <p className="text-sm font-medium">-{savings}€</p>
                  </div>
                )}

                <Separator />

                {/* Total */}
                <div className="flex items-center justify-between">
                  <p className="font-semibold">Totali</p>
                  <div className="text-right">
                    <p className="text-2xl font-bold">{price}€</p>
                    <p className="text-xs text-muted-foreground">/{billingPeriod}</p>
                  </div>
                </div>

                {/* Trial Info */}
                {isTrialActive && (
                  <div className="bg-blue-50 dark:bg-blue-950/30 rounded-lg p-3 flex items-start gap-3">
                    <Clock className="w-5 h-5 text-blue-600 mt-0.5" />
                    <div className="text-sm">
                      <p className="font-medium text-blue-900 dark:text-blue-100">
                        Trial aktiv: {daysRemaining} ditë të mbetura
                      </p>
                      <p className="text-blue-700 dark:text-blue-300 text-xs mt-0.5">
                        Pagesa fillon pas përfundimit të trial-it
                      </p>
                    </div>
                  </div>
                )}

                <Separator />

                {/* Checkout Button */}
                <Button 
                  className={`w-full bg-gradient-to-r ${plan.color} hover:opacity-90 text-white`}
                  size="lg"
                  onClick={handleCheckout}
                  disabled={isProcessing || stripeConfigured === false}
                  data-testid="checkout-btn"
                >
                  {isProcessing ? (
                    <>
                      <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                      Duke u ridrejtuar te Stripe...
                    </>
                  ) : (
                    <>
                      <CreditCard className="w-4 h-4 mr-2" />
                      Vazhdo me Pagesë
                    </>
                  )}
                </Button>

                {/* Cancel Button */}
                <Button 
                  variant="outline" 
                  className="w-full"
                  onClick={handleCancel}
                  disabled={isProcessing}
                  data-testid="cancel-btn"
                >
                  Anulo
                </Button>

                {/* No Contract Text */}
                <p className="text-xs text-center text-muted-foreground">
                  Pa kontratë. Mund ta anuloni kur të doni.
                </p>

                {/* Stripe Badge */}
                <div className="pt-2 flex items-center justify-center gap-2 text-xs text-muted-foreground">
                  <span>Pagesa e sigurt me</span>
                  <span className="font-semibold text-[#635bff]">Stripe</span>
                </div>

                {/* Security Badges */}
                <div className="pt-4 space-y-3">
                  <div className="flex items-center gap-2 text-xs text-muted-foreground">
                    <Shield className="w-4 h-4" />
                    <span>Pagesë e sigurt me SSL</span>
                  </div>
                  <div className="flex items-center gap-2 text-xs text-muted-foreground">
                    <Lock className="w-4 h-4" />
                    <span>Të dhënat tuaja janë të mbrojtura</span>
                  </div>
                </div>

                {/* Payment Methods */}
                <div className="pt-2 border-t">
                  <p className="text-xs text-muted-foreground mb-2">Metodat e pagesës:</p>
                  <div className="flex items-center gap-2">
                    <div className="h-6 px-2 bg-muted rounded flex items-center justify-center">
                      <span className="text-xs font-semibold text-blue-600">VISA</span>
                    </div>
                    <div className="h-6 px-2 bg-muted rounded flex items-center justify-center">
                      <span className="text-xs font-semibold text-red-600">MC</span>
                    </div>
                    <div className="h-6 px-2 bg-muted rounded flex items-center justify-center">
                      <span className="text-xs font-semibold text-blue-800">PayPal</span>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      </div>

      {/* Footer */}
      <footer className="border-t mt-12">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
          <div className="flex items-center justify-between text-sm text-muted-foreground">
            <div className="flex items-center gap-2">
              <div className="w-5 h-5 rounded bg-gradient-to-br from-emerald-500 to-emerald-600 flex items-center justify-center">
                <Receipt className="w-3 h-3 text-white" />
              </div>
              <span>FinWise</span>
            </div>
            <div className="flex items-center gap-4">
              <a href="#" className="hover:text-foreground">Kushtet e Përdorimit</a>
              <a href="#" className="hover:text-foreground">Privatësia</a>
              <a href="#" className="hover:text-foreground">Kontakt</a>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
};

export default CheckoutPage;
