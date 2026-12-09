#!/usr/bin/env python3
"""Content-based cache busting for the portfolio.

Rewrites every  css/style.css?v=...  and  js/main.js?v=...  reference in the
site's HTML pages so the version is the first 10 hex chars of the file's
SHA-256. Run it after changing css/style.css or js/main.js:

    python3 scripts/version-assets.py
"""
import hashlib, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ["css/style.css", "js/main.js"]

def digest(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()[:10]

def main():
    versions = {a: digest(a) for a in ASSETS}
    changed = []
    for page in sorted(ROOT.glob("*.html")):
        text = page.read_text(encoding="utf-8")
        new = text
        for asset, v in versions.items():
            new = re.sub(re.escape(asset) + r"(\?v=[^\"']*)?(?=[\"'])", f"{asset}?v={v}", new)
        if new != text:
            page.write_text(new, encoding="utf-8")
            changed.append(page.name)
    for a, v in versions.items():
        print(f"{a} -> v={v}")
    print("updated:", ", ".join(changed) if changed else "nothing (already current)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
