"""US + EU + KR dietary-supplement ingredient and disease-claim screening."""
from __future__ import annotations

import os
import re
from datetime import date

import httpx

from .common import SourceError, TTLCache, envelope, fetch, json_of, make_client, norm, source

cache = TTLCache()
FDA_DIR = "https://cacmap.fda.gov/food/dietary-supplements/dietary-supplement-products-ingredients"
EU_ANNEX = "https://eur-lex.europa.eu/eli/reg/2006/1925/2025-11-26/eng"
KR_BLOCK = "https://www.data.go.kr/data/15132686/openapi.do"
I2715 = "http://openapi.foodsafetykorea.go.kr/api/{key}/I2715/json/{start}/{end}"
ALOE_NOTE = ("The EU General Court judgment of 13 November 2024 (T-189/21 and related) concerns "
             "Regulation 2021/468, which added these entries. Confirm current legal effect with counsel.")

# (canonical, aliases, severity, rule, note)
US_RULES = [
    ("Ephedrine alkaloids", ["ephedra", "ma huang", "ephedrine", "country mallow"], "prohibited",
     "21 CFR 119.1", "Dietary supplements containing ephedrine alkaloids are adulterated."),
    ("DMAA", ["dmaa", "1 3 dmaa", "1 3 dimethylamylamine", "dimethylamylamine", "methylhexanamine", "geranamine"],
     "prohibited", "FDA Ingredient Directory: DMAA", "FDA states it is not lawful in supplements."),
    ("DMHA", ["dmha", "octodrine", "1 5 dimethylhexylamine", "2 aminoisoheptane"], "high",
     "FDA statement (April 2019)", "FDA considers supplements containing DMHA adulterated."),
    ("Phenibut", ["phenibut", "phenyl gaba"], "high", "FDA statement (April 2019)",
     "FDA: does not meet the dietary ingredient definition."),
    ("DMBA", ["dmba", "amp citrate"], "high", "FDA Ingredient Directory: DMBA", ""),
    ("BMPEA", ["bmpea"], "high", "FDA Ingredient Directory: BMPEA", ""),
    ("Higenamine", ["higenamine", "higenamine hcl"], "review", "FDA Ingredient Directory: Higenamine", ""),
    ("Hordenine", ["hordenine", "hordenine hcl"], "review", "FDA Ingredient Directory: Hordenine", ""),
    ("Tianeptine", ["tianeptine", "tianeptine sodium", "tianeptine sulfate"], "high", "FDA safety statements", ""),
    ("Acacia rigidula", ["acacia rigidula"], "review", "FDA Ingredient Directory: Acacia rigidula", ""),
    ("Kava", ["kava", "piper methysticum"], "review", "FDA Ingredient Directory: Kava", ""),
    ("Comfrey", ["comfrey", "symphytum officinale"], "review", "FDA Ingredient Directory: Comfrey", ""),
    ("Cannabidiol", ["cannabidiol", "cbd"], "review", "FDA Ingredient Directory: Cannabidiol", ""),
]
EU_RULES = [
    ("Ephedra herb", ["ephedra", "ma huang", "ephedra sinica"], "prohibited", "Annex III Part A", ""),
    ("Yohimbe bark", ["yohimbe", "yohimbe bark", "pausinystalia yohimbe", "pausinystalia johimbe"],
     "prohibited", "Annex III Part A", ""),
    ("Aloe-emodin", ["aloe emodin"], "high", "Annex III Part A", ALOE_NOTE),
    ("Emodin", ["emodin"], "high", "Annex III Part A", ALOE_NOTE),
    ("Danthron", ["danthron", "dantron"], "prohibited", "Annex III Part A", ""),
    ("Aloe leaf hydroxyanthracene preparations", ["aloe leaf", "aloe leaf extract"], "review",
     "Annex III Part A (only preparations containing hydroxyanthracene derivatives)", ALOE_NOTE),
]
DISCLAIMER_TEXT = re.compile(r"(this product is )?not intended to diagnose,? treat,? cure,? or prevent any disease\.?", re.I)
DISEASE_EN = (r"(diabetes|cancer|tumou?rs?|hypertension|high blood pressure|high cholesterol|heart disease|"
              r"arthritis|alzheimer'?s?|dementia|depression|anxiety disorder|insomnia|obesity|covid(?:-19)?|"
              r"influenza|the flu|eczema|psoriasis|osteoporosis|adhd)")
