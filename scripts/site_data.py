"""Fetch public records and build the site's shared, privacy-filtered content.

Only Python's standard library is required. The raw presentation CSV is kept in
memory and never written to disk.
"""
from __future__ import annotations

import argparse
import csv
import calendar
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import re
import unicodedata
import urllib.parse
import urllib.request


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "public.json"
GENERATED = ROOT / "generated"
RM = "https://api.researchmap.jp/r.umekawa"
ORCID = "https://pub.orcid.org/v3.0/0009-0008-2677-4916/record"
CROSSREF = "https://api.crossref.org/works/"
SHEET = "https://docs.google.com/spreadsheets/d/1UWDhckUJgN7-VIlu2iDGIBti3dUtH2Bm"
PRESENTATIONS = SHEET + "/gviz/tq?tqx=out:csv&sheet=Conferences"
TRANSLATIONS = SHEET + "/gviz/tq?tqx=out:csv&sheet=NameTranslation"


def request(url: str, accept: str = "application/json") -> bytes:
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "RikuUmekawa-website/1.0"})
    with urllib.request.urlopen(req, timeout=35) as response:
        return response.read()


def json_request(url: str) -> dict:
    return json.loads(request(url))


def csv_request(url: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(request(url, "text/csv").decode("utf-8-sig"))))


def lang(value, locale: str) -> str:
    if isinstance(value, dict):
        return str(value.get(locale) or "")
    return str(value or "")


def clean(value: str) -> str:
    return " ".join(str(value or "").replace("\u00a0", " ").split())


def categories(root: dict) -> dict[str, list]:
    result = {}
    for category in root.get("@graph", []):
        name = category.get("@type")
        total = category.get("total_items", 0)
        items = category.get("items", [])
        if len(items) < total:
            items = []
            offset = 0
            while offset < total:
                page = json_request(f"{RM}/{name}?limit=100&offset={offset}")
                chunk = page.get("items", [])
                if not chunk:
                    raise ValueError(f"researchmap pagination stopped: {name} {offset}/{total}")
                items.extend(chunk)
                offset += len(chunk)
        if len(items) != total:
            raise ValueError(f"researchmap count mismatch: {name} {len(items)}/{total}")
        result[name] = [item for item in items if item.get("display") == "disclosed"]
    return result


def date_parts(raw: str) -> tuple[str, int]:
    match = re.search(r"([0-9]{4})年\s*([0-9]{1,2})月\s*([0-9]{1,2})日", unicodedata.normalize("NFKC", raw))
    if not match:
        raise ValueError(f"Cannot read presentation date: {raw}")
    year, month, day = map(int, match.groups())
    return f"{year:04d}-{month:02d}-{day:02d}", year


def conference_date(raw: str, locale: str) -> str:
    normalized = unicodedata.normalize("NFKC", raw)
    start = re.search(r"([0-9]{4})年\s*([0-9]{1,2})月\s*([0-9]{1,2})日", normalized)
    if not start:
        raise ValueError(f"Cannot read conference date: {raw}")
    year, month, day = map(int, start.groups())
    tail = normalized[start.end():]
    end_full = re.search(r"[~〜～–-]\s*([0-9]{1,2})月\s*([0-9]{1,2})日", tail)
    end_day = re.search(r"[~〜～–-]\s*([0-9]{1,2})日", tail)
    if locale == "ja":
        if end_full:
            return f"{year}年{month}月{day}日–{int(end_full.group(1))}月{int(end_full.group(2))}日"
        if end_day:
            return f"{year}年{month}月{day}日–{int(end_day.group(1))}日"
        return f"{year}年{month}月{day}日"
    first = f"{calendar.month_name[month]} {day}"
    if end_full:
        end_month, last = map(int, end_full.groups())
        return f"{year}, {first}–{calendar.month_name[end_month]} {last}"
    if end_day:
        return f"{year}, {first}–{int(end_day.group(1))}"
    return f"{year}, {first}"


def is_english_title(title: str) -> bool:
    return bool(re.search(r"[A-Za-z]", title)) and not bool(re.search(r"[\u3040-\u30ff\u3400-\u9fff]", title))


def skeleton(name: str) -> str:
    name = re.sub(r"\s+", "", unicodedata.normalize("NFKC", name))
    name = re.sub(r"[0-9]{4}年", "", name)
    return re.sub(r"第[0-9]+回", "第#回", name)


