from pathlib import Path
import urllib.request

root = Path(__file__).resolve().parents[1] / "assets" / "brands"
root.mkdir(parents=True, exist_ok=True)
assets = {
    "orcid.svg": "https://orcid.org/assets/vectors/orcid.logo.icon.svg",
    "researchmap-logo.gif": "https://researchmap.jp/img/logo_small.gif",
}
for name, url in assets.items():
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=25) as response:
        body = response.read()
    (root / name).write_bytes(body)
    print(name, len(body))
