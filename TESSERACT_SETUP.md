# Tesseract OCR Setup Guide

## Why is Tesseract needed?
Tesseract OCR enables the app to extract text from:
- Screenshots of job descriptions
- Scanned PDF documents
- Images containing text

## Installation Steps (Windows)

### 1. Download Tesseract
Visit: https://github.com/UB-Mannheim/tesseract/wiki

Or direct download: https://digi.bib.uni-mannheim.de/tesseract/tesseract-ocr-w64-setup-5.3.3.20231005.exe

### 2. Install Tesseract
- Run the downloaded `.exe` file
- **Important:** Use the default installation path: `C:\Program Files\Tesseract-OCR`
- Complete the installation wizard

### 3. Verify Installation
Open PowerShell and run:
```powershell
& "C:\Program Files\Tesseract-OCR\tesseract.exe" --version
```

You should see version information if installed correctly.

### 4. Restart the App
After installing Tesseract, restart your Streamlit app:
```powershell
streamlit run app.py
```

The app will automatically detect Tesseract and enable OCR features.

## Troubleshooting

### OCR still not working?
If you installed Tesseract in a custom location, you can manually set the path in `app.py`:

```python
import pytesseract
pytesseract.pytesseract.tesseract_cmd = r"C:\Your\Custom\Path\tesseract.exe"
```

### Alternative: Add to PATH
1. Search for "Environment Variables" in Windows
2. Edit "System variables" → "Path"
3. Add: `C:\Program Files\Tesseract-OCR`
4. Restart your terminal and the app

## Testing OCR
Once installed:
1. Take a screenshot of a job description
2. Upload it in the app's "Job Description" section
3. The app should extract and display the text automatically

---
*This setup guide is part of the Cover Letter Generator project, licensed under the MIT License.*
