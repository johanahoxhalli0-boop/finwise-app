import jsPDF from "jspdf";
import React, { useState, useEffect, useCallback, useRef } from 'react';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Switch } from '@/components/ui/switch';
import { Badge } from '@/components/ui/badge';
import { useToast } from '@/hooks/use-toast';
import { 
  Building2, Calendar, Receipt, Calculator, CreditCard, 
  Loader2, AlertTriangle, CheckCircle2, Save, X, Info,
  Upload, FileImage, FileText, Trash2, Sparkles
} from 'lucide-react';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// ============================================
// IMAGE NORMALIZATION HELPERS (Mobile Camera)
// ============================================

/**
 * Normalize image for OCR: fix EXIF orientation, resize, convert to JPEG
 * Critical for mobile camera captures which may have wrong orientation
 */
const normalizeImageForOcr = async (file) => {
  return new Promise((resolve, reject) => {
    // Skip if PDF
    if (file.type === 'application/pdf') {
      resolve(file);
      return;
    }

    const img = new Image();
    const reader = new FileReader();

    reader.onload = (e) => {
      img.onload = () => {
        try {
          // Get EXIF orientation
          const orientation = getExifOrientation(e.target.result);
          
          // Calculate new dimensions (max 2000px width for good OCR)
          const maxWidth = 2000;
          const maxHeight = 2000;
          let { width, height } = img;
          
          // Swap dimensions if rotated 90/270
          if (orientation >= 5 && orientation <= 8) {
            [width, height] = [height, width];
          }
          
          // Scale down if needed
          const scale = Math.min(1, maxWidth / width, maxHeight / height);
          const newWidth = Math.round(img.width * scale);
          const newHeight = Math.round(img.height * scale);
          
          // Create canvas and apply transformations
          const canvas = document.createElement('canvas');
          const ctx = canvas.getContext('2d');
          
          // Set canvas size based on orientation
          if (orientation >= 5 && orientation <= 8) {
            canvas.width = newHeight;
            canvas.height = newWidth;
          } else {
            canvas.width = newWidth;
            canvas.height = newHeight;
          }
          
          // Apply EXIF orientation transforms
          applyExifOrientation(ctx, orientation, newWidth, newHeight);
          
          // Draw image
          ctx.drawImage(img, 0, 0, newWidth, newHeight);
          
          // Convert to JPEG blob
          canvas.toBlob((blob) => {
            if (!blob) {
              resolve(file); // Fallback to original
              return;
            }
            
            // Create proper File object with correct name and type
            const timestamp = Date.now();
            const filename = `invoice_capture_${timestamp}.jpg`;
            const normalizedFile = new File([blob], filename, { 
              type: 'image/jpeg',
              lastModified: timestamp
            });
            
            console.log(`📸 [Mobile] Normalized image: ${newWidth}x${canvas.height}, orientation=${orientation}, size=${Math.round(blob.size/1024)}KB`);
            resolve(normalizedFile);
          }, 'image/jpeg', 0.85);
        } catch (err) {
          console.warn('Image normalization failed, using original:', err);
          resolve(file);
        }
      };
      
      img.onerror = () => {
        console.warn('Image load failed, using original file');
        resolve(file);
      };
      
      img.src = e.target.result;
    };
    
    reader.onerror = () => reject(new Error('Failed to read file'));
    reader.readAsDataURL(file);
  });
};

/**
 * Extract EXIF orientation from image data
 */
const getExifOrientation = (dataUrl) => {
  try {
    // Convert base64 to binary
    const base64 = dataUrl.split(',')[1];
    const binary = atob(base64);
    const view = new DataView(new ArrayBuffer(binary.length));
    for (let i = 0; i < binary.length; i++) {
      view.setUint8(i, binary.charCodeAt(i));
    }
    
    // Check for JPEG SOI marker
    if (view.getUint16(0, false) !== 0xFFD8) return 1;
    
    let offset = 2;
    while (offset < view.byteLength) {
      if (view.getUint16(offset, false) === 0xFFE1) {
        // Found EXIF marker
        const exifLength = view.getUint16(offset + 2, false);
        const exifData = new DataView(view.buffer, offset + 4, exifLength - 2);
        
        // Check for "Exif" string
        if (String.fromCharCode(...[0,1,2,3].map(i => exifData.getUint8(i))) !== 'Exif') {
          return 1;
        }
        
        // Find orientation tag
        const tiffOffset = 6;
        const littleEndian = exifData.getUint16(tiffOffset) === 0x4949;
        const ifdOffset = exifData.getUint32(tiffOffset + 4, littleEndian);
        const numTags = exifData.getUint16(tiffOffset + ifdOffset, littleEndian);
        
        for (let i = 0; i < numTags; i++) {
          const tagOffset = tiffOffset + ifdOffset + 2 + i * 12;
          if (exifData.getUint16(tagOffset, littleEndian) === 0x0112) {
            return exifData.getUint16(tagOffset + 8, littleEndian);
          }
        }
        return 1;
      }
      offset += 2 + view.getUint16(offset + 2, false);
    }
    return 1;
  } catch (e) {
    return 1; // Default orientation
  }
};

/**
 * Apply EXIF orientation transforms to canvas context
 */
const applyExifOrientation = (ctx, orientation, width, height) => {
  switch (orientation) {
    case 2: ctx.transform(-1, 0, 0, 1, width, 0); break;
    case 3: ctx.transform(-1, 0, 0, -1, width, height); break;
    case 4: ctx.transform(1, 0, 0, -1, 0, height); break;
    case 5: ctx.transform(0, 1, 1, 0, 0, 0); break;
    case 6: ctx.transform(0, 1, -1, 0, height, 0); break;
    case 7: ctx.transform(0, -1, -1, 0, height, width); break;
    case 8: ctx.transform(0, -1, 1, 0, 0, width); break;
    default: break;
  }
};

/**
 * Ensure file has proper name and type for upload
 */
const ensureProperFile = (file) => {
  // If file has no name or wrong type, create a proper File object
  const hasValidName = file.name && !file.name.startsWith('blob');
  const hasValidType = file.type && file.type !== 'application/octet-stream';
  
  if (!hasValidName || !hasValidType) {
    const timestamp = Date.now();
    const extension = file.type?.includes('pdf') ? 'pdf' : 'jpg';
    const mimeType = file.type?.includes('pdf') ? 'application/pdf' : 'image/jpeg';
    const filename = `invoice_${timestamp}.${extension}`;
    
    console.log(`📎 [Mobile] Fixed file: ${file.name || 'blob'} -> ${filename}`);
    return new File([file], filename, { type: mimeType, lastModified: timestamp });
  }
  
  return file;
};

// ============================================
// END IMAGE HELPERS
// ============================================

// Country options
const COUNTRIES = [
  { value: 'AL', label: 'Shqipëri (AL)', flag: '🇦🇱' },
  { value: 'XK', label: 'Kosovë (XK)', flag: '🇽🇰' },
  { value: 'MK', label: 'Maqedoni (MK)', flag: '🇲🇰' },
  { value: 'ME', label: 'Mal i Zi (ME)', flag: '🇲🇪' },
];

