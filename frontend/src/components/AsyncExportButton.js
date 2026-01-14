import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Button } from '../components/ui/button';
import { Progress } from '../components/ui/progress';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '../components/ui/dialog';
import { Download, Loader2, CheckCircle, XCircle, Clock, FileSpreadsheet } from 'lucide-react';
import axios from 'axios';

const API = process.env.REACT_APP_BACKEND_URL;

/**
 * AsyncExportButton - Non-blocking Excel export with polling
 * 
 * Features:
 * - Creates async export job
 * - Polls for status with progress bar
 * - Auto-downloads when ready
 * - Shows error messages if failed
 * - Handles rate limiting
 */
export default function AsyncExportButton({ 
  userId, 
  businessId = null, 
  businessName = null,
  period = null,
  buttonText = "Shkarko Excel",
  buttonVariant = "outline",
  buttonSize = "default",
  className = "",
  onExportStart = null,
  onExportComplete = null,
  onExportError = null,
  disabled = false,
  showProgressDialog = true,
  dataTestId = "async-export-btn"
}) {
  const [isExporting, setIsExporting] = useState(false);
  const [showDialog, setShowDialog] = useState(false);
  const [exportStatus, setExportStatus] = useState(null);
  const [error, setError] = useState(null);
  
  const pollIntervalRef = useRef(null);
  const jobIdRef = useRef(null);

  // Cleanup polling on unmount
  useEffect(() => {
    return () => {
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
      }
    };
  }, []);

  const pollStatus = useCallback(async (jobId) => {
    try {
      const response = await axios.get(`${API}/api/excel/status/${jobId}`, {
        params: { user_id: userId }
      });
      
      const status = response.data;
      setExportStatus(status);
      
      if (status.status === 'DONE') {
        // Stop polling
        if (pollIntervalRef.current) {
          clearInterval(pollIntervalRef.current);
          pollIntervalRef.current = null;
        }
        
        // Auto-download the file
        await downloadFile(jobId, status.file_name);
        
        setIsExporting(false);
        if (onExportComplete) {
          onExportComplete(status);
        }
        
        // Close dialog after short delay to show completion
        setTimeout(() => {
          setShowDialog(false);
        }, 1500);
        
      } else if (status.status === 'FAILED') {
        // Stop polling
        if (pollIntervalRef.current) {
          clearInterval(pollIntervalRef.current);
          pollIntervalRef.current = null;
        }
        
        setError(status.error_message || 'Eksporti dështoi');
        setIsExporting(false);
        if (onExportError) {
          onExportError(status.error_message);
        }
      }
      // PENDING and PROCESSING continue polling
      
    } catch (err) {
      console.error('Polling error:', err);
      // Don't stop on network errors, retry
    }
  }, [userId, onExportComplete, onExportError]);

  const downloadFile = async (jobId, fileName) => {
    try {
      const response = await axios.get(`${API}/api/excel/download/${jobId}`, {
        params: { user_id: userId },
        responseType: 'blob'
      });
      
      // Create download link
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', fileName || 'export.xlsx');
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      
    } catch (err) {
      console.error('Download error:', err);
      setError('Gabim në shkarkimin e file-it');
    }
  };

  const handleExport = async () => {
    setIsExporting(true);
    setError(null);
    setExportStatus(null);
    
    if (showProgressDialog) {
      setShowDialog(true);
    }
    
    try {
      // Create async export job
      const response = await axios.post(`${API}/api/excel/generate`, {
        business_id: businessId,
        period: period
      }, {
        params: { user_id: userId }
      });
      
      const job = response.data;
      jobIdRef.current = job.job_id;
      setExportStatus(job);
      
      if (onExportStart) {
        onExportStart(job);
      }
      
      // Start polling every 500ms
      pollIntervalRef.current = setInterval(() => {
        pollStatus(job.job_id);
      }, 500);
      
    } catch (err) {
      setIsExporting(false);
      const errorMessage = err.response?.data?.detail || 'Gabim në krijimin e eksportit';
      setError(errorMessage);
      
      if (onExportError) {
        onExportError(errorMessage);
      }
    }
  };

  const getStatusIcon = () => {
    if (!exportStatus) return <Loader2 className="h-8 w-8 animate-spin text-blue-500" />;
    
    switch (exportStatus.status) {
      case 'PENDING':
        return <Clock className="h-8 w-8 text-yellow-500" />;
      case 'PROCESSING':
        return <Loader2 className="h-8 w-8 animate-spin text-blue-500" />;
      case 'DONE':
        return <CheckCircle className="h-8 w-8 text-green-500" />;
      case 'FAILED':
        return <XCircle className="h-8 w-8 text-red-500" />;
      default:
        return <Loader2 className="h-8 w-8 animate-spin text-blue-500" />;
    }
  };

  const getStatusText = () => {
    if (!exportStatus) return 'Duke filluar...';
    
    switch (exportStatus.status) {
      case 'PENDING':
        return 'Duke pritur...';
      case 'PROCESSING':
        return `Duke procesuar... ${exportStatus.progress_pct}%`;
      case 'DONE':
        return 'Gati! Duke shkarkuar...';
      case 'FAILED':
        return 'Dështoi';
      default:
        return 'Duke procesuar...';
    }
  };

  const handleCancel = () => {
    if (pollIntervalRef.current) {
      clearInterval(pollIntervalRef.current);
      pollIntervalRef.current = null;
    }
    setIsExporting(false);
    setShowDialog(false);
    setExportStatus(null);
    setError(null);
  };

  return (
    <>
      <Button
        variant={buttonVariant}
        size={buttonSize}
        className={className}
        onClick={handleExport}
        disabled={disabled || isExporting}
        data-testid={dataTestId}
      >
        {isExporting ? (
          <>
            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            Duke eksportuar...
          </>
        ) : (
          <>
            <Download className="mr-2 h-4 w-4" />
            {buttonText}
          </>
        )}
      </Button>

      {showProgressDialog && (
        <Dialog open={showDialog} onOpenChange={(open) => !isExporting && setShowDialog(open)}>
          <DialogContent className="sm:max-w-md" data-testid="async-export-dialog">
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                <FileSpreadsheet className="h-5 w-5 text-green-600" />
                Eksportimi i Excel-it
              </DialogTitle>
              <DialogDescription>
                {businessName ? `Biznesi: ${businessName}` : 'Duke eksportuar faturat...'}
              </DialogDescription>
            </DialogHeader>

            <div className="py-6 space-y-4">
              {/* Status Icon */}
              <div className="flex justify-center">
                {getStatusIcon()}
              </div>

              {/* Status Text */}
              <p className="text-center text-sm text-gray-600 dark:text-gray-300">
                {getStatusText()}
              </p>

              {/* Progress Bar */}
              {exportStatus && exportStatus.status !== 'FAILED' && (
                <div className="space-y-2">
                  <Progress 
                    value={exportStatus.progress_pct || 0} 
                    className="h-2"
                  />
                  <div className="flex justify-between text-xs text-gray-500">
                    <span>
                      {exportStatus.invoice_count > 0 
                        ? `${exportStatus.invoice_count} fatura` 
                        : 'Duke numëruar...'}
                    </span>
                    <span>{exportStatus.progress_pct || 0}%</span>
                  </div>
                </div>
              )}

              {/* Error Message */}
              {error && (
                <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg p-3">
                  <p className="text-sm text-red-700 dark:text-red-300">{error}</p>
                </div>
              )}

              {/* Success Info */}
              {exportStatus?.status === 'DONE' && (
                <div className="bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 rounded-lg p-3">
                  <p className="text-sm text-green-700 dark:text-green-300">
                    ✅ Eksporti përfundoi! File-i po shkarkohet automatikisht.
                  </p>
                </div>
              )}
            </div>

            <DialogFooter>
              {exportStatus?.status === 'FAILED' || error ? (
                <Button variant="outline" onClick={handleCancel} data-testid="export-dialog-close">
                  Mbyll
                </Button>
              ) : exportStatus?.status !== 'DONE' ? (
                <Button variant="ghost" onClick={handleCancel} data-testid="export-dialog-cancel">
                  Anulo
                </Button>
              ) : (
                <Button variant="outline" onClick={() => setShowDialog(false)} data-testid="export-dialog-done">
                  U krye
                </Button>
              )}
            </DialogFooter>
          </DialogContent>
        </Dialog>
      )}
    </>
  );
}
