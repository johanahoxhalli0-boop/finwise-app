import React, { useState } from 'react';
import axios from 'axios';
import { Building2, Calculator, Crown, Loader2, Users, UserCheck } from 'lucide-react';
import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { Badge } from '@/components/ui/badge';
import { useToast } from '@/hooks/use-toast';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Demo plan configurations
const DEMO_PLANS = [
  {
    id: 'business',
    name: 'Biznes',
    role: 'business',
    plan: 'BUSINESS',
    icon: Building2,
    color: 'bg-blue-100 text-blue-700 hover:bg-blue-200',
    description: '25€/muaj',
    urlParam: 'business',
  },
  {
    id: 'accountant',
    name: 'Kontabilist',
    role: 'accountant',
    plan: 'ACCOUNTANT',
    icon: Calculator,
    color: 'bg-emerald-100 text-emerald-700 hover:bg-emerald-200',
    description: '49€/muaj',
    urlParam: 'accountant',
  },
  {
    id: 'staff',
    name: 'Staff (Zyrë)',
    role: 'accountant',
    plan: 'ACCOUNTANT',
    icon: UserCheck,
    color: 'bg-amber-100 text-amber-700 hover:bg-amber-200',
    description: 'Kontabilist në zyrë',
    urlParam: 'staff',
  },
  {
    id: 'kontabilist_pro',
    name: 'Kontabilist PRO',
    role: 'kontabilist_pro',
    plan: 'KONTABILIST_PRO',
    icon: Crown,
    color: 'bg-violet-100 text-violet-700 hover:bg-violet-200',
    description: '99€/muaj + API',
    urlParam: 'kontabilist_pro',
  },
];

const DemoSwitcher = ({ userId, currentRole, currentPlan, onSwitch }) => {
  const [loading, setLoading] = useState(false);
  const [switchingTo, setSwitchingTo] = useState(null);
  const { toast } = useToast();

  const handleSwitch = (demoConfig) => {
    if (loading) return;
    
    // Use URL params for switching (simpler and works with mock auth)
    const currentUrl = new URL(window.location.href);
    const currentUserParam = currentUrl.searchParams.get('user');
    
    // Don't switch if already on this user type
    if (currentUserParam === demoConfig.urlParam) {
      toast({
        title: "Tashmë në këtë plan",
        description: `Ju jeni tashmë në planin ${demoConfig.name}`,
      });
      return;
    }

    setLoading(true);
    setSwitchingTo(demoConfig.id);

    // Navigate using URL params
    currentUrl.searchParams.set('user', demoConfig.urlParam);
    
    // Use window.location.assign to avoid linting issue
    setTimeout(() => {
      window.location.assign(currentUrl.toString());
    }, 0);
  };

  // Get current plan config for display based on URL param
  const getCurrentPlanConfig = () => {
    const currentUrl = new URL(window.location.href);
    const userParam = currentUrl.searchParams.get('user') || 'business';
    return DEMO_PLANS.find(p => p.urlParam === userParam) || DEMO_PLANS[0];
  };

  const currentConfig = getCurrentPlanConfig();
  const CurrentIcon = currentConfig.icon;
  const currentUserParam = new URL(window.location.href).searchParams.get('user') || 'business';

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button 
          variant="outline" 
          size="sm" 
          className="gap-2"
          data-testid="demo-switcher-btn"
        >
          <Users className="w-4 h-4" />
          <span className="hidden sm:inline">Demo</span>
          {loading && <Loader2 className="w-3 h-3 animate-spin" />}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-56">
        <DropdownMenuLabel className="flex items-center gap-2">
          <span>Ndrysho Planin Demo</span>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        
        {DEMO_PLANS.map((demoConfig) => {
          const Icon = demoConfig.icon;
          const isActive = currentUserParam === demoConfig.urlParam;
          const isSwitching = switchingTo === demoConfig.id;

          return (
            <DropdownMenuItem
              key={demoConfig.id}
              onClick={() => handleSwitch(demoConfig)}
              disabled={loading}
              className={`cursor-pointer ${isActive ? 'bg-muted' : ''}`}
              data-testid={`demo-switch-${demoConfig.id}`}
            >
              <div className="flex items-center justify-between w-full">
                <div className="flex items-center gap-3">
                  <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${demoConfig.color}`}>
                    {isSwitching ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <Icon className="w-4 h-4" />
                    )}
                  </div>
                  <div>
                    <p className="font-medium text-sm">{demoConfig.name}</p>
                    <p className="text-xs text-muted-foreground">{demoConfig.description}</p>
                  </div>
                </div>
                {isActive && (
                  <Badge variant="secondary" className="text-xs">
                    Aktiv
                  </Badge>
                )}
              </div>
            </DropdownMenuItem>
          );
        })}

        <DropdownMenuSeparator />
        <div className="px-2 py-1.5 text-xs text-muted-foreground">
          Kjo është modaliteti demo. Ndryshimet janë të menjëhershme.
        </div>
      </DropdownMenuContent>
    </DropdownMenu>
  );
};

export default DemoSwitcher;