def ordinal(number: int) -> str:
    suffix = "th" if number % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return f"{number}{suffix}"


def translate_meeting(name: str, year: int, rows: list[dict], notices: list[str]) -> str:
    if not re.search(r"[\u3040-\u30ff\u3400-\u9fff]", name):
        return name
    matches = [row for row in rows if skeleton(row.get("JAP", "")) == skeleton(name)]
    if len(matches) != 1:
        notices.append(f"大会名の英語対応を確認: {name} (候補 {len(matches)})")
        return name
    source = matches[0]
    translated = clean(source.get("ENG", ""))
    if not translated:
        notices.append(f"大会名の英語欄が空: {name}")
        return name
    source_name = unicodedata.normalize("NFKC", source["JAP"])
    original_name = unicodedata.normalize("NFKC", name)
    source_ordinal = re.search(r"第([0-9]+)回", source_name)
    target_ordinal = re.search(r"第([0-9]+)回", original_name)
    if source_ordinal and target_ordinal:
        translated = re.sub(rf"\b{source_ordinal.group(1)}(?:st|nd|rd|th)\b", ordinal(int(target_ordinal.group(1))), translated, count=1)
    explicit_year = re.search(r"([0-9]{4})年", original_name)
    if explicit_year and int(explicit_year.group(1)) != year:
        notices.append(f"大会名と日時の年が異なる: {name} / {year}")
    target_year = int(explicit_year.group(1)) if explicit_year else year
    source_year = re.search(r"([0-9]{4})年", source_name)
    if source_year:
        translated = re.sub(rf"\b{source_year.group(1)}\b", str(target_year), translated, count=1)
    elif re.search(r"\b[0-9]{4}\b", translated):
        translated = re.sub(r"\b[0-9]{4}\b", str(target_year), translated, count=1)
    if translated.endswith("Societ"):
        notices.append(f"NameTranslation の末尾表記を確認: {name} → {translated}")
    return translated


def fetch(*, refresh_researchmap: bool = False) -> dict:
    notices = []
    if refresh_researchmap:
        records = fetch_researchmap()
    else:
        saved = json.loads(DATA.read_text(encoding="utf-8"))
        records = {key: saved[key] for key in ("profile", "projects", "fellowships", "awards")}
        # Legacy snapshots used a single timestamp for all sources.
        records["researchmap_updated"] = saved.get("researchmap_updated", saved["updated"])
        print("Using saved researchmap records from", records["researchmap_updated"])
    if not records["profile"].get("name", {}).get("ja"):
        raise ValueError("Missing researchmap profile")
    if not records["profile"]["email"]:
        notices.append("researchmap に公開メールがありません")

    original = csv_request(PRESENTATIONS)
    translation = csv_request(TRANSLATIONS)
    if not original or "タイトル" not in original[0] or "日時" not in original[0]:
        raise ValueError("Presentation CSV headers changed")
    if not translation or {"JAP", "ENG"} - set(translation[0]):
        raise ValueError("NameTranslation CSV headers changed")
    presentations = []
    seen = set()
    for row in original:
        title = clean(row.get("タイトル", ""))
        if not title:
            continue
        date, year = date_parts(row.get("日時", ""))
        meeting = clean(row.get("大会名", ""))
        key = (title, date, meeting)
        if key in seen:
            continue
        seen.add(key)
        presentations.append({
            "title": title, "date": date, "date_label": clean(row.get("日時", "")),
            "year": year, "meeting": meeting,
            "meeting_en": translate_meeting(meeting, year, translation, notices),
            "venue": clean(row.get("開催地", "")), "authors": clean(row.get("名義", "")),
            "english_title": is_english_title(title),
        })
    if not presentations:
        raise ValueError("Presentation list unexpectedly empty")
    presentations.sort(key=lambda item: (item["date"], item["title"]), reverse=True)

    record = json_request(ORCID)
    works = []
    doi_seen = set()
    for group in record.get("activities-summary", {}).get("works", {}).get("group", []):
        for summary in group.get("work-summary", []):
            ids = summary.get("external-ids", {}).get("external-id", [])
            doi = next((clean(i.get("external-id-value", "")).lower() for i in ids if i.get("external-id-type", "").lower() == "doi"), "")
            title = clean((summary.get("title") or {}).get("title", {}).get("value", ""))
            key = doi or title.casefold()
            if not title or key in doi_seen:
                continue
            doi_seen.add(key)
            date_info = summary.get("publication-date") or {}
            year = (date_info.get("year") or {}).get("value", "")
            if not doi:
                raise ValueError(f"APA journal metadata needs a DOI: {title}")
            crossref = json_request(CROSSREF + urllib.parse.quote(doi, safe="/"))["message"]
            authors = [{"given": clean(a.get("given", "")), "family": clean(a.get("family", ""))} for a in crossref.get("author", [])]
            if not authors or any(not a["given"] or not a["family"] for a in authors):
                raise ValueError(f"Incomplete Crossref authors: {doi}")
            journal = (crossref.get("container-title") or [""])[0] or (summary.get("journal-title") or {}).get("value", "")
            works.append({"title": title, "year": year, "journal": journal, "doi": doi,
                          "authors": authors, "volume": str(crossref.get("volume") or ""),
                          "issue": str(crossref.get("issue") or ""),
                          "page": str(crossref.get("article-number") or crossref.get("page") or "")})
    if not works:
        raise ValueError("ORCID work list unexpectedly empty")
    works.sort(key=lambda item: (item["year"], item["title"]), reverse=True)

    return {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        **records,
        "publications": works,
        "presentations": presentations,
        "notices": sorted(set(notices)),
        "source_counts": {
            "sheet_rows": len(original),
            "presentations": len(presentations),
            "english_presentations": sum(p["english_title"] for p in presentations),
            "orcid_works": len(works),
        },
    }


