/**
 * FinWise Pricing Configuration
 * Single source of truth for all pricing data
 * 
 * UNIFIED PRICING: 15€/month for all plans
 */

export const PRICING_CONFIG = {
  // Unified price for all plans
  UNIFIED_PRICE_MONTHLY: 15,
  UNIFIED_PRICE_YEARLY: 150, // 10 months price (2 months free)
  
  // Currency
  CURRENCY: '€',
  CURRENCY_CODE: 'EUR',
  
  // Trial settings
  TRIAL_DAYS: 7,
  
  // Stripe Price IDs (set from environment or use defaults)
  STRIPE_PRICE_ID_MONTHLY: process.env.REACT_APP_STRIPE_PRICE_ID_MONTHLY || 'price_15eur_monthly',
  STRIPE_PRICE_ID_YEARLY: process.env.REACT_APP_STRIPE_PRICE_ID_YEARLY || 'price_150eur_yearly',
};

// All plans use the same unified pricing
export const PLANS = {
  business: {
    id: 'business',
    name: 'Biznes',
    subtitle: 'Për pronarë biznesi',
    description: 'Perfekt për bizneset e vogla dhe mesme që duan të menaxhojnë faturat e tyre',
    monthlyPrice: PRICING_CONFIG.UNIFIED_PRICE_MONTHLY,
    yearlyPrice: PRICING_CONFIG.UNIFIED_PRICE_YEARLY,
    trialDays: PRICING_CONFIG.TRIAL_DAYS,
    color: 'from-blue-500 to-blue-600',
    features: [
      { name: '200 fatura/muaj skanim OCR', included: true },
      { name: 'Eksport Excel i plotë', included: true },
      { name: '5 përdorues', included: true },
      { name: 'Ruajtje 2 vjet historik', included: true },
      { name: 'Email & chat suport', included: true },
      { name: 'Raporte bazike', included: true },
    ],
  },
  accountant: {
    id: 'accountant',
    name: 'Kontabilist',
    subtitle: 'Për kontabilistët',
    description: 'Për kontabilistë që menaxhojnë shumë biznese',
    monthlyPrice: PRICING_CONFIG.UNIFIED_PRICE_MONTHLY,
    yearlyPrice: PRICING_CONFIG.UNIFIED_PRICE_YEARLY,
    trialDays: PRICING_CONFIG.TRIAL_DAYS,
    color: 'from-violet-500 to-violet-600',
    features: [
      { name: 'Deri në 10 biznese', included: true },
      { name: '500 fatura/muaj total', included: true },
      { name: 'Dashboard multi-biznes', included: true },
      { name: 'Eksport Excel për secilin biznes', included: true },
      { name: 'Notifikime automatike', included: true },
      { name: 'Raporte të avancuara', included: true },
    ],
  },
  kontabilist_pro: {
    id: 'kontabilist_pro',
    name: 'Kontabilist PRO',
    subtitle: 'Për zyra kontabiliteti',
    description: 'Për zyra profesionale me staf dhe API',
    monthlyPrice: PRICING_CONFIG.UNIFIED_PRICE_MONTHLY,
    yearlyPrice: PRICING_CONFIG.UNIFIED_PRICE_YEARLY,
    trialDays: PRICING_CONFIG.TRIAL_DAYS,
    color: 'from-purple-500 to-purple-600',
    popular: true,
    features: [
      { name: 'Biznese pa limit', included: true },
      { name: 'Fatura pa limit', included: true },
      { name: 'Menaxhim stafi', included: true },
      { name: 'API akses', included: true },
      { name: 'White-label raporte', included: true },
      { name: 'Prioritet suport 24/7', included: true },
    ],
  },
};

// Helper to get plan by ID
export const getPlanById = (planId) => {
  const normalizedId = planId?.toLowerCase().replace('biznes', 'business').replace('kontabilist', 'accountant');
  return PLANS[normalizedId] || PLANS.business;
};

// Get display price
export const getDisplayPrice = (isYearly = false) => {
  const price = isYearly ? PRICING_CONFIG.UNIFIED_PRICE_YEARLY : PRICING_CONFIG.UNIFIED_PRICE_MONTHLY;
  return `${price}${PRICING_CONFIG.CURRENCY}`;
};

// Get monthly equivalent for yearly
export const getMonthlyEquivalent = () => {
  return Math.round(PRICING_CONFIG.UNIFIED_PRICE_YEARLY / 12);
};

// Get yearly savings
export const getYearlySavings = () => {
  return (PRICING_CONFIG.UNIFIED_PRICE_MONTHLY * 12) - PRICING_CONFIG.UNIFIED_PRICE_YEARLY;
};

export default PRICING_CONFIG;
