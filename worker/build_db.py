import argparse
import csv
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import unquote

import cv2
import numpy as np
import requests

from appearance import AppearanceEncoder
from face_engine import FaceEngine

ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"
PHOTO_DIR = DATA_DIR / "photos"
API_URL = "https://open.assembly.go.kr/portal/openapi/nwvrqwxyaytdsfvhu"
PHOTO_URL = "https://www.assembly.go.kr/static/portal/img/openassm/{}.jpg"
HEADERS = {"User-Agent": "Mozilla/5.0"}
WIKI_HEADERS = {"User-Agent": "politician-lookalike/1.0 (educational project)"}
WIKIDATA_URL = "https://query.wikidata.org/sparql"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
THUMB_WIDTH = 500
WIKIDATA_QUERY = """
SELECT ?p ?name ?img (MAX(?termNo) AS ?last) (SAMPLE(?partyName) AS ?party) (SAMPLE(?article) AS ?title) WHERE {
  ?p p:P39 ?st ; wdt:P18 ?img .
  ?st ps:P39 wd:Q14850694 .
  OPTIONAL { ?st pq:P2937 ?term . ?term wdt:P1545 ?termNo . }
  OPTIONAL { ?p wdt:P102 ?partyItem . ?partyItem rdfs:label ?partyName . FILTER(LANG(?partyName) = "ko") }
  OPTIONAL { ?page schema:about ?p ; schema:isPartOf <https://ko.wikipedia.org/> ; schema:name ?article . }
  ?p rdfs:label ?name . FILTER(LANG(?name) = "ko")
} GROUP BY ?p ?name ?img
"""


def split_name(name):
    m = re.match(r"^(.*?)\s*(\([^)]*\))?$", name.strip())
    return m.group(1), m.group(2) or ""


def display_name(label, title=None):
    base, suffix = split_name(label)
    if title:
        base = split_name(title)[0]
    return f"{base} {suffix}".strip()


def fetch_members(api_key):
    size = 100 if api_key else 5
    rows, page, total = [], 1, None
    while total is None or len(rows) < total:
        params = {"Type": "json", "pIndex": page, "pSize": size}
        if api_key:
            params["KEY"] = api_key
        res = requests.get(API_URL, params=params, headers=HEADERS, timeout=30)
        res.raise_for_status()
        body = res.json().get("nwvrqwxyaytdsfvhu")
        if not body:
            break
        total = body[0]["head"][0]["list_total_count"]
        chunk = body[1]["row"] if len(body) > 1 else []
        if not chunk:
            break
        rows.extend(chunk)
        page += 1
        print(f"\r국회의원 목록 {len(rows)}/{total}", end="", flush=True)
    print()
    return [
        {
            "id": r["MONA_CD"],
            "name": r["HG_NM"],
            "party": r.get("POLY_NM") or "",
            "district": r.get("ORIG_NM") or "",
            "source": PHOTO_URL.format(r["MONA_CD"]),
        }
        for r in rows
    ]


def fetch_wikidata(min_term, refresh):
    for attempt in range(5):
        res = requests.post(
            WIKIDATA_URL,
            data={"query": WIKIDATA_QUERY, "format": "json"},
            headers={**WIKI_HEADERS, "Accept": "application/sparql-results+json"},
            timeout=120,
        )
        if res.status_code != 429:
            break
        wait = int(res.headers.get("Retry-After", "0") or 0) or 10 * (attempt + 1)
        print(f"위키데이터 요청 제한, {wait}초 대기")
        time.sleep(wait)
    res.raise_for_status()
    people, seen = [], set()
    for b in res.json()["results"]["bindings"]:
        qid = b["p"]["value"].rsplit("/", 1)[1]
        if qid in seen:
            continue
        last = b.get("last", {}).get("value", "")
        term = int(last) if last.isdigit() else 0
        if term < min_term:
            continue
        seen.add(qid)
        people.append(
            {
                "id": qid,
                "name": display_name(b["name"]["value"], b.get("title", {}).get("value")),
                "party": b.get("party", {}).get("value", ""),
                "district": f"제{term}대 국회의원" if term else "국회의원",
                "file": unquote(b["img"]["value"].rsplit("/", 1)[1]),
                "wiki": True,
            }
        )
    print(f"위키데이터 {len(people)}명")
    resolve_thumbs(people, refresh)
    return [p for p in people if p.get("source")]


def resolve_thumbs(people, refresh):
    pending = [p for p in people if refresh or not (PHOTO_DIR / f"{p['id']}.jpg").exists()]
    pending_ids = {p["id"] for p in pending}
    for p in people:
        p["source"] = "" if p["id"] in pending_ids else "cached"
    by_title = {}
    for p in pending:
        by_title.setdefault("File:" + p["file"].replace("_", " "), []).append(p)
    titles = list(by_title)
    for i in range(0, len(titles), 50):
        batch = titles[i : i + 50]
        res = requests.get(
            COMMONS_API,
            params={
                "action": "query",
                "titles": "|".join(batch),
                "prop": "imageinfo",
                "iiprop": "url",
                "iiurlwidth": THUMB_WIDTH,
                "format": "json",
                "formatversion": 2,
            },
            headers=WIKI_HEADERS,
            timeout=60,
        )
        res.raise_for_status()
        body = res.json()["query"]
        alias = {n["to"]: n["from"] for n in body.get("normalized", [])}
        for page in body.get("pages", []):
            info = page.get("imageinfo")
            if not info:
                continue
            url = info[0].get("thumburl") or info[0].get("url")
            for person in by_title.get(alias.get(page["title"], page["title"]), []):
                person["source"] = url
                person["fallback"] = info[0].get("url")
        print(f"\r사진 주소 확인 {min(i + 50, len(titles))}/{len(titles)}", end="", flush=True)
    if titles:
        print()