def fetch_researchmap() -> dict:
    rm = json_request(RM)
    graph = categories(rm)
    profile = {
        "name": {code: clean(lang(rm.get("family_name"), code) + lang(rm.get("given_name"), code)) if code == "ja" else clean(lang(rm.get("given_name"), code) + " " + lang(rm.get("family_name"), code)) for code in ("ja", "en")},
        "name_kana": clean(lang(rm.get("family_name"), "ja-Kana") + " " + lang(rm.get("given_name"), "ja-Kana")),
        "email": rm.get("contact_point") if rm.get("display_contact_point") == "disclosed" and isinstance(rm.get("contact_point"), str) else "",
        "affiliations": [{code: clean(" · ".join(part for part in (lang(item.get("affiliation"), code), lang(item.get("section"), code)) if part)) for code in ("ja", "en")} for item in rm.get("affiliations", []) if item.get("display_affiliation") == "disclosed"],
        "degree": [{"date": item.get("degree_date", ""), **{code: clean(lang(item.get("degree"), code) + " · " + lang(item.get("degree_institution"), code)) for code in ("ja", "en")}} for item in rm.get("degrees", []) if item.get("display_degree") == "disclosed"],
        "education": [{"from": item.get("from_date", ""), "to": item.get("to_date", ""), **{code: clean(lang(item.get("affiliation"), code) + " · " + lang(item.get("department"), code)) for code in ("ja", "en")}} for item in graph.get("education", [])],
        "experience": [{"from": item.get("from_date", ""), "to": item.get("to_date", ""), **{code: clean(" · ".join(part for part in (lang(item.get("job"), code), lang(item.get("affiliation"), code)) if part)) if lang(item.get("job"), code) else "" for code in ("ja", "en")}} for item in graph.get("research_experience", [])],
        "interests": {code: [lang(item.get("keyword"), code) for item in graph.get("research_interests", []) if lang(item.get("keyword"), code)] for code in ("ja", "en")},
        "areas": {code: [lang(item.get("research_field"), code) for item in graph.get("research_areas", []) if lang(item.get("research_field"), code)] for code in ("ja", "en")},
    }
    projects = []
    for item in graph.get("research_projects", []):
        projects.append({"from": item.get("from_date", ""), "to": item.get("to_date", ""), **{field: {code: lang(item.get(source), code) for code in ("ja", "en")} for field, source in (("title", "research_project_title"), ("system", "system_name"), ("organization", "offer_organization"))}})
    fellowships = []
    for item in graph.get("research_experience", []):
        if "特別研究員" in lang(item.get("job"), "ja") or "research fellow" in lang(item.get("job"), "en").lower():
            fellowships.append({"from": item.get("from_date", ""), "to": item.get("to_date", ""), "job": {code: lang(item.get("job"), code) for code in ("ja", "en")}, "organization": {code: lang(item.get("affiliation"), code) for code in ("ja", "en")}})
    awards = []
    for item in graph.get("awards", []):
        names = {code: lang(item.get("award_name"), code) for code in ("ja", "en")}
        if any(names[code] and names[code] == project["system"][code] for project in projects for code in ("ja", "en")):
            continue  # This award is already listed as a funded research project.
        awards.append({"date": item.get("award_date", ""), "name": names, "organization": {code: lang(item.get("association"), code) for code in ("ja", "en")}})
    return {
        "researchmap_updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "profile": profile,
        "projects": projects,
        "fellowships": fellowships,
        "awards": awards,
    }


