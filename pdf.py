
import pypdf
import sys

with open(sys.argv[1], 'rb') as file:
    reader = pypdf.PdfReader(file)
    text = ""
    for page in reader.pages:
        text += page.extract_text()
    print(text)