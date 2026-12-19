"""Make showcase/public/qr.svg for the website address.  .\\.venv\\Scripts\\python showcase\\make_qr.py https://your-site.vercel.app"""
import sys
from pathlib import Path

import segno

url = sys.argv[1] if len(sys.argv) > 1 else "https://github.com/kalariya-nikunj/Anonymous-ISP138-2026/tree/main/zavix-ai"
segno.make(url, error="m").save(Path(__file__).resolve().parent / "public" / "qr.svg", scale=6, border=2)
print("QR code for", url)
