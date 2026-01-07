import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, Download, Check, CheckCheck, FileSpreadsheet, Clock, AlertTriangle, Eye, CreditCard, Timer, Shield } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from '@/components/ui/popover';
import { ScrollArea } from '@/components/ui/scroll-area';
import { useNotifications } from '@/context/NotificationContext';
import { useToast } from '@/hooks/use-toast';

const NotificationBell = () => {
  const navigate = useNavigate();
  const { toast } = useToast();
  const {
    notifications,
    unreadCount,
    loading,
    markAsRead,
    markAllAsRead,
    downloadExport,
  } = useNotifications();
  
  const [open, setOpen] = useState(false);
  const [downloadingId, setDownloadingId] = useState(null);

  // Handle Excel download (only for EXPORT_READY)
  const handleDownload = async (notification) => {
    try {
      // Defensive check: must be EXPORT_READY type with valid export_job_id
      if (notification.type !== 'EXPORT_READY') {
        toast({
          title: "Gabim",
          description: "Ky njoftim nuk është për shkarkim Excel.",
          variant: "destructive",
        });
        return;
      }
      
      // Check for valid export_job_id (not null, undefined, or empty string)
      if (!notification.export_job_id || notification.export_job_id.trim() === '') {
        toast({
          title: "Gabim",
          description: "ID e eksportit mungon. Eksporti mund të mos jetë gati ende.",
          variant: "destructive",
        });
        return;
      }

      // Guard: Check if business context is available
      const businessId = notification.metadata?.businessId || notification.business_id;
      if (!businessId) {
        toast({
          title: "⚠️ Biznesi mungon",
          description: "Informacioni i biznesit mungon. Provo të shkarkosh nga dashboard-i.",
          variant: "destructive",
        });
        return;
      }
      
      setDownloadingId(notification.export_job_id);
      
      const result = await downloadExport(notification.export_job_id);
      
      if (result.success) {
        if (!notification.is_read) {
          await markAsRead(notification.id);
        }
        const businessName = notification.metadata?.businessName || notification.business_name || 'Biznes';
        toast({
          title: "✅ Sukses",
          description: `Excel për "${businessName}" u shkarkua me sukses!`,
        });
      } else {
        toast({
          title: "Gabim",
          description: result.error || 'Gabim në shkarkimin e skedarit',
          variant: "destructive",
        });
      }
    } catch (err) {
      console.error('Download error:', err);
      toast({
        title: "Gabim",
        description: "Ndodhi një gabim. Provo përsëri.",
        variant: "destructive",
      });
    } finally {
      setDownloadingId(null);
    }
  };

  // Handle opening invoice (for INVOICE_FLAG)
  const handleOpenInvoice = async (notification) => {
    try {
      // Mark as read
      if (!notification.is_read) {
        await markAsRead(notification.id);
      }
      
      // Close popover
      setOpen(false);
      
      // Navigate to dashboard with invoice ID to open
      if (notification.invoice_id) {
        navigate(`/dashboard?openInvoice=${notification.invoice_id}`);
      } else {
        // Fallback: navigate to dashboard with problem filter
        navigate('/dashboard?status=Me%20Probleme');
      }
    } catch (err) {
      console.error('Open invoice error:', err);
      toast({
        title: "Gabim",
        description: "Ndodhi një gabim. Provo përsëri.",
        variant: "destructive",
      });
    }
  };

  // Handle trial notification - navigate to pricing
  const handleTrialNotification = async (notification) => {
    try {
      if (!notification.is_read) {
        await markAsRead(notification.id);
      }
      setOpen(false);
      navigate('/pricing?demo=true');
    } catch (err) {
      console.error('Trial notification error:', err);
    }
  };

  // Handle verification request notification - navigate to admin verifications
  const handleVerificationRequest = async (notification) => {
    try {
      if (!notification.is_read) {
        await markAsRead(notification.id);
      }
      setOpen(false);
      // Navigate to admin verification queue, with businessId if available
      const businessId = notification.metadata?.businessId;
      if (businessId) {
        navigate(`/admin/verifikime?business=${businessId}`);
      } else {
        navigate('/admin/verifikime');
      }
    } catch (err) {
      console.error('Verification request notification error:', err);
      // Fallback navigation
      navigate('/admin/verifikime');
    }
  };

  // Handle notification click (entire row)
  const handleNotificationClick = (notification) => {
    if (notification.type === 'INVOICE_FLAG') {
      handleOpenInvoice(notification);
    } else if (notification.type === 'TRIAL_WARNING' || notification.type === 'TRIAL_EXPIRED') {
      handleTrialNotification(notification);
    } else if (notification.type === 'VERIFICATION_REQUEST') {
      handleVerificationRequest(notification);
    }
    // For EXPORT_READY, we don't auto-download on row click
  };

  const formatTime = (dateStr) => {
    const date = new Date(dateStr);
    const now = new Date();
    const diff = now - date;
    
    const minutes = Math.floor(diff / 60000);
    const hours = Math.floor(diff / 3600000);
    const days = Math.floor(diff / 86400000);
    
    if (minutes < 1) return 'Tani';
    if (minutes < 60) return `${minutes} min më parë`;
    if (hours < 24) return `${hours} orë më parë`;
    if (days < 7) return `${days} ditë më parë`;
    
    return date.toLocaleDateString('sq-AL', {
      day: 'numeric',
      month: 'short',
    });
  };

  // Get icon and colors based on notification type
  const getNotificationStyle = (type) => {
    switch (type) {
      case 'INVOICE_FLAG':
        return {
          icon: AlertTriangle,
          bgColor: 'bg-amber-100 text-amber-600',
          ctaText: 'Hap Faturën',
          ctaIcon: Eye,
          ctaColor: 'bg-amber-600 hover:bg-amber-700',
        };
      case 'TRIAL_WARNING':
        return {
          icon: Timer,
          bgColor: 'bg-orange-100 text-orange-600',
          ctaText: 'Shko te Çmimet',
          ctaIcon: CreditCard,
          ctaColor: 'bg-orange-600 hover:bg-orange-700',
        };
      case 'TRIAL_EXPIRED':
        return {
          icon: AlertTriangle,
          bgColor: 'bg-red-100 text-red-600',
          ctaText: 'Aktivizo Planin',
          ctaIcon: CreditCard,
          ctaColor: 'bg-red-600 hover:bg-red-700',
        };
      case 'VERIFICATION_REQUEST':
        return {
          icon: Shield,
          bgColor: 'bg-violet-100 text-violet-600',
          ctaText: 'Hap Verifikimet',
          ctaIcon: Shield,
          ctaColor: 'bg-violet-600 hover:bg-violet-700',
        };
      case 'EXPORT_READY':
      default:
        return {
          icon: FileSpreadsheet,
          bgColor: 'bg-emerald-100 text-emerald-600',
          ctaText: 'Shkarko Excel',
          ctaIcon: Download,
          ctaColor: 'bg-emerald-600 hover:bg-emerald-700',
        };
    }
  };

  // Render CTA button based on notification type
  const renderCTAButton = (notification) => {
    const style = getNotificationStyle(notification.type);
    const IconComponent = style.ctaIcon;
    
    if (notification.type === 'INVOICE_FLAG') {
      return (
        <Button
          size="sm"
          variant="default"
          className={`h-7 text-xs ${style.ctaColor}`}
          onClick={(e) => {
            e.stopPropagation();
            handleOpenInvoice(notification);
          }}
          data-testid={`open-invoice-btn-${notification.id}`}
        >
          <IconComponent className="w-3 h-3 mr-1" />
          {notification.invoice_id ? 'Hap Faturën' : 'Shiko Faturat'}
        </Button>
      );
    }
    
    // TRIAL_WARNING or TRIAL_EXPIRED - Go to pricing
    if (notification.type === 'TRIAL_WARNING' || notification.type === 'TRIAL_EXPIRED') {
      return (
        <Button
          size="sm"
          variant="default"
          className={`h-7 text-xs ${style.ctaColor}`}
          onClick={(e) => {
            e.stopPropagation();
            handleTrialNotification(notification);
          }}
          data-testid={`trial-btn-${notification.id}`}
        >
          <IconComponent className="w-3 h-3 mr-1" />
          {style.ctaText}
        </Button>
      );
    }
    
    // VERIFICATION_REQUEST - Go to admin verifications
    if (notification.type === 'VERIFICATION_REQUEST') {
      return (
        <Button
          size="sm"
          variant="default"
          className={`h-7 text-xs ${style.ctaColor}`}
          onClick={(e) => {
            e.stopPropagation();
            handleVerificationRequest(notification);
          }}
          data-testid={`verification-btn-${notification.id}`}
        >
          <IconComponent className="w-3 h-3 mr-1" />
          {style.ctaText}
        </Button>
      );
    }
    
    // EXPORT_READY - Download Excel (ONLY if export_job_id is valid)
    if (notification.type === 'EXPORT_READY') {
      const hasValidExportId = notification.export_job_id && notification.export_job_id.trim() !== '';
      
      return (
        <Button
          size="sm"
          variant="default"
          className={`h-7 text-xs ${style.ctaColor}`}
          onClick={(e) => {
            e.stopPropagation();
            handleDownload(notification);
          }}
          disabled={downloadingId === notification.export_job_id || !hasValidExportId}
          data-testid={`download-btn-${notification.id}`}
        >
          {downloadingId === notification.export_job_id ? (
            <div className="animate-spin rounded-full h-3 w-3 border-b-2 border-white mr-1" />
          ) : (
            <IconComponent className="w-3 h-3 mr-1" />
          )}
          {style.ctaText}
        </Button>
      );
    }
    
    // Unknown notification type - no CTA button (safe fallback)
    return null;
  };

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button 
          variant="ghost" 
          size="icon" 
          className="relative"
          data-testid="notification-bell"
        >
          <Bell className="h-5 w-5" />
          {unreadCount > 0 && (
            <Badge 
              className="absolute -top-1 -right-1 h-5 w-5 flex items-center justify-center p-0 bg-red-500 text-white text-xs"
              data-testid="unread-badge"
            >
              {unreadCount > 9 ? '9+' : unreadCount}
            </Badge>
          )}
        </Button>
      </PopoverTrigger>
      <PopoverContent 
        className="w-80 p-0" 
        align="end"
        data-testid="notifications-popover"
      >
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b">
          <h3 className="font-semibold text-sm">Njoftimet</h3>
          {unreadCount > 0 && (
            <Button
              variant="ghost"
              size="sm"
              className="text-xs h-7 px-2"
              onClick={markAllAsRead}
            >
              <CheckCheck className="w-3 h-3 mr-1" />
              Shëno të gjitha
            </Button>
          )}
        </div>
        
        {/* Notifications list */}
        <ScrollArea className="h-80">
          {loading ? (
            <div className="flex items-center justify-center h-32">
              <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-emerald-500" />
            </div>
          ) : notifications.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-32 text-muted-foreground">
              <Bell className="w-8 h-8 mb-2 opacity-50" />
              <p className="text-sm">Asnjë njoftim</p>
            </div>
          ) : (
            <div className="divide-y">
              {notifications.map((notification) => {
                const style = getNotificationStyle(notification.type);
                const IconComponent = style.icon;
                const businessName = notification.metadata?.businessName || notification.business_name;
                
                return (
                  <div
                    key={notification.id}
                    className={`p-4 transition-colors cursor-pointer hover:bg-muted/50 ${
                      notification.is_read ? 'bg-background' : 'bg-emerald-50/50'
                    }`}
                    onClick={() => handleNotificationClick(notification)}
                    data-testid={`notification-${notification.id}`}
                  >
                    <div className="flex items-start gap-3">
                      <div className={`w-9 h-9 rounded-full flex items-center justify-center flex-shrink-0 ${style.bgColor}`}>
                        <IconComponent className="w-4 h-4" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium text-foreground">
                          {notification.title}
                        </p>
                        {/* Show business name prominently for EXPORT_READY */}
                        {notification.type === 'EXPORT_READY' && businessName && (
                          <p className="text-xs font-medium text-violet-600 mt-0.5">
                            📁 {businessName}
                          </p>
                        )}
                        <p className="text-xs text-muted-foreground mt-0.5 truncate">
                          {notification.message || notification.business_name}
                        </p>
                        <div className="flex items-center gap-2 mt-2">
                          {renderCTAButton(notification)}
                          {!notification.is_read && (
                            <Button
                              size="sm"
                              variant="ghost"
                              className="h-7 text-xs"
                              onClick={(e) => {
                                e.stopPropagation();
                                markAsRead(notification.id);
                              }}
                            >
                              <Check className="w-3 h-3" />
                            </Button>
                          )}
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center gap-1 mt-2 text-xs text-muted-foreground">
                      <Clock className="w-3 h-3" />
                      <span>{formatTime(notification.created_at)}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </ScrollArea>
      </PopoverContent>
    </Popover>
  );
};

export default NotificationBell;
