"""Build HTML and both CV PDFs from the committed public data snapshot."""
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
QUARTO = shutil.which("quarto") or str(ROOT / ".tools" / "quarto" / "bin" / "quarto.exe")


def run(*args):
    subprocess.run([QUARTO, *args], cwd=ROOT, check=True)


subprocess.run([sys.executable, "scripts/site_data.py", "render"], cwd=ROOT, check=True)
run("render", "--to", "html")
destination = ROOT / "_site" / "downloads"
destination.mkdir(parents=True, exist_ok=True)
for language in ("ja", "en"):
    run("render", f"pdf/cv-{language}.qmd", "--to", "typst")
    source = ROOT / "pdf" / f"cv-{language}.pdf"
    shutil.copy2(source, destination / source.name)
print("Site and CV PDFs built in", ROOT / "_site")
