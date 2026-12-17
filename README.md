# Global Supplement Compliance API

*by ClearLabel Labs / InventorINTP*

[![RapidAPI — free tier 100 requests/month](https://img.shields.io/badge/RapidAPI-Try%20free%20%C2%B7%20100%20req%2Fmo-0072FF?logo=rapid&logoColor=white)](https://rapidapi.com/inventorintp/api/global-supplement-compliance-api)

**▶ Try it on RapidAPI — free tier 100 requests/month, hosted and key-managed by RapidAPI:** <https://rapidapi.com/inventorintp/api/global-supplement-compliance-api>

### 30-second quickstart (RapidAPI — no deploy)

Subscribe to the free BASIC plan on [RapidAPI](https://rapidapi.com/inventorintp/api/global-supplement-compliance-api), copy your `x-rapidapi-key`, then run:

```bash
curl -s -X POST "https://global-supplement-compliance-api.p.rapidapi.com/v1/screen" \
  -H "content-type: application/json" \
  -H "x-rapidapi-host: global-supplement-compliance-api.p.rapidapi.com" \
  -H "x-rapidapi-key: YOUR_RAPIDAPI_KEY" \
  -d '{"ingredients":["Vitamin C","Yohimbe bark extract","1,3-DMAA"],"claim_text":"Our capsules reverse diabetes."}'
```

```python
import requests

response = requests.post(
    "https://global-supplement-compliance-api.p.rapidapi.com/v1/screen",
    headers={
        "content-type": "application/json",
        "x-rapidapi-host": "global-supplement-compliance-api.p.rapidapi.com",
        "x-rapidapi-key": "YOUR_RAPIDAPI_KEY",
    },
    json={
        "ingredients": ["Vitamin C", "Yohimbe bark extract", "1,3-DMAA"],
        "claim_text": "Our capsules reverse diabetes.",
    },
    timeout=60,
)
print(response.json()["verdict"])
# → "flagged"
```

**Plans**

| Plan | Price | Requests / month |
|---|---|---|
| BASIC | $0 | 100 |
| PRO | $19 | 2,000 |
| ULTRA | $79 | 15,000 |

Quotas are enforced per month with no overage fee: a request beyond the quota is refused until the next period. The free-tier backend runs on a Render instance that may sleep when idle, so the first call after a quiet period can take ~15–30 s; later calls are fast.


## Catch the ingredient, and the sentence

A supplement listing can fail for two reasons: an ingredient that one market will not accept, and marketing copy that sounds like a medicine. This API screens both in one request across the US, EU and Korea.

**Built for** supplement brands going cross-border, marketplace sellers, contract manufacturers, and agencies reviewing ad copy.

- Ingredient screen against FDA and EU Annex III snapshots, plus Korea's blocked-ingredient sources
- Disease-claim detection in English and Korean, each tied to the rule it risks
- Unconfigured sources are reported, not silently skipped

> **Disclaimer.** This API provides automated screening / reference lookup only and does NOT constitute legal, regulatory, medical, or compliance advice. Absence of a match ('not found' / 'pass') does not guarantee legal compliance or absence of restrictions. Users are solely responsible for independent verification against official sources and qualified legal counsel.


## Run locally (self-host)

```bash
pip install -r requirements-dev.txt
pytest
uvicorn app.main:app --port 8000      # docs at /docs
```

| Item | Value |
|---|---|
| Health | `GET /health` |
| Main endpoint | `POST /v1/screen` |
| Spec | `openapi.yaml` (OpenAPI 3.0.3; regenerate with `python scripts/gen_openapi.py`) |
| Auth | Set `API_KEY` (header `X-API-Key`) or `RAPIDAPI_PROXY_SECRET`. **If neither is set the API is open.** |
| Config | See `.env.example` (export the variables; the file is not auto-loaded) |

data.go.kr issues an *Encoding* and a *Decoding* key: use the **Decoding** key.


**Apify:** `apify push` from this folder, then `python examples/call_actor.py <user>/<actor>`.

## Example

Produced by the engine with no Korean API key configured, so the verdict reports Korea as unchecked for ingredients.

Request:

```
POST /v1/screen
{
  "ingredients": [
    "Vitamin C",
    "Yohimbe bark extract",
    "1,3-DMAA"
  ],
  "claim_text": "Our capsules reverse diabetes."
}
```

Response:

```json
{
  "verdict": "flagged",
  "findings": [
    {
      "ingredient": "Yohimbe bark extract",
      "jurisdiction": "EU",
      "severity": "prohibited",
      "rule": "Regulation (EC) 1925/2006 Annex III Part A",
      "matched_name": "Yohimbe bark",
      "note": ""
    },
    {
      "ingredient": "1,3-DMAA",
      "jurisdiction": "US",
      "severity": "prohibited",
      "rule": "FDA Ingredient Directory: DMAA",
      "matched_name": "DMAA",
      "note": "FDA states it is not lawful in supplements."
    },
    {
      "type": "disease_claim_en",
      "jurisdiction": "US",
      "severity": "high",
      "rule": "21 CFR 101.93(g) (disease claims)",
      "evidence": "reverse diabetes"
    },
    {
      "type": "disease_claim_en",
      "jurisdiction": "EU",
      "severity": "high",
      "rule": "Regulation (EU) 1169/2011 Art. 7(3)",
      "evidence": "reverse diabetes"
    }
  ],
  "sources": [
    {
      "source": "FDA rules snapshot (curated, not exhaustive)",
      "jurisdiction": "US",
      "status": "checked",
      "detail": "",
      "reference": "https://cacmap.fda.gov/food/dietary-supplements/dietary-supplement-products-ingredients"
    },
    {
      "source": "EU Regulation 1925/2006 Annex III snapshot (Part A only)",
      "jurisdiction": "EU",
      "status": "checked",
      "detail": "",
      "reference": "https://eur-lex.europa.eu/eli/reg/2006/1925/2025-11-26/eng"
    },
    {
      "source": "MFDS blocked ingredients for overseas direct purchase",
      "jurisdiction": "KR",
      "status": "not_configured",
      "detail": "Set MFDS_BLOCKED_INGREDIENT_API_URL + DATA_GO_KR_SERVICE_KEY",
      "reference": "https://www.data.go.kr/data/15132686/openapi.do"
    },
    {
      "source": "FoodSafetyKorea blocked overseas products (I2715)",
      "jurisdiction": "KR",
      "status": "not_configured",
      "detail": "Set FOODSAFETYKOREA_KEY",
      "reference": "http://openapi.foodsafetykorea.go.kr/api/{key}/I2715/json/{start}/{end}"
    }
  ],
  "ingredients_checked": 3,
  "claim_text_checked": true,
  "limits": "Not checked: EU Novel Food status, authorised health-claim register, dose limits.",
  "disclaimer": "Screening aid only. Not legal, medical or regulatory advice. 'no_match' means nothing matched in the sources marked 'checked'; it is not a clearance.",
  "provider": "ClearLabel Labs / InventorINTP"
}
```

## Data sources and verification status (2026-12-12)

| Source | Endpoint / origin | Status |
|---|---|---|
| US | Curated from the [FDA Dietary Supplement Ingredient Directory](https://cacmap.fda.gov/food/dietary-supplements/dietary-supplement-products-ingredients), FDA statements and 21 CFR 119.1 | Snapshot, **not exhaustive**. No key, no external call. |
| EU | [Regulation (EC) 1925/2006 Annex III](https://eur-lex.europa.eu/eli/reg/2006/1925/2025-11-26/eng), Part A | Snapshot. There is no EFSA block-list API; EFSA assesses, the Commission lists. |
| Korea — banned overseas-purchase ingredients | data.go.kr [15132686](https://www.data.go.kr/data/15132686/openapi.do), operation `https://apis.data.go.kr/1471000/BlockRawIrdntInfoService/getBlockRawIrdntInfo` (params `pageNo`, `numOfRows`, `type`, `RAW_IRDNT_NM`, `RAW_IRDNT_ENG_NM`; fields `RAW_IRDNT_NM`, `RAW_IRDNT_ENG_NM`, `RAW_IRDNT_ETC_NM`, `APPN_RELS_DVS`, `APPN_DT`, `RELS_DT`) | **Endpoint confirmed, key not yet entitled.** Called with the account's key: HTTP 403 `SERVICE_KEY_IS_NOT_REGISTERED_ERROR` (code 30) — a 활용신청 for this dataset is still needed. The portal marks it 개발단계 자동승인 (10,000 calls/day), so approval is immediate once applied for. Set `MFDS_BLOCKED_INGREDIENT_API_URL` to the operation URL. |
| Korea — blocked overseas products | FoodSafetyKorea open API `I2715`, `http://openapi.foodsafetykorea.go.kr/api/{key}/I2715/json/{start}/{end}` | **Live endpoint confirmed.** An unauthenticated call answers `{"I2715":{"RESULT":{"CODE":"INFO-100","MSG":"인증키가 유효하지 않습니다…"}}}` — the service exists and the wrapper matches the parser. Needs a separate key from foodsafetykorea.go.kr (not the data.go.kr key). Set `FOODSAFETYKOREA_KEY`. |

### Live run (local uvicorn, 2026-12-12)

| Request | Result |
|---|---|
| `POST /v1/screen` with Ephedra sinica, Yohimbe bark, Cannabidiol, Vitamin C and a claim text that first carries the standard "not intended to diagnose…" sentence and then says "cures diabetes and lowers blood pressure" | `flagged`: Ephedra → 21 CFR 119.1 + Reg. 1925/2006 Annex III Part A; Yohimbe → Annex III Part A; Cannabidiol → FDA Ingredient Directory (review); the standard disclaimer sentence ignored, "cures diabetes" and "lowers blood pressure" caught as disease / drug-like claims in both US and EU |
| `POST /v1/screen` with only a Korean claim text ("이 제품은 당뇨를 치료하고 고혈압을 예방합니다.") | `flagged`: two `disease_claim_ko` findings under 식품 등의 표시·광고에 관한 법률 제8조 |

**What this means for a buyer today:** the US, EU and claim checks work with no key. The two Korean ingredient
lists need one 활용신청 (data.go.kr) and one FoodsafetyKorea key; until then Korea's ingredient side reports
`not_configured` and the verdict stays `incomplete` whenever ingredients are screened.

## Known limitations

- Claim rules are keyword patterns; they miss paraphrases and can over-flag. Citations for claim rules were not re-checked against the legal text during this build.
- No Novel Food, authorised health-claim register, or dose-limit checks.
- The EU aloe / emodin entries are affected by 2024 General Court litigation and are returned with a note.

## Disclaimer

This API provides automated screening / reference lookup only and does NOT constitute legal, regulatory, medical, or compliance advice. Absence of a match ('not found' / 'pass') does not guarantee legal compliance or absence of restrictions. Users are solely responsible for independent verification against official sources and qualified legal counsel.

Every response repeats this text in its `disclaimer` field.

---

## More regulatory APIs from ClearLabel Labs

| API | What it screens | RapidAPI |
|---|---|---|
| **Regulatory Data API** | Korea MFDS cosmetics + food recalls / inspection failures / enforcement, openFDA aesthetic devices, SEC EDGAR — REST + MCP | [Try free](https://rapidapi.com/inventorintp/api/regulatory-data-api) |
| **Global Cosmetic Compliance API** | Cosmetic ingredients across US, EU CosIng and Korea MFDS Notice 2026-19 | [Try free](https://rapidapi.com/inventorintp/api/global-cosmetic-compliance-api) |
| **Global Supplement Compliance API** | Supplement ingredients and disease claims (US FDA / EU / Korea) | [Try free](https://rapidapi.com/inventorintp/api/global-supplement-compliance-api) |
| **FDA MedSpa Device Warning API** | 510(k) clearances, MAUDE adverse events, recalls, warning letters | [Try free](https://rapidapi.com/inventorintp/api/fda-medspa-device-warning-api) |
| **US Healthcare HIPAA FTC Guard** | HIPAA PHI and FTC 16 CFR 465 pre-publication check for review replies and promotions | [Try free](https://rapidapi.com/inventorintp/api/us-healthcare-hipaa-ftc-guard) |
| **Global Sanctions KYB Bridge** | OFAC SDN, EU list, GLEIF LEI, Korea NTS/FSC registry | [Try free](https://rapidapi.com/inventorintp/api/global-sanctions-kyb-bridge) |
| **Korea Supplement Verify API** | 46,807 MFDS health-functional-food products | [Try free](https://rapidapi.com/inventorintp/api/korea-supplement-verify-api1) |
| **Korea Business Verify API** | NTS business registration status, single + batch (100) | [Try free](https://rapidapi.com/inventorintp/api/korea-business-verify-api) |

All are free to try (100 requests / month) and live on RapidAPI.
