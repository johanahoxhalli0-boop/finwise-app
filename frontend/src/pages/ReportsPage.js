import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { 
  Receipt, BarChart3, TrendingUp, TrendingDown, ArrowLeft,
  Calendar, Calculator, CheckCircle2, Clock, AlertTriangle, Loader2
} from 'lucide-react';
import { useTrialContext, FEATURES } from '@/context/TrialContext';
import { useFeatureAccess } from '@/components/FeatureGate';
import NotificationBell from '@/components/NotificationBell';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const DEMO_USER_ID = 'demo-user-123';

const ReportsPage = () => {
  const navigate = useNavigate();
  const { hasFullAccess, canAccessFeature } = useTrialContext();
  const { checkAccess, FeatureModal } = useFeatureAccess();
  const [period, setPeriod] = useState('current');
  const [loading, setLoading] = useState(true);
  const [reportData, setReportData] = useState(null);

  // Check access only once on mount
  const hasAccess = canAccessFeature(FEATURES.ADVANCED_REPORTS);
  
  useEffect(() => {
    if (!hasAccess) {
      checkAccess(FEATURES.ADVANCED_REPORTS);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Fetch report data
  useEffect(() => {
    const fetchReports = async () => {
      setLoading(true);
      try {
        const response = await axios.get(`${API}/reports/summary`, {
          params: { user_id: DEMO_USER_ID, period }
        });
        setReportData(response.data);
      } catch (err) {
        console.error('Error fetching reports:', err);
      } finally {
        setLoading(false);
      }
    };
    
    if (hasAccess) {
      fetchReports();
    } else {
      setLoading(false);
    }
  }, [period, hasAccess]);

  // Simple bar chart component
  const BarChart = ({ data }) => {
    if (!data || data.length === 0) return null;
    
    const maxValue = Math.max(...data.map(d => d.total));
    
    return (
      <div className="flex items-end gap-2 h-48">
        {data.map((item, i) => {
          const height = (item.total / maxValue) * 100;
          return (
            <div key={i} className="flex-1 flex flex-col items-center gap-1">
              <div 
                className="w-full bg-emerald-500 rounded-t transition-all hover:bg-emerald-600"
                style={{ height: `${height}%`, minHeight: '4px' }}
                title={`${item.total.toFixed(2)}€`}
              />
              <span className="text-xs text-muted-foreground truncate w-full text-center">
                {item.month.slice(0, 3)}
              </span>
            </div>
          );
        })}
      </div>
    );
  };

  // Status pie chart (simplified)
  const StatusChart = ({ breakdown }) => {
    if (!breakdown) return null;
    
    const total = Object.values(breakdown).reduce((a, b) => a + b, 0);
    const colors = {
      'Aprovuar': 'bg-emerald-500',
      'Në Pritje': 'bg-amber-500',
      'Me Probleme': 'bg-red-500',
    };
    
    return (
      <div className="space-y-3">
        {Object.entries(breakdown).map(([status, count]) => {
          const percentage = total > 0 ? (count / total) * 100 : 0;
          return (
            <div key={status} className="space-y-1">
              <div className="flex justify-between text-sm">
                <span className="flex items-center gap-2">
                  <span className={`w-3 h-3 rounded-full ${colors[status]}`} />
                  {status}
                </span>
                <span className="font-medium">{count} ({percentage.toFixed(0)}%)</span>
              </div>
              <div className="h-2 bg-muted rounded-full overflow-hidden">
                <div 
                  className={`h-full ${colors[status]} transition-all`}
                  style={{ width: `${percentage}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-gradient-to-b from-background to-muted/30">
      {/* Navigation */}
      <nav className="border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60 sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <Link to="/" className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-emerald-500 to-emerald-600 flex items-center justify-center">
                <Receipt className="w-5 h-5 text-white" />
              </div>
              <span className="font-bold text-xl">FinWise</span>
            </Link>
            <div className="flex items-center gap-4">
              <Link to="/" className="text-sm text-muted-foreground hover:text-foreground">
                Kryefaqja
              </Link>
              <Link to="/dashboard" className="text-sm text-muted-foreground hover:text-foreground">
                Dashboard
              </Link>
              <Link to="/reports" className="text-sm font-medium">
                Raporte
              </Link>
              <NotificationBell />
              <Button size="sm" variant="outline">Demo User</Button>
            </div>
          </div>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div className="flex items-center gap-4">
            <Button 
              variant="ghost" 
              size="icon"
              onClick={() => navigate('/dashboard')}
            >
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <div>
              <h1 className="text-3xl font-bold flex items-center gap-2">
                <BarChart3 className="w-8 h-8 text-emerald-600" />
                Raporte të Avancuara
              </h1>
              <p className="text-muted-foreground mt-1">
                Analiza dhe raporte vizuale për performancën e biznesit
              </p>
            </div>
          </div>
          
          {/* Period Filter */}
          <Select value={period} onValueChange={setPeriod}>
            <SelectTrigger className="w-48">
              <Calendar className="w-4 h-4 mr-2" />
              <SelectValue placeholder="Zgjidh periudhën" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="current">Muaji aktual</SelectItem>
              <SelectItem value="last3">3 muajt e fundit</SelectItem>
              <SelectItem value="last6">6 muajt e fundit</SelectItem>
              <SelectItem value="year">Viti aktual</SelectItem>
            </SelectContent>
          </Select>
        </div>

        {/* Info Banner */}
        <div className="mb-6 p-4 bg-blue-50 border border-blue-100 rounded-lg">
          <p className="text-sm text-blue-700">
            <strong>Shënim:</strong> Kjo faqe ofron analiza vizuale. Nuk është eksport dhe nuk dërgohet te kontabilisti.
            Për të dërguar të dhëna te kontabilisti, përdorni "Dërgo te Kontabilisti" në Dashboard.
          </p>
        </div>

        {loading ? (
          <div className="flex items-center justify-center h-64">
            <Loader2 className="w-8 h-8 animate-spin text-emerald-600" />
          </div>
        ) : reportData ? (
          <>
            {/* Summary Cards */}
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
              <Card>
                <CardContent className="p-4">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-lg bg-emerald-100 flex items-center justify-center">
                      <Calculator className="w-5 h-5 text-emerald-600" />
                    </div>
                    <div>
                      <p className="text-2xl font-bold">{reportData.summary.total_amount.toFixed(2)}€</p>
                      <p className="text-xs text-muted-foreground">Totali i Faturave</p>
                    </div>
                  </div>
                </CardContent>
              </Card>
              
              <Card>
                <CardContent className="p-4">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-lg bg-blue-100 flex items-center justify-center">
                      <Receipt className="w-5 h-5 text-blue-600" />
                    </div>
                    <div>
                      <p className="text-2xl font-bold">{reportData.summary.invoice_count}</p>
                      <p className="text-xs text-muted-foreground">Fatura Totale</p>
                    </div>
                  </div>
                </CardContent>
              </Card>
              
              <Card>
                <CardContent className="p-4">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-lg bg-violet-100 flex items-center justify-center">
                      <TrendingUp className="w-5 h-5 text-violet-600" />
                    </div>
                    <div>
                      <p className="text-2xl font-bold">{reportData.summary.total_vat.toFixed(2)}€</p>
                      <p className="text-xs text-muted-foreground">TVSH Total</p>
                    </div>
                  </div>
                </CardContent>
              </Card>
              
              <Card>
                <CardContent className="p-4">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-lg bg-amber-100 flex items-center justify-center">
                      <CheckCircle2 className="w-5 h-5 text-amber-600" />
                    </div>
                    <div>
                      <p className="text-2xl font-bold">
                        {reportData.summary.status_breakdown['Aprovuar'] || 0}
                      </p>
                      <p className="text-xs text-muted-foreground">Fatura të Aprovuara</p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Monthly Revenue Chart */}
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <TrendingUp className="w-5 h-5 text-emerald-600" />
                    Të Ardhurat Mujore
                  </CardTitle>
                  <CardDescription>
                    Krahasimi i të ardhurave për 6 muajt e fundit
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <BarChart data={reportData.monthly_data} />
                  
                  {/* Legend */}
                  <div className="mt-4 pt-4 border-t">
                    <div className="flex items-center justify-between text-sm">
                      <span className="text-muted-foreground">Mesatarja mujore:</span>
                      <span className="font-medium">
                        {(reportData.monthly_data.reduce((a, b) => a + b.total, 0) / reportData.monthly_data.length).toFixed(2)}€
                      </span>
                    </div>
                  </div>
                </CardContent>
              </Card>

              {/* Invoice Status Breakdown */}
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Receipt className="w-5 h-5 text-blue-600" />
                    Statusi i Faturave
                  </CardTitle>
                  <CardDescription>
                    Shpërndarja sipas statusit për {reportData.current_month} {reportData.current_year}
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <StatusChart breakdown={reportData.summary.status_breakdown} />
                  
                  {/* Summary */}
                  <div className="mt-4 pt-4 border-t">
                    <div className="grid grid-cols-3 gap-2 text-center">
                      <div className="p-2 bg-emerald-50 rounded">
                        <CheckCircle2 className="w-4 h-4 text-emerald-600 mx-auto mb-1" />
                        <p className="text-xs text-muted-foreground">Aprovuar</p>
                        <p className="font-bold">{reportData.summary.status_breakdown['Aprovuar'] || 0}</p>
                      </div>
                      <div className="p-2 bg-amber-50 rounded">
                        <Clock className="w-4 h-4 text-amber-600 mx-auto mb-1" />
                        <p className="text-xs text-muted-foreground">Në Pritje</p>
                        <p className="font-bold">{reportData.summary.status_breakdown['Në Pritje'] || 0}</p>
                      </div>
                      <div className="p-2 bg-red-50 rounded">
                        <AlertTriangle className="w-4 h-4 text-red-600 mx-auto mb-1" />
                        <p className="text-xs text-muted-foreground">Me Probleme</p>
                        <p className="font-bold">{reportData.summary.status_breakdown['Me Probleme'] || 0}</p>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>

              {/* VAT Summary */}
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Calculator className="w-5 h-5 text-violet-600" />
                    Përmbledhje TVSH
                  </CardTitle>
                  <CardDescription>
                    Kalkulimi i TVSH-së për periudhën e zgjedhur
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="space-y-4">
                    <div className="flex justify-between items-center p-3 bg-muted/50 rounded-lg">
                      <span className="text-muted-foreground">Totali pa TVSH:</span>
                      <span className="font-bold text-lg">
                        {(reportData.summary.total_amount - reportData.summary.total_vat).toFixed(2)}€
                      </span>
                    </div>
                    <div className="flex justify-between items-center p-3 bg-violet-50 rounded-lg">
                      <span className="text-violet-700">TVSH (20%):</span>
                      <span className="font-bold text-lg text-violet-700">
                        {reportData.summary.total_vat.toFixed(2)}€
                      </span>
                    </div>
                    <div className="flex justify-between items-center p-3 bg-emerald-50 rounded-lg border-2 border-emerald-200">
                      <span className="text-emerald-700 font-medium">Totali me TVSH:</span>
                      <span className="font-bold text-xl text-emerald-700">
                        {reportData.summary.total_amount.toFixed(2)}€
                      </span>
                    </div>
                  </div>
                </CardContent>
              </Card>

              {/* Month Comparison */}
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <TrendingUp className="w-5 h-5 text-emerald-600" />
                    Krahasimi Muaj–Muaj
                  </CardTitle>
                  <CardDescription>
                    Ndryshimi nga muaji i kaluar
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  {reportData.monthly_data.length >= 2 && (
                    <div className="space-y-4">
                      {(() => {
                        const current = reportData.monthly_data[reportData.monthly_data.length - 1];
                        const previous = reportData.monthly_data[reportData.monthly_data.length - 2];
                        const change = current.total - previous.total;
                        const changePercent = previous.total > 0 ? (change / previous.total) * 100 : 0;
                        const isPositive = change >= 0;
                        
                        return (
                          <>
                            <div className="flex items-center justify-between p-4 bg-muted/50 rounded-lg">
                              <div>
                                <p className="text-sm text-muted-foreground">{previous.month}</p>
                                <p className="text-xl font-bold">{previous.total.toFixed(2)}€</p>
                              </div>
                              <div className="text-center px-4">
                                {isPositive ? (
                                  <TrendingUp className="w-8 h-8 text-emerald-500 mx-auto" />
                                ) : (
                                  <TrendingDown className="w-8 h-8 text-red-500 mx-auto" />
                                )}
                                <Badge className={isPositive ? 'bg-emerald-100 text-emerald-700' : 'bg-red-100 text-red-700'}>
                                  {isPositive ? '+' : ''}{changePercent.toFixed(1)}%
                                </Badge>
                              </div>
                              <div className="text-right">
                                <p className="text-sm text-muted-foreground">{current.month}</p>
                                <p className="text-xl font-bold">{current.total.toFixed(2)}€</p>
                              </div>
                            </div>
                            <div className={`p-3 rounded-lg ${isPositive ? 'bg-emerald-50' : 'bg-red-50'}`}>
                              <p className={`text-sm ${isPositive ? 'text-emerald-700' : 'text-red-700'}`}>
                                {isPositive ? '📈' : '📉'} Ndryshimi: {isPositive ? '+' : ''}{change.toFixed(2)}€ 
                                ({isPositive ? '+' : ''}{changePercent.toFixed(1)}%)
                              </p>
                            </div>
                          </>
                        );
                      })()}
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          </>
        ) : (
          <div className="text-center py-12">
            <BarChart3 className="w-12 h-12 text-muted-foreground mx-auto mb-4" />
            <p className="text-muted-foreground">Nuk ka të dhëna për të shfaqur</p>
          </div>
        )}
      </div>

      {/* Feature Modal for upgrade */}
      <FeatureModal />
    </div>
  );
};

export default ReportsPage;