CLAIM_PATTERNS = [
    ("disease_claim_en", re.compile(
        rf"\b(cur(?:e|es|ed|ing)|treat(?:s|ed|ing|ment of)?|prevent(?:s|ed|ing|ion of)?|heal(?:s|ed|ing)?|"
        rf"revers(?:e|es|ed|ing)|fight(?:s|ing)?|reliev(?:e|es|ed|ing))\b[^.!?]{{0,40}}?\b{DISEASE_EN}\b", re.I)),
    ("drug_like_claim_en", re.compile(
        r"\b(lowers?|reduces?) (blood pressure|blood sugar|cholesterol)\b|"
        r"\b(replaces?|alternative to) (your )?(medication|prescription|insulin|statins?)\b", re.I)),
    ("disease_claim_ko", re.compile(
        r"(당뇨|고혈압|암|관절염|치매|비만|고지혈증|아토피|우울증|불면증|탈모|골다공증|감기|독감)"
        r"(?:병|증)?(?:을|를|의|에)?\s?.{0,12}?(치료|예방|완치|개선|낫게|낫는)")),
]
CLAIM_RULES = {"US": "21 CFR 101.93(g) (disease claims)", "EU": "Regulation (EU) 1169/2011 Art. 7(3)",
               "KR": "식품 등의 표시·광고에 관한 법률 제8조"}


def check_rules(ingredient: str, rules: list, jurisdiction: str) -> list[dict]:
    key = f" {norm(ingredient)} "
    out = []
    for canonical, aliases, severity, rule, note in rules:
        matched = next((a for a in aliases if f" {norm(a)} " in key), None)
        if not matched:
            continue
        # "aloe emodin" must not also count as plain "emodin"
        if canonical == "Emodin" and " aloe emodin " in key:
            continue
        out.append({"ingredient": ingredient, "jurisdiction": jurisdiction, "severity": severity,
                    "rule": rule if jurisdiction == "US" else f"Regulation (EC) 1925/2006 {rule}",
                    "matched_name": canonical, "note": note})
    return out


def check_claims(text: str) -> list[dict]:
    cleaned = DISCLAIMER_TEXT.sub(" ", text or "")
    out = []
    for kind, pattern in CLAIM_PATTERNS:
        for match in pattern.finditer(cleaned):
            jurisdictions = ["KR"] if kind.endswith("_ko") else ["US", "EU"]
            out += [{"type": kind, "jurisdiction": j, "severity": "high", "rule": CLAIM_RULES[j],
                     "evidence": match.group(0).strip()} for j in jurisdictions]
    return out


def find_records(node) -> list[dict]:
    if isinstance(node, list):
        if node and all(isinstance(i, dict) for i in node):
            return [i["item"] if list(i) == ["item"] else i for i in node]
        return next((r for r in map(find_records, node) if r), [])
    if isinstance(node, dict):
        if isinstance(node.get("item"), dict):
            return [node["item"]]
        return next((r for r in map(find_records, node.values()) if r), [])
    return []


def total_of(node) -> int | None:
    if isinstance(node, dict):
        for key, value in node.items():
            if key.lower() in ("totalcount", "total_count"):
                return int(value)
            found = total_of(value)
            if found is not None:
                return found
    return None


def _paged(get_page, size: int) -> list[dict]:
    records: list[dict] = []
    for page in range(300):
        body = get_page(page)
        batch, total = find_records(body), total_of(body)
        records += batch
        if not batch or (total is not None and len(records) >= total) or (total is None and len(batch) < size):
            break
    else:
        raise SourceError("dataset larger than page cap; result would be partial")
    if not records or (total is not None and len(records) < total):
        raise SourceError("empty or partial dataset")
    return records


