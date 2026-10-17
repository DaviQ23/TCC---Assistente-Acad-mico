from pypdf import PdfReader

def load_pages(path):
    reader = PdfReader(path)
    if reader.is_encrypted: raise ValueError("PDF protegido: utilize uma cópia sem senha")
    if len(reader.pages)>500: raise ValueError("Limite de 500 páginas por documento")
    pages=[{"page":i+1,"text":p.extract_text() or ""} for i,p in enumerate(reader.pages)]
    if not any(p["text"].strip() for p in pages):
        raise ValueError("PDF sem texto extraível. Aplique OCR local antes do upload.")
    return pages
