from __future__ import annotations

import json
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import requests


BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = ROOT / "work" / "verified_references_40.json"
OUT_CSV = ROOT / "tables" / "reference_verification_40.csv"

pmids = [
    "30348463",
    "37517372",
    "34784064",
    "26773077",
    "30346225",
    "25992505",
    "21714640",
    "36958363",
    "25271389",
    "28936712",
    "33639997",
    "36432536",
    "27129307",
    "32998412",
    "37739675",
    "25605706",
    "27623980",
    "28800404",
    "15855223",
    "33490957",
    "35724444",
    "11794168",
    "19318384",
    "33095849",
    "37248514",
    "23394211",
    "2868172",
    "26110027",
    "27330520",
    "2799131",
    "20573762",
    "20087875",
    "21225900",
    "17938396",
    "26440803",
    "28693043",
    "20335814",
    "36596836",
    "30204154",
    "16537344",
]

manual_doi = {"2868172": "10.1016/S0140-6736(86)90837-8"}


def fetch_records(ids: list[str]) -> list[dict]:
    response = requests.get(
        f"{BASE}/efetch.fcgi",
        params={"db": "pubmed", "id": ",".join(ids), "retmode": "xml"},
        timeout=60,
    )
    response.raise_for_status()
    root = ET.fromstring(response.content)
    records = []
    for article in root.findall(".//PubmedArticle"):
        pmid = article.findtext(".//PMID") or ""
        title_node = article.find(".//ArticleTitle")
        title = "".join(title_node.itertext()) if title_node is not None else ""
        journal = (
            article.findtext(".//Journal/ISOAbbreviation")
            or article.findtext(".//Journal/Title")
            or ""
        )
        year = (
            article.findtext(".//JournalIssue/PubDate/Year")
            or article.findtext(".//JournalIssue/PubDate/MedlineDate")
            or ""
        )
        volume = article.findtext(".//JournalIssue/Volume") or ""
        issue = article.findtext(".//JournalIssue/Issue") or ""
        pages = (
            article.findtext(".//Pagination/MedlinePgn")
            or article.findtext(".//Pagination/StartPage")
            or ""
        )
        authors = []
        for author in article.findall(".//AuthorList/Author"):
            family = author.findtext("LastName") or ""
            given = author.findtext("Initials") or author.findtext("ForeName") or ""
            collective = author.findtext("CollectiveName") or ""
            if collective:
                authors.append(collective)
            elif family:
                authors.append(f"{family} {given}".strip())
        doi = ""
        for identifier in article.findall(".//ArticleId"):
            if identifier.attrib.get("IdType") == "doi":
                doi = (identifier.text or "").strip()
                break
        records.append(
            {
                "pmid": pmid,
                "title": title,
                "journal": journal,
                "year": year,
                "volume": volume,
                "issue": issue,
                "pages": pages,
                "authors": authors,
                "doi": doi or manual_doi.get(pmid, ""),
            }
        )
    return records


records = []
for start in range(0, len(pmids), 10):
    records.extend(fetch_records(pmids[start : start + 10]))
    time.sleep(0.4)
by_pmid = {record["pmid"]: record for record in records}
ordered = [by_pmid[pmid] for pmid in pmids]

verification = []
for index, record in enumerate(ordered, 1):
    doi = record["doi"]
    crossref_status = ""
    crossref_title = ""
    if doi:
        try:
            response = requests.get(
                f"https://api.crossref.org/works/{doi}",
                headers={"User-Agent": "critical-care-measurement-study/1.0"},
                timeout=30,
            )
            crossref_status = response.status_code
            if response.ok:
                metadata = response.json()["message"]
                crossref_title = (
                    metadata.get("title", [""])[0]
                    if metadata.get("title")
                    else ""
                )
        except Exception as exc:
            crossref_status = f"error:{type(exc).__name__}"
        time.sleep(0.08)
    record["number"] = index
    record["crossref_status"] = crossref_status
    record["crossref_title"] = crossref_title
    authors = record["authors"]
    author_text = ", ".join(authors[:6]) + (", et al." if len(authors) > 6 else ".")
    citation = (
        f"{author_text} {record['title']} {record['journal']}. "
        f"{record['year']};{record['volume']}"
        + (f"({record['issue']})" if record["issue"] else "")
        + (f":{record['pages']}" if record["pages"] else "")
        + f". doi:{record['doi']}"
    )
    record["citation"] = citation
    verification.append(record)

OUT_JSON.write_text(
    json.dumps(verification, ensure_ascii=False, indent=2), encoding="utf-8"
)
import pandas as pd

pd.DataFrame(
    [
        {
            "number": r["number"],
            "pmid": r["pmid"],
            "doi": r["doi"],
            "title": r["title"],
            "journal": r["journal"],
            "year": r["year"],
            "crossref_status": r["crossref_status"],
            "crossref_title": r["crossref_title"],
        }
        for r in verification
    ]
).to_csv(OUT_CSV, index=False)
print("references", len(verification))
print(
    "crossref_ok",
    sum(str(r["crossref_status"]).startswith("2") for r in verification),
)
