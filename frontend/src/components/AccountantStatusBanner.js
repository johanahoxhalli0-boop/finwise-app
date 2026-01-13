import React, { useState, useEffect } from 'react';
import { X, Sparkles, CheckCircle2, AlertTriangle, Users } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

/**
 * AccountantStatusBanner
 * 
 * Shows different UI based on qualified_business_count:
 * - < 10: Trial warning with progress bar and CTA
 * - >= 10: "FREE aktiv" badge (no banner, just small indicator)
 */
const AccountantStatusBanner = ({ userId, userRole, onAddBusinessClick }) => {
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [dismissed, setDismissed] = useState(false);
  const [error, setError] = useState(null);

  // Only show for accountant role
  const isAccountant = userRole === 'accountant' || userRole === 'ACCOUNTANT';

  useEffect(() => {
    if (!isAccountant || !userId) {
      setLoading(false);
      return;
    }

    const fetchStatus = async () => {
      try {
        const response = await axios.get(`${API}/accountant/status`, {
          params: { user_id: userId }
        });
        setStatus(response.data);
        setError(null);
      } catch (err) {
        console.error('Error fetching accountant status:', err);
        setError('Nuk u mor statusi');
      } finally {
        setLoading(false);
      }
    };

    fetchStatus();
  }, [userId, isAccountant]);

  // Don't render anything if not accountant
  if (!isAccountant) {
    return null;
  }

  // Show loading state briefly
  if (loading) {
    return null;
  }

  // Handle error silently (don't block UI)
  if (error || !status) {
    return null;
  }

  const { 
    qualified_business_count = 0, 
    free_eligible = false,
    grace_active = false,
    days_left_in_grace = null,
    threshold = 10,
    businesses_needed = 10
  } = status;

  // ============================================
  // CASE 1: >= 10 qualified - Show "FREE aktiv" badge only
  // ============================================
  if (qualified_business_count >= threshold && free_eligible && !grace_active) {
    // Return a small, non-intrusive badge instead of banner
    return (
      <div 
        className="bg-emerald-500 py-1.5 px-4 text-center"
        data-testid="accountant-free-banner"
      >
        <div className="max-w-7xl mx-auto flex items-center justify-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-white" />
          <span className="text-white text-sm font-medium">
            FREE aktiv
          </span>
          <Badge className="bg-white/20 text-white border-white/30 text-xs">
            {qualified_business_count}/{threshold}
          </Badge>
          <span className="text-white/80 text-xs">
            biznese të kualifikuara – Kontabilist FREE
          </span>
        </div>
      </div>
    );
  }

  // ============================================
  // CASE 2: In grace period - Show warning
  // ============================================
  if (grace_active && days_left_in_grace !== null) {
    if (dismissed) return null;
    
    return (
      <div 
        className="relative bg-gradient-to-r from-orange-500 to-amber-500 py-2.5 px-4 text-center text-sm font-medium text-white"
        data-testid="accountant-grace-banner"
      >
        <div className="max-w-7xl mx-auto flex items-center justify-center gap-3 flex-wrap">
          <AlertTriangle className="w-4 h-4 animate-pulse" />
          
          <span>
            <strong>Grace Period:</strong> Ju kanë mbetur{' '}
            <strong>{days_left_in_grace} ditë</strong> për të rikthyer {threshold} biznese të kualifikuara
          </span>

          {/* Progress indicator */}
          <Badge className="bg-white/20 text-white border-white/30">
            {qualified_business_count}/{threshold}
          </Badge>

          <Button
            size="sm"
            variant="secondary"
            className="h-7 px-3 text-xs font-semibold bg-white text-orange-600 hover:bg-white/90"
            onClick={onAddBusinessClick}
            data-testid="accountant-add-business-btn"
          >
            <Users className="w-3 h-3 mr-1" />
            Shto biznese
          </Button>

          <button
            onClick={() => setDismissed(true)}
            className="absolute right-4 top-1/2 -translate-y-1/2 p-1 rounded-full hover:bg-white/20 text-white/80 hover:text-white"
            aria-label="Mbyll"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>
    );
  }

  // ============================================
  // CASE 3: < 10 qualified - Show trial/progress banner
  // ============================================
  if (qualified_business_count < threshold) {
    if (dismissed) return null;

    const progress = (qualified_business_count / threshold) * 100;
    const isLow = qualified_business_count < 3;

    return (
      <div 
        className={`relative py-2.5 px-4 text-center text-sm font-medium ${
          isLow 
            ? 'bg-gradient-to-r from-red-500 to-orange-500 text-white'
            : 'bg-gradient-to-r from-amber-400 to-yellow-400 text-amber-900'
        }`}
        data-testid="accountant-trial-banner"
      >
        <div className="max-w-7xl mx-auto flex items-center justify-center gap-3 flex-wrap">
          <Sparkles className={`w-4 h-4 ${isLow ? 'animate-pulse' : ''}`} />
          
          <span>
            Trial i planit kontabilist po përfundon
          </span>

          {/* Progress bar */}
          <div className="flex items-center gap-2">
            <div className={`w-24 h-2 rounded-full ${isLow ? 'bg-white/30' : 'bg-amber-600/30'}`}>
              <div 
                className={`h-full rounded-full transition-all ${isLow ? 'bg-white' : 'bg-amber-700'}`}
                style={{ width: `${progress}%` }}
              />
            </div>
            <span className={`font-bold ${isLow ? 'text-white' : 'text-amber-900'}`}>
              {qualified_business_count}/{threshold}
            </span>
            <span className={`text-xs ${isLow ? 'text-white/80' : 'text-amber-700'}`}>
              biznese të kualifikuara
            </span>
          </div>

          <Button
            size="sm"
            variant={isLow ? "secondary" : "outline"}
            className={`h-7 px-3 text-xs font-semibold ${
              isLow 
                ? 'bg-white text-red-600 hover:bg-white/90' 
                : 'border-amber-700 text-amber-900 hover:bg-amber-500/20'
            }`}
            onClick={onAddBusinessClick}
            data-testid="accountant-add-business-btn"
          >
            <Users className="w-3 h-3 mr-1" />
            Shto biznese aktive
          </Button>

          <button
            onClick={() => setDismissed(true)}
            className={`absolute right-4 top-1/2 -translate-y-1/2 p-1 rounded-full transition-colors ${
              isLow
                ? 'hover:bg-white/20 text-white/80 hover:text-white'
                : 'hover:bg-amber-600/20 text-amber-800/80 hover:text-amber-900'
            }`}
            aria-label="Mbyll bannerin"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>
    );
  }

  // Fallback - no banner needed
  return null;
};

export default AccountantStatusBanner;
