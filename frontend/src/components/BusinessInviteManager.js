import React, { useState, useEffect, useCallback } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Badge } from '@/components/ui/badge';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { useToast } from '@/hooks/use-toast';
import { 
  Mail, Plus, Loader2, RefreshCw, MoreVertical, Send, 
  XCircle, Clock, CheckCircle2, AlertTriangle, Copy, Building2
} from 'lucide-react';
import axios from 'axios';

const API = process.env.REACT_APP_BACKEND_URL;

/**
 * BusinessInviteManager - Accountant component for inviting businesses
 * 
 * Features:
 * - Send invite by email
 * - List all invites with status
 * - Resend/Cancel invites
 */
export default function BusinessInviteManager({ userId }) {
  const { toast } = useToast();
  const [invites, setInvites] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showInviteDialog, setShowInviteDialog] = useState(false);
  
  // Invite form
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteMessage, setInviteMessage] = useState('');
  const [inviting, setInviting] = useState(false);
  const [newInviteLink, setNewInviteLink] = useState(null);
  
  const fetchInvites = useCallback(async () => {
    setLoading(true);
    try {
      const response = await axios.get(`${API}/api/accountant/invites`, {
        params: { user_id: userId }
      });
      setInvites(response.data.invites || []);
    } catch (err) {
      console.error('Error fetching invites:', err);
    } finally {
      setLoading(false);
    }
  }, [userId]);
  
  useEffect(() => {
    fetchInvites();
  }, [fetchInvites]);
  
  const handleSendInvite = async () => {
    if (!inviteEmail.trim()) {
      toast({
        title: 'Gabim',
        description: 'Ju lutem shkruani email-in e biznesit',
        variant: 'destructive',
      });
      return;
    }
    
    if (!inviteEmail.includes('@')) {
      toast({
        title: 'Gabim',
        description: 'Email i pavlefshëm',
        variant: 'destructive',
      });
      return;
    }
    
    setInviting(true);
    setNewInviteLink(null);
    
    try {
      const response = await axios.post(`${API}/api/accountant/email-invites`, {
        business_email: inviteEmail.trim().toLowerCase(),
        message: inviteMessage.trim() || null
      }, {
        params: { user_id: userId }
      });
      
      toast({
        title: '✅ Ftesa u dërgua',
        description: `Ftesa u dërgua te ${inviteEmail}`,
      });
      
      setNewInviteLink(response.data.invite_link);
      
      // Reset form but keep dialog open to show link
      setInviteEmail('');
      setInviteMessage('');
      
      // Refresh list
      fetchInvites();
      
    } catch (err) {
      toast({
        title: '❌ Gabim',
        description: err.response?.data?.detail || 'Gabim në dërgimin e ftesës',
        variant: 'destructive',
      });
    } finally {
      setInviting(false);
    }
  };
  
  const handleResend = async (inviteId) => {
    try {
      const response = await axios.post(`${API}/api/accountant/invites/resend`, null, {
        params: { user_id: userId, invite_id: inviteId }
      });
      
      toast({
        title: '✅ Ftesa u ridërgua',
        description: 'Email-i u dërgua përsëri',
      });
      
      fetchInvites();
    } catch (err) {
      toast({
        title: '❌ Gabim',
        description: err.response?.data?.detail || 'Gabim në ridërgimin e ftesës',
        variant: 'destructive',
      });
    }
  };
  
  const handleCancel = async (inviteId) => {
    try {
      await axios.post(`${API}/api/accountant/invites/cancel`, null, {
        params: { user_id: userId, invite_id: inviteId }
      });
      
      toast({
        title: 'Ftesa u anulua',
        description: 'Ftesa nuk është më e vlefshme',
      });
      
      fetchInvites();
    } catch (err) {
      toast({
        title: '❌ Gabim',
        description: err.response?.data?.detail || 'Gabim në anulimin e ftesës',
        variant: 'destructive',
      });
    }
  };
  
  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text);
    toast({
      title: 'U kopjua',
      description: 'Linku u kopjua në clipboard',
    });
  };
  
  const getStatusBadge = (status) => {
    switch (status) {
      case 'PENDING_SIGNUP':
        return (
          <Badge variant="outline" className="bg-yellow-50 text-yellow-700 border-yellow-200">
            <Clock className="w-3 h-3 mr-1" />
            Në pritje (pa llogari)
          </Badge>
        );
      case 'PENDING_ACCEPT':
        return (
          <Badge variant="outline" className="bg-blue-50 text-blue-700 border-blue-200">
            <Clock className="w-3 h-3 mr-1" />
            Në pritje
          </Badge>
        );
      case 'PENDING_VERIFICATION':
        return (
          <Badge variant="outline" className="bg-orange-50 text-orange-700 border-orange-200">
            <AlertTriangle className="w-3 h-3 mr-1" />
            Në verifikim
          </Badge>
        );
      case 'CONNECTED':
        return (
          <Badge variant="outline" className="bg-emerald-50 text-emerald-700 border-emerald-200">
            <CheckCircle2 className="w-3 h-3 mr-1" />
            Aktiv
          </Badge>
        );
      case 'CANCELLED':
        return (
          <Badge variant="outline" className="bg-gray-50 text-gray-500 border-gray-200">
            <XCircle className="w-3 h-3 mr-1" />
            Anuluar
          </Badge>
        );
      case 'EXPIRED':
        return (
          <Badge variant="outline" className="bg-red-50 text-red-700 border-red-200">
            <XCircle className="w-3 h-3 mr-1" />
            Skaduar
          </Badge>
        );
      default:
        return (
          <Badge variant="outline">{status}</Badge>
        );
    }
  };
  
  const formatDate = (dateStr) => {
    if (!dateStr) return '-';
    try {
      return new Date(dateStr).toLocaleDateString('sq-AL', {
        day: '2-digit',
        month: 'short',
        year: 'numeric',
      });
    } catch {
      return dateStr;
    }
  };
  
  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-lg font-semibold">Ftesat e Bizneseve</h3>
          <p className="text-sm text-muted-foreground">
            Ftoni biznese të reja me email
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={fetchInvites}
            disabled={loading}
          >
            <RefreshCw className={`w-4 h-4 mr-1 ${loading ? 'animate-spin' : ''}`} />
            Rifresko
          </Button>
          <Button
            size="sm"
            onClick={() => {
              setNewInviteLink(null);
              setShowInviteDialog(true);
            }}
            data-testid="invite-business-btn"
          >
            <Plus className="w-4 h-4 mr-1" />
            Fto Biznes
          </Button>
        </div>
      </div>
      
      {/* Invites Table */}
      <Card>
        <CardContent className="p-0">
          {loading ? (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="w-6 h-6 animate-spin text-gray-400" />
            </div>
          ) : invites.length === 0 ? (
            <div className="text-center py-8 text-gray-500">
              <Mail className="w-12 h-12 mx-auto mb-3 text-gray-300" />
              <p>Asnjë ftesë ende</p>
              <p className="text-sm">Klikoni "Fto Biznes" për të dërguar ftesën e parë</p>
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Email</TableHead>
                  <TableHead>Biznesi</TableHead>
                  <TableHead>Statusi</TableHead>
                  <TableHead>Data</TableHead>
                  <TableHead className="w-12"></TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {invites.map((invite) => (
                  <TableRow key={invite.id} data-testid={`invite-row-${invite.id}`}>
                    <TableCell>
                      <div className="flex items-center gap-2">
                        <Mail className="w-4 h-4 text-gray-400" />
                        <span className="font-medium">{invite.business_email}</span>
                      </div>
                    </TableCell>
                    <TableCell>
                      {invite.business_name ? (
                        <div className="flex items-center gap-2">
                          <Building2 className="w-4 h-4 text-gray-400" />
                          <span>{invite.business_name}</span>
                        </div>
                      ) : (
                        <span className="text-gray-400">-</span>
                      )}
                    </TableCell>
                    <TableCell>
                      {getStatusBadge(invite.status)}
                    </TableCell>
                    <TableCell className="text-sm text-gray-500">
                      {formatDate(invite.created_at)}
                    </TableCell>
                    <TableCell>
                      {['PENDING_SIGNUP', 'PENDING_ACCEPT', 'EXPIRED'].includes(invite.status) && (
                        <DropdownMenu>
                          <DropdownMenuTrigger asChild>
                            <Button variant="ghost" size="sm">
                              <MoreVertical className="w-4 h-4" />
                            </Button>
                          </DropdownMenuTrigger>
                          <DropdownMenuContent align="end">
                            <DropdownMenuItem onClick={() => handleResend(invite.id)}>
                              <Send className="w-4 h-4 mr-2" />
                              Ridërgo
                            </DropdownMenuItem>
                            {invite.status !== 'EXPIRED' && (
                              <DropdownMenuItem 
                                onClick={() => handleCancel(invite.id)}
                                className="text-red-600"
                              >
                                <XCircle className="w-4 h-4 mr-2" />
                                Anulo
                              </DropdownMenuItem>
                            )}
                          </DropdownMenuContent>
                        </DropdownMenu>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
      
      {/* Invite Dialog */}
      <Dialog open={showInviteDialog} onOpenChange={setShowInviteDialog}>
        <DialogContent className="sm:max-w-md" data-testid="invite-dialog">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Mail className="w-5 h-5 text-emerald-600" />
              Fto Biznes me Email
            </DialogTitle>
            <DialogDescription>
              Dërgoni ftesë me email. Biznesi do të marrë një link për tu regjistruar dhe lidhur me ju.
            </DialogDescription>
          </DialogHeader>
          
          {newInviteLink ? (
            // Show success with link
            <div className="py-4 space-y-4">
              <div className="bg-emerald-50 border border-emerald-200 rounded-lg p-4">
                <div className="flex items-center gap-2 text-emerald-700 mb-2">
                  <CheckCircle2 className="w-5 h-5" />
                  <span className="font-medium">Ftesa u dërgua!</span>
                </div>
                <p className="text-sm text-emerald-600">
                  Email-i u dërgua. Ju mund të kopjoni edhe linkun:
                </p>
              </div>
              
              <div className="flex items-center gap-2">
                <Input
                  value={newInviteLink}
                  readOnly
                  className="font-mono text-xs"
                />
                <Button
                  variant="outline"
                  size="icon"
                  onClick={() => copyToClipboard(newInviteLink)}
                >
                  <Copy className="w-4 h-4" />
                </Button>
              </div>
              
              <Button
                variant="outline"
                className="w-full"
                onClick={() => {
                  setNewInviteLink(null);
                  setShowInviteDialog(false);
                }}
              >
                Mbyll
              </Button>
            </div>
          ) : (
            // Show form
            <div className="py-4 space-y-4">
              <div className="space-y-2">
                <Label htmlFor="invite-email">Email i biznesit *</Label>
                <div className="relative">
                  <Mail className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                  <Input
                    id="invite-email"
                    type="email"
                    placeholder="biznes@shembull.com"
                    value={inviteEmail}
                    onChange={(e) => setInviteEmail(e.target.value)}
                    className="pl-10"
                    disabled={inviting}
                    data-testid="invite-email-input"
                  />
                </div>
              </div>
              
              <div className="space-y-2">
                <Label htmlFor="invite-message">Mesazh (opsional)</Label>
                <Textarea
                  id="invite-message"
                  placeholder="Përshëndetje, ju ftoj të lidheni me zyrën tonë..."
                  value={inviteMessage}
                  onChange={(e) => setInviteMessage(e.target.value)}
                  rows={3}
                  disabled={inviting}
                  data-testid="invite-message-input"
                />
              </div>
            </div>
          )}
          
          {!newInviteLink && (
            <DialogFooter>
              <Button
                variant="ghost"
                onClick={() => setShowInviteDialog(false)}
                disabled={inviting}
              >
                Anulo
              </Button>
              <Button
                onClick={handleSendInvite}
                disabled={inviting || !inviteEmail.trim()}
                data-testid="send-invite-btn"
              >
                {inviting ? (
                  <Loader2 className="w-4 h-4 animate-spin mr-2" />
                ) : (
                  <Send className="w-4 h-4 mr-2" />
                )}
                Dërgo Ftesën
              </Button>
            </DialogFooter>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
