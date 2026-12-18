"""List or download the public files of a FERC eLibrary filing (by accession number).

eLibrary's file-list pages are drawn by JavaScript, so a plain fetch sees an empty page.
This calls the same JSON endpoints the page does. Downloads go to
discovery/downloads/ferc/<accession>/ (gitignored). Privileged/CEII files are skipped. FERC refuses some large
files to scripts; download those in a browser (see FERC_ELIBRARY_API_HOWTO.md).

    .venv/bin/python ferc_fetch.py 20261130-5270                 # list files
    .venv/bin/python ferc_fetch.py 20261130-5270 --get "Section 7" --get RR10
    .venv/bin/python ferc_fetch.py 20261207-5029 --all --max-mb 50
"""
import argparse
import os
import re
import sys

import requests

import discovery_sources as ds

API = "https://elibrary.ferc.gov/eLibraryWebAPI/api/File"
OUT = os.path.join(ds.DISCOVERY_DIR, "downloads", "ferc")


def list_files(accession, session=requests):
    r = session.get(f"{API}/GetFileListFromP8/{accession}", headers=ds.UA, timeout=60)
    r.raise_for_status()
    body = r.json()
    if not isinstance(body, dict) or "DataList" not in body:
        raise ds.SourceError("eLibrary file list: unexpected response shape")
    files = []
    for it in body["DataList"]:
        files.append({"id": it.get("ID"), "name": it.get("Orig_File_Name") or it.get("ID"),
                      "mb": (it.get("File_Size_Num") or 0) / 1e6, "public": it.get("Availability_Mode") == "P",
                      "order": it.get("File_List_Order") or 0})
    return sorted(files, key=lambda f: f["order"])


def safe_name(name):
    return re.sub(r"[^\w.\- ]+", "_", name).strip() or "file"


def download(accession, f, session=requests):
    folder = os.path.join(OUT, accession)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, safe_name(f["name"]))
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path, False
    body = {"fileidLst": [f["id"]], "Islegacy": False}
    with session.post(f"{API}/DownloadP8File", json=body, headers=ds.UA, timeout=600, stream=True) as r:
        r.raise_for_status()
        ctype = r.headers.get("Content-Type", "")
        if "json" in ctype or "html" in ctype:
            raise ds.SourceError(f"{f['name']}: got {ctype}, not a file")
        tmp = path + ".part"
        with open(tmp, "wb") as out:
            for chunk in r.iter_content(1 << 20):
                out.write(chunk)
    os.replace(tmp, path)
    return path, True


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("accession")
    p.add_argument("--get", action="append", default=[], help="download files whose name contains this (repeatable)")
    p.add_argument("--all", action="store_true", help="download every public file")
    p.add_argument("--max-mb", type=float, default=300.0, help="skip files larger than this")
    args = p.parse_args(argv)

    files = list_files(args.accession)
    want = [f for f in files if args.all or any(g.lower() in f["name"].lower() for g in args.get)]
    for f in files:
        mark = "*" if f in want else " "
        print(f"{mark} {f['mb']:8.1f} MB  {'public' if f['public'] else 'NOT PUBLIC'}  {f['name']}")
    status = 0
    for f in want:
        if not f["public"]:
            print(f"skip (not public): {f['name']}")
            continue
        if f["mb"] > args.max_mb:
            print(f"skip (> {args.max_mb:g} MB): {f['name']}")
            continue
        try:
            path, fresh = download(args.accession, f)
            print(f"{'saved' if fresh else 'have '} {os.path.relpath(path, os.path.dirname(ds.DISCOVERY_DIR))}")
        except (requests.RequestException, ds.SourceError) as e:
            print(f"FAILED {f['name']}: {e}", file=sys.stderr)
            if getattr(getattr(e, "response", None), "status_code", None) == 401:
                # eLibrary refuses large downloads to scripts (Cloudflare screening);
                # see FERC_ELIBRARY_API_HOWTO.md section 4. Don't work around it.
                print("  FERC refused this download to a script. Open "
                      f"{ds.FERC_FILELIST.format(args.accession)} in a browser and download it there.",
                      file=sys.stderr)
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