def read_csv(path):
    people = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for i, r in enumerate(csv.DictReader(f)):
            src = r.get("photo") or r.get("photo_url") or ""
            if not src:
                continue
            people.append(
                {
                    "id": r.get("id") or f"csv{i:05d}",
                    "name": r.get("name") or r.get("name_kr") or "",
                    "party": r.get("party") or "",
                    "district": r.get("district") or "",
                    "source": src,
                }
            )
    return people


def download(src, headers):
    for attempt in range(3):
        res = requests.get(src, headers=headers, timeout=60)
        if res.status_code != 429:
            break
        time.sleep(min(int(res.headers.get("Retry-After", "0") or 0) or 3, 3 * (attempt + 1)))
    if res.status_code != 200 or not res.headers.get("content-type", "").startswith("image"):
        return None
    return res.content


def shrink(data, size=600):
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None or max(img.shape[:2]) <= size:
        return data
    k = size / max(img.shape[:2])
    img = cv2.resize(img, (int(img.shape[1] * k), int(img.shape[0] * k)), interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes()


def read_local():
    path = DATA_DIR / "politicians.json"
    if not path.exists():
        raise SystemExit("기존 DB가 없습니다: 먼저 다른 소스로 빌드하세요")
    people = json.loads(path.read_text(encoding="utf-8"))
    return [{**p, "source": str(PHOTO_DIR / f"{p['id']}.jpg")} for p in people]


def load_photo(person, refresh):
    dest = PHOTO_DIR / f"{person['id']}.jpg"
    if dest.exists() and not refresh:
        return dest.read_bytes()
    src = person["source"]
    if src.startswith("http"):
        headers = WIKI_HEADERS if person.get("wiki") else HEADERS
        data = download(src, headers)
        if data is None and person.get("fallback") and person["fallback"] != src:
            data = download(person["fallback"], headers)
        if data is None:
            return None
        data = shrink(data)
        time.sleep(0.1)
    else:
        p = Path(src)
        if not p.is_absolute():
            p = ROOT / p
        if not p.exists():
            return None
        data = p.read_bytes()
    dest.write_bytes(data)
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api-key", default=os.environ.get("ASSEMBLY_API_KEY", ""))
    ap.add_argument("--csv", action="append", default=[])
    ap.add_argument("--source", choices=["auto", "assembly", "wikidata", "local", "none"], default="auto")
    ap.add_argument("--min-term", type=int, default=0)
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()

    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    people = []
    source = args.source
    if source == "auto":
        source = "assembly" if args.api_key else "wikidata"
    if source == "assembly":
        if not args.api_key:
            raise SystemExit("국회 API 키가 필요합니다: --api-key 또는 ASSEMBLY_API_KEY")
        people += fetch_members(args.api_key)
    elif source == "wikidata":
        people += fetch_wikidata(args.min_term, args.refresh)
    elif source == "local":
        people += read_local()
    for path in args.csv:
        people += read_csv(path)

    engine = FaceEngine(score_threshold=0.6)
    seen, meta, feats, heads, failed = set(), [], [], [], []
    keep = {p["id"] for p in people}
    for old in PHOTO_DIR.glob("*.jpg"):
        if old.stem not in keep:
            old.unlink()
    for i, p in enumerate(people, 1):
        if p["id"] in seen:
            continue
        seen.add(p["id"])
        print(f"\r얼굴 임베딩 {i}/{len(people)}", end="", flush=True)
        try:
            data = load_photo(p, args.refresh)
            if data is None:
                failed.append(p["name"])
                continue
            face = engine.analyze(engine.decode(data))
        except Exception:
            failed.append(p["name"])
            continue
        if face is None:
            failed.append(p["name"])
            continue
        meta.append(
            {
                "id": p["id"],
                "name": p["name"],
                "party": p["party"],
                "district": p["district"],
                "photo": f"/photos/{p['id']}.jpg",
            }
        )
        feats.append(face["feat"])
        heads.append(face["heads"])
    print()

    if not feats:
        raise SystemExit("임베딩된 인물이 없습니다")
    print("외모 임베딩 계산 중...")
    looks = AppearanceEncoder().encode_mean(heads)
    np.save(DATA_DIR / "embeddings.npy", np.stack(feats))
    np.save(DATA_DIR / "appearance.npy", looks)
    (DATA_DIR / "politicians.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"완료: {len(meta)}명 저장, 실패 {len(failed)}명")
    if failed:
        print("실패:", ", ".join(failed[:30]))


if __name__ == "__main__":
    main()