// VAT rates by country
const VAT_RATES = {
  AL: [{ value: 0, label: '0%' }, { value: 6, label: '6%' }, { value: 10, label: '10%' }, { value: 20, label: '20%' }],
  XK: [{ value: 0, label: '0%' }, { value: 8, label: '8%' }, { value: 18, label: '18%' }],
  MK: [{ value: 0, label: '0%' }, { value: 5, label: '5%' }, { value: 18, label: '18%' }],
  ME: [{ value: 0, label: '0%' }, { value: 7, label: '7%' }, { value: 21, label: '21%' }],
};

const DEFAULT_VAT = { AL: 20, XK: 18, MK: 18, ME: 21 };
const DEFAULT_CURRENCY = { AL: 'ALL', XK: 'EUR', MK: 'MKD', ME: 'EUR' };

// Business ID hints
const BUSINESS_ID_HINTS = {
  AL: 'NUIS/NIPT (psh. K12345678A)',
  XK: 'NRB (8-9 shifra)',
  MK: 'EDN/EMBS (13 shifra)',
  ME: 'PIB/Tax ID (8 shifra)',
};

// Expense categories
const EXPENSE_CATEGORIES = [
  { value: 'GOODS_INVENTORY', label: 'Mallra/Inventar' },
  { value: 'SERVICES', label: 'Shërbime' },
  { value: 'RENT', label: 'Qira' },
  { value: 'FUEL', label: 'Karburant' },
  { value: 'TELECOM', label: 'Telekom/Internet' },
  { value: 'TRAVEL', label: 'Udhëtime' },
  { value: 'OTHER', label: 'Të tjera' },
];

// Deductibility options
const DEDUCTIBILITY = [
  { value: 'DEDUCTIBLE', label: 'E zbritshme' },
  { value: 'PARTIAL', label: 'Pjesërisht e zbritshme' },
  { value: 'NON_DEDUCTIBLE', label: 'Jo e zbritshme' },
];

// Payment methods
const PAYMENT_METHODS = [
  { value: 'BANK', label: 'Bankë' },
  { value: 'CASH', label: 'Cash' },
  { value: 'CARD', label: 'Kartelë' },
];

// Currencies
const CURRENCIES = [
  { value: 'EUR', label: '€ Euro', symbol: '€' },
  { value: 'ALL', label: 'L Lek', symbol: 'L' },
  { value: 'MKD', label: 'ден Denar', symbol: 'ден' },
];

