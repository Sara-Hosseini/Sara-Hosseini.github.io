"""Playwright audit for the portfolio. Usage: python3 run_tests.py BASE_URL OUTDIR"""
import json, sys, pathlib, re
from urllib.parse import urljoin, urlparse
from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/") + "/"
OUT = pathlib.Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
PAGES = ["index.html", "project-analytics.html", "project-thesis.html", "business-card.html"]
VIEWPORTS = {"desktop": (1440, 900), "laptop": (1280, 800), "tablet": (768, 1024), "mobile": (390, 844)}

CONTRAST_JS = r"""
(theme) => {
  function parse(c){const m=c.match(/rgba?\(([^)]+)\)/); if(!m) return null; const p=m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1};}
  function lum(c){const f=v=>{v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4)};return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b);}
  function ratio(a,b){const l1=lum(a),l2=lum(b);return (Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05);}
  function blend(top,bot){const a=top.a;return {r:top.r*a+bot.r*(1-a),g:top.g*a+bot.g*(1-a),b:top.b*a+bot.b*(1-a),a:1};}
  // Worst-case stops of the hero gradients (lightest in dark, darkest in light)
  const gradWorst = theme==='dark' ? {r:0x1A,g:0x3A,b:0x5C,a:1} : {r:0xE0,g:0xF2,b:0xFE,a:1};
  function bgOf(el){const layers=[];let e=el;while(e&&e.nodeType===1){const cs=getComputedStyle(e);
      if(cs.backgroundImage&&cs.backgroundImage.includes('gradient')){layers.push(gradWorst);break;}
      const c=parse(cs.backgroundColor); if(c&&c.a>0){layers.push(c); if(c.a>=1) break;} e=e.parentElement;}
    let base={r:255,g:255,b:255,a:1}; if(!layers.length||layers[layers.length-1].a<1){const b=parse(getComputedStyle(document.body).backgroundColor); if(b) layers.push(b);}
    for(let i=layers.length-1;i>=0;i--) base=blend(layers[i],base); return base;}
  const fails=[];const seen=new Set();let checked=0;
  const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
  while(walker.nextNode()){const t=walker.currentNode; if(!t.textContent.trim()) continue; const el=t.parentElement; if(!el||seen.has(el)) continue; seen.add(el);
    if(el.closest('script,style,noscript,dialog:not([open]),.skip-link')) continue;
    const cs=getComputedStyle(el); if(cs.visibility==='hidden'||cs.display==='none'||parseFloat(cs.opacity)===0) continue;
    const r=el.getBoundingClientRect(); if(r.width===0||r.height===0) continue;
    const fg=parse(cs.color); const bg=bgOf(el); const c=ratio(blend(fg,bg),bg);
    const size=parseFloat(cs.fontSize); const bold=parseInt(cs.fontWeight)>=700; const large=size>=24||(bold&&size>=18.66);
    const need=large?3:4.5; checked++;
    if(c<need) fails.push({text:t.textContent.trim().slice(0,50),tag:el.tagName,cls:el.className,ratio:+c.toFixed(2),need,color:cs.color});}
  return {checked,fails};
}
"""

