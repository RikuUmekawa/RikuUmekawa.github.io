"""Focused checks for presentation rules and generated public output."""
import json
from pathlib import Path
import sys
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from site_data import is_english_title, ordinal, translate_meeting

data = json.loads((ROOT / "data" / "public.json").read_text(encoding="utf-8"))
presentations = data["presentations"]
counts = data["source_counts"]
assert len(presentations) == counts["presentations"] > 0
english_count = sum(p["english_title"] for p in presentations)
assert english_count == counts["english_presentations"]
assert all(p["english_title"] == is_english_title(p["title"]) for p in presentations)
assert len(data["publications"]) == counts["orcid_works"] > 0
assert not is_english_title("乳児のImplied motion順応におけるERP反応")
assert is_english_title("Measuring brain activity in awake infants using fMRI")
assert ordinal(1) == "1st" and ordinal(2) == "2nd" and ordinal(3) == "3rd"
assert ordinal(11) == "11th" and ordinal(12) == "12th" and ordinal(13) == "13th"
assert ordinal(27) == "27th" and ordinal(43) == "43rd"
translations = [
    {"JAP": "日本基礎心理学会第45回大会", "ENG": "The 45th Annual Meeting of the Japanese Psychonomic Society"},
    {"JAP": "日本視覚学会2026年夏季大会", "ENG": "Vision Society of Japan Summer Meeting 2026"},
    {"JAP": "日本赤ちゃん学会第26回学術集会", "ENG": "The Japanese Society of Baby Science 2026"},
]
notices = []
assert translate_meeting("日本基礎心理学会第43回大会", 2024, translations, notices) == "The 43rd Annual Meeting of the Japanese Psychonomic Society"
assert translate_meeting("日本視覚学会夏季大会", 2023, translations, notices) == "Vision Society of Japan Summer Meeting 2023"
assert translate_meeting("日本赤ちゃん学会第24回学術集会", 2024, translations, notices) == "The Japanese Society of Baby Science 2024"
changed = [dict(translations[0], ENG="The 45th Meeting of the Japanese Psychonomic Society")]
assert translate_meeting("日本基礎心理学会第43回大会", 2024, changed, notices) == "The 43rd Meeting of the Japanese Psychonomic Society"
assert not any(x in json.dumps(data, ensure_ascii=False) for x in ("支出資金", "諸経費", "減額後諸経費"))
for language, expected in (("ja", len(presentations)), ("en", english_count)):
    lines = (ROOT / "generated" / f"presentations-{language}.md").read_text(encoding="utf-8").splitlines()
    assert sum(line.startswith("- ") and ("[Conference presentation]" in line or "［学会発表］" in line) for line in lines) == expected
    assert (ROOT / "_site" / "downloads" / f"cv-{language}.pdf").is_file()
for page in ("index.html", "en/index.html", "presentations.html", "en/presentations.html", "cv.html", "en/cv.html"):
    assert (ROOT / "_site" / page).is_file()


class PresentationTitles(HTMLParser):
    def __init__(self):
        super().__init__()
        self.titles = []
        self.in_item = False
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "li":
            self.in_item = True
        elif tag == "em" and self.in_item:
            self.in_title = True
            self.titles.append("")

    def handle_endtag(self, tag):
        if tag == "em":
            self.in_title = False
        elif tag == "li":
            self.in_item = False

    def handle_data(self, part):
        if self.in_title:
            self.titles[-1] += part


for language in ("ja", "en"):
    page = ROOT / "_site" / ("presentations.html" if language == "ja" else "en/presentations.html")
    html = page.read_text(encoding="utf-8")
    parser = PresentationTitles()
    parser.feed(html)
    # A title can also appear as a substring of another entry or a venue.
    expected = [p["title"] for p in presentations if language == "ja" or p["english_title"]]
    assert parser.titles == expected, f"Presentation titles or order changed: {language}"
    assert 'class="site-sidebar"' in html
    assert 'class="language-switch"' in html
    target = '/en/presentations.html' if language == 'ja' else '/presentations.html'
    assert target in html
for page in ("index.html", "en/index.html"):
    html = (ROOT / "_site" / page).read_text(encoding="utf-8")
    assert "umekawa_pic.png" in html and 'class="quick-links"' in html
assert "<ruby>梅川璃空<rt>うめかわ りく</rt></ruby>" in (ROOT / "_site" / "index.html").read_text(encoding="utf-8")
for asset in ("images/umekawa_pic.png", "brands/orcid.svg", "brands/researchmap-logo.gif"):
    assert (ROOT / "_site" / "assets" / asset).is_file()
print(f"Checks passed: {len(presentations)} presentations on JA site, {english_count} on EN site, translations, privacy and outputs")