def write_atomic(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def md(value: str) -> str:
    safe = re.sub(r"([\\`*_\[\]<>^])", r"\\\1", str(value or ""))
    return safe.replace("~", "&#126;")


def apa_authors(authors: list[dict]) -> str:
    names = []
    for author in authors:
        initials = " ".join(part[0].upper() + "." for part in re.findall(r"[A-Za-z]+", author["given"]))
        names.append(f"{md(author['family'])}, {initials}")
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return " & ".join(names)
    return ", ".join(names[:-1]) + ", & " + names[-1]


def apa_article(work: dict) -> str:
    title = md(work["title"])
    title_end = "" if title.endswith(("?", "!", "？", "！", ".")) else "."
    journal = md(work["journal"])
    source = f"*{journal}"
    if work.get("volume"):
        source += f", {md(work['volume'])}"
    source += "*"
    if work.get("issue"):
        source += f"({md(work['issue'])})"
    if work.get("page"):
        source += f", {md(work['page'])}"
    return (f"- {apa_authors(work['authors'])} ({work['year']}). {title}{title_end} "
            f"{source}. <https://doi.org/{urllib.parse.quote(work['doi'], safe='/')}>")


def presentation_authors(item: dict) -> str:
    source = clean(item["authors"])
    if item["english_title"] and source.startswith("Riku Umekawa, "):
        full_names = re.split(r",\s*|\s+and\s+", source)
        authors = []
        for full_name in full_names:
            parts = full_name.split()
            if len(parts) < 2:
                raise ValueError(f"Cannot format presentation author: {source}")
            authors.append({"given": " ".join(parts[:-1]), "family": parts[-1]})
        return apa_authors(authors).rstrip(". ")
    if item["english_title"]:
        matches = re.findall(r"([A-Za-z'-]+),\s*((?:[A-Z]\.?(?:\s*))+)", source)
        if matches:
            authors = [{"family": family, "given": " ".join(re.findall(r"[A-Z]", initials))}
                       for family, initials in matches]
            return apa_authors(authors).rstrip(". ")
    return md(source).rstrip(". ")


def apa_presentation(item: dict, locale: str) -> str:
    english = item["english_title"]
    authors = presentation_authors(item)
    meeting = md(item["meeting_en"] if locale == "en" else item["meeting"])
    venue = md(item["venue"].rstrip(". "))
    title = md(item["title"])
    date = conference_date(item["date_label"], "en" if english else "ja")
    if english:
        return f"- {authors}. ({date}). *{title}* [Conference presentation]. {meeting}" + (f", {venue}." if venue else ".")
    return f"- {authors}（{date}）．*{title}*［学会発表］．{meeting}" + (f"，{venue}．" if venue else "．")


def period(start: str, end: str, locale: str) -> str:
    return f"{start}–{('現在' if locale == 'ja' else 'Present') if end == '9999' else end}"


def entries(title: str, records: list[str]) -> str:
    return "## " + title + "\n\n" + ("\n\n".join(records) if records else "—") + "\n"


def render(data: dict):
    p = data["profile"]
    for locale in ("ja", "en"):
        j = locale == "ja"
        local = lambda values: md(values.get(locale) or values.get("ja") or values.get("en") or "")
        pub = [apa_article(w) for w in data["publications"]]
        write_atomic(GENERATED / f"publications-{locale}.md", "\n".join(pub) + "\n")
        pres = []
        for item in data["presentations"]:
            if not j and not item["english_title"]:
                continue
            pres.append(apa_presentation(item, locale))
        write_atomic(GENERATED / f"presentations-{locale}.md", "\n".join(pres) + "\n")
        grants = []
        for item in data["projects"]:
            grants.append(f"- **{local(item['system'])}** ({period(item['from'], item['to'], locale)}). {local(item['title'])}. {local(item['organization'])}.")
        fellows = [f"- **{local(item['job'])}** ({period(item['from'], item['to'], locale)}). {local(item['organization'])}." for item in data["fellowships"]]
        write_atomic(GENERATED / f"funding-{locale}.md", entries("研究費" if j else "Research funding", grants) + "\n" + entries("フェローシップ" if j else "Fellowships", fellows))
        education = [f"- {period(item['from'], item['to'], locale)} — {md(item[locale])}" for item in p["education"] if item[locale]]
        degree = [f"- {item['date']} — {md(item[locale])}" for item in p["degree"] if item[locale]]
        experience = [f"- {period(item['from'], item['to'], locale)} — {md(item[locale])}" for item in p["experience"] if item[locale]]
        write_atomic(GENERATED / f"profile-{locale}.md", entries("学歴" if j else "Education", education) + "\n" + entries("学位" if j else "Degree", degree) + "\n" + entries("経歴" if j else "Experience", experience))
        write_atomic(GENERATED / f"keywords-{locale}.md", " · ".join(md(x) for x in p["interests"][locale]) + "\n")
        label_affiliation = "所属" if j else "Affiliation"
        label_contact = "連絡先" if j else "Contact"
        label_profiles = "外部プロフィール" if j else "Profiles"
        affiliation = md(p["affiliations"][0][locale]) if p["affiliations"] else ""
        email = p["email"]
        summary = [f"**{label_affiliation}**　{affiliation}", f"**{label_contact}**　[{email}](mailto:{email})" if email else f"**{label_contact}**　未設定" if j else f"**{label_contact}**　Not listed", f"**{label_profiles}**　[researchmap](https://researchmap.jp/r.umekawa) · [ORCID](https://orcid.org/0009-0008-2677-4916) · [GitHub](https://github.com/RikuUmekawa)"]
        write_atomic(GENERATED / f"summary-{locale}.md", "::: {.profile-card}\n\n" + "  \n".join(summary) + "\n\n:::\n")
        awards = [f"- {item['date']} — **{local(item['name'])}**. {local(item['organization'])}." for item in data["awards"] if item["name"].get(locale)]
        write_atomic(GENERATED / f"awards-{locale}.md", "\n".join(awards) + "\n")
        cv_name = "梅川璃空（うめかわ りく）(Riku UMEKAWA)" if j else "Riku UMEKAWA"
        cv = [f"# {cv_name} / CV", "", f"{md(p['affiliations'][0][locale]) if p['affiliations'] else ''}  ", f"{p['email']}  ", "https://orcid.org/0009-0008-2677-4916", "", entries("学歴" if j else "Education", education), entries("学位" if j else "Degree", degree), entries("経歴" if j else "Experience", experience), entries("論文" if j else "Publications", pub), entries("学会発表" if j else "Presentations", pres), entries("研究費" if j else "Research funding", grants), entries("フェローシップ" if j else "Fellowships", fellows), entries("受賞" if j else "Awards", awards)]
        if not j:
            position = cv.index(entries("研究費" if j else "Research funding", grants))
            cv.insert(position, "```{=typst}\n#pagebreak()\n```")
        if j:
            write_atomic(GENERATED / "cv-ja-pdf-body.md", "\n".join(cv))
            cv[0] = "# <ruby>梅川璃空<rt>うめかわ りく</rt></ruby> (Riku UMEKAWA) / CV"
        write_atomic(GENERATED / f"cv-{locale}-body.md", "\n".join(cv))
    print(json.dumps(data["source_counts"], ensure_ascii=False))
    for notice in data["notices"]:
        print("NOTICE:", notice)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("refresh", "render"))
    parser.add_argument("--refresh-researchmap", action="store_true",
                        help="Also fetch researchmap from a registered network")
    args = parser.parse_args()
    if args.refresh_researchmap and args.mode != "refresh":
        parser.error("--refresh-researchmap requires refresh")
    if args.mode == "refresh":
        data = fetch(refresh_researchmap=args.refresh_researchmap)
        write_atomic(DATA, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    else:
        data = json.loads(DATA.read_text(encoding="utf-8"))
    render(data)


if __name__ == "__main__":
    main()
