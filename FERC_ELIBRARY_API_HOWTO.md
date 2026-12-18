# How to Query FERC eLibrary via its Undocumented JSON API

FERC's eLibrary (https://elibrary.ferc.gov) holds every filing and issuance in the Commission's dockets: pipeline certificate applications, environmental resource reports, comments, orders. The website is a JavaScript app, so a plain fetch of a search or file-list page returns an empty shell. Behind it is a JSON API that needs no login or key. FERC doesn't document it.

This guide covers the three calls you need:

1. Search filings.
2. List a filing's files.
3. Download a file.

Everything here was tested against the live service on 2026-12-18. Because the API is undocumented, FERC can change it without notice. Check the response shape before you trust an empty result.

## For agents: the short version

- **Search:** `POST https://elibrary.ferc.gov/eLibraryWebAPI/api/Search/AdvancedSearch` with the full JSON body in §1. Leaving fields out is not safe; send them all.
- **Paging:** `curPage` counts from **1**. Page 0 is read as page 1, so a loop that starts at 0 gets the first page twice. `resultsPerPage` of 1000 works.
- **Accession field:** the accession number is spelled `acesssionNumber` (three s's) in search results.
- **Dates:** send dates as `YYYY-MM-DD`. Results come back as `MM/DD/YYYY`.
- **Empty answers:** treat `totalHits: 0` as suspect. Retry once or twice before you believe it.
- **Shape check:** if `totalHits` is missing, the API has changed. Stop and report it; don't report "no results."
- **Files:** `GET .../api/File/GetFileListFromP8/<accession>` lists them. Only `Availability_Mode == "P"` files are public.
- **Downloads:** `POST .../api/File/DownloadP8File` with `{"fileidLst": ["<file ID>"], "Islegacy": false}`. Large files may be refused to scripts (§4). If so, download them in a browser. Don't try to get around it.
- **Links for people:** `https://elibrary.ferc.gov/eLibrary/filelist?accession_num=<accession>`.

## 1. Search: `Search/AdvancedSearch`

```
POST https://elibrary.ferc.gov/eLibraryWebAPI/api/Search/AdvancedSearch
Content-Type: application/json
```

Full request body. Every field is shown; the ones worth changing are explained below.

```json
{
  "searchText": "\"data center\"",
  "searchFullText": true,
  "searchDescription": true,
  "dateSearches": [
    {"dateType": "filed_date", "startDate": "2026-11-01", "endDate": "2026-12-18"}
  ],
  "allDates": false,
  "docketSearches": [],
  "resultsPerPage": 100,
  "curPage": 1,
  "availability": null,
  "affiliations": [],
  "categories": [],
  "libraries": [],
  "accessionNumber": null,
  "eFiling": false,
  "classTypes": [],
  "sortBy": "",
  "groupBy": "NONE",
  "idolResultID": ""
}
```

| Field | What it does |
|---|---|
| `searchText` | Search words. Put a phrase in escaped double quotes (`"\"Prior Notice\""`). Use `"*"` to match everything, for example to list a whole docket. |
| `searchFullText` | `true` searches the text of the documents. `false` searches only the descriptions. Full text finds far more, including passing mentions deep in a 500-page report. |
| `searchDescription` | Search the filing's one-line description. Leave it `true`. |
| `dateSearches` | Date window. `dateType` is `filed_date`. Dates are `YYYY-MM-DD`. |
| `allDates` | Set it to `true` and `dateSearches` to `[]` to search all dates. Set it to `false` when you send a window. |
| `docketSearches` | Limit the search to dockets: `[{"docketNumber": "CP27-34", "subDocketNumbers": []}]`. `CP27-34` and `CP27-34-000` both work. |
| `resultsPerPage` | Page size. 1000 worked in testing. |
| `curPage` | Page number, **counting from 1**. |

### Response

```json
{
  "success": true,
  "errorMessage": null,
  "totalHits": 87,
  "numHits": 5,
  "searchResultId": "...",
  "searchHits": [
    {
      "acesssionNumber": "20261218-5153",
      "filedDate": "12/18/2026",
      "issuedDate": null,
      "postedDate": "12/18/2026",
      "docketNumbers": ["CP27-34-000"],
      "description": "Comment of ... in Docket(s)/Project(s) CP27-34-000\nSubmission Date: 12/18/2026\n",
      "category": "...",
      "classTypes": [...],
      "affiliations": [...],
      "libraries": [...],
      "documentId": "...",
      "availCode": "...",
      "score": 0,
      "summary": "...",
      "reference": "...",
      "familyValue": "...",
      "transmittals": [...]
    }
  ]
}
```

Things to know about the response:

- `acesssionNumber` is FERC's misspelling. Read `accessionNumber` as a fallback in case they fix it.
- `filedDate` is `MM/DD/YYYY`.
- `docketNumbers` has come back as a list of strings. Code defensively, since it may also be a list of objects with a `docketNumber` key.
- `description` has embedded newlines and runs of spaces. Collapse the whitespace before you display it.
- Results are newest first.
- Accession numbers are `YYYYMMDD-NNNN`, where the date is when FERC received the filing. In testing, filings from outside parties numbered in the 5000s, and FERC's own letters and notices in the 3000s and below. That pattern was observed, not documented.

### Useful queries

| Goal | `searchText` | Other settings |
|---|---|---|
| Everything in one docket | `*` | `docketSearches: [{"docketNumber": "CP27-34", ...}]`, `allDates: true` |
| New gas pipeline applications | `"Certificate of Public Convenience"` | `searchFullText: false`, date window |
| Small pipeline projects under blanket authority | `"Prior Notice"` | `searchFullText: false`, date window |
| Projects before formal application | `"Pre-Filing"` | `searchFullText: false`, date window |
| Any filing that mentions a topic | `"data center"` | `searchFullText: true`, date window |

Docket prefixes tell you what kind of proceeding a filing belongs to:

| Prefix | Proceeding |
|---|---|
| `CP` | Gas pipeline certificate cases: new construction, prior notices, abandonments |
| `PF` | Pre-filing review for a pipeline project, usually months before the CP application |
| `RP` | Gas pipeline rates and tariffs |
| `ER`, `EL` | Electric rates and complaints |

Restricting text-search hits to `CP` and `PF` dockets removes most of the noise from tariff filings.

## 2. List a filing's files: `File/GetFileListFromP8`

```
GET https://elibrary.ferc.gov/eLibraryWebAPI/api/File/GetFileListFromP8/20261130-5270
```

The response is `{"DataList": [...], "ErrorList": [...]}`, with one `DataList` item per file. Each item has about 90 fields. These are the ones you need:

| Field | Meaning |
|---|---|
| `ID` | File ID (a GUID). Pass it to the download call. |
| `Orig_File_Name` | The file name as filed, such as `VOL I_DSW Section 7 Application.pdf`. |
| `File_Size_Num` | Size in bytes. |
| `Availability_Mode` | `"P"` means public. Other values are privileged or CEII (Critical Energy Infrastructure Information) and can't be downloaded without FERC's approval. |
| `File_List_Order` | The order the website shows the files in. |

A major pipeline application can have 30 or more files: the application, exhibits, and one or more PDFs per resource report. Route maps and alignment sheets are often public, and individual files can top 150 MB.

## 3. Download a file: `File/DownloadP8File`

```
POST https://elibrary.ferc.gov/eLibraryWebAPI/api/File/DownloadP8File
Content-Type: application/json

{"fileidLst": ["F309169E-D9FC-CDFB-913A-A22E07B00000"], "Islegacy": false}
```

A good response is `application/octet-stream` with a `Content-Length`. If you get JSON or HTML back instead, the download failed. Stream large files to disk; don't hold them in memory.

## 4. Quirks and limits

**Pages count from 1.** `curPage: 0` returns the same results as `curPage: 1`. A loop that starts at 0 gets page 1 twice and never asks for the last page. Results can also repeat across page boundaries, so remove duplicates by accession number.

**Empty answers that aren't.** A description search for `"Pre-Filing"` returned `totalHits: 0` once, then 66 on each of three reruns a few minutes later with the same body. Retry a zero once or twice, a couple of seconds apart, before you believe it.

**Results vary a little between calls.** Two runs of the same week's searches returned slightly different sets of filings. For monitoring, re-check a window that overlaps your last run (we use 14 days) and track which accession numbers you have already seen.

**Large downloads are refused to scripts.** On 2026-12-18 a 102 MB public file returned `401 Unauthorized` to a Python script, while a 0.2 MB file from the same filing downloaded fine. The identical request made from a browser tab on elibrary.ferc.gov returned the file. This looks like Cloudflare bot screening; the site sets a `__cf_bm` cookie, and the cookie alone didn't help. Don't try to get around the screening. Download large files in an ordinary browser.

**Privileged and CEII files.** The file list includes them, but they can't be downloaded. Detailed facility drawings and landowner lists are usually filed this way.

**Check the shape.** If `totalHits` or `DataList` is missing, the endpoint has changed. Fail loudly rather than report "no results."

**Be polite.** There's no published rate limit. Space out bulk requests, and send a normal `User-Agent`.

## 5. Worked examples

### curl: list a docket's filings

```bash
curl -s -X POST https://elibrary.ferc.gov/eLibraryWebAPI/api/Search/AdvancedSearch \
  -H "Content-Type: application/json" -A "Mozilla/5.0" \
  -d '{"searchText":"*","searchFullText":true,"searchDescription":true,"dateSearches":[],"allDates":true,
       "docketSearches":[{"docketNumber":"CP27-34","subDocketNumbers":[]}],"resultsPerPage":100,"curPage":1,
       "availability":null,"affiliations":[],"categories":[],"libraries":[],"accessionNumber":null,
       "eFiling":false,"classTypes":[],"sortBy":"","groupBy":"NONE","idolResultID":""}' \
  | jq -r '.totalHits, (.searchHits[] | [.acesssionNumber, .filedDate, (.description|gsub("\\s+";" "))] | @tsv)'
```

### curl: list a filing's files

```bash
curl -s -A "Mozilla/5.0" https://elibrary.ferc.gov/eLibraryWebAPI/api/File/GetFileListFromP8/20261130-5270 \
  | jq -r '.DataList | sort_by(.File_List_Order)[] | [.ID, (.File_Size_Num/1e6|floor|tostring)+" MB", .Availability_Mode, .Orig_File_Name] | @tsv'
```

### Python: search with paging, retries and a shape check

```python
import time
import requests

SEARCH = "https://elibrary.ferc.gov/eLibraryWebAPI/api/Search/AdvancedSearch"
UA = {"User-Agent": "Mozilla/5.0"}


def ferc_search(text, start=None, end=None, docket=None, full_text=True, max_hits=500):
    """start/end are 'YYYY-MM-DD' strings. Returns a list of dicts, newest first."""
    hits, seen, page, per = [], set(), 1, min(100, max_hits)   # pages count from 1
    while len(hits) < max_hits:
        body = {"searchText": text or "*", "searchFullText": full_text, "searchDescription": True,
                "dateSearches": [], "allDates": True, "docketSearches": [],
                "resultsPerPage": per, "curPage": page,
                "availability": None, "affiliations": [], "categories": [], "libraries": [],
                "accessionNumber": None, "eFiling": False, "classTypes": [], "sortBy": "",
                "groupBy": "NONE", "idolResultID": ""}
        if start or end:
            body["allDates"] = False
            body["dateSearches"] = [{"dateType": "filed_date",
                                     "startDate": start or "1900-01-01", "endDate": end or time.strftime("%Y-%m-%d")}]
        if docket:
            body["docketSearches"] = [{"docketNumber": docket, "subDocketNumbers": []}]
        for attempt in range(3):                      # an empty first answer is often wrong
            data = requests.post(SEARCH, json=body, headers=UA, timeout=60).json()
            if page > 1 or data.get("totalHits", 1) != 0:
                break
            time.sleep(2)
        if "totalHits" not in data:
            raise RuntimeError("eLibrary response shape changed")
        batch = data.get("searchHits") or []
        for h in batch:
            acc = h.get("acesssionNumber") or h.get("accessionNumber")   # sic
            if acc in seen:
                continue
            seen.add(acc)
            dockets = [d.get("docketNumber") if isinstance(d, dict) else d for d in h.get("docketNumbers") or []]
            hits.append({"accession": acc, "filed": h.get("filedDate"), "dockets": dockets,
                         "description": " ".join((h.get("description") or "").split()),
                         "url": f"https://elibrary.ferc.gov/eLibrary/filelist?accession_num={acc}"})
        if len(batch) < per:
            break
        page += 1
    return hits[:max_hits]


for h in ferc_search('"Prior Notice"', start="2026-12-01", end="2026-12-18", full_text=False):
    print(h["filed"], h["dockets"], h["accession"], h["description"][:90])
```

### Python: download a filing's public files

```python
import os
import requests

API = "https://elibrary.ferc.gov/eLibraryWebAPI/api/File"
UA = {"User-Agent": "Mozilla/5.0"}


def download_public_files(accession, folder, max_mb=50):
    items = requests.get(f"{API}/GetFileListFromP8/{accession}", headers=UA, timeout=60).json()["DataList"]
    os.makedirs(folder, exist_ok=True)
    for it in sorted(items, key=lambda i: i.get("File_List_Order") or 0):
        name, mb = it["Orig_File_Name"], (it.get("File_Size_Num") or 0) / 1e6
        if it.get("Availability_Mode") != "P":
            print("not public:", name)
            continue
        if mb > max_mb:
            print(f"too big for a script ({mb:.0f} MB), download in a browser:", name)
            continue
        with requests.post(f"{API}/DownloadP8File", json={"fileidLst": [it["ID"]], "Islegacy": False},
                           headers=UA, timeout=600, stream=True) as r:
            r.raise_for_status()
            if "json" in r.headers.get("Content-Type", "") or "html" in r.headers.get("Content-Type", ""):
                raise RuntimeError(f"{name}: got a page, not a file")
            with open(os.path.join(folder, name.replace("/", "_")), "wb") as out:
                for chunk in r.iter_content(1 << 20):
                    out.write(chunk)
        print("saved", name)


download_public_files("20261130-5270", "ferc_downloads")
```

## 6. In this repository

`discovery_sources.py` (`ferc_search`) and `ferc_fetch.py` implement the calls above. `site_scan.py` and `infra_watch.py` use them. `tests/test_discovery.py` covers the paging, retry and shape-check behavior.
