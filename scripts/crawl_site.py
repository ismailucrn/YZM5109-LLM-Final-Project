"""Tek bir site icindeki Turkce sayfalari ve ekli belgeleri indirir (genislik oncelikli).

Kullanim: python crawl_site.py <baslangic_url> <cikti_klasoru> [--max 500]
Cikti: pages/*.html, files/*, manifest.csv
"""
import argparse, csv, hashlib, re, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote, urldefrag, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

DOCS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx"}
SKIP_EXT = {".css", ".js", ".ico", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".mp4", ".zip", ".xml"}
SKIP_PATH = re.compile(r"^/(en(/|$)|core/|profiles/|admin|search|user/|comment/|filter/tips|node/add|modules/|themes/)")


def wanted(url, host):
    p = urlsplit(url)
    if "sinif-listesi" in p.path:  # aday listeleri: ad ve T.C. kimlik no iceriyor
        return False
    return (p.scheme in ("http", "https") and p.netloc == host and not SKIP_PATH.match(p.path)
            and Path(p.path).suffix.lower() not in SKIP_EXT
            and (not p.query or re.fullmatch(r"page=\d+", p.query)))


def normalize(base, href):
    url = urldefrag(urljoin(base, href.strip()))[0]
    return re.sub(r"^http://", "https://", url).rstrip("/") or url


def fetch(session, url):
    for attempt in range(3):
        try:
            r = session.get(url, timeout=30)
            if r.status_code < 500:
                return r, ""
            err = f"HTTP {r.status_code}"
        except requests.RequestException as e:
            err = type(e).__name__
        time.sleep(1 + attempt)
    return None, err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("start"); ap.add_argument("out", type=Path); ap.add_argument("--max", type=int, default=500)
    a = ap.parse_args()
    host = urlsplit(a.start).netloc
    for d in ("pages", "files"):
        (a.out / d).mkdir(parents=True, exist_ok=True)
    session, seen, queue, hashes, rows = requests.Session(), {a.start.rstrip("/")}, [a.start.rstrip("/")], {}, []
    with ThreadPoolExecutor(4) as pool:
        while queue and len(rows) < a.max:
            batch, queue = queue[: min(8, a.max - len(rows))], queue[8:] if a.max - len(rows) >= 8 else []
            for url, (r, err) in zip(batch, pool.map(lambda u: fetch(session, u), batch)):
                if r is None or r.status_code != 200:
                    rows.append([url, "", "", err or f"HTTP {r.status_code}"]); continue
                if urlsplit(r.url).netloc != host:
                    rows.append([url, "", "", f"baska siteye yonleniyor: {r.url}"]); continue
                ext = Path(urlsplit(r.url).path).suffix.lower()
                stem = re.sub(r"[^\w.-]+", "-", unquote(urlsplit(url).path + ("?" + urlsplit(url).query if urlsplit(url).query else "")).strip("/"))[-110:] or "index"
                if "html" not in r.headers.get("content-type", ""):
                    path = a.out / "files" / (stem if ext else stem + ".bin")
                    path.write_bytes(r.content); rows.append([url, "dosya", str(path.relative_to(a.out)), "ok"]); continue
                soup = BeautifulSoup(r.text, "html.parser")
                links = [normalize(r.url, x["href"]) for x in soup.find_all("a", href=True)]
                for link in links:
                    if link not in seen and wanted(link, host):
                        seen.add(link); queue.append(link)
                body = soup.find("main") or soup
                digest = hashlib.sha1(body.get_text(" ", strip=True).encode()).hexdigest()
                if digest in hashes:
                    rows.append([url, "sayfa", hashes[digest], "ayni icerik"]); continue
                path = a.out / "pages" / (hashlib.sha1(url.encode()).hexdigest()[:6] + "_" + stem + ".html")
                hashes[digest] = str(path.relative_to(a.out))
                path.write_text(r.text, encoding="utf-8"); rows.append([url, "sayfa", hashes[digest], "ok"])
    with open(a.out / "manifest.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["url", "tur", "dosya", "durum"]); w.writerows(rows)
    print(f"{len(rows)} adres, kuyrukta kalan {len(queue)}")


if __name__ == "__main__":
    main()
