import pdfplumber
import pandas as pd

def parse_pdf_to_csv(pdf_path, csv_path):
    data = {}
    with pdfplumber.open(pdf_path) as pdf:
         for page in pdf.pages:
            text = page.extract_text()
            lines = text.split('\n')
            for line in lines:
                if ':' in line:
                    key, value = line.split(':', 1)
                    data[key.strip()] = value.strip()

    df = pd.DataFrame([data])  # One row per PDF
    df.to_csv(csv_path, index=False)

# Example usage
parse_pdf_to_csv("spring boot RESUME2.pdf", "client_data.csv")