def download_i2715(client: httpx.Client) -> list[dict]:
    key = os.environ["FOODSAFETYKOREA_KEY"]

    def page(n):
        url = I2715.format(key=key, start=n * 1000 + 1, end=(n + 1) * 1000)
        return json_of(fetch(client, "GET", url))

    today = date.today().strftime("%Y%m%d")
    return [r for r in _paged(page, 1000) if (r.get("END_YMD") or "99991231") >= today]


def download_block_list(client: httpx.Client) -> list[dict]:
    url, key = os.environ["MFDS_BLOCKED_INGREDIENT_API_URL"], os.environ["DATA_GO_KR_SERVICE_KEY"]
    return _paged(lambda n: json_of(fetch(client, "GET", url, params={
        "serviceKey": key, "pageNo": n + 1, "numOfRows": 100, "type": "json"})), 100)


def index_records(records: list[dict], only_field: str | None = None) -> dict:
    index: dict[str, dict] = {}
    for record in records:
        values = [record.get(only_field, "")] if only_field else list(record.values())
        for value in values:
            if isinstance(value, str):
                for part in [value, *re.split(r",\s+|;|/|\n|\(|\)|、", value)]:
                    if len(norm(part)) > 2:
                        index.setdefault(norm(part), record)
    return index


def kr_sources(client: httpx.Client) -> list[tuple[dict, dict | None]]:
    specs = [
        ("MFDS blocked ingredients for overseas direct purchase", KR_BLOCK,
         ("MFDS_BLOCKED_INGREDIENT_API_URL", "DATA_GO_KR_SERVICE_KEY"),
         lambda: index_records(download_block_list(client))),
        ("FoodSafetyKorea blocked overseas products (I2715)", "http://openapi.foodsafetykorea.go.kr/api/{key}/I2715/json/{start}/{end}",
         ("FOODSAFETYKOREA_KEY",), lambda: index_records(download_i2715(client), "INGR_NM_LST")),
    ]
    out = []
    for name, ref, env, build in specs:
        if not all(os.getenv(e) for e in env):
            out.append((source(name, "KR", "not_configured", "Set " + " + ".join(env), ref), None))
            continue
        try:
            index = cache.get(name, build)
            out.append((source(name, "KR", "checked", url=ref), index))
        except SourceError as exc:
            out.append((source(name, "KR", "error", str(exc), ref), None))
    return out


def screen(ingredients: list[str], claim_text: str = "", client: httpx.Client | None = None) -> dict:
    items = [i.strip() for i in ingredients if i and i.strip()]
    if not items and not claim_text.strip():
        raise ValueError("provide ingredients and/or claim_text")
    client = client or make_client()
    findings: list[dict] = []
    korea = kr_sources(client) if items else []
    for item in items:
        findings += check_rules(item, US_RULES, "US") + check_rules(item, EU_RULES, "EU")
        for status, index in korea:
            record = (index or {}).get(norm(item))
            if record:
                findings.append({"ingredient": item, "jurisdiction": "KR", "severity": "high",
                                 "rule": status["source"], "matched_name": item, "record": record})
    findings += check_claims(claim_text)
    sources = [
        source("FDA rules snapshot (curated, not exhaustive)", "US", "checked", url=FDA_DIR),
        source("EU Regulation 1925/2006 Annex III snapshot (Part A only)", "EU", "checked", url=EU_ANNEX),
        *[s for s, _ in korea],
    ]
    if not korea:
        sources.append(source("MFDS ingredient sources", "KR", "checked", "claim text only: rule patterns"))
    return envelope(findings, sources, ingredients_checked=len(items), claim_text_checked=bool(claim_text),
                    limits="Not checked: EU Novel Food status, authorised health-claim register, dose limits.")
