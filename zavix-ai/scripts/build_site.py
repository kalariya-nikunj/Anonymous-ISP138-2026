"""Assemble the public site and authenticated workspace without publishing local data."""
import shutil
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
output = root / "dist"
shutil.copytree(root / "showcase/public", output, dirs_exist_ok=True)
for source in (root / "web/static").iterdir():
    if source.is_file() and source.suffix in {".js", ".css", ".html", ".txt", ".png"}:
        if source.name == "index.html":
            page = source.read_text(encoding="utf-8").replace(
                '<script src="/app.js" defer>',
                '<script src="/vendor/supabase.js" defer></script>\n'
                '<script src="/cloud.js" defer></script>\n<script src="/app.js" defer>')
            page = page.replace("Runs only on this computer.", "Practice data is saved to your account.")
            (output / "workspace.html").write_text(page, encoding="utf-8")
        else:
            shutil.copyfile(source, output / source.name)

# The optional browser model uses pinned assets, checked by the existing installer.
subprocess.run([sys.executable, str(root / "scripts/fetch_ai_runtime.py"), "--dest", str(output)], check=True)
