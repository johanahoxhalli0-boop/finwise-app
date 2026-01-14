import React, { useState, useEffect } from 'react';
import { useNavigate, useSearchParams, Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, CardFooter } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { useToast } from '@/hooks/use-toast';
import { Toaster } from '@/components/ui/toaster';
import { useAuth } from '@/context/AuthContext';
import { 
  Mail, Lock, User, Building2, Briefcase, ArrowRight, 
  Loader2, Eye, EyeOff, Sparkles, Shield
} from 'lucide-react';

/**
 * LoginPage - Real authentication page
 * 
 * Behavior:
 * - /login → Real login form (DEFAULT)
 * - /login?demo=true → Demo mode entry
 */
export default function LoginPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { toast } = useToast();
  const { login, register, isDemo, isAuthenticated, loading: authLoading } = useAuth();
  
  // Check if demo mode
  const isDemoMode = searchParams.get('demo') === 'true';
  
  // Form state
  const [tab, setTab] = useState('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [name, setName] = useState('');
  const [role, setRole] = useState('business');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  
  // If already authenticated and not demo, redirect to dashboard
  useEffect(() => {
    if (!authLoading && isAuthenticated && !isDemoMode) {
      navigate('/dashboard');
    }
  }, [isAuthenticated, authLoading, isDemoMode, navigate]);
  
  // Demo mode entry
  useEffect(() => {
    if (isDemoMode && !authLoading) {
      // If demo mode, redirect to dashboard with demo param
      const userType = searchParams.get('user') || 'business';
      navigate(`/dashboard?demo=true&user=${userType}`);
    }
  }, [isDemoMode, authLoading, searchParams, navigate]);
  
  const handleLogin = async (e) => {
    e.preventDefault();
    
    if (!email || !password) {
      toast({
        title: "Gabim",
        description: "Ju lutem plotësoni të gjitha fushat.",
        variant: "destructive",
      });
      return;
    }
    
    setLoading(true);
    
    const result = await login(email, password);
    
    if (result.success) {
      toast({
        title: "✅ Mirësevini!",
        description: `Hyri si ${result.user.email}`,
      });
      navigate('/dashboard');
    } else {
      toast({
        title: "❌ Gabim",
        description: result.error,
        variant: "destructive",
      });
    }
    
    setLoading(false);
  };
  
  const handleRegister = async (e) => {
    e.preventDefault();
    
    if (!email || !password || !name) {
      toast({
        title: "Gabim",
        description: "Ju lutem plotësoni të gjitha fushat.",
        variant: "destructive",
      });
      return;
    }
    
    if (password !== confirmPassword) {
      toast({
        title: "Gabim",
        description: "Fjalëkalimet nuk përputhen.",
        variant: "destructive",
      });
      return;
    }
    
    if (password.length < 6) {
      toast({
        title: "Gabim",
        description: "Fjalëkalimi duhet të ketë të paktën 6 karaktere.",
        variant: "destructive",
      });
      return;
    }
    
    setLoading(true);
    
    const result = await register({
      email,
      password,
      name,
      role,
    });
    
    if (result.success) {
      toast({
        title: "✅ U regjistrua me sukses!",
        description: "Tani mund të hyni në llogarinë tuaj.",
      });
      navigate('/dashboard');
    } else {
      toast({
        title: "❌ Gabim",
        description: result.error,
        variant: "destructive",
      });
    }
    
    setLoading(false);
  };
  
  const handleDemoEntry = (userType) => {
    navigate(`/dashboard?demo=true&user=${userType}`);
  };
  
  // Show loading while checking auth
  if (authLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-emerald-50 via-white to-teal-50">
        <Loader2 className="h-8 w-8 animate-spin text-emerald-600" />
      </div>
    );
  }
  
  return (
    <div className="min-h-screen bg-gradient-to-br from-emerald-50 via-white to-teal-50 flex items-center justify-center p-4">
      <Toaster />
      
      <div className="w-full max-w-md">
        {/* Logo */}
        <div className="text-center mb-8">
          <Link to="/" className="inline-flex items-center gap-2">
            <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-emerald-500 to-teal-600 flex items-center justify-center">
              <Sparkles className="h-6 w-6 text-white" />
            </div>
            <span className="text-2xl font-bold bg-gradient-to-r from-emerald-600 to-teal-600 bg-clip-text text-transparent">
              FinWise
            </span>
          </Link>
          <p className="mt-2 text-gray-600">Menaxhimi i faturave i thjeshtë</p>
        </div>
        
        <Card className="shadow-xl border-0">
          <CardHeader className="space-y-1 pb-4">
            <CardTitle className="text-2xl text-center">
              {tab === 'login' ? 'Hyni në llogari' : 'Krijo llogari'}
            </CardTitle>
            <CardDescription className="text-center">
              {tab === 'login' 
                ? 'Shkruani email dhe fjalëkalimin tuaj' 
                : 'Plotësoni të dhënat për të krijuar llogari'}
            </CardDescription>
          </CardHeader>
          
          <CardContent>
            <Tabs value={tab} onValueChange={setTab} className="w-full">
              <TabsList className="grid w-full grid-cols-2 mb-6">
                <TabsTrigger value="login" data-testid="login-tab">Hyrje</TabsTrigger>
                <TabsTrigger value="register" data-testid="register-tab">Regjistrim</TabsTrigger>
              </TabsList>
              
              {/* Login Tab */}
              <TabsContent value="login">
                <form onSubmit={handleLogin} className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="email">Email</Label>
                    <div className="relative">
                      <Mail className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                      <Input
                        id="email"
                        type="email"
                        placeholder="email@shembull.com"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        className="pl-10"
                        data-testid="login-email"
                        disabled={loading}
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
                        data-testid="login-password"
                        disabled={loading}
                      />
                      <button
                        type="button"
                        onClick={() => setShowPassword(!showPassword)}
                        className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
                      >
                        {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                      </button>
                    </div>
                  </div>
                  
                  <Button 
                    type="submit" 
                    className="w-full bg-gradient-to-r from-emerald-500 to-teal-600 hover:from-emerald-600 hover:to-teal-700"
                    disabled={loading}
                    data-testid="login-submit"
                  >
                    {loading ? (
                      <Loader2 className="h-4 w-4 animate-spin mr-2" />
                    ) : (
                      <ArrowRight className="h-4 w-4 mr-2" />
                    )}
                    Hyr
                  </Button>
                </form>
              </TabsContent>
              
              {/* Register Tab */}
              <TabsContent value="register">
                <form onSubmit={handleRegister} className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="reg-name">Emri i plotë</Label>
                    <div className="relative">
                      <User className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                      <Input
                        id="reg-name"
                        type="text"
                        placeholder="Emri Mbiemri"
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        className="pl-10"
                        data-testid="register-name"
                        disabled={loading}
                      />
                    </div>
                  </div>
                  
                  <div className="space-y-2">
                    <Label htmlFor="reg-email">Email</Label>
                    <div className="relative">
                      <Mail className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                      <Input
                        id="reg-email"
                        type="email"
                        placeholder="email@shembull.com"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        className="pl-10"
                        data-testid="register-email"
                        disabled={loading}
                      />
                    </div>
                  </div>
                  
                  <div className="space-y-2">
                    <Label htmlFor="reg-role">Lloji i llogarisë</Label>
                    <Select value={role} onValueChange={setRole} disabled={loading}>
                      <SelectTrigger data-testid="register-role">
                        <SelectValue placeholder="Zgjidhni llojin" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="business">
                          <div className="flex items-center gap-2">
                            <Building2 className="h-4 w-4" />
                            Biznes
                          </div>
                        </SelectItem>
                        <SelectItem value="accountant">
                          <div className="flex items-center gap-2">
                            <Briefcase className="h-4 w-4" />
                            Kontabilist
                          </div>
                        </SelectItem>
                        <SelectItem value="kontabilist_pro">
                          <div className="flex items-center gap-2">
                            <Shield className="h-4 w-4" />
                            Kontabilist PRO
                          </div>
                        </SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  
                  <div className="space-y-2">
                    <Label htmlFor="reg-password">Fjalëkalimi</Label>
                    <div className="relative">
                      <Lock className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                      <Input
                        id="reg-password"
                        type={showPassword ? 'text' : 'password'}
                        placeholder="••••••••"
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        className="pl-10"
                        data-testid="register-password"
                        disabled={loading}
                      />
                    </div>
                  </div>
                  
                  <div className="space-y-2">
                    <Label htmlFor="reg-confirm">Konfirmo fjalëkalimin</Label>
                    <div className="relative">
                      <Lock className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                      <Input
                        id="reg-confirm"
                        type={showPassword ? 'text' : 'password'}
                        placeholder="••••••••"
                        value={confirmPassword}
                        onChange={(e) => setConfirmPassword(e.target.value)}
                        className="pl-10"
                        data-testid="register-confirm-password"
                        disabled={loading}
                      />
                    </div>
                  </div>
                  
                  <Button 
                    type="submit" 
                    className="w-full bg-gradient-to-r from-emerald-500 to-teal-600 hover:from-emerald-600 hover:to-teal-700"
                    disabled={loading}
                    data-testid="register-submit"
                  >
                    {loading ? (
                      <Loader2 className="h-4 w-4 animate-spin mr-2" />
                    ) : (
                      <ArrowRight className="h-4 w-4 mr-2" />
                    )}
                    Regjistrohu
                  </Button>
                </form>
              </TabsContent>
            </Tabs>
          </CardContent>
          
          <CardFooter className="flex flex-col gap-4 border-t pt-6">
            <div className="relative w-full">
              <div className="absolute inset-0 flex items-center">
                <span className="w-full border-t" />
              </div>
              <div className="relative flex justify-center text-xs uppercase">
                <span className="bg-white px-2 text-gray-500">ose</span>
              </div>
            </div>
            
            {/* Demo Entry */}
            <div className="w-full">
              <p className="text-sm text-center text-gray-500 mb-3">
                Provoni aplikacionin pa llogari
              </p>
              <div className="grid grid-cols-2 gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => handleDemoEntry('business')}
                  data-testid="demo-business"
                >
                  <Building2 className="h-4 w-4 mr-1" />
                  Demo Biznes
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => handleDemoEntry('accountant')}
                  data-testid="demo-accountant"
                >
                  <Briefcase className="h-4 w-4 mr-1" />
                  Demo Kontabilist
                </Button>
              </div>
            </div>
          </CardFooter>
        </Card>
        
        {/* Back to home */}
        <p className="text-center text-sm text-gray-500 mt-6">
          <Link to="/" className="hover:text-emerald-600">
            ← Kthehu në faqen kryesore
          </Link>
        </p>
      </div>
    </div>
  );
}
