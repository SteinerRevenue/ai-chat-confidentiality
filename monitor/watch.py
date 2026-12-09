"""Policy change monitor for the AI Chat Confidentiality Scorecard.

Fetches every source page listed in data.json, reduces it to readable text,
and compares it with the last snapshot. Changed pages are written to
snapshots/<slug>.txt and listed in changes.json, so anyone can see when a
company quietly edits what it promises about your chats.

Usage: python monitor/watch.py   (standard library only)
"""
import hashlib, html, json, pathlib, re, sys, urllib.request, datetime, difflib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SNAP = ROOT / "snapshots"
UA = "ai-chat-confidentiality-monitor/0.1 (+open source; policy change watch)"

def slug(url):
    return re.sub(r"[^a-z0-9]+", "-", url.lower()).strip("-")[:90] + "-" + hashlib.sha1(url.encode()).hexdigest()[:8]

def to_text(raw):
    raw = re.sub(r"(?is)<(script|style|noscript|svg).*?</\1>", " ", raw)
    raw = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h\d|tr)>", "\n", raw)
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    lines = [re.sub(r"\s+", " ", l).strip() for l in text.splitlines()]
    return "\n".join(l for l in lines if l)

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode(r.headers.get_content_charset() or "utf-8", "replace")

def main():
    data = json.loads((ROOT / "data.json").read_text())
    urls = sorted({s[0] for t in data["tools"].values() for s in t["sources"]})
    SNAP.mkdir(exist_ok=True)
    log_path = ROOT / "changes.json"
    log = json.loads(log_path.read_text()) if log_path.exists() else []
    today = datetime.date.today().isoformat()
    for url in urls:
        f = SNAP / (slug(url) + ".txt")
        try:
            new = to_text(fetch(url))
        except Exception as e:
            print("FAILED", url, e, file=sys.stderr)
            continue
        old = f.read_text() if f.exists() else None
        if old is None:
            f.write_text(new)
            print("baseline", url)
        elif old != new:
            diff = list(difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm="", n=0))
            added = [l[1:] for l in diff if l.startswith("+") and not l.startswith("+++")]
            removed = [l[1:] for l in diff if l.startswith("-") and not l.startswith("---")]
            log.append({"date": today, "url": url, "added": added[:50], "removed": removed[:50]})
            f.write_text(new)
            print("CHANGED", url, len(added), "added", len(removed), "removed")
    log_path.write_text(json.dumps(log, indent=1, ensure_ascii=False))

if __name__ == "__main__":
    main()
