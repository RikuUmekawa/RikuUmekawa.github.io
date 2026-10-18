"""Start Quarto's local preview using an installed or portable CLI."""
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
quarto = shutil.which("quarto") or str(ROOT / ".tools" / "quarto" / "bin" / "quarto.exe")
subprocess.run([quarto, "preview", "--no-browser", "--port", "4322"], cwd=ROOT, check=True)