results = {"pages": [], "global": []}
def log(kind, ok, msg): results["global"].append({"check": kind, "ok": ok, "detail": msg}); print(("PASS " if ok else "FAIL ") + kind + ": " + msg)

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])

    # ---------- Matrix: every page x viewport x theme ----------
    for vp_name, (w, h) in VIEWPORTS.items():
        for theme in ["dark", "light"]:
            ctx = browser.new_context(viewport={"width": w, "height": h}, accept_downloads=True)
            ctx.add_init_script(f"try{{localStorage.setItem('theme','{theme}')}}catch(e){{}}")
            ctx.route(re.compile(r".*formspree\.io.*"), lambda r: r.abort())
            for page_name in PAGES:
                pg = ctx.new_page()
                console, failed = [], []
                pg.on("console", lambda m: m.type == "error" and console.append(m.text))
                pg.on("pageerror", lambda e: console.append(str(e)))
                pg.on("requestfailed", lambda r: urlparse(r.url).netloc in urlparse(BASE).netloc and failed.append(r.url))
                pg.on("response", lambda r: r.status >= 400 and urlparse(r.url).netloc in urlparse(BASE).netloc and failed.append(f"{r.status} {r.url}"))
                pg.goto(BASE + page_name, wait_until="networkidle")
                # force lazy images to load
                pg.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i=>i.loading='eager')")
                pg.wait_for_timeout(300)
                info = pg.evaluate("""() => ({
                  theme: document.documentElement.dataset.theme,
                  overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                  sheetRules: [...document.styleSheets].reduce((n,s)=>{try{return n+s.cssRules.length}catch(e){return n}},0),
                  font: getComputedStyle(document.body).fontFamily.slice(0,30),
                  brokenImgs: [...document.images].filter(i=>i.getAttribute('src') && i.complete && i.naturalWidth===0).map(i=>i.src),
                  navDisplay: (()=>{const u=document.querySelector('.nav-links'); return u?getComputedStyle(u).display+'/'+getComputedStyle(u).flexDirection:'n/a'})(),
                  portrait: (()=>{const i=document.querySelector('.hero-portrait'); if(!i) return null; const r=i.getBoundingClientRect(); return {w:r.width,radius:getComputedStyle(i).borderRadius,center:Math.round(r.left+r.width/2 - document.documentElement.clientWidth/2)}})(),
                  btnBg: (()=>{const b=document.querySelector('.btn'); return b?getComputedStyle(b).backgroundColor:null})()
                })""")
                contrast = pg.evaluate(CONTRAST_JS, theme)
                shot = OUT / f"{page_name.replace('.html','')}_{vp_name}_{theme}.png"
                pg.screenshot(path=str(shot), full_page=True)
                rec = {"page": page_name, "viewport": vp_name, "theme": theme, **info,
                       "contrast_checked": contrast["checked"], "contrast_fails": contrast["fails"],
                       "console_errors": console, "failed_requests": failed}
                ok = (info["theme"] == theme and info["overflow"] <= 0 and not info["brokenImgs"]
                      and not contrast["fails"] and not console and not failed and info["sheetRules"] > 100)
                rec["ok"] = ok
                results["pages"].append(rec)
                print(("PASS" if ok else "FAIL"), page_name, vp_name, theme,
                      f"overflow={info['overflow']} rules={info['sheetRules']} contrast={contrast['checked']}/{len(contrast['fails'])}fail nav={info['navDisplay']}",
                      "" if ok else json.dumps({k: rec[k] for k in ['contrast_fails','console_errors','failed_requests','brokenImgs']})[:600])
                pg.close()
            ctx.close()

    # ---------- Functional checks ----------
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
    sent = []
    ctx.route(re.compile(r".*formspree\.io.*"), lambda r: (sent.append(r.request.url), r.abort()))
    pg = ctx.new_page()
    pg.goto(BASE + "index.html", wait_until="networkidle")
    log("default theme is dark", pg.evaluate("document.documentElement.dataset.theme") == "dark", pg.evaluate("document.documentElement.dataset.theme"))
    bg_dark = pg.evaluate("getComputedStyle(document.body).backgroundColor")
    pg.click(".theme-toggle")
    t = pg.evaluate("[document.documentElement.dataset.theme, localStorage.getItem('theme'), getComputedStyle(document.body).backgroundColor, document.querySelector('.theme-toggle').textContent]")
    log("toggle switches to light", t[0] == "light" and t[1] == "light" and t[2] != bg_dark, str(t))
    # Foreground colours change too
    fg = pg.evaluate("[getComputedStyle(document.querySelector('h2')).color, getComputedStyle(document.querySelector('.stats span')).color, getComputedStyle(document.querySelector('footer')).backgroundColor]")
    log("foreground tokens change in light", fg[0] == "rgb(15, 23, 42)" and fg[1] == "rgb(71, 85, 105)", str(fg))
    pg.click("a[href='project-analytics.html#sql']")
    pg.wait_for_load_state("networkidle")
    log("theme persists across navigation", pg.evaluate("document.documentElement.dataset.theme") == "light", pg.url)
    pg.reload(); log("theme persists after reload", pg.evaluate("document.documentElement.dataset.theme") == "light", "")
    ctx2 = browser.new_context(storage_state=ctx.storage_state())
    p2 = ctx2.new_page(); p2.goto(BASE + "project-thesis.html")
    log("theme persists in new session (stored state)", p2.evaluate("document.documentElement.dataset.theme") == "light", "")
    ctx2.close()
    pg.click(".theme-toggle"); log("toggle back to dark", pg.evaluate("document.documentElement.dataset.theme") == "dark", "")

    # Image modal
    pg.goto(BASE + "project-analytics.html", wait_until="networkidle")
    btns = pg.locator(".img-button"); n = btns.count(); okm = n == 4
    for i in range(n):
        btns.nth(i).click()
        st = pg.evaluate("[document.getElementById('imgDialog').open, document.getElementById('imgDialogContent').naturalWidth, document.getElementById('imgDialogContent').getBoundingClientRect().width]")
        if i == 0: pg.screenshot(path=str(OUT / "modal_open_desktop.png"))
        okm = okm and st[0] and st[1] > 0 and st[2] > 600
        if i % 2: pg.keyboard.press("Escape")
        else: pg.mouse.click(5, 5)
        okm = okm and not pg.evaluate("document.getElementById('imgDialog').open")
    log("image modal opens/closes for all charts (click + Escape)", okm, f"{n} charts")

    # Internal links & anchors on every page
    bad = []
    for page_name in PAGES:
        pg.goto(BASE + page_name, wait_until="domcontentloaded")
        hrefs = pg.evaluate("[...document.querySelectorAll('a[href]')].map(a=>a.getAttribute('href'))")
        for h in hrefs:
            if h.startswith(("http", "mailto:")): continue
            url = urljoin(BASE + page_name, h)
            path, _, frag = url.partition("#")
            r = ctx.request.get(path)
            if r.status != 200: bad.append(f"{page_name}: {h} -> {r.status}"); continue
            if frag:
                p3 = ctx.new_page(); p3.goto(path, wait_until="domcontentloaded")
                if not p3.evaluate(f"!!document.getElementById({json.dumps(frag)})"): bad.append(f"{page_name}: {h} missing anchor")
                p3.close()
    log("internal links and anchors resolve", not bad, "; ".join(bad) or "all OK")
    ext = set()
    for page_name in PAGES:
        pg.goto(BASE + page_name, wait_until="domcontentloaded")
        ext |= set(pg.evaluate("[...document.querySelectorAll('a[href^=http],a[href^=mailto]')].map(a=>a.href)"))
        noopener = pg.evaluate("[...document.querySelectorAll('a[target=_blank]')].filter(a=>!/noopener/.test(a.rel)).map(a=>a.href)")
        if noopener: log("target=_blank has rel=noopener", False, page_name + str(noopener))
    (OUT / "external_links.json").write_text(json.dumps(sorted(ext), indent=1))

    # CV download
    pg.goto(BASE + "index.html", wait_until="networkidle")
    with pg.expect_download() as d:
        pg.click("a[href='assets/Sara-Hosseini-CV.pdf']")
    dl = d.value; data = pathlib.Path(dl.path()).read_bytes()
    log("CV download is a valid PDF", data[:5] == b"%PDF-", f"{dl.suggested_filename}, {len(data)} bytes")

    # Contact form configuration (never submitted)
    form = pg.evaluate("""(()=>{const f=document.querySelector('#contact form');return {action:f.action,method:f.method,
        fields:[...f.elements].filter(e=>e.name).map(e=>e.name+(e.required?'*':'')), labels:[...f.querySelectorAll('label')].every(l=>document.getElementById(l.htmlFor))}})()""")
    log("contact form configured (Formspree POST, required fields, labels)",
        form["action"].startswith("https://formspree.io/f/") and form["method"] == "post" and form["fields"] == ["name*", "email*", "message*"] and form["labels"], str(form))
    pg.click("#contact input[type=submit]")
    log("empty form blocked by validation, nothing sent", not sent and pg.evaluate("!document.querySelector('#contact form').checkValidity()"), f"requests to formspree: {len(sent)}")

    # Business card + QR
    pg.goto(BASE + "business-card.html", wait_until="networkidle")
    qr = pg.evaluate("(()=>{const i=document.querySelector('.qr');return [i.naturalWidth,i.getAttribute('src')]})()")
    log("QR image loads on business card", qr[0] > 0, str(qr))

    # Mobile menu
    m = browser.new_context(viewport={"width": 390, "height": 844}); mp = m.new_page()
    mp.goto(BASE + "index.html", wait_until="networkidle")
    closed = mp.evaluate("getComputedStyle(document.querySelector('.nav-links')).display")
    mp.click(".nav-toggle"); opened = mp.evaluate("[getComputedStyle(document.querySelector('.nav-links')).display, document.querySelector('.nav-toggle').getAttribute('aria-expanded')]")
    mp.screenshot(path=str(OUT / "mobile_menu_open_dark.png"))
    mp.click(".nav-links a[href='#projects']"); mp.wait_for_timeout(600)
    after = mp.evaluate("[getComputedStyle(document.querySelector('.nav-links')).display, location.hash]")
    log("mobile menu toggles and closes on navigation", closed == "none" and opened == ["flex", "true"] and after == ["none", "#projects"], f"{closed} {opened} {after}")
    m.close()

    # Desktop nav horizontal
    pg.goto(BASE + "index.html", wait_until="networkidle")
    tops = pg.evaluate("[...document.querySelectorAll('.nav-links a')].map(a=>Math.round(a.getBoundingClientRect().top))")
    log("desktop nav is a single horizontal row", len(set(tops)) == 1, str(tops))
    browser.close()

pages_ok = sum(r["ok"] for r in results["pages"]); glob_ok = sum(g["ok"] for g in results["global"])
print(f"\nMATRIX: {pages_ok}/{len(results['pages'])} passed · FUNCTIONAL: {glob_ok}/{len(results['global'])} passed")
(OUT / "results.json").write_text(json.dumps(results, indent=1))
