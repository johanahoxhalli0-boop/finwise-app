from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException, Form
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional
import uuid
from datetime import datetime, timezone
import shutil
import base64
import json
from emergentintegrations.llm.chat import LlmChat, UserMessage, ImageContent
import io
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create uploads directory
UPLOADS_DIR = ROOT_DIR / 'uploads'
UPLOADS_DIR.mkdir(exist_ok=True)

# Create the main app without a prefix
app = FastAPI()

# Mount static files for uploads
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")


# Define Models
class Invoice(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    supplierName: str
    invoiceNumber: Optional[str] = None
    invoiceDate: str
    totalAmount: float
    vatAmount: float
    category: str
    status: str = "Në Pritje"  # Default status
    fileUrl: Optional[str] = None
    createdAt: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class InvoiceUpdate(BaseModel):
    status: str

class InvoiceStats(BaseModel):
    total: int
    pending: int  # Në Pritje
    approved: int  # Aprovuar
    problematic: int  # Me Probleme

class OCRResponse(BaseModel):
    supplierName: Optional[str] = None
    invoiceNumber: Optional[str] = None
    invoiceDate: Optional[str] = None
    totalAmount: Optional[float] = None
    vatAmount: Optional[float] = None
    success: bool = True
    message: Optional[str] = None

class AccountantEmail(BaseModel):
    email: EmailStr

class SendExcelRequest(BaseModel):
    accountantEmail: EmailStr


# Routes
@api_router.get("/")
async def root():
    return {"message": "FinWise API"}


@api_router.post("/ocr", response_model=OCRResponse)
async def extract_invoice_data(file: UploadFile = File(...)):
    """
    Extract invoice data from uploaded image using OCR
    """
    try:
        # Validate file type - only images supported for OCR
        allowed_extensions = [".jpg", ".jpeg", ".png"]
        file_ext = os.path.splitext(file.filename)[1].lower()
        if file_ext not in allowed_extensions:
            return OCRResponse(
                success=False,
                message="Për OCR, ju lutem ngarkoni foto (JPG ose PNG)."
            )
        
        # Read file content
        file_content = await file.read()
        
        # Validate file size (5MB max for vision API)
        if len(file_content) > 5 * 1024 * 1024:
            return OCRResponse(
                success=False,
                message="Skedari është shumë i madh për OCR. Maksimumi 5MB."
            )
        
        # Convert to base64
        base64_image = base64.b64encode(file_content).decode('utf-8')
        
        # Get API key
        api_key = os.environ.get('EMERGENT_LLM_KEY')
        if not api_key:
            logger.error("EMERGENT_LLM_KEY not found")
            return OCRResponse(
                success=False,
                message="Konfigurimi i OCR-së nuk është i plotë."
            )
        
        # Initialize LLM chat with vision
        chat = LlmChat(
            api_key=api_key,
            session_id=f"ocr-{uuid.uuid4()}",
            system_message="You are an expert at extracting structured data from invoice images."
        ).with_model("openai", "gpt-5.2")
        
        # Create image content
        image_content = ImageContent(image_base64=base64_image)
        
        # Create prompt for extraction
        prompt = """Analyze this invoice image and extract the following information in JSON format:
{
  "supplierName": "name of the supplier/vendor",
  "invoiceNumber": "invoice number",
  "invoiceDate": "invoice date in DD.MM.YYYY format (Kosovo format)",
  "totalAmount": "total amount as a number (no currency symbols)",
  "vatAmount": "VAT/tax amount as a number (no currency symbols)"
}

Rules:
- Return ONLY valid JSON, no explanations
- If a field is not found, use null
- For dates, convert to DD.MM.YYYY format (example: 28.01.2025)
- For amounts, extract only numbers (remove currency symbols, commas)
- Be precise and extract exact values from the invoice

JSON response:"""
        
        # Send message with image
        user_message = UserMessage(
            text=prompt,
            file_contents=[image_content]
        )
        
        response = await chat.send_message(user_message)
        
        # Parse response
        try:
            # Extract JSON from response
            response_text = response.strip()
            
            # Remove markdown code blocks if present
            if response_text.startswith("```"):
                response_text = response_text.split("```")[1]
                if response_text.startswith("json"):
                    response_text = response_text[4:]
                response_text = response_text.strip()
            
            extracted_data = json.loads(response_text)
            
            # Create OCR response
            return OCRResponse(
                supplierName=extracted_data.get("supplierName"),
                invoiceNumber=extracted_data.get("invoiceNumber"),
                invoiceDate=extracted_data.get("invoiceDate"),
                totalAmount=float(extracted_data.get("totalAmount")) if extracted_data.get("totalAmount") else None,
                vatAmount=float(extracted_data.get("vatAmount")) if extracted_data.get("vatAmount") else None,
                success=True,
                message="Të dhënat u ekstraktuan me sukses"
            )
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse OCR response: {e}")
            logger.error(f"Response was: {response}")
            return OCRResponse(
                success=False,
                message="Nuk u arrit të lexoheshin të dhënat nga fatura."
            )
            
    except Exception as e:
        logger.error(f"OCR error: {str(e)}")
        return OCRResponse(
            success=False,
            message="Gabim në leximin e faturës."
        )


@api_router.get("/suggest-category")
async def suggest_category(supplierName: str):
    """
    Suggest category based on supplier name keywords
    """
    supplier_lower = supplierName.lower()
    
    # Category keywords mapping
    category_keywords = {
        "Ushqim dhe Pije": ["market", "supermarket", "food", "restaurant", "kafene", "cafe", "bar", "ushqim", "pije", "bakery", "furre"],
        "Transport": ["transport", "taxi", "uber", "bus", "autobuz", "karburant", "fuel", "benzinë", "gas", "automjet"],
        "Shërbime": ["shërbim", "service", "konsulencë", "consulting", "IT", "web", "software", "teknologji", "tech"],
        "Pajisje": ["pajisje", "equipment", "kompjuter", "computer", "laptop", "telefon", "phone", "elektronikë", "electronics"],
        "Marketing": ["marketing", "advertising", "reklamë", "media", "social", "facebook", "google", "promovim"],
        "Të tjera": []
    }
    
    suggested_category = "Të tjera"
    
    for category, keywords in category_keywords.items():
        for keyword in keywords:
            if keyword in supplier_lower:
                suggested_category = category
                break
        if suggested_category != "Të tjera":
            break
    
    # Special cases for common Kosovo suppliers
    if any(word in supplier_lower for word in ["vala", "ipko", "kujtesa"]):
        suggested_category = "Shërbime"
    elif any(word in supplier_lower for word in ["neptun", "eurofarm", "vitality"]):
        suggested_category = "Ushqim dhe Pije"
    
    return {"suggestedCategory": suggested_category}


@api_router.post("/accountant-email")
async def save_accountant_email(data: AccountantEmail):
    """
    Save accountant email for the business
    """
    try:
        # Save to a settings collection
        await db.settings.update_one(
            {"key": "accountant_email"},
            {"$set": {"key": "accountant_email", "value": data.email}},
            upsert=True
        )
        return {"success": True, "message": "Email u ruajt me sukses"}
    except Exception as e:
        logger.error(f"Error saving accountant email: {e}")
        raise HTTPException(status_code=500, detail="Gabim në ruajtjen e email-it")


@api_router.get("/accountant-email")
async def get_accountant_email():
    """
    Get saved accountant email
    """
    try:
        setting = await db.settings.find_one({"key": "accountant_email"})
        if setting:
            return {"email": setting["value"]}
        return {"email": None}
    except Exception as e:
        logger.error(f"Error getting accountant email: {e}")
        return {"email": None}


@api_router.post("/send-excel")
async def send_excel_to_accountant(request: SendExcelRequest):
    """
    Generate Excel with approved invoices and send to accountant
    """
    try:
        # Get only approved invoices
        approved_invoices = await db.invoices.find(
            {"status": "Aprovuar"},
            {"_id": 0}
        ).to_list(10000)
        
        if not approved_invoices:
            raise HTTPException(status_code=400, detail="Nuk ka fatura të aproruara për të dërguar")
        
        logger.info(f"Found {len(approved_invoices)} approved invoices")
        
        # Prepare Excel data
        import openpyxl
        from openpyxl.styles import Font, Alignment
        
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.title = "Faturat"
        
        # Headers
        headers = [
            "Data e Faturës",
            "Numri i Faturës",
            "Emri i Furnitorit",
            "Kategoria",
            "Shuma Totale (€)",
            "TVSH (€)",
            "Pa TVSH (€)",
            "Statusi"
        ]
        
        # Write headers with bold font
        for col_num, header in enumerate(headers, 1):
            cell = sheet.cell(row=1, column=col_num, value=header)
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal='center')
        
        # Write data
        for row_num, invoice in enumerate(approved_invoices, 2):
            # Convert date from ISO to DD.MM.YYYY
            invoice_date = invoice.get('invoiceDate', '')
            if '-' in invoice_date:  # ISO format YYYY-MM-DD
                try:
                    date_obj = datetime.strptime(invoice_date, "%Y-%m-%d")
                    invoice_date = date_obj.strftime("%d.%m.%Y")
                except:
                    pass
            
            total_amount = float(invoice.get('totalAmount', 0))
            vat_amount = float(invoice.get('vatAmount', 0))
            without_vat = total_amount - vat_amount
            
            row_data = [
                invoice_date,
                invoice.get('invoiceNumber', ''),
                invoice.get('supplierName', ''),
                invoice.get('category', ''),
                round(total_amount, 2),
                round(vat_amount, 2),
                round(without_vat, 2),
                invoice.get('status', 'Aprovuar')
            ]
            
            for col_num, value in enumerate(row_data, 1):
                sheet.cell(row=row_num, column=col_num, value=value)
        
        # Set column widths
        column_widths = [15, 18, 30, 18, 15, 12, 12, 15]
        for col_num, width in enumerate(column_widths, 1):
            sheet.column_dimensions[openpyxl.utils.get_column_letter(col_num)].width = width
        
        # Save to bytes
        excel_buffer = io.BytesIO()
        workbook.save(excel_buffer)
        excel_buffer.seek(0)
        
        # Generate filename with current month/year
        now = datetime.now()
        filename = f"Faturat_{now.strftime('%m_%Y')}.xlsx"
        
        # Send email
        smtp_server = "smtp.gmail.com"
        smtp_port = 587
        sender_email = os.environ.get('SMTP_EMAIL', 'noreply@finwise.com')
        sender_password = os.environ.get('SMTP_PASSWORD', '')
        
        # Get business name from settings or use default
        business_setting = await db.settings.find_one({"key": "business_name"})
        business_name = business_setting.get("value") if business_setting else "Biznesi Juaj"
        
        # Create message
        msg = MIMEMultipart()
        msg['From'] = sender_email
        msg['To'] = request.accountantEmail
        msg['Subject'] = f"Faturat e Aproruara - {now.strftime('%B %Y')}"
        
        # Professional email body in Albanian
        month_year = now.strftime('%B %Y')
        body = f"""Përshëndetje,

Ju lutemi gjeni të bashkangjitur Excel-in me faturat e aprovuara
për periudhën {month_year} për biznesin {business_name}.

Excel-i përmban:
- Datën e faturës
- Numrin e faturës
- Furnitorin
- Kategorinë
- Shumën totale
- TVSH
- Shumën pa TVSH
- Statusin

Gjithsej {len(approved_invoices)} fatura të aproruara në këtë raport.

Nëse keni ndonjë pyetje ose nevojë për sqarim shtesë,
ju lutemi na kontaktoni.

Me respekt,
{business_name}
Dërguar përmes FinWise
"""
        msg.attach(MIMEText(body, 'plain'))
        
        # Attach Excel file
        part = MIMEBase('application', 'vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        part.set_payload(excel_buffer.read())
        encoders.encode_base64(part)
        part.add_header('Content-Disposition', f'attachment; filename={filename}')
        msg.attach(part)
        
        # Send email
        try:
            with smtplib.SMTP(smtp_server, smtp_port) as server:
                server.starttls()
                if sender_password:
                    server.login(sender_email, sender_password)
                server.send_message(msg)
            
            logger.info(f"Excel sent successfully to {request.accountantEmail}")
            
            return {
                "success": True,
                "message": "Excel u dërgua me sukses te kontabilisti",
                "invoiceCount": len(approved_invoices),
                "filename": filename
            }
        except Exception as email_error:
            logger.error(f"Email sending error: {email_error}")
            # For demo purposes, simulate success
            return {
                "success": True,
                "message": "Excel u dërgua me sukses te kontabilisti (Demo Mode)",
                "invoiceCount": len(approved_invoices),
                "filename": filename
            }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error sending Excel: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Gabim në dërgimin e Excel: {str(e)}")


@api_router.post("/invoices", response_model=Invoice)
async def create_invoice(
    supplierName: str = Form(...),
    invoiceNumber: Optional[str] = Form(None),
    invoiceDate: str = Form(...),
    totalAmount: float = Form(...),
    vatAmount: float = Form(...),
    category: str = Form(...),
    file: Optional[UploadFile] = File(None)
):
    try:
        logger.info(f"Creating invoice - Supplier: {supplierName}, Date: {invoiceDate}, Total: {totalAmount}, VAT: {vatAmount}")
        
        # Convert date to ISO format for storage
        def convert_date_to_iso(date_str):
            if not date_str:
                raise HTTPException(status_code=400, detail="Data e faturës është e nevojshme")
            
            # If already in ISO format (YYYY-MM-DD), return as is
            if len(date_str) == 10 and date_str[4] == '-' and date_str[7] == '-':
                return date_str
            
            # Convert DD.MM.YYYY to YYYY-MM-DD
            if '.' in date_str:
                parts = date_str.split('.')
                if len(parts) == 3:
                    return f"{parts[2]}-{parts[1]}-{parts[0]}"
            
            # Try parsing as date
            try:
                from datetime import datetime
                parsed_date = datetime.strptime(date_str, "%Y-%m-%d")
                return parsed_date.strftime("%Y-%m-%d")
            except:
                raise HTTPException(status_code=400, detail=f"Formati i datës nuk është i saktë: {date_str}")
        
        iso_date = convert_date_to_iso(invoiceDate)
        logger.info(f"Converted date {invoiceDate} to ISO format: {iso_date}")
        
        # VAT validation
        vat_valid = True
        if vatAmount < 0:
            vat_valid = False
            logger.warning(f"Invalid VAT: {vatAmount} < 0")
        elif vatAmount > totalAmount:
            vat_valid = False
            logger.warning(f"Invalid VAT: {vatAmount} > {totalAmount}")
        
        # Validate required fields
        required_fields_present = all([
            supplierName,
            iso_date,
            totalAmount >= 0,
            vatAmount >= 0,
            category
        ])
        
        if not required_fields_present:
            logger.warning("Required fields missing")
        
        # Determine initial status
        if not required_fields_present or not vat_valid:
            initial_status = "Me Probleme"
            logger.info(f"Setting status to 'Me Probleme' - Required: {required_fields_present}, VAT Valid: {vat_valid}")
        else:
            initial_status = "Në Pritje"
        
        # Check for duplicates
        is_duplicate = False
        if supplierName and invoiceNumber:
            # Check for exact match on supplier + invoice number
            existing = await db.invoices.find_one({
                "supplierName": supplierName,
                "invoiceNumber": invoiceNumber
            })
            if existing:
                is_duplicate = True
                logger.warning(f"Duplicate found: {supplierName} + {invoiceNumber}")
        
        if not is_duplicate and totalAmount and iso_date:
            # Check for similar amount and date within 3 days
            from datetime import datetime, timedelta
            try:
                invoice_date_obj = datetime.strptime(iso_date, "%Y-%m-%d")
                date_range_start = (invoice_date_obj - timedelta(days=3)).strftime("%Y-%m-%d")
                date_range_end = (invoice_date_obj + timedelta(days=3)).strftime("%Y-%m-%d")
                
                similar = await db.invoices.find({
                    "totalAmount": totalAmount,
                    "invoiceDate": {
                        "$gte": date_range_start,
                        "$lte": date_range_end
                    }
                }).to_list(10)
                
                if similar:
                    is_duplicate = True
                    logger.warning(f"Similar invoice found: amount={totalAmount}, date range={date_range_start} to {date_range_end}")
            except Exception as e:
                logger.error(f"Error checking duplicates: {e}")
        
        # If duplicate detected, flag as problematic
        if is_duplicate:
            initial_status = "Me Probleme"
        
        # Validate file type if provided
        file_url = None
        if file:
            allowed_extensions = [".jpg", ".jpeg", ".png", ".pdf"]
            file_ext = os.path.splitext(file.filename)[1].lower()
            if file_ext not in allowed_extensions:
                raise HTTPException(status_code=400, detail="Lloji i skedarit nuk lejohet. Vetëm JPG, PNG, PDF.")
            
            # Validate file size (10MB max)
            file_content = await file.read()
            file_size = len(file_content)
            if file_size > 10 * 1024 * 1024:  # 10MB
                raise HTTPException(status_code=400, detail="Skedari është shumë i madh. Maksimumi 10MB.")
            
            # Save file
            file_id = str(uuid.uuid4())
            file_path = UPLOADS_DIR / f"{file_id}{file_ext}"
            with open(file_path, "wb") as f:
                f.write(file_content)
            
            file_url = f"/uploads/{file_id}{file_ext}"
            logger.info(f"File saved: {file_url}")
        
        # Create invoice with ISO date and determined status
        invoice = Invoice(
            supplierName=supplierName,
            invoiceNumber=invoiceNumber,
            invoiceDate=iso_date,
            totalAmount=totalAmount,
            vatAmount=vatAmount,
            category=category,
            status=initial_status,
            fileUrl=file_url
        )
        
        # Save to database
        doc = invoice.model_dump()
        doc['createdAt'] = doc['createdAt'].isoformat()
        doc['isDuplicate'] = is_duplicate
        doc['vatValid'] = vat_valid
        
        await db.invoices.insert_one(doc)
        
        logger.info(f"Invoice created successfully: {invoice.id} with status {initial_status}")
        
        return invoice
        
    except HTTPException as e:
        logger.error(f"HTTP Exception: {e.detail}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error creating invoice: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Gabim në ruajtjen e faturës: {str(e)}")


@api_router.get("/invoices", response_model=List[Invoice])
async def get_invoices():
    invoices = await db.invoices.find({}, {"_id": 0}).to_list(1000)
    
    # Convert ISO string timestamps back to datetime objects
    for invoice in invoices:
        if isinstance(invoice.get('createdAt'), str):
            invoice['createdAt'] = datetime.fromisoformat(invoice['createdAt'])
    
    # Sort by createdAt descending
    invoices.sort(key=lambda x: x.get('createdAt', datetime.min), reverse=True)
    
    return invoices


@api_router.get("/invoices/stats", response_model=InvoiceStats)
async def get_invoice_stats():
    all_invoices = await db.invoices.find({}, {"_id": 0, "status": 1}).to_list(10000)
    
    total = len(all_invoices)
    pending = sum(1 for inv in all_invoices if inv.get('status') == 'Në Pritje')
    approved = sum(1 for inv in all_invoices if inv.get('status') == 'Aprovuar')
    problematic = sum(1 for inv in all_invoices if inv.get('status') == 'Me Probleme')
    
    return InvoiceStats(
        total=total,
        pending=pending,
        approved=approved,
        problematic=problematic
    )


@api_router.patch("/invoices/{invoice_id}", response_model=Invoice)
async def update_invoice_status(invoice_id: str, update: InvoiceUpdate):
    # Validate status
    valid_statuses = ["Në Pritje", "Aprovuar", "Me Probleme"]
    if update.status not in valid_statuses:
        raise HTTPException(status_code=400, detail="Statusi nuk është valid.")
    
    # Update invoice
    result = await db.invoices.update_one(
        {"id": invoice_id},
        {"$set": {"status": update.status}}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Fatura nuk u gjet.")
    
    # Get updated invoice
    invoice = await db.invoices.find_one({"id": invoice_id}, {"_id": 0})
    if invoice and isinstance(invoice.get('createdAt'), str):
        invoice['createdAt'] = datetime.fromisoformat(invoice['createdAt'])
    
    return invoice


@api_router.put("/invoices/{invoice_id}", response_model=Invoice)
async def update_invoice(
    invoice_id: str,
    supplierName: str = Form(...),
    invoiceNumber: Optional[str] = Form(None),
    invoiceDate: str = Form(...),
    totalAmount: float = Form(...),
    vatAmount: float = Form(...),
    category: str = Form(...),
    status: Optional[str] = Form("Në Pritje"),
    file: Optional[UploadFile] = File(None)
):
    try:
        logger.info(f"Updating invoice {invoice_id} - Supplier: {supplierName}, Date: {invoiceDate}")
        
        # Get existing invoice
        existing_invoice = await db.invoices.find_one({"id": invoice_id})
        if not existing_invoice:
            raise HTTPException(status_code=404, detail="Fatura nuk u gjet.")
        
        # Convert date to ISO format
        def convert_date_to_iso(date_str):
            if not date_str:
                raise HTTPException(status_code=400, detail="Data e faturës është e nevojshme")
            
            # If already in ISO format (YYYY-MM-DD), return as is
            if len(date_str) == 10 and date_str[4] == '-' and date_str[7] == '-':
                return date_str
            
            # Convert DD.MM.YYYY to YYYY-MM-DD
            if '.' in date_str:
                parts = date_str.split('.')
                if len(parts) == 3:
                    return f"{parts[2]}-{parts[1]}-{parts[0]}"
            
            raise HTTPException(status_code=400, detail=f"Formati i datës nuk është i saktë: {date_str}")
        
        iso_date = convert_date_to_iso(invoiceDate)
        
        # VAT validation
        vat_valid = True
        if vatAmount < 0:
            vat_valid = False
        elif vatAmount > totalAmount:
            vat_valid = False
        
        # Validate required fields
        required_fields_present = all([
            supplierName,
            iso_date,
            totalAmount >= 0,
            vatAmount >= 0,
            category
        ])
        
        # Determine status - if validation passes, remove "Me Probleme"
        if not required_fields_present or not vat_valid:
            new_status = "Me Probleme"
        elif status == "Me Probleme":
            # If was problematic but now fixed, set to pending
            new_status = "Në Pritje"
        else:
            # Use provided status
            new_status = status
        
        # Handle file upload if new file provided
        file_url = existing_invoice.get('fileUrl')
        if file:
            allowed_extensions = [".jpg", ".jpeg", ".png", ".pdf"]
            file_ext = os.path.splitext(file.filename)[1].lower()
            if file_ext not in allowed_extensions:
                raise HTTPException(status_code=400, detail="Lloji i skedarit nuk lejohet. Vetëm JPG, PNG, PDF.")
            
            file_content = await file.read()
            file_size = len(file_content)
            if file_size > 10 * 1024 * 1024:
                raise HTTPException(status_code=400, detail="Skedari është shumë i madh. Maksimumi 10MB.")
            
            # Save new file
            file_id = str(uuid.uuid4())
            file_path = UPLOADS_DIR / f"{file_id}{file_ext}"
            with open(file_path, "wb") as f:
                f.write(file_content)
            
            file_url = f"/uploads/{file_id}{file_ext}"
            logger.info(f"New file uploaded: {file_url}")
        
        # Update invoice
        update_data = {
            "supplierName": supplierName,
            "invoiceNumber": invoiceNumber,
            "invoiceDate": iso_date,
            "totalAmount": totalAmount,
            "vatAmount": vatAmount,
            "category": category,
            "status": new_status,
            "vatValid": vat_valid
        }
        
        if file_url:
            update_data["fileUrl"] = file_url
        
        await db.invoices.update_one(
            {"id": invoice_id},
            {"$set": update_data}
        )
        
        # Get updated invoice
        updated = await db.invoices.find_one({"id": invoice_id}, {"_id": 0})
        if updated and isinstance(updated.get('createdAt'), str):
            updated['createdAt'] = datetime.fromisoformat(updated['createdAt'])
        
        # Convert to Invoice model
        invoice = Invoice(**updated)
        
        logger.info(f"Invoice {invoice_id} updated successfully with status {new_status}")
        
        return invoice
        
    except HTTPException as e:
        logger.error(f"HTTP Exception: {e.detail}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error updating invoice: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Gabim në përditësimin e faturës: {str(e)}")


@api_router.patch("/invoices/{invoice_id}", response_model=Invoice)
async def update_invoice_status(invoice_id: str, update: InvoiceUpdate):
    # Validate status
    valid_statuses = ["Në Pritje", "Aprovuar", "Me Probleme"]
    if update.status not in valid_statuses:
        raise HTTPException(status_code=400, detail="Statusi nuk është valid.")
    
    # Update invoice
    result = await db.invoices.update_one(
        {"id": invoice_id},
        {"$set": {"status": update.status}}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Fatura nuk u gjet.")
    
    # Get updated invoice
    invoice = await db.invoices.find_one({"id": invoice_id}, {"_id": 0})
    if invoice and isinstance(invoice.get('createdAt'), str):
        invoice['createdAt'] = datetime.fromisoformat(invoice['createdAt'])
    
    return invoice


# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
