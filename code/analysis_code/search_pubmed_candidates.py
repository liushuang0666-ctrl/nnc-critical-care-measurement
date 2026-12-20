from __future__ import annotations

import json
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import requests


BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
OUT = Path(__file__).resolve().parents[1] / "work" / "pubmed_candidates.json"

queries = {
    "guideline_espen": "ESPEN guideline clinical nutrition in the intensive care unit",
    "guideline_aspen": "Guidelines for the Provision and Assessment of Nutrition Support Therapy in the Adult Critically Ill Patient",
    "target_trial": "TARGET trial energy-dense enteral nutrition critically ill",
    "eat_icu": "EAT-ICU early goal-directed nutrition critically ill",
    "permit": "PermiT trial permissive underfeeding critically ill",
    "epanic": "EPaNIC early versus late parenteral nutrition critically ill",
    "calories": "CALORIES trial parenteral versus enteral nutrition critically ill",
    "nutrirea3": "NUTRIREA-3 calorie restriction critically ill",
    "indirect_calorimetry": "indirect calorimetry critically ill nutrition systematic review",
    "propofol_calories": "propofol lipid calories critically ill energy intake",
    "propofol_pediatric": "propofol caloric intake mechanical ventilation",
    "dextrose_critical": "dextrose containing intravenous fluids calories critically ill",
    "glucose_control": "intensive insulin therapy critically ill van den Berghe",
    "nice_sugar": "intensive versus conventional glucose control critically ill NICE-SUGAR",
    "citrate_crrt": "regional citrate anticoagulation continuous renal replacement therapy",
    "kdigo_aki": "KDIGO clinical practice guideline acute kidney injury",
    "bland_altman": "Statistical methods for assessing agreement between two methods of clinical measurement",
    "icc_absolute": "A guideline of selecting and reporting intraclass correlation coefficients for reliability research",
    "regression_calibration": "Correction of logistic regression relative risk estimates confidence intervals systematic within-person measurement error",
    "measurement_error_bmj": "Random measurement error and regression dilution bias",
    "rcs": "Dose-response analyses using restricted cubic spline functions in public health research",
    "mice": "Multiple imputation using chained equations issues and guidance",
    "strobe": "Strengthening the Reporting of Observational Studies in Epidemiology STROBE statement",
    "record": "REporting of studies Conducted using Observational Routinely-collected health Data RECORD statement",
    "evalue": "Sensitivity Analysis in Observational Research Introducing the E-Value",
    "negative_controls": "Negative controls a tool for detecting confounding and bias in observational studies",
    "mimic4": "MIMIC-IV a freely accessible electronic health record dataset",
    "eicu": "eICU Collaborative Research Database freely available multi-center database critical care research",
    "multilevel_icc": "A brief conceptual tutorial of multilevel analysis in social epidemiology intraclass correlation",
    "tripod": "Transparent Reporting of a multivariable prediction model for Individual Prognosis Or Diagnosis TRIPOD statement",
    "harrell_rcs": "Regression Modeling Strategies restricted cubic splines Harrell",
    "nutrition_metaanalysis": "enteral versus parenteral nutrition critically ill meta-analysis",
    "energy_targets": "energy delivery outcomes critically ill systematic review meta-analysis",
    "hypertriglyceridemia_ppn": "propofol hypertriglyceridemia critically ill",
    "critical_care_glycemia": "glycemic variability critical illness outcomes",
}


def search(query: str, retmax: int = 5) -> list[str]:
    response = requests.get(
        f"{BASE}/esearch.fcgi",
        params={
            "db": "pubmed",
            "term": query,
            "retmode": "json",
            "retmax": retmax,
            "sort": "relevance",
            "tool": "codex_literature",
            "email": "research@example.com",
        },
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["esearchresult"]["idlist"]


def fetch(pmids: list[str]) -> list[dict]:
    if not pmids:
        return []
    response = requests.get(
        f"{BASE}/efetch.fcgi",
        params={
            "db": "pubmed",
            "id": ",".join(pmids),
            "retmode": "xml",
            "tool": "codex_literature",
            "email": "research@example.com",
        },
        timeout=30,
    )
    response.raise_for_status()
    root = ET.fromstring(response.content)
    records = []
    for article in root.findall(".//PubmedArticle"):
        pmid = article.findtext(".//PMID")
        title = "".join(article.find(".//ArticleTitle").itertext()) if article.find(".//ArticleTitle") is not None else ""
        journal = article.findtext(".//Journal/Title") or article.findtext(".//Journal/ISOAbbreviation") or ""
        year = (
            article.findtext(".//JournalIssue/PubDate/Year")
            or article.findtext(".//JournalIssue/PubDate/MedlineDate")
            or ""
        )
        volume = article.findtext(".//JournalIssue/Volume") or ""
        issue = article.findtext(".//JournalIssue/Issue") or ""
        pages = article.findtext(".//Pagination/MedlinePgn") or article.findtext(".//Pagination/StartPage") or ""
        authors = []
        for author in article.findall(".//AuthorList/Author"):
            family = author.findtext("LastName") or author.findtext("CollectiveName") or ""
            given = author.findtext("ForeName") or author.findtext("Initials") or ""
            if family:
                authors.append(f"{family} {given}".strip())
        doi = ""
        for identifier in article.findall(".//ArticleId"):
            if identifier.attrib.get("IdType") == "doi":
                doi = (identifier.text or "").strip()
                break
        abstract_parts = []
        for abstract in article.findall(".//Abstract/AbstractText"):
            abstract_parts.append("".join(abstract.itertext()))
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
                "doi": doi,
                "abstract": " ".join(abstract_parts),
            }
        )
    return records


results = {}
all_pmids: set[str] = set()
for topic, query in queries.items():
    pmids = search(query)
    results[topic] = {"query": query, "pmids": pmids}
    all_pmids.update(pmids)
    time.sleep(0.36)

records = fetch(sorted(all_pmids, key=int))
by_pmid = {record["pmid"]: record for record in records}
for topic, data in results.items():
    data["records"] = [by_pmid[pmid] for pmid in data["pmids"] if pmid in by_pmid]

OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
for topic, data in results.items():
    print(f"\n## {topic}")
    for record in data["records"]:
        print(record["pmid"], record["year"], record["title"])
        print(" ", record["journal"], record["doi"])
