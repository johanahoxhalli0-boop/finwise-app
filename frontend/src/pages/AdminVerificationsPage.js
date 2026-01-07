import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { useToast } from '@/hooks/use-toast';
import { 
  Shield, 
  CheckCircle2, 
  Clock, 
  Building2, 
  ArrowLeft,
  Loader2,
  User,
  RefreshCw,
  AlertTriangle,
  Calendar
} from 'lucide-react';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// For demo, we use admin-user-001 as the admin
const ADMIN_USER_ID = 'admin-user-001';

const AdminVerificationsPage = () => {
  const navigate = useNavigate();
  const { toast } = useToast();
  const [searchParams] = useSearchParams();
  const highlightBusinessId = searchParams.get('business');
  
  const [loading, setLoading] = useState(true);
  const [verifying, setVerifying] = useState(null);
  const [pendingVerifications, setPendingVerifications] = useState([]);

  const fetchPendingVerifications = useCallback(async () => {
    setLoading(true);
    try {
      const response = await axios.get(`${API}/admin/pending-verifications`, {
        params: { user_id: ADMIN_USER_ID }
      });
      setPendingVerifications(response.data.pending_verifications || []);
    } catch (err) {
      console.error('Error fetching pending verifications:', err);
      if (err.response?.status === 403) {
        toast({
          title: "Akses i ndaluar",
          description: "Vetëm administratorët mund të aksesojnë këtë faqe.",
          variant: "destructive",
        });
      }
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    fetchPendingVerifications();
  }, [fetchPendingVerifications]);

  const handleVerify = async (businessId) => {
    setVerifying(businessId);
    try {
      await axios.post(`${API}/businesses/${businessId}/verify-nipt`, {
        verified_by: ADMIN_USER_ID
      });
      
      toast({
        title: "✅ NIPT u verifikua",
        description: "NIPT-i u verifikua me sukses.",
      });
      
      // Remove from list
      setPendingVerifications(prev => 
        prev.filter(v => v.business_id !== businessId)
      );
    } catch (err) {
      toast({
        title: "Gabim",
        description: err.response?.data?.detail || "Gabim në verifikimin e NIPT-it",
        variant: "destructive",
      });
    } finally {
      setVerifying(null);
    }
  };

  const formatDate = (dateStr) => {
    if (!dateStr) return 'Pa datë';
    const date = new Date(dateStr);
    return date.toLocaleDateString('sq-AL', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-violet-50 via-white to-purple-50">
      {/* Header */}
      <header className="bg-white/80 backdrop-blur-sm border-b sticky top-0 z-10">
        <div className="container mx-auto px-4 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Button 
                variant="ghost" 
                size="icon"
                onClick={() => navigate('/dashboard')}
              >
                <ArrowLeft className="w-5 h-5" />
              </Button>
              <div className="flex items-center gap-2">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500 to-purple-600 flex items-center justify-center">
                  <Shield className="w-5 h-5 text-white" />
                </div>
                <div>
                  <h1 className="text-xl font-bold text-gray-900">Verifikimet NIPT</h1>
                  <p className="text-sm text-muted-foreground">Paneli i Administratorit</p>
                </div>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Badge variant="outline" className="bg-violet-50 text-violet-700 border-violet-200">
                <User className="w-3 h-3 mr-1" />
                Admin
              </Badge>
              <Button 
                variant="outline" 
                size="sm"
                onClick={fetchPendingVerifications}
                disabled={loading}
              >
                <RefreshCw className={`w-4 h-4 mr-1 ${loading ? 'animate-spin' : ''}`} />
                Rifresko
              </Button>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="container mx-auto px-4 py-8">
        {/* Stats Card */}
        <Card className="mb-6 border-violet-200 bg-violet-50/50">
          <CardContent className="p-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-12 h-12 rounded-xl bg-violet-100 flex items-center justify-center">
                  <Clock className="w-6 h-6 text-violet-600" />
                </div>
                <div>
                  <p className="text-sm text-muted-foreground">Kërkesa në pritje</p>
                  <p className="text-2xl font-bold text-violet-700">{pendingVerifications.length}</p>
                </div>
              </div>
              {pendingVerifications.length > 0 && (
                <Badge className="bg-amber-100 text-amber-700 border-amber-200">
                  <AlertTriangle className="w-3 h-3 mr-1" />
                  Kërkon vëmendje
                </Badge>
              )}
            </div>
          </CardContent>
        </Card>

        {/* Pending Verifications List */}
        {loading ? (
          <div className="flex items-center justify-center py-16">
            <Loader2 className="w-8 h-8 animate-spin text-violet-600" />
          </div>
        ) : pendingVerifications.length === 0 ? (
          <Card className="text-center py-16">
            <CardContent>
              <CheckCircle2 className="w-16 h-16 mx-auto text-emerald-500 mb-4" />
              <h3 className="text-lg font-semibold mb-2">Asnjë kërkesë në pritje</h3>
              <p className="text-muted-foreground">Të gjitha kërkesat për verifikim janë përpunuar.</p>
            </CardContent>
          </Card>
        ) : (
          <div className="space-y-4">
            {pendingVerifications.map((verification) => {
              const isHighlighted = highlightBusinessId === verification.business_id;
              
              return (
                <Card 
                  key={verification.business_id}
                  className={`transition-all ${
                    isHighlighted 
                      ? 'ring-2 ring-violet-500 bg-violet-50/50' 
                      : 'hover:shadow-md'
                  }`}
                  data-testid={`verification-card-${verification.business_id}`}
                >
                  <CardHeader className="pb-3">
                    <div className="flex items-start justify-between">
                      <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-blue-500 to-blue-600 flex items-center justify-center">
                          <Building2 className="w-5 h-5 text-white" />
                        </div>
                        <div>
                          <CardTitle className="text-lg">{verification.business_name}</CardTitle>
                          <CardDescription className="flex items-center gap-2">
                            <span className="font-mono bg-gray-100 px-2 py-0.5 rounded text-sm">
                              {verification.nipt}
                            </span>
                            <Badge className="bg-amber-100 text-amber-700 border-amber-200">
                              <Clock className="w-3 h-3 mr-1" />
                              Në Pritje
                            </Badge>
                          </CardDescription>
                        </div>
                      </div>
                      <Button
                        onClick={() => handleVerify(verification.business_id)}
                        disabled={verifying === verification.business_id}
                        className="bg-emerald-600 hover:bg-emerald-700"
                        data-testid={`verify-btn-${verification.business_id}`}
                      >
                        {verifying === verification.business_id ? (
                          <Loader2 className="w-4 h-4 animate-spin mr-2" />
                        ) : (
                          <CheckCircle2 className="w-4 h-4 mr-2" />
                        )}
                        Verifiko NIPT
                      </Button>
                    </div>
                  </CardHeader>
                  <CardContent>
                    <div className="grid grid-cols-2 gap-4 text-sm">
                      <div>
                        <p className="text-muted-foreground mb-1">Kërkuar nga</p>
                        <div className="flex items-center gap-2">
                          <User className="w-4 h-4 text-muted-foreground" />
                          <span>{verification.requested_by?.name || verification.requested_by?.email || 'I panjohur'}</span>
                        </div>
                      </div>
                      <div>
                        <p className="text-muted-foreground mb-1">Data e kërkesës</p>
                        <div className="flex items-center gap-2">
                          <Calendar className="w-4 h-4 text-muted-foreground" />
                          <span>{formatDate(verification.requested_at)}</span>
                        </div>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        )}
      </main>
    </div>
  );
};

export default AdminVerificationsPage;