const ProInvoiceForm = ({
  isOpen,
  onClose,
  onSave,
  invoice = null,  // null = create new, object = edit existing
  userId,
  userRole = 'business',
  loading = false
}) => {
  const isAccountant = userRole === 'accountant' || userRole === 'kontabilist_pro';
  const isEditing = !!invoice;
  
  // Form state
  const [form, setForm] = useState({
    // Block A: Supplier
    supplier_name: '',
    supplier_country: 'AL',
    supplier_business_id: '',
    supplier_vat_registered: false,
    supplier_invoice_number: '',
    
    // Block B: Details
    invoice_date: new Date().toISOString().split('T')[0],
    invoice_type: 'PURCHASE',
    description_activity: '',
    
    // Block C: Values
    currency: 'EUR',
    net_amount: '',
    vat_rate: 20,
    vat_amount: '',
    vat_manual_override: false,
    
    // Block D: Classification
    expense_category: 'OTHER',
    deductibility: 'DEDUCTIBLE',
    notes_internal: '',
    
    // Block E: Payment
    payment_method: 'BANK',
    payment_status: 'UNPAID',
    payment_date: '',
    payment_ref: '',
  });
  
  const { toast } = useToast();
  const [validation, setValidation] = useState({});
  const [businessIdWarning, setBusinessIdWarning] = useState(null);
  const [saving, setSaving] = useState(false);
  
  // Duplicate detection state
  const [duplicateWarning, setDuplicateWarning] = useState(null);
  
  // File upload state
  const cameraInputRef = useRef(null);  // For camera capture (mobile)
  const fileInputRef = useRef(null);    // For gallery/file picker
  const [selectedFile, setSelectedFile] = useState(null);
  const [filePreview, setFilePreview] = useState(null);
  const [uploadedAttachment, setUploadedAttachment] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState(null);
  const [ocrApplied, setOcrApplied] = useState(false);
  
  // OCR confidence tracking
  const [ocrConfidenceWarning, setOcrConfidenceWarning] = useState(false);
  const [ocrConfidenceScore, setOcrConfidenceScore] = useState(1.0);
  
  // Track which fields user has manually touched (to avoid overwriting)
  const [touchedFields, setTouchedFields] = useState({});
  
  // Track which fields have LOW confidence from OCR (show warning)
  const [lowConfidenceFields, setLowConfidenceFields] = useState({});

  // Reset state when modal opens/closes
  useEffect(() => {
    if (isOpen) {
      setTouchedFields({});
      setLowConfidenceFields({});
      setOcrApplied(false);
      setOcrConfidenceWarning(false);
      setOcrConfidenceScore(1.0);
      setUploadedAttachment(null);
      setSelectedFile(null);
      setFilePreview(null);
      setUploadError(null);
    }
  }, [isOpen]);

  // Initialize form when invoice changes
  useEffect(() => {
    if (invoice) {
      setForm({
        supplier_name: invoice.supplier_name || invoice.furnitori || '',
        supplier_country: invoice.supplier_country || 'AL',
        supplier_business_id: invoice.supplier_business_id || invoice.supplier_tax_id || '',
        supplier_vat_registered: invoice.supplier_vat_registered || false,
        supplier_invoice_number: invoice.supplier_invoice_number || '',
        invoice_date: invoice.invoice_date || invoice.date || '',
        invoice_type: invoice.invoice_type || 'PURCHASE',
        description_activity: invoice.description_activity || invoice.pershkrimi || '',
        currency: invoice.currency || 'EUR',
        net_amount: invoice.net_amount?.toString() || '',
        vat_rate: invoice.vat_rate ?? DEFAULT_VAT[invoice.supplier_country || 'AL'],
        vat_amount: invoice.vat_amount?.toString() || '',
        vat_manual_override: invoice.vat_manual_override || false,
        expense_category: invoice.expense_category || 'OTHER',
        deductibility: invoice.deductibility || 'DEDUCTIBLE',
        notes_internal: invoice.notes_internal || invoice.business_note || '',
        payment_method: invoice.payment_method || 'BANK',
        payment_status: invoice.payment_status || 'UNPAID',
        payment_date: invoice.payment_date || '',
        payment_ref: invoice.payment_ref || '',
      });
    } else {
      // Reset for new invoice
      setForm(prev => ({
        ...prev,
        supplier_name: '',
        supplier_business_id: '',
        supplier_invoice_number: '',
        description_activity: '',
        net_amount: '',
        vat_amount: '',
        notes_internal: '',
        payment_date: '',
        payment_ref: '',
        invoice_date: new Date().toISOString().split('T')[0],
      }));
      // Reset upload state for new invoice
      setSelectedFile(null);
      setFilePreview(null);
      setUploadedAttachment(null);
      setUploadError(null);
    }
  }, [invoice, isOpen]);

  // Handle file selection and auto-upload
  const handleFileSelect = async (e) => {
    console.log('📁 [FILE] handleFileSelect triggered');
    
    let file = e.target.files?.[0];
    if (!file) {
      console.log('❌ [FILE] No file selected');
      return;
    }
    
    console.log(`📁 [FILE] Selected: ${file.name}, type=${file.type}, size=${file.size}`);
    
    // MOBILE CAMERA FIX: Ensure file has proper name and type
    file = ensureProperFile(file);
    
    // Validate file type (be permissive for mobile camera captures)
    const validTypes = ['image/jpeg', 'image/jpg', 'image/png', 'application/pdf', 'image/heic', 'image/heif'];
    const isImage = file.type.startsWith('image/') || !file.type || file.type === 'application/octet-stream';
    const isPdf = file.type === 'application/pdf';
    
    if (!validTypes.includes(file.type) && !isImage) {
      console.log('❌ [FILE] Invalid file type:', file.type);
      setUploadError('Tipi i skedarit nuk lejohet. Lejohen: JPG, PNG, PDF');
      return;
    }
    
    // Validate file size (max 10MB)
    if (file.size > 10 * 1024 * 1024) {
      console.log('❌ [FILE] File too large:', file.size);
      setUploadError('Skedari është shumë i madh. Max: 10MB');
      return;
    }
    
    setUploadError(null);
    
    // MOBILE: Normalize image for better OCR (fix EXIF orientation, resize)
    let normalizedFile = file;
    if (isImage && !isPdf) {
      try {
        console.log('📸 [FILE] Normalizing image...');
        normalizedFile = await normalizeImageForOcr(file);
        console.log(`📸 [FILE] Normalized: name=${normalizedFile.name}, type=${normalizedFile.type}, size=${Math.round(normalizedFile.size/1024)}KB`);
      } catch (err) {
        console.warn('⚠️ [FILE] Normalization failed:', err);
        normalizedFile = file;
      }
    }
    
    setSelectedFile(normalizedFile);
    
    // Create preview for images
    if (normalizedFile.type && normalizedFile.type.startsWith('image/')) {
      const reader = new FileReader();
      reader.onload = (ev) => setFilePreview(ev.target.result);
      reader.readAsDataURL(normalizedFile);
    } else {
      setFilePreview(null);
    }
    
    // AUTO-UPLOAD immediately after selection - call directly, don't check uploading flag
    console.log('🚀 [FILE] Starting OCR upload...');
    await doOcrUpload(normalizedFile);
  };
  
  // Upload file to server and auto-fill form with OCR data
  const doOcrUpload = async (file) => {
    if (!file) {
      console.log('❌ [OCR] No file to upload');
      return;
    }
    
    console.log('🚀 [OCR] ========== STARTING OCR UPLOAD ==========');
    console.log('🚀 [OCR] File:', file.name, 'Type:', file.type, 'Size:', file.size);
    console.log('🚀 [OCR] API endpoint:', `${API}/invoices/upload`);
    
    setUploading(true);
    setUploadError(null);
    setLowConfidenceFields({});
    setOcrApplied(false); // Reset OCR status
    
    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('user_id', userId);
      
      console.log('📤 [OCR] Sending POST request to:', `${API}/invoices/upload`);
      
      // Use fetch instead of axios for more explicit control
      const fetchResponse = await fetch(`${API}/invoices/upload`, {
        method: 'POST',
        body: formData
      });
      
      console.log('📥 [OCR] Fetch response status:', fetchResponse.status);
      
      if (!fetchResponse.ok) {
        throw new Error(`HTTP error! status: ${fetchResponse.status}`);
      }
      
      const responseData = await fetchResponse.json();
      console.log('📥 [OCR] Response data:', JSON.stringify(responseData, null, 2));
      
      if (responseData.ok) {
        // Set uploaded attachment ONLY after successful response
        setUploadedAttachment({
          invoice_id: responseData.invoice_id,
          filename: file.name,
          type: file.type,
          size: file.size
        });
        
        // ============================================
        // OCR AUTO-FILL with CONFIDENCE CHECKING
        // ============================================
        const ocrData = responseData.extracted_fields || {};
        const ocrConfidence = responseData.confidence || {};
        
        console.log('🔍 [OCR] Extracted fields:', JSON.stringify(ocrData, null, 2));
        console.log('🔍 [OCR] Confidence levels:', JSON.stringify(ocrConfidence, null, 2));
        console.log('🔍 [OCR] Touched fields (protected):', JSON.stringify(touchedFields, null, 2));
        
        const autoFillData = {};
        const lowConfFields = {};
        
        // Helper: Check confidence level (used for warnings only, not blocking)
        const isLowConfidence = (fieldKey) => {
          const conf = ocrConfidence[fieldKey];
          return conf === 'LOW';
        };
        
        // ============================================
        // APPLY OCR DATA - ALWAYS fill if data exists
        // Show warnings for LOW confidence, but still fill
        // ============================================
        
        console.log('🔍 [OCR DEBUG] Starting auto-fill mapping...');
        console.log('🔍 [OCR DEBUG] Raw ocrData:', JSON.stringify(ocrData, null, 2));
        console.log('🔍 [OCR DEBUG] Touched fields:', JSON.stringify(touchedFields, null, 2));
        
        // Supplier Name - ALWAYS fill if present
        if (ocrData.supplier_name && !touchedFields.supplier_name) {
          autoFillData.supplier_name = String(ocrData.supplier_name);
          if (isLowConfidence('supplier_name')) lowConfFields.supplier_name = true;
          console.log('✅ [OCR] Mapped supplier_name:', autoFillData.supplier_name);
        }
        
        // Supplier Tax ID - ALWAYS fill if present
        if (ocrData.supplier_tax_id && !touchedFields.supplier_business_id) {
          autoFillData.supplier_business_id = String(ocrData.supplier_tax_id);
          if (isLowConfidence('supplier_tax_id')) lowConfFields.supplier_business_id = true;
          console.log('✅ [OCR] Mapped supplier_business_id:', autoFillData.supplier_business_id);
        }
        
        // Invoice Number - ALWAYS fill if present
        if (ocrData.invoice_number && !touchedFields.supplier_invoice_number) {
          autoFillData.supplier_invoice_number = String(ocrData.invoice_number);
          if (isLowConfidence('invoice_number')) lowConfFields.supplier_invoice_number = true;
          console.log('✅ [OCR] Mapped supplier_invoice_number:', autoFillData.supplier_invoice_number);
        }
        
        // Invoice Date - ALWAYS fill if present (ensure YYYY-MM-DD format)
        if (ocrData.invoice_date && !touchedFields.invoice_date) {
          let dateVal = String(ocrData.invoice_date);
          // Normalize date format for input[type="date"] which expects YYYY-MM-DD
          if (dateVal && !dateVal.match(/^\d{4}-\d{2}-\d{2}$/)) {
            // Try to parse DD/MM/YYYY or DD.MM.YYYY
            const parts = dateVal.split(/[/.\-]/);
            if (parts.length === 3) {
              const [d, m, y] = parts;
              if (d.length <= 2 && m.length <= 2) {
                dateVal = `${y.length === 2 ? '20' + y : y}-${m.padStart(2, '0')}-${d.padStart(2, '0')}`;
              }
            }
          }
          autoFillData.invoice_date = dateVal;
          if (isLowConfidence('invoice_date')) lowConfFields.invoice_date = true;
          console.log('✅ [OCR] Mapped invoice_date:', autoFillData.invoice_date);
        }
        
        // Net Amount - ALWAYS fill if present
        if (ocrData.net_amount != null && !touchedFields.net_amount) {
          autoFillData.net_amount = String(ocrData.net_amount);
          if (isLowConfidence('net_amount')) lowConfFields.net_amount = true;
          console.log('✅ [OCR] Mapped net_amount:', autoFillData.net_amount);
        }
        
        // VAT Amount - ALWAYS fill if present
        if (ocrData.vat_amount != null && !touchedFields.vat_amount) {
          autoFillData.vat_amount = String(ocrData.vat_amount);
          if (isLowConfidence('vat_amount')) lowConfFields.vat_amount = true;
          console.log('✅ [OCR] Mapped vat_amount:', autoFillData.vat_amount);
        }
        
      // Total Amount -> Calculate net if net not available
if (
  ocrData.total_amount != null &&
  !autoFillData.net_amount &&
  !touchedFields.net_amount
) {
  const total = parseFloat(ocrData.total_amount) || 0;
  const vatRate = Number(ocrData.vat_rate ?? form.vat_rate ?? 18);
  const calculatedNet = total / (1 + vatRate / 100);

  autoFillData.net_amount = calculatedNet.toFixed(2);
  if (isLowConfidence('total_amount')) lowConfFields.net_amount = true;
  console.log('✅ [OCR] Calculated net_amount from total:', autoFillData.net_amount);

  // Vetëm nëse vat_amount s'ka ardhë dhe user s'e ka prekur
  if (!autoFillData.vat_amount && !touchedFields.vat_amount) {
    autoFillData.vat_amount = (total - calculatedNet).toFixed(2);
    console.log('✅ [OCR] Calculated vat_amount:', autoFillData.vat_amount);
  }
}
        
        // VAT Rate - ALWAYS fill if present
        if (ocrData.vat_rate != null && !touchedFields.vat_rate) {
          autoFillData.vat_rate = parseInt(ocrData.vat_rate) || 18;
          console.log('✅ [OCR] Mapped vat_rate:', autoFillData.vat_rate);
        }
        
        // Currency - ALWAYS fill if present
        if (ocrData.currency && !touchedFields.currency) {
          autoFillData.currency = String(ocrData.currency);
          console.log('✅ [OCR] Mapped currency:', autoFillData.currency);
        }
        
        // ============================================
        // COUNTRY AUTO-SET - CRITICAL FOR USER
        // ============================================
        // Try from OCR first
        let detectedCountry = ocrData.country_code;
        
        // If no country from OCR, try to infer from raw text
        if (!detectedCountry) {
          const rawText = (responseData.raw_text_excerpt || '').toLowerCase();
          if (rawText.includes('kosovo') || rawText.includes('kosov') || rawText.includes('prishtina') || rawText.includes('+383')) {
            detectedCountry = 'XK';
          } else if (rawText.includes('albania') || rawText.includes('shqipëri') || rawText.includes('tiranë') || rawText.includes('+355')) {
            detectedCountry = 'AL';
          } else if (rawText.includes('macedonia') || rawText.includes('shkup') || rawText.includes('+389')) {
            detectedCountry = 'MK';
          } else if (rawText.includes('montenegro') || rawText.includes('podgorica') || rawText.includes('+382')) {
            detectedCountry = 'ME';
          }
          if (detectedCountry) {
            console.log('🌍 [OCR] Inferred country from raw text:', detectedCountry);
          }
        }
        
        if (detectedCountry && !touchedFields.supplier_country) {
          // Validate country code
          const validCountries = ['AL', 'XK', 'MK', 'ME'];
          if (validCountries.includes(detectedCountry.toUpperCase())) {
            autoFillData.supplier_country = detectedCountry.toUpperCase();
            if (isLowConfidence('country_code')) lowConfFields.supplier_country = true;
            console.log('🌍 [OCR] AUTO-SET country to:', autoFillData.supplier_country);
          }
        }
        
        console.log('✅ [OCR] Final auto-fill data to apply:', JSON.stringify(autoFillData, null, 2));
        console.log('⚠️ [OCR] Low confidence fields:', Object.keys(lowConfFields));
        
        // Apply auto-fill to form state
        const fieldsToFill = Object.keys(autoFillData).length;
        if (fieldsToFill > 0) {
          setForm(prev => {
            console.log('📝 [OCR] Form BEFORE update:', JSON.stringify(prev, null, 2));
            const nextState = { ...prev, ...autoFillData };
            console.log('📝 [OCR] Form AFTER update:', JSON.stringify(nextState, null, 2));
            return nextState;
          });
          setOcrApplied(true);
          console.log(`✅ [OCR] Successfully applied ${fieldsToFill} fields to form`);
        } else {
          console.log('⚠️ [OCR] No fields to auto-fill');
        }
        
        // Set low confidence warnings
        setLowConfidenceFields(lowConfFields);
        
        // Show appropriate toast
        const hasLowConf = Object.keys(lowConfFields).length > 0;
        const filledCount = Object.keys(autoFillData).length;
        
        if (filledCount > 0 && hasLowConf) {
          toast({
            title: "⚠️ OCR u aplikua",
            description: `U plotësuan ${filledCount} fusha. Verifiko fushat me shenjë paralajmërimi.`,
            variant: "default",
          });
        } else if (filledCount > 0) {
          toast({
            title: "✅ OCR Auto-Fill",
            description: `U plotësuan ${filledCount} fusha automatikisht. Kontrollo dhe ruaj.`,
          });
        } else if (hasLowConf) {
          toast({
            title: "⚠️ OCR me besueshmëri të ulët",
            description: "Fushat nuk u plotësuan automatikisht. Plotësoji manualisht.",
            variant: "default",
          });
        } else {
          toast({
            title: "ℹ️ OCR",
            description: "Nuk u gjetën të dhëna në faturë. Plotëso manualisht.",
            variant: "default",
          });
        }
        
        // CALCULATE OCR CONFIDENCE SCORE
        // Start at 1.0, subtract 0.2 for each missing key field
        let confidenceScore = 1.0;
        const keyFields = ['supplier_name', 'invoice_number', 'invoice_date', 'total_amount'];
        keyFields.forEach(field => {
          if (!ocrData[field] && !autoFillData[field.replace('total_amount', 'net_amount')]) {
            confidenceScore -= 0.2;
          }
        });
        // Additional penalty for LOW confidence fields
        Object.values(ocrConfidence).forEach(conf => {
          if (conf === 'LOW') confidenceScore -= 0.1;
        });
        confidenceScore = Math.max(0, Math.min(1, confidenceScore));
        setOcrConfidenceScore(confidenceScore);
        
        // Show warning banner if confidence < 0.6 or key fields missing
        const hasMissingKeyFields = keyFields.some(f => !ocrData[f] && !autoFillData[f === 'total_amount' ? 'net_amount' : f]);
        setOcrConfidenceWarning(confidenceScore < 0.6 || hasMissingKeyFields);
        
        // Clear file selection after successful upload
        setSelectedFile(null);
        if (fileInputRef.current) fileInputRef.current.value = '';
        if (cameraInputRef.current) cameraInputRef.current.value = '';
      }
    } catch (err) {
      console.error('❌ [OCR] Upload error:', err);
      
      // Check if it's a rate limit or trial limit error
      if (err.message && err.message.includes('429')) {
        setUploadError('Shumë kërkesa. Provo përsëri pas pak.');
        toast({
          title: "⚠️ Limit i arritur",
          description: "Shumë kërkesa OCR. Provo përsëri pas 1 minute.",
          variant: "default",
        });
      } else if (err.message && err.message.includes('403')) {
        setUploadError('Limiti i provës është arritur.');
        toast({
          title: "⚠️ Limit i provës",
          description: "Aktivizo planin për të vazhduar me ngarkime.",
          variant: "default",
        });
      } else {
        setUploadError(err.message || 'Gabim në ngarkim');
        toast({
          title: "❌ Gabim OCR",
          description: "Ngarkimi dështoi. Provo përsëri.",
          variant: "destructive",
        });
      }
    } finally {
      setUploading(false);
    }
  };

  // Legacy upload handler (kept for manual upload button if needed)
  const handleUploadFile = async () => {
    if (selectedFile) {
      await doOcrUpload(selectedFile);
    }
  };
  
  // Remove uploaded attachment
  const handleRemoveAttachment = () => {
    setUploadedAttachment(null);
    setSelectedFile(null);
    setFilePreview(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
    if (cameraInputRef.current) cameraInputRef.current.value = '';
  };

  // Track when user manually touches a field (to protect from OCR overwrite)
  const markFieldTouched = (fieldName) => {
    setTouchedFields(prev => ({ ...prev, [fieldName]: true }));
  };

  // Handle form field change with touched tracking
  const handleFieldChange = (fieldName, value) => {
    markFieldTouched(fieldName);
    setForm(prev => ({ ...prev, [fieldName]: value }));
  };

  // Handle country change - update defaults
  const handleCountryChange = (country) => {
    setForm(prev => ({
      ...prev,
      supplier_country: country,
      vat_rate: DEFAULT_VAT[country],
       currency: prev.currency || DEFAULT_CURRENCY[country],
    }));
    setBusinessIdWarning(null);
  };

  // Calculate VAT amount
  const calculateVat = useCallback(() => {
    if (form.vat_manual_override) return;
    const net = parseFloat(form.net_amount) || 0;
    const rate = form.vat_rate || 0;
    const vatAmount = Math.round(net * (rate / 100) * 100) / 100;
    setForm(prev => ({ ...prev, vat_amount: vatAmount.toString() }));
  }, [form.net_amount, form.vat_rate, form.vat_manual_override]);

  useEffect(() => {
    calculateVat();
  }, [calculateVat]);

  // Calculated total
  const netAmount = parseFloat(form.net_amount) || 0;
  const vatAmount = parseFloat(form.vat_amount) || 0;
  const totalWithVat = netAmount + vatAmount;

  // Get currency symbol
  const currencySymbol = CURRENCIES.find(c => c.value === form.currency)?.symbol || '€';

  // Validate business ID (soft validation)
  const validateBusinessId = async () => {
    if (!form.supplier_business_id) {
      setBusinessIdWarning(null);
      return;
    }
    
    try {
      const res = await axios.post(`${API}/invoice-validate-business-id`, null, {
        params: {
          country: form.supplier_country,
          business_id: form.supplier_business_id
        }
      });
      setBusinessIdWarning(res.data.valid ? null : res.data.warning);
    } catch (err) {
      setBusinessIdWarning(null);
    }
  };

  // Validate form
  const validate = () => {
    const errors = {};
    
    if (!form.supplier_name.trim()) errors.supplier_name = 'E detyrueshme';
    if (!form.supplier_business_id.trim()) errors.supplier_business_id = 'E detyrueshme';
    if (!form.supplier_invoice_number.trim()) errors.supplier_invoice_number = 'E detyrueshme';
    if (!form.invoice_date) errors.invoice_date = 'E detyrueshme';
    if (!form.net_amount || parseFloat(form.net_amount) <= 0) errors.net_amount = 'Duhet > 0';
    
    setValidation(errors);
    return Object.keys(errors).length === 0;
  };

  // Handle save
  const handleSave = async () => {
    if (!validate()) return;
    
    setSaving(true);
    setDuplicateWarning(null);
    
    try {
      const payload = {
        user_id: userId,
        // Block A
        supplier_name: form.supplier_name,
        supplier_country: form.supplier_country,
        supplier_business_id: form.supplier_business_id,
        supplier_vat_registered: form.supplier_vat_registered,
        supplier_invoice_number: form.supplier_invoice_number,
        // Block B
        invoice_date: form.invoice_date,
        invoice_type: form.invoice_type,
        description_activity: form.description_activity,
        // Block C
        currency: form.currency,
        net_amount: parseFloat(form.net_amount),
        vat_rate: form.vat_rate,
        vat_amount: form.vat_manual_override ? parseFloat(form.vat_amount) : null,
        vat_manual_override: form.vat_manual_override,
        // Block D
        expense_category: form.expense_category,
        deductibility: form.deductibility,
        notes_internal: form.notes_internal,
        // Block E
        payment_method: form.payment_method,
        payment_status: form.payment_status,
        payment_date: form.payment_status === 'PAID' ? form.payment_date : null,
        payment_ref: form.payment_ref,
        // Attachment (if uploaded)
        attachment_invoice_id: uploadedAttachment?.invoice_id || null,
        original_filename: uploadedAttachment?.filename || null,
      };
      
      if (onSave) {
        const result = await onSave(payload, invoice?.id);
        
        // Check for duplicate warning in response
        if (result?.potential_duplicate) {
          toast({
            title: "⚠️ Faturë e dyshimtë",
            description: result.duplicate_warning || "Kjo faturë mund të jetë e dyfishtë. Verifikoni para se të vazhdoni.",
            variant: "default",
          });
        }
        
        // Check for rate limit / trial limit errors
        if (result?.code === "RATE_LIMIT") {
          toast({
            title: "⚠️ Limit i arritur",
            description: result.message,
            variant: "default",
          });
          return; // Don't close modal
        }
        
        if (result?.code === "TRIAL_LIMIT") {
          toast({
            title: "⚠️ Limit i provës",
            description: result.message,
            variant: "default",
          });
          return; // Don't close modal
        }
      }
      
      onClose();
    } catch (err) {
      console.error('Save error:', err);
      
      // Handle API errors
      if (err.response?.data?.code === "TRIAL_LIMIT") {
        toast({
          title: "⚠️ Limit i provës",
          description: err.response.data.message,
          variant: "default",
        });
      } else if (err.response?.data?.code === "RATE_LIMIT") {
        toast({
          title: "⚠️ Shumë kërkesa",
          description: err.response.data.message,
          variant: "default",
        });
      } else {
        toast({
          title: "❌ Gabim",
          description: "Ruajtja dështoi. Provo përsëri.",
          variant: "destructive",
        });
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Receipt className="w-5 h-5 text-emerald-600" />
            {isEditing ? 'Edito Faturën' : 'Faturë e Re (PRO)'}
          </DialogTitle>
          <DialogDescription>
            Plotësoni të dhënat për deklarim tatimor
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-6 py-4">
          {/* Upload Section - Only for BUSINESS users and new invoices */}
          {!isAccountant && !isEditing && (
            <div className="space-y-3 p-4 bg-gradient-to-r from-blue-50 to-indigo-50 rounded-lg border border-blue-200">
              <h3 className="font-medium flex items-center gap-2 text-blue-700">
                <Upload className="w-4 h-4" />
                Ngarko dokument (Foto/PDF)
                <Badge variant="secondary" className="text-xs">Opsional</Badge>
              </h3>
              
              {/* OCR Auto-Fill Success Indicator */}
              {ocrApplied && (
                <div className="flex items-center gap-2 p-2 bg-purple-50 rounded-md border border-purple-200 text-purple-700 text-sm">
                  <Sparkles className="w-4 h-4" />
                  <span>Fushat u plotësuan automatikisht nga OCR. Kontrollo dhe ruaj.</span>
                </div>
              )}
              
              {/* HIDDEN INPUT 1: Camera capture (mobile) - opens back camera */}
              <input
                ref={cameraInputRef}
                type="file"
                accept="image/*"
                capture="environment"
                onChange={handleFileSelect}
                className="hidden"
              />
              
              {/* HIDDEN INPUT 2: Gallery/File picker - no capture attribute */}
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*,application/pdf"
                onChange={handleFileSelect}
                className="hidden"
              />
              
              {/* Upload status display */}
              {uploadedAttachment ? (
                // Uploaded file display
                <div className="flex items-center justify-between p-3 bg-emerald-50 rounded-md border border-emerald-200">
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                    <div>
                      <p className="text-sm font-medium text-emerald-800">
                        {uploadedAttachment.filename}
                      </p>
                      <p className="text-xs text-emerald-600">
                        U ngarkua me sukses
                        {ocrApplied && ' • OCR u aplikua'}
                      </p>
                    </div>
                  </div>
                  {/* BUTTON – hap file picker */}
<Button
  size="sm"
  onClick={() => fileInputRef.current.click()}
>
  Ngarko dokument
</Button>

{/* HIDDEN FILE INPUT */}
<input
  ref={fileInputRef}
  type="file"
  accept="image/*,application/pdf"
  onChange={handleFileSelect}
  className="hidden"
/>
{/* REMOVE FILE BUTTON – shfaqet vetëm kur ka file */}
{uploadedAttachment && (
  <Button
    variant="ghost"
    onClick={handleRemoveAttachment}
    className="text-red-500 hover:text-red-700 hover:bg-red-50"
  >
    <Trash2 className="w-4 h-4" />
  </Button>
)}
                </div>
              ) : selectedFile ? (
                // Selected but not uploaded yet
                <div className="space-y-3">
                  <div className="flex items-center gap-3 p-3 bg-white rounded-md border">
                    {/* Preview for images */}
                    {filePreview ? (
                      <img 
                        src={filePreview} 
                        alt="Preview" 
                        className="w-16 h-16 object-cover rounded border"
                      />
                    ) : (
                      <div className="w-16 h-16 bg-slate-100 rounded border flex items-center justify-center">
                        <FileText className="w-8 h-8 text-slate-400" />
                      </div>
                    )}
                    <div className="flex-1">
                      <p className="text-sm font-medium truncate">{selectedFile.name}</p>
                      <p className="text-xs text-muted-foreground">
                        {selectedFile.type.includes('pdf') ? 'PDF' : 'Foto'} • {(selectedFile.size / 1024).toFixed(0)} KB
                      </p>
                    </div>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        setSelectedFile(null);
                        setFilePreview(null);
                        if (fileInputRef.current) fileInputRef.current.value = '';
                        if (cameraInputRef.current) cameraInputRef.current.value = '';
                      }}
                    >
                      <X className="w-4 h-4" />
                    </Button>
                  </div>
                  
                  <Button
                    size="sm"
                    onClick={handleUploadFile}
                    disabled={uploading}
                    className="w-full bg-blue-600 hover:bg-blue-700"
                  >
                    {uploading ? (
                      <>
                        <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                        Duke ngarkuar...
                      </>
                    ) : (
                      <>
                        <Upload className="w-4 h-4 mr-2" />
                        Ngarko në server
                      </>
                    )}
                  </Button>
                </div>
              ) : (
                // No file selected - show TWO buttons
                <div className="space-y-3">
                  {/* PRIMARY: Camera button (for mobile) */}
                  <div>
                    <Button
                      type="button"
                      onClick={() => cameraInputRef.current?.click()}
                      disabled={uploading}
                      className="w-full bg-blue-600 hover:bg-blue-700 text-white"
                      data-testid="camera-capture-btn"
                    >
                      {uploading ? (
                        <>
                          <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                          Duke procesuar...
                        </>
                      ) : (
                        <>
                          <FileImage className="w-4 h-4 mr-2" />
                          Bëj foto
                        </>
                      )}
                    </Button>
                    <p className="text-xs text-center text-muted-foreground mt-1">
                      Hap kamerën dhe fotografo faturën
                    </p>
                  </div>
                  
                  {/* SECONDARY: Gallery/File picker button */}
                  <div>
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => fileInputRef.current?.click()}
                      disabled={uploading}
                      className="w-full border-dashed border-2 border-blue-300 hover:border-blue-400 hover:bg-blue-50"
                      data-testid="file-upload-btn"
                    >
                      <Upload className="w-4 h-4 mr-2 text-blue-500" />
                      Ngarko nga galeria / PDF
                    </Button>
                    <p className="text-xs text-center text-muted-foreground mt-1">
                      Zgjidh foto ose PDF nga pajisja
                    </p>
                  </div>
                </div>
              )}
              
              {/* Error display */}
              {uploadError && (
                <div className="flex items-center gap-2 text-sm text-red-600">
                  <AlertTriangle className="w-4 h-4" />
                  {uploadError}
                </div>
              )}
              
              {/* OCR CONFIDENCE WARNING BANNER */}
              {ocrApplied && ocrConfidenceWarning && (
                <div className="p-3 bg-amber-50 border border-amber-200 rounded-md">
                  <div className="flex items-start gap-2">
                    <AlertTriangle className="w-5 h-5 text-amber-600 flex-shrink-0 mt-0.5" />
                    <div>
                      <p className="text-sm font-medium text-amber-800">
                        OCR nuk është i sigurt
                      </p>
                      <p className="text-xs text-amber-600 mt-0.5">
                        Ju lutem kontrolloni të dhënat para se të ruani.
                        {ocrConfidenceScore < 0.4 && ' Disa fusha mund të jenë gabim.'}
                      </p>
                    </div>
                  </div>
                </div>
              )}
              
              <p className="text-xs text-blue-600">
                Ngarkoni faturën origjinale për ta ruajtur bashkë me të dhënat. Formatet: JPG, PNG, PDF (max 10MB)
              </p>
            </div>
          )}

          {/* Block A: Supplier Info */}
          <div className="space-y-4 p-4 bg-slate-50 rounded-lg">
            <h3 className="font-medium flex items-center gap-2 text-slate-700">
              <Building2 className="w-4 h-4" />
              Furnitori
            </h3>
            
            <div className="grid grid-cols-2 gap-4">
              {/* Supplier Name */}
              <div className="space-y-1">
                <Label className="text-xs flex items-center gap-1">
                  Emri i Furnitorit *
                  {lowConfidenceFields.supplier_name && (
                    <span className="text-amber-500 text-[10px] flex items-center gap-0.5">
                      <AlertTriangle className="w-3 h-3" />
                      Kërkon verifikim
                    </span>
                  )}
                </Label>
                <Input
                  value={form.supplier_name}
                  onChange={(e) => handleFieldChange('supplier_name', e.target.value)}
                  placeholder="Emri i kompanisë"
                  className={`${validation.supplier_name ? 'border-red-500' : ''} ${lowConfidenceFields.supplier_name ? 'border-amber-300 bg-amber-50' : ''}`}
                />
                {validation.supplier_name && (
                  <span className="text-xs text-red-500">{validation.supplier_name}</span>
                )}
              </div>

              {/* Country */}
              <div className="space-y-1">
                <Label className="text-xs flex items-center gap-1">
                  Vendi *
                  {lowConfidenceFields.supplier_country && (
                    <span className="text-amber-500 text-[10px] flex items-center gap-0.5">
                      <AlertTriangle className="w-3 h-3" />
                      Zgjidhe manualisht
                    </span>
                  )}
                </Label>
                <select
                  value={form.supplier_country}
                  onChange={(e) => { markFieldTouched('supplier_country'); handleCountryChange(e.target.value); }}
                  className={`w-full p-2 border rounded-md text-sm ${lowConfidenceFields.supplier_country ? 'border-amber-300 bg-amber-50' : ''}`}
                >
                  {COUNTRIES.map(c => (
                    <option key={c.value} value={c.value}>{c.flag} {c.label}</option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
              {/* Business ID */}
              <div className="space-y-1">
                <Label className="text-xs flex items-center gap-1">
                  Business Identifier *
                  <span className="text-muted-foreground">({BUSINESS_ID_HINTS[form.supplier_country]})</span>
                  {lowConfidenceFields.supplier_business_id && (
                    <span className="text-amber-500 text-[10px] flex items-center gap-0.5 ml-1">
                      <AlertTriangle className="w-3 h-3" />
                      Kërkon verifikim
                    </span>
                  )}
                </Label>
                <Input
                  value={form.supplier_business_id}
                  onChange={(e) => handleFieldChange('supplier_business_id', e.target.value.toUpperCase())}
                  onBlur={validateBusinessId}
                  placeholder={BUSINESS_ID_HINTS[form.supplier_country]}
                  className={`${validation.supplier_business_id ? 'border-red-500' : businessIdWarning ? 'border-amber-500' : ''} ${lowConfidenceFields.supplier_business_id ? 'border-amber-300 bg-amber-50' : ''}`}
                />
                {validation.supplier_business_id && (
                  <span className="text-xs text-red-500">{validation.supplier_business_id}</span>
                )}
                {businessIdWarning && !validation.supplier_business_id && (
                  <span className="text-xs text-amber-600 flex items-center gap-1">
                    <AlertTriangle className="w-3 h-3" />
                    {businessIdWarning}
                  </span>
                )}
              </div>

              {/* Invoice Number */}
              <div className="space-y-1">
                <Label className="text-xs flex items-center gap-1">
                  Nr. Faturës së Furnitorit *
                  {lowConfidenceFields.supplier_invoice_number && (
                    <span className="text-amber-500 text-[10px] flex items-center gap-0.5">
                      <AlertTriangle className="w-3 h-3" />
                      Kërkon verifikim
                    </span>
                  )}
                </Label>
                <Input
                  value={form.supplier_invoice_number}
                  onChange={(e) => handleFieldChange('supplier_invoice_number', e.target.value)}
                  placeholder="F-00123"
                  className={`${validation.supplier_invoice_number ? 'border-red-500' : ''} ${lowConfidenceFields.supplier_invoice_number ? 'border-amber-300 bg-amber-50' : ''}`}
                />
                {validation.supplier_invoice_number && (
                  <span className="text-xs text-red-500">{validation.supplier_invoice_number}</span>
                )}
              </div>
            </div>

            {/* VAT Registered Toggle */}
            <div className="flex items-center gap-3">
              <Switch
                checked={form.supplier_vat_registered}
                onCheckedChange={(checked) => {
                  setForm({ ...form, supplier_vat_registered: checked });
                  if (!checked) setForm(prev => ({ ...prev, vat_rate: 0 }));
                }}
              />
              <Label className="text-sm">Furnitori është në TVSH?</Label>
            </div>
          </div>

          {/* Block B: Invoice Details */}
          <div className="space-y-4 p-4 bg-blue-50 rounded-lg">
            <h3 className="font-medium flex items-center gap-2 text-blue-700">
              <Calendar className="w-4 h-4" />
              Detajet e Faturës
            </h3>
            
            <div className="grid grid-cols-2 gap-4">
              {/* Date */}
              <div className="space-y-1">
                <Label className="text-xs flex items-center gap-1">
                  Data e Faturës *
                  {lowConfidenceFields.invoice_date && (
                    <span className="text-amber-500 text-[10px] flex items-center gap-0.5">
                      <AlertTriangle className="w-3 h-3" />
                      Kërkon verifikim
                    </span>
                  )}
                </Label>
                <Input
                  type="date"
                  value={form.invoice_date}
                  onChange={(e) => handleFieldChange('invoice_date', e.target.value)}
                  className={`${validation.invoice_date ? 'border-red-500' : ''} ${lowConfidenceFields.invoice_date ? 'border-amber-300 bg-amber-50' : ''}`}
                />
              </div>

              {/* Invoice Type */}
              <div className="space-y-1">
                <Label className="text-xs">Tipi *</Label>
                <select
                  value={form.invoice_type}
                  onChange={(e) => setForm({ ...form, invoice_type: e.target.value })}
                  className="w-full p-2 border rounded-md text-sm"
                >
                  <option value="PURCHASE">Blerje / Shpenzim</option>
                  <option value="SALE">Shitje / Të ardhura</option>
                </select>
              </div>
            </div>

            {/* Description */}
            <div className="space-y-1">
              <Label className="text-xs">Përshkrimi / Aktiviteti</Label>
              <Input
                value={form.description_activity}
                onChange={(e) => setForm({ ...form, description_activity: e.target.value })}
                placeholder="Për çfarë është kjo faturë?"
              />
            </div>
          </div>

          {/* Block C: Values - Calculator Style */}
          <div className="space-y-4 p-4 bg-emerald-50 rounded-lg">
            <h3 className="font-medium flex items-center gap-2 text-emerald-700">
              <Calculator className="w-4 h-4" />
              Vlerat
            </h3>
            
            <div className="grid grid-cols-3 gap-4">
              {/* Currency */}
              <div className="space-y-1">
                <Label className="text-xs">Valuta *</Label>
                <select
                  value={form.currency}
                  onChange={(e) => setForm({ ...form, currency: e.target.value })}
                  className="w-full p-2 border rounded-md text-sm"
                >
                  {CURRENCIES.map(c => (
                    <option key={c.value} value={c.value}>{c.label}</option>
                  ))}
                </select>
              </div>

              {/* Net Amount */}
              <div className="space-y-1">
                <Label className="text-xs flex items-center gap-1">
                  Shuma pa TVSH *
                  {lowConfidenceFields.net_amount && (
                    <span className="text-amber-500 text-[10px] flex items-center gap-0.5">
                      <AlertTriangle className="w-3 h-3" />
                      Verifiko
                    </span>
                  )}
                </Label>
                <div className="relative">
                  <Input
                    type="number"
                    step="0.01"
                    value={form.net_amount}
                    onChange={(e) => handleFieldChange('net_amount', e.target.value)}
                    className={`pr-8 ${validation.net_amount ? 'border-red-500' : ''} ${lowConfidenceFields.net_amount ? 'border-amber-300 bg-amber-50' : ''}`}
                    placeholder="0.00"
                  />
                  <span className="absolute right-2 top-2 text-sm text-muted-foreground">{currencySymbol}</span>
                </div>
                {validation.net_amount && (
                  <span className="text-xs text-red-500">{validation.net_amount}</span>
                )}
              </div>

              {/* VAT Rate */}
              <div className="space-y-1">
                <Label className="text-xs">Norma TVSH *</Label>
                <select
                  value={form.vat_rate}
                  onChange={(e) => { markFieldTouched('vat_rate'); setForm({ ...form, vat_rate: parseInt(e.target.value) }); }}
                  className="w-full p-2 border rounded-md text-sm"
                >
                  {VAT_RATES[form.supplier_country]?.map(r => (
                    <option key={r.value} value={r.value}>{r.label}</option>
                  ))}
                </select>
              </div>
            </div>

            {/* VAT Amount & Total - Calculator Display */}
            <div className="grid grid-cols-2 gap-4 pt-2 border-t border-emerald-200">
              {/* VAT Amount */}
              <div className="space-y-1">
                <div className="flex items-center justify-between">
                  <Label className="text-xs flex items-center gap-1">
                    TVSH
                    {lowConfidenceFields.vat_amount && (
                      <span className="text-amber-500 text-[10px] flex items-center gap-0.5">
                        <AlertTriangle className="w-3 h-3" />
                        Verifiko
                      </span>
                    )}
                  </Label>
                  <label className="flex items-center gap-1 text-xs text-muted-foreground">
                    <input
                      type="checkbox"
                      checked={form.vat_manual_override}
                      onChange={(e) => setForm({ ...form, vat_manual_override: e.target.checked })}
                      className="w-3 h-3"
                    />
                    Manuale
                  </label>
                </div>
                <div className="relative">
                  <Input
                    type="number"
                    step="0.01"
                    value={form.vat_amount}
                    onChange={(e) => handleFieldChange('vat_amount', e.target.value)}
                    disabled={!form.vat_manual_override}
                    className={`pr-8 bg-white ${lowConfidenceFields.vat_amount ? 'border-amber-300 bg-amber-50' : ''}`}
                  />
                  <span className="absolute right-2 top-2 text-sm text-muted-foreground">{currencySymbol}</span>
                </div>
              </div>

              {/* Total */}
              <div className="space-y-1">
                <Label className="text-xs">Total me TVSH</Label>
                <div className="p-2 bg-emerald-100 rounded-md text-lg font-bold text-emerald-800 text-right">
                  {totalWithVat.toLocaleString('sq-AL', { minimumFractionDigits: 2 })} {currencySymbol}
                </div>
              </div>
            </div>
          </div>

          {/* Block D: Classification */}
          <div className="space-y-4 p-4 bg-violet-50 rounded-lg">
            <h3 className="font-medium flex items-center gap-2 text-violet-700">
              <Receipt className="w-4 h-4" />
              Klasifikimi
            </h3>
            
            <div className="grid grid-cols-2 gap-4">
              {/* Expense Category */}
              <div className="space-y-1">
                <Label className="text-xs">Kategoria *</Label>
                <select
                  value={form.expense_category}
                  onChange={(e) => setForm({ ...form, expense_category: e.target.value })}
                  className="w-full p-2 border rounded-md text-sm"
                >
                  {EXPENSE_CATEGORIES.map(c => (
                    <option key={c.value} value={c.value}>{c.label}</option>
                  ))}
                </select>
              </div>

              {/* Deductibility */}
              <div className="space-y-1">
                <Label className="text-xs">Zbritja *</Label>
                <select
                  value={form.deductibility}
                  onChange={(e) => setForm({ ...form, deductibility: e.target.value })}
                  className="w-full p-2 border rounded-md text-sm"
                >
                  {DEDUCTIBILITY.map(d => (
                    <option key={d.value} value={d.value}>{d.label}</option>
                  ))}
                </select>
              </div>
            </div>

            {/* Notes Internal - BUSINESS ONLY */}
            {!isAccountant && (
              <div className="space-y-1">
                <Label className="text-xs flex items-center gap-1">
                  <Info className="w-3 h-3" />
                  Shënim i brendshëm (për kontabilistin)
                </Label>
                <Textarea
                  value={form.notes_internal}
                  onChange={(e) => setForm({ ...form, notes_internal: e.target.value })}
                  placeholder="Shënim opsional..."
                  rows={2}
                />
              </div>
            )}

            {/* Show notes as read-only for accountant if exists */}
            {isAccountant && invoice?.notes_internal && (
              <div className="p-3 bg-blue-100 rounded-md">
                <Label className="text-xs text-blue-700">Shënim nga biznesi:</Label>
                <p className="text-sm text-blue-900 mt-1">{invoice.notes_internal}</p>
              </div>
            )}
          </div>

          {/* Block E: Payment */}
          <div className="space-y-4 p-4 bg-amber-50 rounded-lg">
            <h3 className="font-medium flex items-center gap-2 text-amber-700">
              <CreditCard className="w-4 h-4" />
              Pagesa
            </h3>
            
            <div className="grid grid-cols-3 gap-4">
              {/* Payment Method */}
              <div className="space-y-1">
                <Label className="text-xs">Mënyra *</Label>
                <select
                  value={form.payment_method}
                  onChange={(e) => setForm({ ...form, payment_method: e.target.value })}
                  className="w-full p-2 border rounded-md text-sm"
                >
                  {PAYMENT_METHODS.map(m => (
                    <option key={m.value} value={m.value}>{m.label}</option>
                  ))}
                </select>
              </div>

              {/* Payment Status */}
              <div className="space-y-1">
                <Label className="text-xs">Statusi *</Label>
                <select
                  value={form.payment_status}
                  onChange={(e) => setForm({ ...form, payment_status: e.target.value })}
                  className="w-full p-2 border rounded-md text-sm"
                >
                  <option value="UNPAID">Pa paguar</option>
                  <option value="PAID">E paguar</option>
                </select>
              </div>

              {/* Payment Date - Only if PAID */}
              {form.payment_status === 'PAID' && (
                <div className="space-y-1">
                  <Label className="text-xs">Data e Pagesës</Label>
                  <Input
                    type="date"
                    value={form.payment_date}
                    onChange={(e) => setForm({ ...form, payment_date: e.target.value })}
                  />
                </div>
              )}
            </div>

            {/* Payment Reference */}
            <div className="space-y-1">
              <Label className="text-xs">Referenca / Transaksioni</Label>
              <Input
                value={form.payment_ref}
                onChange={(e) => setForm({ ...form, payment_ref: e.target.value })}
                placeholder="Nr. transaksioni bankar"
              />
            </div>
          </div>
        </div>

        <DialogFooter className="gap-2">
          <Button variant="outline" onClick={onClose} disabled={saving}>
            <X className="w-4 h-4 mr-1" />
            Anulo
          </Button>
          <Button 
            onClick={handleSave} 
            disabled={saving || loading}
            className="bg-emerald-600 hover:bg-emerald-700"
          >
            {saving ? (
              <>
                <Loader2 className="w-4 h-4 mr-1 animate-spin" />
                Duke ruajtur...
              </>
            ) : (
              <>
                <Save className="w-4 h-4 mr-1" />
                Ruaj Faturën
              </>
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default ProInvoiceForm;
