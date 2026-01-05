import { useState, useEffect } from "react";
import "@/App.css";
import axios from "axios";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { toast } from "sonner";
import { Toaster } from "@/components/ui/sonner";
import { FileText, Upload, Calendar, DollarSign, TrendingUp, AlertCircle, CheckCircle, Clock, Download, Lock } from "lucide-react";
import * as XLSX from 'xlsx';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

function App() {
  const [stats, setStats] = useState({ total: 0, pending: 0, approved: 0, problematic: 0 });
  const [invoices, setInvoices] = useState([]);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formData, setFormData] = useState({
    supplierName: "",
    invoiceNumber: "",
    invoiceDate: "",
    totalAmount: "",
    vatAmount: "",
    category: "",
  });
  const [selectedFile, setSelectedFile] = useState(null);
  const [isOcrProcessing, setIsOcrProcessing] = useState(false);
  const [vatError, setVatError] = useState("");
  const [duplicateWarning, setDuplicateWarning] = useState("");
  const [editingInvoice, setEditingInvoice] = useState(null);
  const [problemReason, setProblemReason] = useState("");
  const [accountantEmail, setAccountantEmail] = useState("");
  const [showEmailModal, setShowEmailModal] = useState(false);
  const [isSendingExcel, setIsSendingExcel] = useState(false);
  const [showUpgradeModal, setShowUpgradeModal] = useState(false);
  const [showCheckoutModal, setShowCheckoutModal] = useState(false);
  const [userPlan, setUserPlan] = useState("Fillestar"); // Plans: Fillestar, Biznes, Pro
  const [showPricingPage, setShowPricingPage] = useState(false);
  const [billingCycle, setBillingCycle] = useState("monthly"); // monthly or yearly

  // Fetch stats and invoices
  const fetchData = async () => {
    try {
      const [statsRes, invoicesRes] = await Promise.all([
        axios.get(`${API}/invoices/stats`),
        axios.get(`${API}/invoices`),
      ]);
      setStats(statsRes.data);
      setInvoices(invoicesRes.data);
    } catch (error) {
      console.error("Error fetching data:", error);
      toast.error("Gabim në ngarkimin e të dhënave");
    }
  };

  // Convert date from YYYY-MM-DD to DD.MM.YYYY
  const formatDateToKosovo = (dateStr) => {
    if (!dateStr) return "";
    // If already in DD.MM.YYYY format, return as is
    if (dateStr.includes('.')) return dateStr;
    // Otherwise convert from YYYY-MM-DD
    const date = new Date(dateStr);
    const day = String(date.getDate()).padStart(2, '0');
    const month = String(date.getMonth() + 1).padStart(2, '0');
    const year = date.getFullYear();
    return `${day}.${month}.${year}`;
  };

  // Convert date from DD.MM.YYYY to YYYY-MM-DD
  const formatDateToISO = (dateStr) => {
    if (!dateStr) return "";
    const parts = dateStr.split('.');
    if (parts.length === 3) {
      return `${parts[2]}-${parts[1]}-${parts[0]}`;
    }
    return dateStr;
  };

  useEffect(() => {
    fetchData();
    fetchAccountantEmail();
  }, []);

  // Fetch accountant email
  const fetchAccountantEmail = async () => {
    try {
      const response = await axios.get(`${API}/accountant-email`);
      if (response.data.email) {
        setAccountantEmail(response.data.email);
      }
    } catch (error) {
      console.error("Error fetching accountant email:", error);
    }
  };

  // Handle form input changes
  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));
    
    // VAT validation
    if (name === "vatAmount" || name === "totalAmount") {
      const total = name === "totalAmount" ? parseFloat(value) : parseFloat(formData.totalAmount);
      const vat = name === "vatAmount" ? parseFloat(value) : parseFloat(formData.vatAmount);
      
      if (vat < 0) {
        setVatError("TVSH nuk mund të jetë negative");
      } else if (vat > total) {
        setVatError("TVSH nuk mund të jetë më e madhe se shuma totale");
      } else {
        setVatError("");
      }
    }
    
    // Category suggestion when supplier name changes
    if (name === "supplierName" && value.length > 3 && !formData.category) {
      suggestCategory(value);
    }
  };

  // Suggest category based on supplier name
  const suggestCategory = async (supplierName) => {
    try {
      const response = await axios.get(`${API}/suggest-category`, {
        params: { supplierName }
      });
      if (response.data.suggestedCategory && response.data.suggestedCategory !== "Të tjera") {
        setFormData((prev) => ({ ...prev, category: response.data.suggestedCategory }));
      }
    } catch (error) {
      console.error("Category suggestion error:", error);
    }
  };

  // Handle category select
  const handleCategoryChange = (value) => {
    setFormData((prev) => ({ ...prev, category: value }));
  };

  // Handle file selection
  const handleFileChange = async (e) => {
    const file = e.target.files[0];
    if (file) {
      // Validate file type
      const allowedTypes = ["image/jpeg", "image/jpg", "image/png", "application/pdf"];
      if (!allowedTypes.includes(file.type)) {
        toast.error("Lloji i skedarit nuk lejohet. Vetëm JPG, PNG, PDF.");
        return;
      }
      // Validate file size (10MB)
      if (file.size > 10 * 1024 * 1024) {
        toast.error("Skedari është shumë i madh. Maksimumi 10MB.");
        return;
      }
      setSelectedFile(file);
      
      // Run OCR to extract data
      await processOCR(file);
    }
  };

  // Process OCR on file
  const processOCR = async (file) => {
    // Only process OCR for images (JPG, PNG)
    const ocrSupportedTypes = ["image/jpeg", "image/jpg", "image/png"];
    if (!ocrSupportedTypes.includes(file.type)) {
      // PDF or other file types - skip OCR, allow manual entry
      toast.info("Plotësoni fushat manualisht");
      return;
    }
    
    setIsOcrProcessing(true);
    try {
      const formData = new FormData();
      formData.append("file", file);

      const response = await axios.post(`${API}/ocr`, formData, {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      });

      if (response.data.success) {
        // Auto-fill extracted data
        // If date is in DD.MM.YYYY format, convert to YYYY-MM-DD for the date input
        let dateValue = response.data.invoiceDate || formData.invoiceDate;
        if (dateValue && dateValue.includes('.')) {
          dateValue = formatDateToISO(dateValue);
        }
        
        setFormData((prev) => ({
          ...prev,
          supplierName: response.data.supplierName || prev.supplierName,
          invoiceNumber: response.data.invoiceNumber || prev.invoiceNumber,
          invoiceDate: dateValue,
          totalAmount: response.data.totalAmount ? String(response.data.totalAmount) : prev.totalAmount,
          vatAmount: response.data.vatAmount ? String(response.data.vatAmount) : prev.vatAmount,
        }));
        
        // Suggest category based on supplier name
        if (response.data.supplierName && !formData.category) {
          suggestCategory(response.data.supplierName);
        }
        
        // Show success message if at least some data was extracted
        if (response.data.supplierName || response.data.invoiceNumber || response.data.totalAmount) {
          toast.success("Të dhënat u ekstraktuan automatikisht");
        }
      } else {
        // OCR failed, but allow manual entry
        toast.info("Plotësoni fushat manualisht");
      }
    } catch (error) {
      console.error("OCR error:", error);
      // Don't show error toast, just allow manual entry
      toast.info("Plotësoni fushat manualisht");
    } finally {
      setIsOcrProcessing(false);
    }
  };

  // Handle form submission
  const handleSubmit = async (e) => {
    e.preventDefault();
    
    // Validate required fields before submission
    const errors = [];
    if (!formData.supplierName) errors.push("Emri i furnitorit");
    if (!formData.invoiceDate) errors.push("Data e faturës");
    if (!formData.totalAmount || parseFloat(formData.totalAmount) <= 0) errors.push("Shuma totale");
    if (!formData.vatAmount || parseFloat(formData.vatAmount) < 0) errors.push("TVSH");
    if (!formData.category) errors.push("Kategoria");
    
    if (errors.length > 0) {
      toast.error(`Fushat e kërkuara mungojnë: ${errors.join(", ")}`);
      return;
    }
    
    // Final VAT validation
    if (vatError) {
      toast.error("Ju lutem korrigoni TVSH para se të vazhdoni");
      return;
    }
    
    setIsSubmitting(true);

    try {
      // Create FormData
      const formDataToSend = new FormData();
      formDataToSend.append("supplierName", formData.supplierName);
      formDataToSend.append("invoiceNumber", formData.invoiceNumber || "");
      
      // Send date in YYYY-MM-DD ISO format
      const isoDate = formData.invoiceDate;
      formDataToSend.append("invoiceDate", isoDate);
      
      formDataToSend.append("totalAmount", parseFloat(formData.totalAmount));
      formDataToSend.append("vatAmount", parseFloat(formData.vatAmount));
      formDataToSend.append("category", formData.category);
      
      if (selectedFile) {
        formDataToSend.append("file", selectedFile);
      }

      console.log(editingInvoice ? "=== UPDATING INVOICE ===" : "=== SUBMITTING INVOICE ===");
      console.log("Supplier:", formData.supplierName);
      console.log("Invoice Number:", formData.invoiceNumber || "(empty)");
      console.log("Date (ISO):", isoDate);
      console.log("Total Amount:", formData.totalAmount);
      console.log("VAT Amount:", formData.vatAmount);
      console.log("Category:", formData.category);
      console.log("File:", selectedFile ? selectedFile.name : "(none)");

      // Submit to API (create or update)
      let response;
      if (editingInvoice) {
        // Update existing invoice
        response = await axios.put(`${API}/invoices/${editingInvoice.id}`, formDataToSend, {
          headers: {
            "Content-Type": "multipart/form-data",
          },
        });
        console.log("=== INVOICE UPDATED ===");
      } else {
        // Create new invoice
        response = await axios.post(`${API}/invoices`, formDataToSend, {
          headers: {
            "Content-Type": "multipart/form-data",
          },
        });
        console.log("=== INVOICE CREATED ===");
      }

      console.log("Status Code:", 200);
      console.log("Response:", response.data);

      // Check if it was flagged as problematic
      if (response.data.status === "Me Probleme") {
        toast.warning("Fatura u ruajt si 'Me Probleme' - kontrolloni të dhënat");
      } else if (editingInvoice && editingInvoice.status === "Me Probleme" && response.data.status !== "Me Probleme") {
        toast.success("Fatura u përditësua dhe problemi u zgjidh!");
      } else if (editingInvoice) {
        toast.success("Fatura u përditësua me sukses");
      } else {
        toast.success("Fatura u ngarkua me sukses");
      }
      
      // Close modal and reset form
      setIsModalOpen(false);
      setFormData({
        supplierName: "",
        invoiceNumber: "",
        invoiceDate: "",
        totalAmount: "",
        vatAmount: "",
        category: "",
      });
      setSelectedFile(null);
      setVatError("");
      setDuplicateWarning("");
      setEditingInvoice(null);
      setProblemReason("");

      // Refresh data without page reload
      await fetchData();
    } catch (error) {
      console.error("=== INVOICE SUBMISSION ERROR ===");
      console.error("Error object:", error);
      
      if (error.response) {
        console.error("Status Code:", error.response.status);
        console.error("Response Data:", error.response.data);
        console.error("Response Headers:", error.response.headers);
        
        const errorMessage = error.response.data?.detail || error.response.data?.message || "Gabim në ngarkimin e faturës";
        toast.error(`Gabim: ${errorMessage}`);
      } else if (error.request) {
        console.error("No response received");
        console.error("Request:", error.request);
        toast.error("Nuk u mor përgjigje nga serveri. Kontrolloni lidhjen me internetin.");
      } else {
        console.error("Error message:", error.message);
        toast.error(`Gabim: ${error.message}`);
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  // Handle status update
  const handleStatusUpdate = async (invoiceId, newStatus) => {
    try {
      await axios.patch(`${API}/invoices/${invoiceId}`, { status: newStatus });
      toast.success("Statusi u përditësua me sukses");
      await fetchData();
    } catch (error) {
      console.error("Error updating status:", error);
      toast.error("Gabim në përditësimin e statusit");
    }
  };

  // Handle edit invoice
  const handleEditInvoice = (invoice) => {
    setEditingInvoice(invoice);
    
    // Determine problem reason
    let reason = "";
    if (invoice.status === "Me Probleme") {
      if (!invoice.supplierName) reason = "Mungon emri i furnitorit";
      else if (!invoice.invoiceDate) reason = "Mungon data e faturës";
      else if (!invoice.totalAmount || invoice.totalAmount <= 0) reason = "Shuma totale nuk është e vlefshme";
      else if (!invoice.vatAmount || invoice.vatAmount < 0) reason = "TVSH nuk është e vlefshme";
      else if (invoice.vatAmount > invoice.totalAmount) reason = "TVSH më e madhe se shuma totale";
      else if (!invoice.category) reason = "Mungon kategoria";
      else if (!invoice.vatValid) reason = "TVSH nuk është e vlefshme";
      else if (invoice.isDuplicate) reason = "Fatura e dyshimtë (duplikat)";
      else reason = "Të dhënat e papërfunduara ose të gabuara";
    }
    setProblemReason(reason);
    
    // Pre-fill form
    setFormData({
      supplierName: invoice.supplierName || "",
      invoiceNumber: invoice.invoiceNumber || "",
      invoiceDate: invoice.invoiceDate ? formatDateToISO(invoice.invoiceDate) : "",
      totalAmount: invoice.totalAmount ? String(invoice.totalAmount) : "",
      vatAmount: invoice.vatAmount ? String(invoice.vatAmount) : "",
      category: invoice.category || "",
    });
    
    setIsModalOpen(true);
  };

  // Handle Excel export
  const handleExportExcel = () => {
    // This function is replaced by handleSendToAccountant
    // Keeping for compatibility
  };

  // Handle send Excel to accountant
  const handleSendToAccountant = async () => {
    // Check if user has Pro plan
    if (userPlan !== "Pro") {
      setShowUpgradeModal(true);
      return;
    }

    // Check if email is saved
    if (!accountantEmail) {
      setShowEmailModal(true);
      return;
    }

    // Check if there are approved invoices
    const approvedCount = invoices.filter(inv => inv.status === "Aprovuar").length;
    if (approvedCount === 0) {
      toast.error("Nuk ka fatura të aproruara për të dërguar");
      return;
    }

    setIsSendingExcel(true);
    try {
      const response = await axios.post(`${API}/send-excel`, {
        accountantEmail: accountantEmail
      });

      if (response.data.success) {
        toast.success(`Excel u dërgua me sukses te kontabilisti (${response.data.invoiceCount} fatura)`);
      }
    } catch (error) {
      console.error("Error sending Excel:", error);
      const errorMsg = error.response?.data?.detail || "Gabim në dërgimin e Excel";
      toast.error(errorMsg);
    } finally {
      setIsSendingExcel(false);
    }
  };

  // Save accountant email
  const handleSaveAccountantEmail = async () => {
    if (!accountantEmail || !accountantEmail.includes('@')) {
      toast.error("Ju lutem vendosni një email të vlefshëm");
      return;
    }

    try {
      await axios.post(`${API}/accountant-email`, {
        email: accountantEmail
      });

      toast.success("Email-i u ruajt me sukses");
      setShowEmailModal(false);

      // Now send Excel
      setTimeout(() => {
        handleSendToAccountant();
      }, 500);
    } catch (error) {
      console.error("Error saving email:", error);
      toast.error("Gabim në ruajtjen e email-it");
    }
  };

  // Get status badge
  const getStatusBadge = (status) => {
    switch (status) {
      case "Në Pritje":
        return <Badge variant="secondary" className="flex items-center gap-1"><Clock className="h-3 w-3" /> {status}</Badge>;
      case "Aprovuar":
        return <Badge variant="default" className="bg-green-500 flex items-center gap-1"><CheckCircle className="h-3 w-3" /> {status}</Badge>;
      case "Me Probleme":
        return <Badge variant="destructive" className="flex items-center gap-1"><AlertCircle className="h-3 w-3" /> {status}</Badge>;
      default:
        return <Badge>{status}</Badge>;
    }
  };

  return (
    <div className="min-h-screen bg-gray-50">
      <Toaster position="top-right" />
      
      {/* Header */}
      <header className="bg-white shadow-sm border-b">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex items-center justify-between flex-wrap gap-3">
            <div className="flex items-center gap-3">
              <FileText className="h-6 w-6 sm:h-8 sm:w-8 text-blue-600" />
              <h1 className="text-xl sm:text-2xl font-bold text-gray-900">FinWise</h1>
            </div>
            <Button 
              onClick={() => setIsModalOpen(true)} 
              className="bg-blue-600 hover:bg-blue-700 text-sm sm:text-base"
              data-testid="upload-invoice-button"
            >
              <FileText className="mr-2 h-4 w-4" />
              <span className="hidden sm:inline">Ngarko Faturë (Foto / PDF)</span>
              <span className="sm:hidden">Shto Faturë</span>
            </Button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8">
        <h2 className="text-2xl sm:text-3xl font-bold text-gray-900 mb-4 sm:mb-6">Paneli Kryesor</h2>

        {/* Stats Cards */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-6 mb-6 sm:mb-8">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-xs sm:text-sm font-medium">Totali i Faturave</CardTitle>
              <FileText className="h-3 w-3 sm:h-4 sm:w-4 text-gray-600" />
            </CardHeader>
            <CardContent>
              <div className="text-xl sm:text-2xl font-bold">{stats.total}</div>
              <p className="text-[10px] sm:text-xs text-gray-600 mt-1">Të gjitha faturat</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-xs sm:text-sm font-medium">Në Pritje</CardTitle>
              <Clock className="h-3 w-3 sm:h-4 sm:w-4 text-yellow-600" />
            </CardHeader>
            <CardContent>
              <div className="text-xl sm:text-2xl font-bold">{stats.pending}</div>
              <p className="text-[10px] sm:text-xs text-gray-600 mt-1">Duke pritur aprovim</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-xs sm:text-sm font-medium">Aprovuar</CardTitle>
              <CheckCircle className="h-3 w-3 sm:h-4 sm:w-4 text-green-600" />
            </CardHeader>
            <CardContent>
              <div className="text-xl sm:text-2xl font-bold">{stats.approved}</div>
              <p className="text-[10px] sm:text-xs text-gray-600 mt-1">Fatura të aproruara</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-xs sm:text-sm font-medium">Me Probleme</CardTitle>
              <AlertCircle className="h-3 w-3 sm:h-4 sm:w-4 text-red-600" />
            </CardHeader>
            <CardContent>
              <div className="text-xl sm:text-2xl font-bold">{stats.problematic}</div>
              <p className="text-[10px] sm:text-xs text-gray-600 mt-1">Kërkojnë vëmendje</p>
            </CardContent>
          </Card>
        </div>

        {/* Invoices Table/Cards */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between flex-wrap gap-3">
              <div>
                <CardTitle>Lista e Faturave</CardTitle>
                <CardDescription>Menaxhoni dhe shikoni të gjitha faturat tuaja</CardDescription>
              </div>
              <div className="flex flex-col items-end gap-1">
                <Button 
                  onClick={handleSendToAccountant}
                  className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white"
                  disabled={isSendingExcel || invoices.filter(inv => inv.status === "Aprovuar").length === 0}
                >
                  <Download className="h-4 w-4" />
                  {isSendingExcel ? "Duke dërguar..." : "Dërgo Excel te Kontabilisti"}
                  {userPlan !== "Pro" && <Lock className="h-3 w-3 ml-1" />}
                </Button>
                {userPlan !== "Pro" && (
                  <span className="text-xs text-gray-500 flex items-center gap-1">
                    🔒 E disponueshme vetëm në planin Pro
                  </span>
                )}
              </div>
            </div>
          </CardHeader>
          <CardContent>
            {/* Desktop Table View (hidden on mobile) */}
            <div className="hidden md:block rounded-md border">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Furnitori</TableHead>
                    <TableHead>Numri</TableHead>
                    <TableHead>Data</TableHead>
                    <TableHead>Kategoria</TableHead>
                    <TableHead>Shuma Totale</TableHead>
                    <TableHead>TVSH</TableHead>
                    <TableHead>Statusi</TableHead>
                    <TableHead>Veprime</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {invoices.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={8} className="text-center text-gray-500 py-8">
                        Nuk ka fatura. Klikoni "Ngarko Faturë të Re" për të shtuar.
                      </TableCell>
                    </TableRow>
                  ) : (
                    invoices.map((invoice) => (
                      <TableRow key={invoice.id}>
                        <TableCell className="font-medium">{invoice.supplierName}</TableCell>
                        <TableCell>{invoice.invoiceNumber || "-"}</TableCell>
                        <TableCell>{formatDateToKosovo(invoice.invoiceDate)}</TableCell>
                        <TableCell>{invoice.category}</TableCell>
                        <TableCell>€{invoice.totalAmount.toFixed(2)}</TableCell>
                        <TableCell>€{invoice.vatAmount.toFixed(2)}</TableCell>
                        <TableCell>{getStatusBadge(invoice.status)}</TableCell>
                        <TableCell>
                          <div className="flex flex-col gap-2">
                            <Select 
                              defaultValue={invoice.status} 
                              onValueChange={(value) => handleStatusUpdate(invoice.id, value)}
                            >
                              <SelectTrigger className="w-[140px]">
                                <SelectValue />
                              </SelectTrigger>
                              <SelectContent>
                                <SelectItem value="Në Pritje">Në Pritje</SelectItem>
                                <SelectItem value="Aprovuar">Aprovuar</SelectItem>
                                <SelectItem value="Me Probleme">Me Probleme</SelectItem>
                              </SelectContent>
                            </Select>
                            <Button 
                              variant="outline" 
                              size="sm" 
                              onClick={() => handleEditInvoice(invoice)}
                              className="w-[140px]"
                            >
                              Edito
                            </Button>
                          </div>
                        </TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </div>

            {/* Mobile Card View (hidden on desktop) */}
            <div className="md:hidden space-y-4">
              {invoices.length === 0 ? (
                <div className="text-center text-gray-500 py-8">
                  Nuk ka fatura. Klikoni "Ngarko Faturë të Re" për të shtuar.
                </div>
              ) : (
                invoices.map((invoice) => (
                  <div key={invoice.id} className="border rounded-lg p-4 space-y-3 bg-white shadow-sm">
                    {/* Supplier Name - Prominent */}
                    <div className="font-semibold text-base text-gray-900">
                      {invoice.supplierName}
                    </div>
                    
                    {/* Invoice Number */}
                    <div className="flex items-center justify-between text-sm">
                      <span className="text-gray-600">Numri:</span>
                      <span className="font-medium">{invoice.invoiceNumber || "-"}</span>
                    </div>
                    
                    {/* Date and Category */}
                    <div className="flex items-center justify-between text-sm">
                      <span className="text-gray-600">Data:</span>
                      <span className="font-medium">{formatDateToKosovo(invoice.invoiceDate)}</span>
                    </div>
                    <div className="flex items-center justify-between text-sm">
                      <span className="text-gray-600">Kategoria:</span>
                      <span className="font-medium">{invoice.category}</span>
                    </div>
                    
                    {/* Amounts - Highlighted */}
                    <div className="border-t pt-3 space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="text-sm text-gray-600">Shuma Totale:</span>
                        <span className="text-base font-bold text-gray-900">€{invoice.totalAmount.toFixed(2)}</span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="text-sm text-gray-600">TVSH:</span>
                        <span className="text-sm font-semibold text-gray-700">€{invoice.vatAmount.toFixed(2)}</span>
                      </div>
                    </div>
                    
                    {/* Status Badge */}
                    <div className="border-t pt-3">
                      <div className="flex items-center justify-between">
                        <span className="text-sm text-gray-600">Statusi:</span>
                        {getStatusBadge(invoice.status)}
                      </div>
                    </div>
                    
                    {/* Status Update Dropdown */}
                    <div className="border-t pt-3">
                      <label className="text-xs text-gray-500 mb-1 block">Ndrysho statusin:</label>
                      <Select 
                        defaultValue={invoice.status} 
                        onValueChange={(value) => handleStatusUpdate(invoice.id, value)}
                      >
                        <SelectTrigger className="w-full">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="Në Pritje">Në Pritje</SelectItem>
                          <SelectItem value="Aprovuar">Aprovuar</SelectItem>
                          <SelectItem value="Me Probleme">Me Probleme</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    
                    {/* Edit Button */}
                    <div className="border-t pt-3">
                      <Button 
                        variant="outline" 
                        size="sm" 
                        onClick={() => handleEditInvoice(invoice)}
                        className="w-full"
                      >
                        Edito Faturën
                      </Button>
                    </div>
                  </div>
                ))
              )}
            </div>
          </CardContent>
        </Card>
      </main>

      {/* Upload Modal */}
      <Dialog open={isModalOpen} onOpenChange={setIsModalOpen}>
        <DialogContent className="sm:max-w-[500px]" data-testid="upload-invoice-modal">
          <DialogHeader>
            <DialogTitle>{editingInvoice ? "Edito Faturën" : "Ngarko Faturë të Re"}</DialogTitle>
            <DialogDescription>
              {editingInvoice ? "Përditëso të dhënat e faturës" : "Plotësoni të gjitha fushat për të ngarkuar një faturë të re."}
            </DialogDescription>
          </DialogHeader>
          
          {/* Helper Text for Upload */}
          {!editingInvoice && (
            <div className="bg-blue-50 border border-blue-200 rounded-md p-3 mb-2">
              <div className="flex items-start gap-2">
                <FileText className="h-5 w-5 text-blue-600 mt-0.5" />
                <div>
                  <p className="text-sm text-blue-800">
                    <strong>Ngarko një foto ose PDF të faturës.</strong> Sistemi do ta lexojë automatikisht.
                  </p>
                </div>
              </div>
            </div>
          )}
          
          {/* Problem Reason Banner */}
          {problemReason && (
            <div className="bg-red-50 border border-red-200 rounded-md p-3 mb-2">
              <div className="flex items-start gap-2">
                <AlertCircle className="h-5 w-5 text-red-600 mt-0.5" />
                <div>
                  <p className="text-sm font-semibold text-red-800">Fatura ka probleme:</p>
                  <p className="text-sm text-red-700">{problemReason}</p>
                </div>
              </div>
            </div>
          )}
          
          {/* Existing File Info */}
          {editingInvoice && editingInvoice.fileUrl && (
            <div className="bg-blue-50 border border-blue-200 rounded-md p-3 mb-2">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <FileText className="h-4 w-4 text-blue-600" />
                  <span className="text-sm text-blue-800">Skedari ekzistues:</span>
                </div>
                <a 
                  href={`${process.env.REACT_APP_BACKEND_URL}${editingInvoice.fileUrl}`} 
                  target="_blank" 
                  rel="noopener noreferrer"
                  className="text-sm text-blue-600 hover:text-blue-800 underline"
                >
                  Shiko
                </a>
              </div>
            </div>
          )}
          
          <form onSubmit={handleSubmit}>
            <div className="grid gap-4 py-4">
              <div className="grid gap-2">
                <Label htmlFor="supplierName">Emri i Furnitorit</Label>
                <Input
                  id="supplierName"
                  name="supplierName"
                  value={formData.supplierName}
                  onChange={handleInputChange}
                  data-testid="supplier-name-input"
                />
              </div>

              <div className="grid gap-2">
                <Label htmlFor="invoiceNumber">Numri i Faturës</Label>
                <Input
                  id="invoiceNumber"
                  name="invoiceNumber"
                  value={formData.invoiceNumber}
                  onChange={handleInputChange}
                  data-testid="invoice-number-input"
                />
              </div>

              <div className="grid gap-2">
                <Label htmlFor="invoiceDate">Data e Faturës</Label>
                <Input
                  id="invoiceDate"
                  name="invoiceDate"
                  type="date"
                  value={formData.invoiceDate}
                  onChange={handleInputChange}
                  data-testid="invoice-date-input"
                />
              </div>

              <div className="grid gap-2">
                <Label htmlFor="totalAmount">Shuma Totale (€)</Label>
                <Input
                  id="totalAmount"
                  name="totalAmount"
                  type="number"
                  step="0.01"
                  value={formData.totalAmount}
                  onChange={handleInputChange}
                  data-testid="total-amount-input"
                />
              </div>

              <div className="grid gap-2">
                <Label htmlFor="vatAmount">TVSH (€)</Label>
                <Input
                  id="vatAmount"
                  name="vatAmount"
                  type="number"
                  step="0.01"
                  value={formData.vatAmount}
                  onChange={handleInputChange}
                  data-testid="vat-amount-input"
                  className={vatError ? "border-red-500" : ""}
                />
                {vatError && (
                  <p className="text-sm text-red-600">{vatError}</p>
                )}
              </div>

              <div className="grid gap-2">
                <Label htmlFor="category">Kategoria</Label>
                <Select value={formData.category} onValueChange={handleCategoryChange}>
                  <SelectTrigger data-testid="category-select">
                    <SelectValue placeholder="Zgjidhni kategorinë" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="Ushqim dhe Pije">Ushqim dhe Pije</SelectItem>
                    <SelectItem value="Transport">Transport</SelectItem>
                    <SelectItem value="Shërbime">Shërbime</SelectItem>
                    <SelectItem value="Pajisje">Pajisje</SelectItem>
                    <SelectItem value="Marketing">Marketing</SelectItem>
                    <SelectItem value="Të tjera">Të tjera</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="grid gap-2">
                <Label htmlFor="file">Skedari (JPG, PNG, PDF)</Label>
                <Input
                  id="file"
                  name="file"
                  type="file"
                  accept=".jpg,.jpeg,.png,.pdf"
                  onChange={handleFileChange}
                  data-testid="file-input"
                  disabled={isOcrProcessing}
                />
                {isOcrProcessing && (
                  <p className="text-sm text-blue-600 flex items-center gap-2">
                    <span className="animate-spin">⏳</span>
                    Po lexojmë faturën automatikisht…
                  </p>
                )}
                {selectedFile && !isOcrProcessing && (
                  <p className="text-sm text-gray-600">Zgjedhur: {selectedFile.name}</p>
                )}
              </div>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  setIsModalOpen(false);
                  setEditingInvoice(null);
                  setProblemReason("");
                  setFormData({
                    supplierName: "",
                    invoiceNumber: "",
                    invoiceDate: "",
                    totalAmount: "",
                    vatAmount: "",
                    category: "",
                  });
                  setSelectedFile(null);
                  setVatError("");
                  setDuplicateWarning("");
                }}
                disabled={isSubmitting}
              >
                Anulo
              </Button>
              <Button type="submit" disabled={isSubmitting} data-testid="submit-invoice-button">
                {isSubmitting ? (editingInvoice ? "Duke përditësuar..." : "Duke ngarkuar...") : (editingInvoice ? "Përditëso Faturën" : "Ruaj Faturën")}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Accountant Email Modal */}
      <Dialog open={showEmailModal} onOpenChange={setShowEmailModal}>
        <DialogContent className="sm:max-w-[425px]">
          <DialogHeader>
            <DialogTitle>Email i Kontabilistit</DialogTitle>
            <DialogDescription>
              Vendosni email-in e kontabilistit tuaj për të dërguar automatikisht faturat e aproruara.
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-4 py-4">
            <div className="grid gap-2">
              <Label htmlFor="accountant-email">Email i Kontabilistit</Label>
              <Input
                id="accountant-email"
                type="email"
                placeholder="kontabilisti@example.com"
                value={accountantEmail}
                onChange={(e) => setAccountantEmail(e.target.value)}
              />
              <p className="text-sm text-gray-600">
                Ky email do të ruhet dhe përdoret për dërgime të ardhshme.
              </p>
            </div>
          </div>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => setShowEmailModal(false)}
            >
              Anulo
            </Button>
            <Button onClick={handleSaveAccountantEmail}>
              Ruaj dhe Dërgo
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Upgrade to Pro Modal */}
      <Dialog open={showUpgradeModal} onOpenChange={setShowUpgradeModal}>
        <DialogContent className="sm:max-w-[500px]">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Lock className="h-5 w-5 text-blue-600" />
              Kjo veçori është pjesë e planit Pro
            </DialogTitle>
            <DialogDescription>
              Kjo veçori nuk është e përfshirë në planin tuaj aktual.
              Me Pro, Excel-i dërgohet automatikisht te kontabilisti dhe ju kursen kohë çdo muaj.
            </DialogDescription>
          </DialogHeader>
          
          <div className="py-4">
            <div className="bg-blue-50 rounded-lg p-4 space-y-3">
              <h3 className="font-semibold text-blue-900">Me Planin Kontabilist:</h3>
              <ul className="space-y-2">
                <li className="flex items-start gap-2 text-sm text-blue-800">
                  <CheckCircle className="h-4 w-4 mt-0.5 text-blue-600" />
                  <span>Excel u dërgohet klientëve automatikisht</span>
                </li>
                <li className="flex items-start gap-2 text-sm text-blue-800">
                  <CheckCircle className="h-4 w-4 mt-0.5 text-blue-600" />
                  <span>Pa shkarkime, pa gabime</span>
                </li>
                <li className="flex items-start gap-2 text-sm text-blue-800">
                  <CheckCircle className="h-4 w-4 mt-0.5 text-blue-600" />
                  <span>Gati për deklarim fiskal</span>
                </li>
                <li className="flex items-start gap-2 text-sm text-blue-800">
                  <CheckCircle className="h-4 w-4 mt-0.5 text-blue-600" />
                  <span>Kursen orë pune çdo muaj</span>
                </li>
              </ul>
            </div>
          </div>

          <DialogFooter className="flex-col sm:flex-row gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setShowUpgradeModal(false)}
              className="w-full sm:w-auto"
            >
              Vazhdo me planin aktual
            </Button>
            <Button
              onClick={() => {
                setShowUpgradeModal(false);
                setShowCheckoutModal(true);
              }}
              className="w-full sm:w-auto bg-blue-600 hover:bg-blue-700"
            >
              Kalo në Pro
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Pro Checkout Modal */}
      <Dialog open={showCheckoutModal} onOpenChange={setShowCheckoutModal}>
        <DialogContent className="sm:max-w-[500px]">
          <DialogHeader>
            <DialogTitle className="text-2xl">Kaloni në Planin Pro</DialogTitle>
            <DialogDescription>
              Zgjedhni planin Pro dhe filloni të kurseni kohë çdo muaj
            </DialogDescription>
          </DialogHeader>

          {/* Plan Summary Card */}
          <div className="border-2 border-blue-600 rounded-lg p-6 bg-blue-50">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-lg font-bold text-blue-900">Plan: Pro</h3>
                <div className="flex items-baseline gap-2 mt-1">
                  <span className="text-3xl font-bold text-blue-600">49 €</span>
                  <span className="text-gray-600">/ muaj</span>
                </div>
              </div>
              <div className="bg-blue-600 text-white px-3 py-1 rounded-full text-sm font-semibold">
                Më i Popullarizuar
              </div>
            </div>

            {/* Included Features */}
            <div className="space-y-3 mt-6">
              <h4 className="font-semibold text-gray-900 text-sm uppercase tracking-wide">
                Përfshihet në plan:
              </h4>
              <ul className="space-y-2.5">
                <li className="flex items-start gap-2 text-sm text-gray-700">
                  <CheckCircle className="h-5 w-5 text-blue-600 mt-0.5 flex-shrink-0" />
                  <span>Excel dërgohet automatikisht te kontabilisti</span>
                </li>
                <li className="flex items-start gap-2 text-sm text-gray-700">
                  <CheckCircle className="h-5 w-5 text-blue-600 mt-0.5 flex-shrink-0" />
                  <span>Vetëm faturat e aprovuara</span>
                </li>
                <li className="flex items-start gap-2 text-sm text-gray-700">
                  <CheckCircle className="h-5 w-5 text-blue-600 mt-0.5 flex-shrink-0" />
                  <span>Dërgim automatik çdo muaj</span>
                </li>
                <li className="flex items-start gap-2 text-sm text-gray-700">
                  <CheckCircle className="h-5 w-5 text-blue-600 mt-0.5 flex-shrink-0" />
                  <span>Histori pa limit</span>
                </li>
                <li className="flex items-start gap-2 text-sm text-gray-700">
                  <CheckCircle className="h-5 w-5 text-blue-600 mt-0.5 flex-shrink-0" />
                  <span>Support prioritar</span>
                </li>
              </ul>
            </div>
          </div>

          {/* Reassurance Text */}
          <div className="bg-gray-50 rounded-lg p-4 border border-gray-200">
            <p className="text-sm text-gray-700 text-center">
              <strong>Pa kontrata.</strong> Mund ta anuloni kur të doni.
            </p>
          </div>

          <DialogFooter className="flex-col sm:flex-row gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setShowCheckoutModal(false)}
              className="w-full sm:w-auto"
            >
              Anulo
            </Button>
            <Button
              onClick={() => {
                // In production, this would initiate payment flow
                toast.success("Pagesa do të aktivizohet së shpejti. Faleminderit për interesin!");
                setShowCheckoutModal(false);
              }}
              className="w-full sm:w-auto bg-blue-600 hover:bg-blue-700 text-white"
            >
              Vazhdo me Pagesë
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default App;
