import React, { useState, useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, CardFooter } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { useToast } from '@/hooks/use-toast';
import { Toaster } from '@/components/ui/toaster';
import { useAuth } from '@/context/AuthContext';
import { 
  Loader2, Mail, Lock, User, Building2, CheckCircle2, 
  XCircle, AlertTriangle, ArrowRight, Eye, EyeOff, Sparkles
} from 'lucide-react';
import axios from 'axios';

const API = process.env.REACT_APP_BACKEND_URL;

/**
 * InvitePage - Handle business invites from accountants
 * 
 * States:
 * 1. Loading - Resolving invite token
 * 2. Invalid/Expired - Show error
 * 3. Register - New user needs to register
 * 4. Login - Existing user needs to login
 * 5. Accept - Logged in user accepts invite
 * 6. Success - Invite accepted
 */
export default function InvitePage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { toast } = useToast();
  const { user: authUser, isAuthenticated, login } = useAuth();
  
  const token = searchParams.get('token');
  
  // States
  const [loading, setLoading] = useState(true);
  const [inviteData, setInviteData] = useState(null);
  const [error, setError] = useState(null);
  const [step, setStep] = useState('loading'); // loading, error, register, login, accept, success
  
  // Form states
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [businessName, setBusinessName] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  
  // Resolve invite on mount
  useEffect(() => {
    if (!token) {
      setError('Link i pavlefshëm - mungon token-i');
      setStep('error');
      setLoading(false);
      return;
    }
    
    resolveInvite();
  }, [token]);
  
  // Check auth state when invite data is loaded
  useEffect(() => {
    if (!inviteData || !inviteData.valid) return;
    
    if (isAuthenticated && authUser) {
      // User is logged in - check if email matches
      if (authUser.email === inviteData.business_email) {
        setStep('accept');
      } else {
        setError(`Ju jeni të hyrë si ${authUser.email}, por ftesa është për ${inviteData.business_email}`);
        setStep('error');
      }
    } else if (inviteData.user_exists) {
      // User exists but not logged in
      setStep('login');
      setEmail(inviteData.business_email);
    } else {
      // New user - needs to register
      setStep('register');
      setEmail(inviteData.business_email);
    }
  }, [inviteData, isAuthenticated, authUser]);
  
  const resolveInvite = async () => {
    try {
      const response = await axios.get(`${API}/api/invites/resolve`, {
        params: { token }
      });
      
      const data = response.data;
      setInviteData(data);
      
      if (!data.valid) {
        setError(data.error || 'Ftesa nuk është e vlefshme');
        setStep('error');
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'Gabim në verifikimin e ftesës');
      setStep('error');
    } finally {
      setLoading(false);
    }
  };
  
  const handleRegisterAndAccept = async (e) => {
    e.preventDefault();
    
    if (!name.trim()) {
      toast({ title: 'Gabim', description: 'Ju lutem shkruani emrin', variant: 'destructive' });
      return;
    }
    if (!password || password.length < 8) {
      toast({ title: 'Gabim', description: 'Fjalëkalimi duhet të ketë të paktën 8 karaktere', variant: 'destructive' });
      return;
    }
    
    setSubmitting(true);
    
    try {
      const response = await axios.post(`${API}/api/invites/accept`, {
        token,
        name: name.trim(),
        password,
        business_name: businessName.trim() || null
      });
      
      if (response.data.ok) {
        // Save token for auto-login
        if (response.data.access_token) {
          localStorage.setItem('finwise_token', response.data.access_token);
        }
        
        setStep('success');
        toast({
          title: '✅ Sukses!',
          description: 'Ftesa u pranua dhe llogaria u krijua me sukses.',
        });
        
        // Redirect to dashboard after delay
        setTimeout(() => {
          navigate('/dashboard');
        }, 2000);
      }
    } catch (err) {
      toast({
        title: '❌ Gabim',
        description: err.response?.data?.detail || 'Gabim në pranimin e ftesës',
        variant: 'destructive',
      });
    } finally {
      setSubmitting(false);
    }
  };
  
  const handleLoginAndAccept = async (e) => {
    e.preventDefault();
    
    if (!password) {
      toast({ title: 'Gabim', description: 'Ju lutem shkruani fjalëkalimin', variant: 'destructive' });
      return;
    }
    
    setSubmitting(true);
    
    try {
      // First login
      const loginResult = await login(inviteData.business_email, password);
      
      if (!loginResult.success) {
        toast({
          title: '❌ Gabim',
          description: loginResult.error || 'Email ose fjalëkalim i gabuar',
          variant: 'destructive',
        });
        setSubmitting(false);
        return;
      }
      
      // Then accept invite
      const response = await axios.post(`${API}/api/invites/accept`, {
        token
      });
      
      if (response.data.ok) {
        setStep('success');
        toast({
          title: '✅ Sukses!',
          description: 'Ftesa u pranua me sukses.',
        });
        
        setTimeout(() => {
          navigate('/dashboard');
        }, 2000);
      }
    } catch (err) {
      toast({
        title: '❌ Gabim',
        description: err.response?.data?.detail || 'Gabim në pranimin e ftesës',
        variant: 'destructive',
      });
    } finally {
      setSubmitting(false);
    }
  };
  
  const handleAcceptOnly = async () => {
    setSubmitting(true);
    
    try {
      const response = await axios.post(`${API}/api/invites/accept`, {
        token
      });
      
      if (response.data.ok) {
        setStep('success');
        toast({
          title: '✅ Sukses!',
          description: 'Ftesa u pranua me sukses.',
        });
        
        setTimeout(() => {
          navigate('/dashboard');
        }, 2000);
      }
    } catch (err) {
      toast({
        title: '❌ Gabim',
        description: err.response?.data?.detail || 'Gabim në pranimin e ftesës',
        variant: 'destructive',
      });
    } finally {
      setSubmitting(false);
    }
  };
  
  // Loading state
  if (loading || step === 'loading') {
    return (
      <div className="min-h-screen bg-gradient-to-br from-emerald-50 via-white to-teal-50 flex items-center justify-center p-4">
        <div className="text-center">
          <Loader2 className="h-12 w-12 animate-spin text-emerald-600 mx-auto mb-4" />
          <p className="text-gray-600">Duke verifikuar ftesën...</p>
        </div>
      </div>
    );
  }
  
  // Error state
  if (step === 'error') {
    return (
      <div className="min-h-screen bg-gradient-to-br from-red-50 via-white to-orange-50 flex items-center justify-center p-4">
        <Toaster />
        <Card className="w-full max-w-md shadow-xl">
          <CardHeader className="text-center">
            <div className="w-16 h-16 bg-red-100 rounded-full flex items-center justify-center mx-auto mb-4">
              <XCircle className="h-8 w-8 text-red-600" />
            </div>
            <CardTitle className="text-red-700">Ftesa nuk është e vlefshme</CardTitle>
            <CardDescription>{error}</CardDescription>
          </CardHeader>
          <CardContent className="text-center">
            <Button variant="outline" onClick={() => navigate('/login')}>
              Shko te Hyrja
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }
  
  // Success state
  if (step === 'success') {
    return (
      <div className="min-h-screen bg-gradient-to-br from-emerald-50 via-white to-teal-50 flex items-center justify-center p-4">
        <Toaster />
        <Card className="w-full max-w-md shadow-xl">
          <CardHeader className="text-center">
            <div className="w-16 h-16 bg-emerald-100 rounded-full flex items-center justify-center mx-auto mb-4">
              <CheckCircle2 className="h-8 w-8 text-emerald-600" />
            </div>
            <CardTitle className="text-emerald-700">Ftesa u pranua!</CardTitle>
            <CardDescription>
              Tani jeni të lidhur me kontabilistin tuaj. Duke ju ridrejtuar...
            </CardDescription>
          </CardHeader>
          <CardContent className="text-center">
            <Loader2 className="h-6 w-6 animate-spin text-emerald-600 mx-auto" />
          </CardContent>
        </Card>
      </div>
    );
  }
  
  return (
    <div className="min-h-screen bg-gradient-to-br from-emerald-50 via-white to-teal-50 flex items-center justify-center p-4">
      <Toaster />
      
      <div className="w-full max-w-md">
        {/* Logo */}
        <div className="text-center mb-6">
          <div className="inline-flex items-center gap-2 mb-2">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-500 to-teal-600 flex items-center justify-center">
              <Sparkles className="h-5 w-5 text-white" />
            </div>
            <span className="text-xl font-bold bg-gradient-to-r from-emerald-600 to-teal-600 bg-clip-text text-transparent">
              FinWise
            </span>
          </div>
        </div>
        
        <Card className="shadow-xl border-0">
          <CardHeader className="text-center pb-2">
            <Badge className="w-fit mx-auto mb-3 bg-violet-100 text-violet-700 border-violet-200">
              <Mail className="w-3 h-3 mr-1" />
              Ftesë nga Kontabilisti
            </Badge>
            <CardTitle>
              {step === 'register' ? 'Krijo llogari dhe lidhu' : 
               step === 'login' ? 'Hyr dhe prano ftesën' : 
               'Prano ftesën'}
            </CardTitle>
            <CardDescription>
              <strong>{inviteData?.accountant_name || 'Kontabilisti'}</strong> ju fton të lidheni me zyrën e tyre.
            </CardDescription>
          </CardHeader>
          
          <CardContent className="pt-4">
            {/* Invite info */}
            <div className="bg-gray-50 rounded-lg p-4 mb-6">
              <div className="flex items-center gap-3 mb-2">
                <Building2 className="h-5 w-5 text-gray-500" />
                <span className="text-sm font-medium">{inviteData?.firm_name || 'Zyra e Kontabilistit'}</span>
              </div>
              <div className="flex items-center gap-3">
                <Mail className="h-5 w-5 text-gray-500" />
                <span className="text-sm text-gray-600">{inviteData?.business_email}</span>
              </div>
            </div>
            
            {/* Register form */}
            {step === 'register' && (
              <form onSubmit={handleRegisterAndAccept} className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="name">Emri i plotë</Label>
                  <div className="relative">
                    <User className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                    <Input
                      id="name"
                      placeholder="Emri Mbiemri"
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      className="pl-10"
                      disabled={submitting}
                      data-testid="invite-name"
                    />
                  </div>
                </div>
                
                <div className="space-y-2">
                  <Label htmlFor="business">Emri i biznesit (opsional)</Label>
                  <div className="relative">
                    <Building2 className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                    <Input
                      id="business"
                      placeholder="Biznesi juaj SH.P.K."
                      value={businessName}
                      onChange={(e) => setBusinessName(e.target.value)}
                      className="pl-10"
                      disabled={submitting}
                      data-testid="invite-business-name"
                    />
                  </div>
                </div>
                
                <div className="space-y-2">
                  <Label htmlFor="password">Fjalëkalimi</Label>
                  <div className="relative">
                    <Lock className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                    <Input
                      id="password"
                      type={showPassword ? 'text' : 'password'}
                      placeholder="••••••••"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      className="pl-10 pr-10"
                      disabled={submitting}
                      data-testid="invite-password"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400"
                    >
                      {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                  <p className="text-xs text-gray-500">Minimum 8 karaktere</p>
                </div>
                
                <Button
                  type="submit"
                  className="w-full bg-gradient-to-r from-emerald-500 to-teal-600"
                  disabled={submitting}
                  data-testid="invite-submit"
                >
                  {submitting ? (
                    <Loader2 className="h-4 w-4 animate-spin mr-2" />
                  ) : (
                    <ArrowRight className="h-4 w-4 mr-2" />
                  )}
                  Regjistrohu dhe Prano
                </Button>
              </form>
            )}
            
            {/* Login form */}
            {step === 'login' && (
              <form onSubmit={handleLoginAndAccept} className="space-y-4">
                <Alert className="border-blue-200 bg-blue-50">
                  <AlertTriangle className="h-4 w-4 text-blue-600" />
                  <AlertDescription className="text-blue-700">
                    Ka tashmë një llogari me këtë email. Hyni për të pranuar ftesën.
                  </AlertDescription>
                </Alert>
                
                <div className="space-y-2">
                  <Label htmlFor="email">Email</Label>
                  <div className="relative">
                    <Mail className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                    <Input
                      id="email"
                      type="email"
                      value={email}
                      disabled
                      className="pl-10 bg-gray-50"
                    />
                  </div>
                </div>
                
                <div className="space-y-2">
                  <Label htmlFor="password">Fjalëkalimi</Label>
                  <div className="relative">
                    <Lock className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                    <Input
                      id="password"
                      type={showPassword ? 'text' : 'password'}
                      placeholder="••••••••"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      className="pl-10 pr-10"
                      disabled={submitting}
                      data-testid="invite-password"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400"
                    >
                      {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                </div>
                
                <Button
                  type="submit"
                  className="w-full bg-gradient-to-r from-emerald-500 to-teal-600"
                  disabled={submitting}
                  data-testid="invite-submit"
                >
                  {submitting ? (
                    <Loader2 className="h-4 w-4 animate-spin mr-2" />
                  ) : (
                    <ArrowRight className="h-4 w-4 mr-2" />
                  )}
                  Hyr dhe Prano
                </Button>
              </form>
            )}
            
            {/* Accept only (already logged in) */}
            {step === 'accept' && (
              <div className="space-y-4">
                <Alert className="border-emerald-200 bg-emerald-50">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  <AlertDescription className="text-emerald-700">
                    Jeni të hyrë si <strong>{authUser?.email}</strong>. Klikoni për të pranuar ftesën.
                  </AlertDescription>
                </Alert>
                
                <Button
                  onClick={handleAcceptOnly}
                  className="w-full bg-gradient-to-r from-emerald-500 to-teal-600"
                  disabled={submitting}
                  data-testid="invite-accept"
                >
                  {submitting ? (
                    <Loader2 className="h-4 w-4 animate-spin mr-2" />
                  ) : (
                    <CheckCircle2 className="h-4 w-4 mr-2" />
                  )}
                  Prano Ftesën
                </Button>
              </div>
            )}
          </CardContent>
          
          <CardFooter className="text-center text-sm text-gray-500 pt-0">
            <p className="w-full">
              Duke pranuar ftesën, kontabilisti do të mund të shohë dhe menaxhojë faturat e biznesit tuaj.
            </p>
          </CardFooter>
        </Card>
      </div>
    </div>
  );
}
