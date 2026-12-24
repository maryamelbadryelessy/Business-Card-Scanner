Business Card Scanner

The app reads a business card image and gets the name, company, job title,
phone, email, website and address. It works with English and Arabic cards.

How to run:
1. pip install -r requirements.txt
2. Install Tesseract OCR in C:\Program Files\Tesseract-OCR
3. python -m streamlit run app.py

Keep the tessdata folder next to app.py.

Notes:
- Some names or numbers can be read wrong, so check the fields.
- Arabic digits are not read well.
- A clear, straight photo gives better results.
