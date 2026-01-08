import React, { useState, useEffect } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { useToast } from '@/hooks/use-toast';
import { Toaster } from '@/components/ui/toaster';
import { Users, CheckCircle2, Loader2, AlertCircle, Building2 } from 'lucide-react';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const InvitePage = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { toast } = useToast();
  
  const token = searchParams.get('token');
  
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState(null);
  const [name, setName] = useState('');
  const [resultData, setResultData] = useState(null);

  useEffect(() => {
    if (!token) {
      setError('Link i pavlefshëm. Mungon token-i i ftesës.');
    }
  }, [token]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (!name.trim()) {
      toast({
        title: "Gabim",
        description: "Ju lutem shkruani emrin tuaj",
        variant: "destructive",
      });
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const response = await axios.post(`${API}/firm/invites/accept`, {
        token: token,
        name: name.trim(),
      });

      setSuccess(true);
      setResultData(response.data);
      
      toast({
        title: "✅ Sukses!",
        description: response.data.message || "U regjistruat me sukses",
      });

      // Redirect after 2 seconds
      setTimeout(() => {
        navigate(`/dashboard?user=${response.data.user_id}`);
      }, 2000);

    } catch (err) {
      const errorMessage = err.response?.data?.detail || 'Ndodhi një gabim. Provoni përsëri.';
      setError(errorMessage);
      toast({
        title: "Gabim",
        description: errorMessage,
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  if (!token) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-purple-50 to-indigo-100 flex items-center justify-center p-4">
        <Card className="w-full max-w-md">
          <CardHeader className="text-center">
            <div className="mx-auto w-12 h-12 rounded-full bg-red-100 flex items-center justify-center mb-4">
              <AlertCircle className="w-6 h-6 text-red-600" />
            </div>
            <CardTitle className="text-xl text-red-700">Link i Pavlefshëm</CardTitle>
            <CardDescription>
              Ky link ftese nuk është i vlefshëm ose ka skaduar.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button 
              className="w-full" 
              variant="outline"
              onClick={() => navigate('/')}
            >
              Kthehu në Faqen Kryesore
            </Button>
          </CardContent>
        </Card>
        <Toaster />
      </div>
    );
  }

  if (success && resultData) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-purple-50 to-indigo-100 flex items-center justify-center p-4">
        <Card className="w-full max-w-md">
          <CardHeader className="text-center">
            <div className="mx-auto w-12 h-12 rounded-full bg-emerald-100 flex items-center justify-center mb-4">
              <CheckCircle2 className="w-6 h-6 text-emerald-600" />
            </div>
            <CardTitle className="text-xl text-emerald-700">Regjistrimi u Kompletua!</CardTitle>
            <CardDescription>
              Mirësevini në ekipin e &ldquo;{resultData.firm_name || 'zyrës'}&rdquo;
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="bg-emerald-50 rounded-lg p-4 space-y-2">
              <div className="flex items-center gap-2 text-sm">
                <span className="text-slate-500">Emri:</span>
                <span className="font-medium">{resultData.name}</span>
              </div>
              <div className="flex items-center gap-2 text-sm">
                <span className="text-slate-500">Email:</span>
                <span className="font-medium">{resultData.email}</span>
              </div>
              <div className="flex items-center gap-2 text-sm">
                <span className="text-slate-500">Roli:</span>
                <span className="font-medium">Staf (STAFF)</span>
              </div>
            </div>
            <p className="text-sm text-center text-muted-foreground">
              Po ju ridrejtojmë te dashboard-i...
            </p>
            <div className="flex justify-center">
              <Loader2 className="w-5 h-5 animate-spin text-purple-500" />
            </div>
          </CardContent>
        </Card>
        <Toaster />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-purple-50 to-indigo-100 flex items-center justify-center p-4">
      <Card className="w-full max-w-md">
        <CardHeader className="text-center">
          <div className="mx-auto w-12 h-12 rounded-full bg-purple-100 flex items-center justify-center mb-4">
            <Users className="w-6 h-6 text-purple-600" />
          </div>
          <CardTitle className="text-xl">Regjistrohu si Staf</CardTitle>
          <CardDescription>
            Ju jeni ftuar të bashkoheni si staf në një zyrë kontabiliteti.
            <br />
            Plotësoni të dhënat tuaja për të vazhduar.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="name">Emri i Plotë *</Label>
              <Input
                id="name"
                type="text"
                placeholder="p.sh. Arta Berisha"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                minLength={2}
                disabled={loading}
              />
            </div>

            {error && (
              <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-700 flex items-start gap-2">
                <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <Button 
              type="submit" 
              className="w-full bg-purple-600 hover:bg-purple-700"
              disabled={loading || !name.trim()}
            >
              {loading ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  Duke u regjistruar...
                </>
              ) : (
                <>
                  <CheckCircle2 className="w-4 h-4 mr-2" />
                  Prano Ftesën
                </>
              )}
            </Button>

            <p className="text-xs text-center text-muted-foreground mt-4">
              Duke pranuar ftesën, ju bëheni pjesë e zyrës dhe mund të filloni
              punën menjëherë. Nuk kërkohet pagesë - llogaria juaj mbulohet nga 
              plani i zyrës.
            </p>
          </form>
        </CardContent>
      </Card>
      <Toaster />
    </div>
  );
};

export default InvitePage;
