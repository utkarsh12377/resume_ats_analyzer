from PIL import Image, ImageDraw, ImageFont
import zipfile
import os

# Create a simple PDF with a single text line
pdf_bytes = b"""%PDF-1.1
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>
endobj
4 0 obj
<< /Length 44 >>
stream
BT
/F1 24 Tf
100 700 Td
(John Doe - Software Engineer) Tj
ET
endstream
endobj
5 0 obj
<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>
endobj
xref
0 6
0000000000 65535 f 
0000000010 00000 n 
0000000061 00000 n 
0000000116 00000 n 
0000000211 00000 n 
0000000312 00000 n 
trailer << /Root 1 0 R /Size 6 >>
startxref
399
%%EOF"""

with open('sample_resume.pdf', 'wb') as f:
    f.write(pdf_bytes)

# Create a placeholder screenshot PNG
w, h = 900, 600
img = Image.new('RGB', (w, h), color=(245, 248, 255))
d = ImageDraw.Draw(img)
# Draw a header bar
d.rectangle([0, 0, w, 100], fill=(37, 99, 235))
# Add title text
try:
    font = ImageFont.truetype('arial.ttf', 36)
except Exception:
    font = ImageFont.load_default()

d.text((28, 28), 'Resume ATS Analyzer (Demo Screenshot)', font=font, fill=(255,255,255))
img.save('sample_screenshot.png')

# Create README summary
with open('README_SUMMARY.md', 'w', encoding='utf-8') as f:
    f.write('# Quick Demo Files\n\nIncluded files:\n- sample_resume.pdf\n- sample_screenshot.png\n- SUBMISSION_SUMMARY.md\n\nUsage: drop `sample_resume.pdf` into the UI or call the `/analyze_api` endpoint.')

# Zip them
zip_name = 'resume_ats_submission.zip'
with zipfile.ZipFile(zip_name, 'w') as z:
    z.write('sample_resume.pdf')
    z.write('sample_screenshot.png')
    z.write('SUBMISSION_SUMMARY.md')
    z.write('README_SUMMARY.md')

print('Created:', zip_name)
print('Contents:', z.namelist())
