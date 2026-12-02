"""Collect Bangla and English headlines into news.json (titles + links only)."""
import json, re, html, urllib.request, datetime as dt
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET

FEEDS = {
    "bn": [
        ("BBC Bangla", "https://feeds.bbci.co.uk/bengali/rss.xml"),
        ("Jago News", "https://www.jagonews24.com/rss/rss.xml"),
        ("Risingbd", "https://www.risingbd.com/rss/rss.xml"),
        ("Google News", "https://news.google.com/rss?hl=bn&gl=BD&ceid=BD:bn"),
    ],
    "en": [
        ("Prothom Alo", "https://en.prothomalo.com/feed/"),
        ("Dhaka Tribune", "https://www.dhakatribune.com/feed/"),
        ("Google News", "https://news.google.com/rss?hl=en-BD&gl=BD&ceid=BD:en"),
    ],
}
PER_SOURCE, PER_LANG = 15, 60

def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return re.sub(r"\s+", " ", s).strip()

def when(s):
    s = (s or "").strip()
    if not s:
        return 0
    try:
        return int(parsedate_to_datetime(s).timestamp())
    except Exception:
        pass
    try:
        return int(dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())
    except Exception:
        return 0

def local(tag):
    return tag.rsplit("}", 1)[-1]

def parse(xml_bytes, default_src):
    root = ET.fromstring(xml_bytes)
    out = []
    for el in root.iter():
        name = local(el.tag)
        if name not in ("item", "entry"):
            continue
        f = {local(c.tag): c for c in el}
        title = clean(f["title"].text if "title" in f else "")
        link = ""
        if "link" in f:
            link = (f["link"].text or f["link"].get("href") or "").strip()
        ts = when((f.get("pubDate") if f.get("pubDate") is not None else f.get("published", f.get("updated"))).text if any(k in f for k in ("pubDate", "published", "updated")) else "")
        src = default_src
        if "source" in f and (f["source"].text or "").strip():
            src = clean(f["source"].text)
            # Google News titles end with " - Source"
            if title.endswith(" - " + src):
                title = title[: -len(" - " + src)].strip()
        if title and re.match(r"^https?://", link):
            out.append({"t": title[:220], "u": link, "s": src[:40], "ts": ts})
    return out

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (AllInOneApp news bot)"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read()

def main():
    data = {"updated": int(dt.datetime.now(dt.timezone.utc).timestamp()), "bn": [], "en": []}
    for lang, feeds in FEEDS.items():
        items, seen = [], set()
        for name, url in feeds:
            try:
                got = parse(fetch(url), name)
            except Exception as e:
                print("skip", name, e)
                continue
            got.sort(key=lambda x: x["ts"], reverse=True)
            n = 0
            for it in got:
                k = re.sub(r"\W+", "", it["t"].lower())[:80]
                if k in seen:
                    continue
                seen.add(k)
                items.append(it)
                n += 1
                if n >= PER_SOURCE:
                    break
            print(lang, name, n)
        items.sort(key=lambda x: x["ts"], reverse=True)
        data[lang] = items[:PER_LANG]
    if not data["bn"] and not data["en"]:
        raise SystemExit("no news fetched; keeping old file")
    with open("news.json", "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__":
    main()
