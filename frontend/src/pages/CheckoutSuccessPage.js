import React, { useEffect, useState } from 'react';
import { Link, useSearchParams, useNavigate } from 'react-router-dom';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Receipt, CheckCircle2, Loader2, Sparkles, ArrowRight, Home } from 'lucide-react';
import { useTrialContext, getPlanDisplayName } from '@/context/TrialContext';
import { useAuth } from '@/context/AuthContext';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const CheckoutSuccessPage = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const sessionId = searchParams.get('session_id');
  const { fetchTrialStatus } = useTrialContext();
  const { user: authUser, getUserId, isDemo } = useAuth();
  
  // Get user ID from auth context or demo params
  const userId = getUserId() || 
    (searchParams.get('user') === 'accountant' ? 'accountant-user-001' : 
     searchParams.get('user') === 'kontabilist_pro' ? 'kontabilist-pro-001' : 
     searchParams.get('user') || 'demo-user-123');
  
  const [loading, setLoading] = useState(true);
  const [sessionData, setSessionData] = useState(null);
  const [error, setError] = useState(null);
  const [syncStatus, setSyncStatus] = useState('pending');

  useEffect(() => {
    const verifyAndSyncSession = async () => {
      if (!sessionId) {
        setError('Sesioni i pagesës nuk u gjet.');
        setLoading(false);
        return;
      }

      try {
        // Step 1: Verify session with Stripe
        setSyncStatus('verifying');
        const response = await axios.get(`${API}/stripe/session/${sessionId}`);
        setSessionData(response.data);
        
        // Step 2: If payment was successful, sync subscription
        if (response.data.payment_status === 'paid') {
          setSyncStatus('syncing');
          
          // Try to sync subscription from Stripe
          try {
            await axios.post(`${API}/stripe/sync-subscription/${DEMO_USER_ID}`);
            console.log('Subscription synced successfully');
          } catch (syncErr) {
            console.log('Sync via API failed, webhook should handle it:', syncErr);
          }
        }
        
        // Step 3: Refresh trial status to get updated subscription
        setSyncStatus('refreshing');
        await fetchTrialStatus();
        
        setSyncStatus('complete');
        
      } catch (err) {
        console.error('Error verifying session:', err);
        setError('Gabim në verifikimin e pagesës. Ju lutem kontaktoni suportin.');
      } finally {
        setLoading(false);
      }
    };

    verifyAndSyncSession();
  }, [sessionId, fetchTrialStatus]);

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-b from-background to-muted/30 flex items-center justify-center">
        <div className="text-center">
          <Loader2 className="w-12 h-12 animate-spin text-emerald-500 mx-auto mb-4" />
          <p className="text-lg font-medium">
            {syncStatus === 'verifying' && 'Duke verifikuar pagesën...'}
            {syncStatus === 'syncing' && 'Duke aktivizuar planin...'}
            {syncStatus === 'refreshing' && 'Duke përfunduar...'}
            {syncStatus === 'pending' && 'Duke u ngarkuar...'}
          </p>
          <p className="text-sm text-muted-foreground mt-1">Ju lutem prisni</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen bg-gradient-to-b from-background to-muted/30">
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

        <div className="max-w-md mx-auto px-4 py-20">
          <Card className="text-center">
            <CardContent className="pt-8 pb-6">
              <div className="w-16 h-16 rounded-full bg-red-100 flex items-center justify-center mx-auto mb-4">
                <span className="text-3xl">⚠️</span>
              </div>
              <h2 className="text-xl font-bold mb-2">Gabim</h2>
              <p className="text-muted-foreground mb-6">{error}</p>
              <Button onClick={() => navigate('/pricing')}>
                Kthehu te Çmimet
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
    );
  }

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
        <Card className="text-center" data-testid="success-card">
          <CardHeader className="pb-4">
            {/* Success Animation */}
            <div className="relative mx-auto mb-4">
              <div className="w-20 h-20 rounded-full bg-gradient-to-br from-emerald-400 to-emerald-600 flex items-center justify-center animate-bounce-slow">
                <CheckCircle2 className="w-10 h-10 text-white" />
              </div>
              <div className="absolute -top-1 -right-1">
                <Sparkles className="w-6 h-6 text-amber-500" />
              </div>
            </div>
            
            <CardTitle className="text-2xl text-emerald-600">
              Plani u aktivizua me sukses!
            </CardTitle>
            <CardDescription className="text-base mt-2">
              Faleminderit për besimin tuaj. Tani keni akses të plotë në të gjitha funksionet.
            </CardDescription>
          </CardHeader>
          
          <CardContent className="space-y-6">
            {/* Plan Details */}
            {sessionData && (
              <div className="bg-emerald-50 dark:bg-emerald-950/30 rounded-xl p-4 text-left">
                <h3 className="font-semibold mb-3 flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-emerald-600" />
                  Detajet e Planit
                </h3>
                <div className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Plani:</span>
                    <span className="font-medium">{getPlanDisplayName(sessionData.plan_id)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Faturimi:</span>
                    <span className="font-medium">
                      {sessionData.billing_cycle === 'yearly' ? 'Vjetor' : 'Mujor'}
                    </span>
                  </div>
                  {sessionData.customer_email && (
                    <div className="flex justify-between">
                      <span className="text-muted-foreground">Email:</span>
                      <span className="font-medium">{sessionData.customer_email}</span>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* What's Next */}
            <div className="text-left">
              <h3 className="font-semibold mb-3">Çfarë mund të bëni tani:</h3>
              <ul className="space-y-2 text-sm text-muted-foreground">
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                  Ngarkoni dhe skanoni fatura me OCR
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                  Eksportoni të dhënat në Excel
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                  Aksesoni raporte të avancuara
                </li>
              </ul>
            </div>

            {/* Action Buttons */}
            <div className="space-y-3 pt-4">
              <Button 
                className="w-full bg-gradient-to-r from-emerald-500 to-emerald-600 hover:from-emerald-600 hover:to-emerald-700"
                size="lg"
                onClick={() => navigate('/dashboard')}
                data-testid="go-to-dashboard-btn"
              >
                Shko te Dashboard
                <ArrowRight className="w-4 h-4 ml-2" />
              </Button>
              
              <Button 
                variant="outline"
                className="w-full"
                onClick={() => navigate('/')}
              >
                <Home className="w-4 h-4 mr-2" />
                Kryefaqja
              </Button>
            </div>

            {/* Support Note */}
            <p className="text-xs text-muted-foreground pt-4">
              Keni pyetje? Na kontaktoni në{' '}
              <a href="mailto:support@finwise.app" className="text-emerald-600 hover:underline">
                support@finwise.app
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

export default CheckoutSuccessPage;
