"""Download the official portable Quarto build for local verification."""
from pathlib import Path
import urllib.request
import zipfile

version = "1.10.18"
root = Path(__file__).resolve().parents[1]
tools = root / ".tools"
archive = tools / f"quarto-{version}-win.zip"
url = f"https://github.com/quarto-dev/quarto-cli/releases/download/v{version}/{archive.name}"
tools.mkdir(exist_ok=True)
if not archive.exists():
    urllib.request.urlretrieve(url, archive)
    print("Downloaded", archive, archive.stat().st_size)
with zipfile.ZipFile(archive) as bundle:
    bundle.extractall(tools / "quarto")
print("Extracted", tools / "quarto")
