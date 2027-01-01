#!/usr/bin/env python3
"""Deterministic standard-library static site generator. No network or source deletions."""
import argparse
import datetime as dt
import html
import json
import math
import re
import shutil
import sys
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
MAX = 100
PAGE_SIZE = 12
VERSION = 1
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
IMAGE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._/-]*\.(?:png|jpe?g|webp|avif|gif)\Z",re.I)
ARTICLE_KEYS = {"serial","id","slug","status","date","title","summary","image","image_alt","image_credit","sections","sources","tags"}
PUBLICATION_KEYS = {"published_at","website_published_at","social_publications"}
YOUTUBE_ID = re.compile(r"[A-Za-z0-9_-]{11}\Z")
BLOCK_KEYS = {"type","text","items","language"}
def load(path):
    def no_dup(items):
        d = {}
        for key, value in items:
            if key in d: raise ValueError(f"{path}: duplicate JSON key {key}")
            d[key] = value
        return d
    return json.loads(path.read_text(encoding="utf-8"),object_pairs_hook=no_dup)
def dump(path,obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
def write(path,data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data,encoding="utf-8")
def expect(condition,message):
    if not condition: raise ValueError(message)
def string(value,where,minimum=1,maximum=500):
    expect(isinstance(value,str) and minimum<=len(value.strip())<=maximum, f"{where}: expected {minimum}–{maximum} characters")
    return value.strip()
def safe_url(value):
    p=urlsplit(value)
    return p.scheme=="https" and bool(p.netloc) and not p.username and not p.password
def date(value):
    expect(isinstance(value,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}",value),f"Invalid date {value}")
    return dt.date.fromisoformat(value)
ACTUAL_TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-](?:0\d|1[0-4]):[0-5]\d)\Z")
SOCIAL_PLATFORMS = {
    "facebook": ("Facebook", {"facebook.com", "www.facebook.com", "m.facebook.com", "fb.com"}),
    "instagram": ("Instagram", {"instagram.com", "www.instagram.com"}),
    "linkedin": ("LinkedIn", {"linkedin.com", "www.linkedin.com"}),
    "youtube": ("YouTube", {"youtube.com", "www.youtube.com", "youtu.be"}),
    "tiktok": ("TikTok", {"tiktok.com", "www.tiktok.com"}),
    "x": ("X", {"x.com", "www.x.com", "twitter.com", "www.twitter.com"}),
    "threads": ("Threads", {"threads.net", "www.threads.net", "threads.com", "www.threads.com"}),
    "reddit": ("Reddit", {"reddit.com", "www.reddit.com", "old.reddit.com"}),
    "pinterest": ("Pinterest", {"pinterest.com", "www.pinterest.com"}),
    "tumblr": ("Tumblr", {"tumblr.com", "www.tumblr.com"}),
    "bluesky": ("Bluesky", {"bsky.app"}),
    "telegram": ("Telegram", {"t.me"}),
    "substack": ("Substack", {"substack.com", "www.substack.com"}),
}

def reference_url(value):
    if not isinstance(value,str) or len(value)>500 or any(c.isspace() or ord(c)<32 or c=="\\" for c in value):
        raise ValueError("unsafe social URL")
    u=urlsplit(value)
    if (u.scheme!="https" or not u.hostname or u.username or u.password or u.fragment or u.port not in (None,443)
            or not re.fullmatch(r"[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+",u.hostname)):
        raise ValueError("unsafe social URL")
    return value

def timestamp(value,loc):
    if value is None: return None
    expect(isinstance(value,str) and ACTUAL_TIMESTAMP.fullmatch(value) and not value.endswith("-00:00") and not re.search(r"[+-]14:(?!00)\d{2}$",value),f"{loc}: timestamp requires whole-second ISO 8601 with an explicit known timezone")
    try: return dt.datetime.fromisoformat(value.replace("Z","+00:00"))
    except (ValueError,OverflowError) as e: raise ValueError(f"{loc}: invalid timestamp") from e

def actual_time(value):
    stamp=timestamp(value,"publication")
    return stamp.astimezone(dt.timezone.utc) if stamp else None

def public_social_key(platform, value):
    if not isinstance(platform, str) or platform not in SOCIAL_PLATFORMS:
        raise ValueError("unknown social platform")
    reference_url(value)
    u = urlsplit(value)
    host = u.hostname
    allowed = SOCIAL_PLATFORMS[platform][1]
    if host not in allowed and not (platform in {"tumblr", "substack"} and re.fullmatch(r"[a-z0-9-]+\."+platform+r"\.com", host)):
        raise ValueError("social URL must match its named public platform")
    # Canonical public-post paths only, without tracking, invite or secret parameters.
    p = u.path.rstrip("/")
    patterns = {
        "facebook": r"/(?:[A-Za-z0-9._-]+/(?:posts|videos|reel)/[A-Za-z0-9_-]+|reel/[0-9]+|permalink\.php|story\.php)",
        "instagram": r"/(?:p|reel|tv)/[A-Za-z0-9_-]+",
        "linkedin": r"/(?:posts/[A-Za-z0-9_-]+|feed/update/urn:li:(?:activity|share|ugcPost):[0-9]+|pulse/[A-Za-z0-9_-]+)",
        "youtube": r"/(?:watch|shorts/[A-Za-z0-9_-]{11}|live/[A-Za-z0-9_-]{11}|[A-Za-z0-9_-]{11})",
        "tiktok": r"/@[A-Za-z0-9._-]+/video/[0-9]+",
        "x": r"/[A-Za-z0-9_]+/status/[0-9]+",
        "threads": r"/@[A-Za-z0-9._-]+/post/[A-Za-z0-9_-]+",
        "reddit": r"/r/[A-Za-z0-9_]+/comments/[A-Za-z0-9]+(?:/[A-Za-z0-9_-]+)?",
        "pinterest": r"/pin/[0-9]+",
        "tumblr": r"/(?:[A-Za-z0-9_-]+/)?post/[0-9]+(?:/[A-Za-z0-9_-]+)?|/[A-Za-z0-9_-]+/[0-9]+(?:/[A-Za-z0-9_-]+)?",
        "bluesky": r"/profile/[A-Za-z0-9.:-]+/post/[A-Za-z0-9]+",
        "telegram": r"/(?:s/)?[A-Za-z0-9_]+/[0-9]+",
        "substack": r"/p/[A-Za-z0-9_-]+",
    }
    if not re.fullmatch(patterns[platform], p):
        raise ValueError("social URL must be a canonical public post permalink")
    query = parse_qsl(u.query, keep_blank_values=True)
    if platform == "youtube" and p == "/watch" and host != "youtu.be":
        if len(query) != 1 or query[0][0] != "v" or not YOUTUBE_ID.fullmatch(query[0][1]):
            raise ValueError("YouTube watch URL requires only its public video ID")
        return platform, query[0][1]
    if platform == "youtube":
        if (host == "youtu.be" and not re.fullmatch(r"/[A-Za-z0-9_-]{11}", p)) or (host != "youtu.be" and not re.fullmatch(r"/(?:shorts|live)/[A-Za-z0-9_-]{11}", p)):
            raise ValueError("invalid YouTube public video permalink")
        if query:
            raise ValueError("social URL must not contain tracking or secret parameters")
        return platform, p.rsplit("/", 1)[-1]
    if platform == "facebook" and p in {"/permalink.php", "/story.php"}:
        if len(query) != 2 or {k for k, _ in query} != {"id", "story_fbid"} or not all(re.fullmatch(r"[A-Za-z0-9_-]+", v) for _, v in query):
            raise ValueError("Facebook public permalink requires only id and story_fbid")
        return platform, tuple(sorted(query))
    if query:
        raise ValueError("social URL must not contain tracking or secret parameters")
    if platform in {"tumblr", "substack"}:
        return platform, host.removeprefix("www."), p
    return platform, p.removeprefix("/s/") if platform == "telegram" else p

def validate_publications(it, now):
    for field in ("published_at", "website_published_at"):
        stamp = actual_time(it.get(field))
        if stamp is not None and stamp > now:
            raise ValueError(f"{field}: actual publication cannot be in the future")
    rows = it.get("social_publications", [])
    if not isinstance(rows, list) or len(rows) > 20:
        raise ValueError("social_publications must be an array of at most 20 public permalinks")
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"platform", "url", "published_at"}:
            raise ValueError("social publication requires platform, url and published_at")
        key = public_social_key(row["platform"], row["url"])
        if key in seen:
            raise ValueError("duplicate social publication URL")
        seen.add(key)
        stamp = actual_time(row["published_at"])
        if stamp is not None and stamp > now:
            raise ValueError("social publication cannot be in the future")

def display_time(stamp):
    return stamp.strftime("%d %b %Y, %H:%M UTC")

def validate_post(p, category, serial, root):
    loc=f"{category} #{serial}"
    expect(isinstance(p,dict) and ARTICLE_KEYS <= set(p) <= ARTICLE_KEYS | {"video"} | PUBLICATION_KEYS, f"{loc}: invalid fields; use docs/post-template.json")
    video=p.get("video")
    if video is not None:
        expect(isinstance(video,dict) and set(video)=={"youtube_id","title","caption"}, f"{loc}: video requires youtube_id, title and caption only")
        expect(isinstance(video["youtube_id"],str) and YOUTUBE_ID.fullmatch(video["youtube_id"]), f"{loc}: video requires an exact 11-character YouTube ID, not a URL")
        string(video["title"],loc+" video title",5,150)
        string(video["caption"],loc+" video caption",5,500)
    expect(type(p["serial"]) is int and p["serial"]==serial,f"{loc}: expected serial {serial}")
    expect(p["id"]==f"{category}-{serial:06d}",f"{loc}: invalid immutable id")
    expect(isinstance(p["slug"],str) and SLUG.fullmatch(p["slug"]) and len(p["slug"])<=100,f"{loc}: invalid slug")
    expect(p["status"] in ("draft","published"),f"{loc}: invalid status")
    date(p["date"])
    validate_publications(p,dt.datetime.now(dt.timezone.utc))
    string(p["title"],loc+" title",5,120); string(p["summary"],loc+" summary",35,250)
    expect(isinstance(p["tags"],list) and len(p["tags"])<=8 and len(p["tags"])==len(set(p["tags"])),f"{loc}: invalid tags")
    for tag in p["tags"]: string(tag,loc+" tag",1,45)
    if p["image"]:
        expect(isinstance(p["image"],str) and IMAGE.fullmatch(p["image"]) and ".." not in Path(p["image"]).parts, f"{loc}: invalid local image")
        target=root/"content/images"/p["image"]
        expect(target.is_file() and target.resolve().is_relative_to((root/"content/images").resolve()),f"{loc}: missing or escaped image")
        string(p["image_alt"],loc+" alt",5,180); string(p["image_credit"],loc+" image credit",2,180)
    else:
        expect(p["image"] is None and p["image_alt"]=="" and p["image_credit"]=="",f"{loc}: empty image must be null with empty alt/credit")
    expect(isinstance(p["sections"],list) and 1<=len(p["sections"])<=12,f"{loc}: missing article sections")
    wordcount=0
    for s in p["sections"]:
        expect(isinstance(s,dict) and set(s)=={"heading","blocks"},f"{loc}: invalid section")
        string(s["heading"],loc+" heading",3,130)
        expect(isinstance(s["blocks"],list) and 1<=len(s["blocks"])<=30,f"{loc}: missing section blocks")
        for b in s["blocks"]:
            expect(isinstance(b,dict) and set(b).issubset(BLOCK_KEYS) and "type" in b,f"{loc}: invalid block")
            kind=b["type"]
            if kind in ("paragraph","quote"):
                expect(set(b)=={"type","text"},f"{loc}: invalid text block")
                string(b["text"],loc+" text",1,5000); wordcount+=len(b["text"].split())
            elif kind=="code":
                expect(set(b)=={"type","text","language"},f"{loc}: invalid code block")
                string(b["text"],loc+" code",1,8000); string(b["language"],loc+" language",1,40)
            elif kind in ("list","steps"):
                expect(set(b)=={"type","items"} and isinstance(b["items"],list) and 1<=len(b["items"])<=20,f"{loc}: invalid list")
                for item in b["items"]: string(item,loc+" item",1,1000); wordcount+=len(item.split())
            else: raise ValueError(f"{loc}: unknown block type {kind}")
    expect(isinstance(p["sources"],list) and len(p["sources"])<=15,f"{loc}: invalid sources")
    for s in p["sources"]:
        expect(isinstance(s,dict) and set(s)=={"label","url"},f"{loc}: malformed source")
        string(s["label"],loc+" source label",3,160)
        expect(isinstance(s["url"],str) and safe_url(s["url"]),f"{loc}: source must be a valid HTTPS URL")
    if p["status"]=="published":
        expect(len(p["sections"])>=2 and wordcount>=120,f"{loc}: published article needs two sections and at least 120 words")
        expect(len(p["sources"])>=1,f"{loc}: published article needs a verified reference")
    return p
def registry(root):
    categories=load(root/"content/categories.json")
    expect(isinstance(categories,list) and categories,f"Missing categories")
    ids=[c["id"] for c in categories]
    expect(len(ids)==len(set(ids)) and all(SLUG.fullmatch(x) for x in ids),"Invalid or duplicate category ids")
    files={c:[] for c in ids}
    for f in sorted((root/"content/insights").glob("*.json")):
        m=re.fullmatch(r"(.+)-([1-9]\d*)\.json",f.name)
        expect(m and m[1] in ids,f"Unexpected content volume {f.name}")
        files[m[1]].append((int(m[2]),f))
    all_posts=[]; all_slugs=set(); volume_info=[]
    for category in ids:
        vols=sorted(files[category])
        expect(vols,f"Missing {category}-1.json")
        serial=1
        for pos,(num,path) in enumerate(vols,1):
            expect(num==pos,f"{category}: volume gap, expected {pos}")
            data=load(path)
            expect(isinstance(data,dict) and set(data)=={"_comment","version","category","volume","posts"},f"{path}: invalid volume fields")
            expect(data["version"]==VERSION and data["category"]==category and type(data["volume"]) is int and data["volume"]==num,f"{path}: mismatched header")
            string(data["_comment"],f"{path}: comment",1,400)
            posts=data["posts"]
            expect(isinstance(posts,list) and len(posts)<=MAX,f"{path}: max {MAX} posts")
            if pos<len(vols): expect(len(posts)==MAX,f"{path}: previous volumes must fill before rollover")
            volume_info.append({"category":category,"volume":num,"file":path.name,"count":len(posts),"published":sum(p.get("status")=="published" for p in posts if isinstance(p,dict))})
            for p in posts:
                validate_post(p,category,serial,root)
                expect(p["slug"] not in all_slugs,f"Duplicate slug {p['slug']}")
                all_slugs.add(p["slug"])
                all_posts.append({**p,"category":category,"volume":num}); serial+=1
    return categories,all_posts,volume_info
def esc(v): return html.escape(str(v),quote=True)
def url(p): return f"/insights/{p['category']}/{p['id']}-{p['slug']}/"
def category_url(c):return f"/insights/{c}/"
def img_url(p):return "/images/"+p["image"] if p["image"] else None
def stamp_readable(value):
    return timestamp(value,"publication").astimezone(dt.timezone.utc).strftime("%d %b %Y, %H:%M UTC")
def publication_date(p): return p.get("published_at") or p["date"]
def date_readable(p):
    return stamp_readable(p["published_at"]) if p.get("published_at") else date(p["date"]).strftime("%d %b %Y")
def publication_history(p):
    rows=[]
    if p.get("website_published_at"):
        value=p["website_published_at"]
        rows.append(f'<li>Website publication · <time datetime="{esc(value)}">{stamp_readable(value)}</time></li>')
    for item in p.get("social_publications",[]):
        value=item["published_at"]
        when=f'<time datetime="{esc(value)}">{stamp_readable(value)}</time>' if value else "Time not verified"
        rows.append(f'<li><a href="{esc(item["url"])}" rel="noopener noreferrer">{esc(SOCIAL_PLATFORMS[item["platform"]][0])} ↗</a> · {when}</li>')
    return '<section><h2>Publication history</h2><ul>'+"".join(rows)+"</ul></section>" if rows else ""
def head(cfg,title,description,path,og_image=None,article_date=None):
    canonical=cfg["site_url"]+path
    image=cfg["site_url"]+(og_image or cfg["logo"])
    schema={"@context":"https://schema.org","@type":"Article" if article_date else "Organization","name":title if article_date else cfg["company"],"url":canonical,"description":description}
    if article_date: schema.update(headline=title,datePublished=article_date,publisher={"@type":"Organization","name":cfg["company"]})
    else: schema.update(logo=image,sameAs=[x for x in (cfg.get("linkedin"),cfg.get("facebook"),cfg.get("x"),cfg.get("telegram")) if x])
    safejson=json.dumps(schema,ensure_ascii=False).replace("<","\\u003c")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} | {esc(cfg["company"])}</title><meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(canonical)}"><link rel="icon" href="{esc(cfg['favicon'])}">
<meta name="theme-color" content="#102838">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description)}"><meta property="og:type" content="{'article' if article_date else 'website'}"><meta property="og:url" content="{esc(canonical)}"><meta property="og:image" content="{esc(image)}">
<meta name="twitter:card" content="summary_large_image"><link rel="alternate" type="application/rss+xml" title="Solvinux Insights" href="/feed.xml">
<link rel="stylesheet" href="/assets/styles.css"><script type="application/ld+json">{safejson}</script></head>"""
def nav(cfg):
    return f"""<a href="#main" class="skip">Skip to content</a><header class="masthead"><div class="wrap nav">
<a class="brand" href="/" aria-label="Solvinux Solutions, Inc. home"><img src="{esc(cfg['logo'])}" alt="" width="48" height="48"><span>Solvinux<small>Solutions, Inc.</small></span></a>
<nav class="navlinks" aria-label="Main navigation"><a href="/#services">Services</a><a href="/#solutions">Solutions</a><a href="/insights/">Insights</a><a class="nav-contact" href="/contact/">Contact ↗</a></nav></div></header>"""
def links(cfg):
    return "".join(f'<a href="{esc(cfg[key])}" rel="noopener noreferrer">{label}</a>' for key,label in (("linkedin","LinkedIn"),("facebook","Facebook"),("x","X"),("telegram","Telegram")) if cfg.get(key))
def footer(cfg):
    return f"""<footer class="footer"><div class="wrap footer-grid"><div>© {esc(cfg['company'])} · Technology. Design. Better systems.</div><div class="footerlinks">{links(cfg)}<a href="/feed.xml">RSS</a><a href="/contact/">Contact</a></div></div></footer>"""
def layout(cfg,title,desc,path,body,og_image=None,article_date=None,archive=False,video=False):
    return head(cfg,title,desc,path,og_image,article_date)+f"<body>{nav(cfg)}<main id='main'>{body}</main>{footer(cfg)}"+('<script src="/assets/archive.js" defer></script>' if archive else '')+('<script src="/assets/video.js" defer></script>' if video else '')+"</body></html>"
def card(p,categories):
    image=f'<img src="{esc(img_url(p))}" alt="{esc(p["image_alt"])}" loading="lazy" decoding="async">' if p["image"] else ""
    return f"""<article class="post-card{' no-image' if not p['image'] else ''}" data-post-id="{esc(p['id'])}">
{image}<div class="card-copy"><div class="post-meta"><span>{esc(categories[p['category']])}</span><span><time datetime="{esc(publication_date(p))}">{esc(date_readable(p))}</time></span></div><h3><a href="{esc(url(p))}">{esc(p['title'])}</a></h3><p>{esc(p['summary'])}</p><a class="read" href="{esc(url(p))}">Read article →</a></div></article>"""
def chips(categories,current=None):
    def item(link,label,selected):
        return f'<li><a href="{link}"'+(' aria-current="page"' if selected else '')+f'>{esc(label)}</a></li>'
    return '<nav aria-label="Article categories"><ul class="chips">'+item("/insights/","All insights",current is None)+"".join(item(category_url(c["id"]),c["name"],current==c["id"]) for c in categories)+"</ul></nav>"
def empty():
    return '<div class="empty"><h3>Good ideas take thoughtful work.</h3><p>New technical guides, practical examples and verified industry insights will appear here as they are published.</p></div>'
def cta():
    return """<section class="cta-band"><div class="wrap cta-grid"><div><p class="eyebrow">Let's build something useful</p><h2>Better systems start with a conversation.</h2><p>Tell us what you need, what is slowing you down, or what you want to build.</p></div><a class="button light" href="/contact/">Start a conversation ↗</a></div></section>"""
def homepage(cfg,categories,posts,names):
    icons=['<rect x="4" y="5" width="24" height="22" rx="3"/><path d="M4 11h24m-19 7 4 3-4 3m14-6-4 3 4 3"/>','<circle cx="16" cy="16" r="4"/><circle cx="6" cy="6" r="3"/><circle cx="26" cy="6" r="3"/><circle cx="6" cy="26" r="3"/><circle cx="26" cy="26" r="3"/><path d="m8 8 5 5m11-5-5 5M8 24l5-5m11 5-5-5"/>','<path d="m4 23 14-14 6 6-14 14H4zM18 9l4-4 6 6-4 4M6 23l4 4"/><circle cx="8" cy="7" r="3"/>','<rect x="5" y="5" width="9" height="9" rx="1"/><rect x="18" y="5" width="9" height="9" rx="1"/><rect x="5" y="18" width="9" height="9" rx="1"/><rect x="18" y="18" width="9" height="9" rx="1"/>']
    services=[("Web design & development","Design responsive, purposeful websites with clear journeys, maintainable foundations and practical performance.","Landing pages · Websites · Web applications"),("AI & automation","Connect the tools and information your team already uses. Reduce repetitive work while preserving human oversight.","Workflow automation · AI assistants · RAG"),("Graphics & branding","Build a confident visual identity, with consistent digital assets that look as good as they communicate.","Brand identity · UI/UX · Digital creative"),("Digital solutions","Connect workflows, integrations, search visibility and supporting digital infrastructure to strengthen your online presence.","Integrations · SEO & digital marketing · Digital systems")]
    scards=""
    for i,(title,desc,tag) in enumerate(services):
        scards+=f'<article class="service"><div class="service-icon"><svg viewBox="0 0 32 32" aria-hidden="true">{icons[i]}</svg><span>0{i+1} / SERVICE</span></div><h3>{title}</h3><p>{desc}</p><p class="tags">{tag}</p></article>'
    visual="""<div class="visual" role="img" aria-label="Illustration of information moving from inputs through a connected system to purposeful outcomes"><div class="visual-title">Solvinux / System design</div><svg viewBox="0 0 420 300" aria-hidden="true"><g fill="none" stroke="#83c9bc" stroke-opacity=".3"><circle cx="210" cy="150" r="88"/><circle cx="210" cy="150" r="111" stroke-dasharray="2 8"/><path d="M15 150h195m0-130v260m0-130h195M82 80l128 70 128-70M82 220l128-70 128 70"/></g><g fill="#183f4a" stroke="#b8efdf"><rect x="14" y="57" width="120" height="45" rx="8"/><rect x="14" y="197" width="120" height="45" rx="8"/><rect x="286" y="57" width="120" height="45" rx="8"/><rect x="286" y="197" width="120" height="45" rx="8"/><rect x="163" y="103" width="94" height="94" rx="19" fill="#b8efdf"/></g><g fill="#d7ede6" font-family="system-ui" font-size="13" text-anchor="middle"><text x="74" y="84">Information</text><text x="74" y="224">Workflows</text><text x="346" y="84">Experience</text><text x="346" y="224">Decisions</text></g><g fill="none" stroke="#183f4a" stroke-width="2.2"><path d="m190 136 10 14-10 14m40-28-10 14 10 14m-17-34-6 40"/><circle cx="210" cy="150" r="35" stroke-opacity=".18"/></g><g fill="#b8efdf"><circle cx="148" cy="116" r="3"/><circle cx="148" cy="184" r="3"/><circle cx="272" cy="116" r="3"/><circle cx="272" cy="184" r="3"/></g></svg><div class="visual-caption"><span>Clarity → Connection → Outcome</span><span>01</span></div></div>"""
    latest="".join(card(p,names) for p in posts[:2])
    return layout(cfg,"Build smarter. Grow faster.","Solvinux Solutions, Inc. helps businesses build useful websites, smarter workflows, thoughtful visual identities and connected digital systems.","/",f"""
<section class="hero"><div class="wrap hero-grid"><div><p class="eyebrow">Technology built with intent</p><h1>Build smarter.<span>Grow faster.</span></h1><p class="intro">Digital experiences, AI automation and thoughtful design for businesses that want their technology to work better together.</p><div class="actions"><a class="button" href="#services">Explore services ↓</a><a class="button secondary" href="/contact/">Discuss your project ↗</a></div></div>{visual}</div></section>
<section class="section" id="services"><div class="wrap"><div class="section-lead"><p class="eyebrow">01 / Capabilities</p><h2>From an idea to a system that works.</h2><p>Choose the right technology for the problem, not the other way around.</p></div><div class="services-grid">{scards}</div></div></section>
<section class="section cases-section" id="solutions"><div class="wrap"><div class="section-lead"><p class="eyebrow">02 / Practical solutions</p><h2>What could work better?</h2><p>Illustrative solutions, not claims about completed client projects.</p></div><div class="case-grid"><article class="case"><p class="mini">Information access</p><h3>Make knowledge searchable.</h3><p>Turn dispersed internal documents into a guided search experience, with citations and human review.</p><div class="flow">Documents <b>→</b> Retrieval <b>→</b> Answer</div></article><article class="case"><p class="mini">Business operations</p><h3>Take repetition out of work.</h3><p>Route routine requests, reminders and file updates through reliable workflows with appropriate approvals.</p><div class="flow">Trigger <b>→</b> Rules <b>→</b> Action</div></article><article class="case"><p class="mini">Digital presence</p><h3>Give your brand a clearer home.</h3><p>Connect a purposeful website with consistent creative, searchable information and direct customer enquiries.</p><div class="flow">Identity <b>→</b> Website <b>→</b> Contact</div></article></div></div></section>
<section class="section"><div class="wrap"><p class="eyebrow">03 / Our approach</p><h2>Considered by design.</h2><div class="steps"><article class="step"><strong>01 / Understand</strong><h3>Clarify the goal.</h3><p>Map the audience, needs and constraints before choosing a solution.</p></article><article class="step"><strong>02 / Design</strong><h3>Build with purpose.</h3><p>Keep the experience clear, secure and maintainable.</p></article><article class="step"><strong>03 / Improve</strong><h3>Review what works.</h3><p>Test the result and refine based on evidence and feedback.</p></article></div></div></section>
<section class="section cases-section" id="insights"><div class="wrap"><div class="section-head"><div><p class="eyebrow">04 / Insights</p><h2>Learn what matters.</h2></div><a class="button" href="/insights/">Explore insights →</a></div><p>Technology explained with care. Discover practical guides, AI, security, design and meaningful updates.</p>{chips(categories)}{f'<div class="journal-list">{latest}</div>' if latest else empty()}</div></section>
{cta()}""")
def contact(cfg):
    e=cfg["contact_email"]
    return layout(cfg,"Contact","Discuss your next website, AI automation, brand identity or connected digital solution.","/contact/",f"""<section class="page-hero"><div class="wrap"><p class="eyebrow">Contact</p><h1>Let's talk about what's next.</h1><p>Bring a question, a business need, or the idea you want to turn into something useful.</p></div></section><section class="section"><div class="wrap contact-grid"><div class="contact-card"><p class="eyebrow">Project enquiries</p><h2>Tell us what you're building.</h2><p>Send a short note with your goal, a little context, and any timeline or constraints you already know.</p><p><a href="mailto:{esc(e)}">{esc(e)}</a></p><a class="button" href="mailto:{esc(e)}?subject=Solvinux%20project%20enquiry">Email us ↗</a></div><div class="contact-card"><p class="eyebrow">Connect</p><h2>Follow Solvinux.</h2><p>Keep in touch with our updates and technical insights.</p><div class="contact-options">{links(cfg)}</div></div></div></section>""")
def render_block(b):
    kind=b["type"]
    if kind=="paragraph":return '<p>'+esc(b["text"])+'</p>'
    if kind=="quote":return '<blockquote>'+esc(b["text"])+'</blockquote>'
    if kind=="code":return '<pre><code>'+esc(b["text"])+'</code></pre>'
    tag="ol" if kind=="steps" else "ul"
    return f"<{tag}>"+"".join(f"<li>{esc(i)}</li>" for i in b["items"])+f"</{tag}>"
def render_video(video):
    if not video: return ""
    ident=esc(video["youtube_id"]);title=esc(video["title"]);caption=esc(video["caption"])
    return f"""<section class="article-video" aria-labelledby="related-video-title"><h2 id="related-video-title">Related video</h2><div class="video-frame" data-youtube-id="{ident}" data-video-title="{title}"><button type="button" class="button video-load" hidden>Play video on YouTube</button><p class="video-privacy">The YouTube player loads only when you choose to play it.</p></div><p><strong>{title}</strong> — {caption}</p><p><a href="https://www.youtube.com/watch?v={ident}" rel="noopener noreferrer">Watch on YouTube ↗</a></p></section>"""
def article(cfg,p,categories):
    date_fmt=date_readable(p)
    figure=f'<figure><img src="{esc(img_url(p))}" alt="{esc(p["image_alt"])}" decoding="async"><figcaption>{esc(p["image_credit"])}</figcaption></figure>' if p["image"] else ""
    sections="".join("<section><h2>"+esc(s["heading"])+"</h2>"+"".join(render_block(b) for b in s["blocks"])+"</section>" for s in p["sections"])
    sources='<section><h2>Further reading &amp; references</h2><ul>'+"".join(f'<li><a href="{esc(s["url"])}" rel="noopener noreferrer">{esc(s["label"])} ↗</a></li>' for s in p["sources"])+"</ul></section>" if p["sources"] else ""
    body=f"""<article class="article"><a class="back" href="{category_url(p['category'])}">← {esc(categories[p['category']])}</a><div class="post-meta"><span>{esc(categories[p['category']])}</span><span><time datetime="{esc(publication_date(p))}">{date_fmt}</time></span></div><h1>{esc(p['title'])}</h1><p class="deck">{esc(p['summary'])}</p>{figure}<div class="article-body">{sections}{render_video(p.get("video"))}{sources}{publication_history(p)}</div><aside class="article-cta"><h3>Need a solution for your business?</h3><p>Talk to Solvinux about your own requirements.</p><a class="button" href="/contact/">Contact us ↗</a></aside></article>"""
    return layout(cfg,p["title"],p["summary"],url(p),body,img_url(p),publication_date(p),video=bool(p.get("video")))
def preview(p,names):
    return {"id":p["id"],"serial":p["serial"],"category":names[p["category"]],"title":p["title"],"summary":p["summary"],"date":date_readable(p),"datetime":publication_date(p),"image":img_url(p),"alt":p["image_alt"],"url":url(p)}
def static_archive(cfg,categories,all_posts,names,out,category=None):
    subset=[p for p in all_posts if not category or p["category"]==category]
    if category: subset.sort(key=lambda p:p["serial"],reverse=True)
    base=category_url(category) if category else "/insights/"
    page_count=max(1,math.ceil(len(subset)/PAGE_SIZE))
    archive_id=category or "all"
    # The single-post previews are compact, bodies are separate crawlable HTML documents.
    index_path=f"/archive/{archive_id}.json"
    dump(out/index_path.lstrip("/"),{"version":VERSION,"category":category,"total":len(subset),"items":[{"id":p["id"],"serial":p["serial"],"preview":f"/archive/posts/{p['id']}.json","url":url(p)} for p in subset]})
    for page in range(1,page_count+1):
        path=base if page==1 else base+f"page/{page}/"
        next_path=base+f"page/{page+1}/" if page<page_count else None
        prior_path=(base if page==2 else base+f"page/{page-1}/") if page>1 else None
        current=subset[(page-1)*PAGE_SIZE:page*PAGE_SIZE]
        title=names[category] if category else "Insights"
        desc=next((c["description"] for c in categories if c["id"]==category),"Verified technical news, how-to guides, AI in practice, and ideas you can use.")
        pnl='<nav class="pagination" data-fallback-pagination aria-label="Article pages">'+(f'<a href="{prior_path}">← Newer posts</a>' if prior_path else "<span></span>")+f"<span>Page {page} of {page_count}</span>"+(f'<a href="{next_path}">Older posts →</a>' if next_path else "<span></span>")+"</nav>"
        progressive=f'<div class="archive-next" data-archive="{index_path}"><button type="button" class="button" data-load-next hidden>Load next article ↓</button><span class="archive-count" aria-live="polite" data-post-status></span></div>' if page==1 and current else ""
        cards='<div class="blog-grid" data-post-list>'+"".join(card(p,names) for p in current)+"</div>" if current else empty()
        body=f'<section class="page-hero"><div class="wrap"><p class="eyebrow">Solvinux knowledge journal</p><h1>{esc(title)}</h1><p>{esc(desc)}</p></div></section><section class="section"><div class="wrap">{chips(categories,category)}{cards}{progressive}{pnl}</div></section>'
        write(out/path.lstrip("/")/"index.html",layout(cfg,title+(f" · Page {page}" if page>1 else ""),desc,path,body,archive=bool(progressive)))
def publish_date(p):
    return format_datetime(timestamp(p["published_at"],"RSS").astimezone(dt.timezone.utc),usegmt=True) if p.get("published_at") else None
def feeds(cfg,posts,out,urls):
    rss=ET.Element("rss",version="2.0"); ch=ET.SubElement(rss,"channel")
    for k,v in (("title","Solvinux Insights"),("link",cfg["site_url"]+"/insights/"),("description","Practical technology and design insights from Solvinux Solutions, Inc."),("language","en")):ET.SubElement(ch,k).text=v
    for p in posts[:50]:
        item=ET.SubElement(ch,"item")
        for k,v in (("title",p["title"]),("link",cfg["site_url"]+url(p)),("guid",cfg["site_url"]+url(p)),("description",p["summary"]),("category",p["category"])):ET.SubElement(item,k).text=v
        if p.get("published_at"): ET.SubElement(item,"pubDate").text=publish_date(p)
        if p["image"]:
            ext=Path(p["image"]).suffix.lower()
            mime={".jpg":"image/jpeg",".jpeg":"image/jpeg",".png":"image/png",".webp":"image/webp",".avif":"image/avif",".gif":"image/gif"}[ext]
            ET.SubElement(item,"enclosure",url=cfg["site_url"]+img_url(p),type=mime,length=str((out/img_url(p).lstrip("/")).stat().st_size))
    xml=ET.tostring(rss,encoding="utf-8",xml_declaration=True)
    (out/"feed.xml").write_bytes(xml)
    site=ET.Element("urlset",xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for path in sorted(set(urls)):
        ET.SubElement(ET.SubElement(site,"url"),"loc").text=cfg["site_url"]+path
    (out/"sitemap.xml").write_bytes(ET.tostring(site,encoding="utf-8",xml_declaration=True))
def config(root):
    cfg=load(root/"content/config.json")
    expect(cfg["company"]=="Solvinux Solutions, Inc." and cfg["site_url"]=="https://solvinux.github.io","Unexpected brand identity/site URL")
    expect(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",cfg["contact_email"]),"Verified contact email required")
    for key in ("linkedin","facebook","x","telegram"):
        expect(not cfg.get(key) or safe_url(cfg[key]),f"Invalid {key} contact URL")
    for key in ("logo","favicon"):
        val=cfg[key]
        expect(val.startswith("/assets/") and ".." not in Path(val).parts and (root/"site"/val.lstrip("/")).is_file(),f"Brand asset missing: {val}")
    return cfg
def build(root,out):
    cfg=config(root)
    categories,all_posts,vols=registry(root)
    names={c["id"]:c["name"] for c in categories}
    published=sorted((p for p in all_posts if p["status"]=="published"),key=lambda p:(p["date"],p["serial"],p["category"]),reverse=True)
    expect(not out.exists(),f"Output {out} already exists. Use a fresh directory; build never deletes.")
    out.mkdir(parents=True)
    shutil.copytree(root/"site",out,dirs_exist_ok=True)
    for p in published:
        if p["image"]:
            target=out/img_url(p).lstrip("/")
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(root/"content/images"/p["image"],target)
        write(out/url(p).lstrip("/")/"index.html",article(cfg,p,names))
        dump(out/"archive/posts"/f'{p["id"]}.json',preview(p,names))
    dump(out/"archive/manifest.json",{"version":VERSION,"max_posts_per_volume":MAX,"total_records":len(all_posts),"total_published":len(published),"volumes":vols,"categories":[{"id":c["id"],"name":c["name"],"published":sum(p["category"]==c["id"] for p in published),"index":f"/archive/{c['id']}.json"} for c in categories]})
    write(out/"index.html",homepage(cfg,categories,published,names))
    write(out/"contact/index.html",contact(cfg))
    static_archive(cfg,categories,published,names,out)
    for c in categories:static_archive(cfg,categories,published,names,out,c["id"])
    all_paths=["/","/contact/","/insights/"]+[category_url(c["id"]) for c in categories]+[url(p) for p in published]
    for category in [None]+[c["id"] for c in categories]:
        base=category_url(category) if category else "/insights/"
        n=sum(p["category"]==category for p in published) if category else len(published)
        all_paths += [base+f"page/{i}/" for i in range(2,math.ceil(n/PAGE_SIZE)+1)]
    feeds(cfg,published,out,all_paths)
    print(f"Validated {len(all_posts)} records in {len(vols)} volumes; built {len(published)} published articles. Output: {out}")
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out",type=Path,default=ROOT/"dist")
    ap.add_argument("--validate-only",action="store_true")
    ap.add_argument("--dry-run-cleanup",action="store_true",help="List generated output files only; never delete source")
    args=ap.parse_args()
    try:
        if args.dry_run_cleanup:
            expect(args.out.resolve()==(ROOT/"dist").resolve(),"Cleanup report restricted to repository dist directory")
            for path in sorted(args.out.rglob("*")):
                if path.is_file():print(path.relative_to(ROOT))
            return
        if args.validate_only:
            config(ROOT); cats,posts,vols=registry(ROOT);print(f"Valid: {len(cats)} categories, {len(vols)} volumes, {len(posts)} posts");return
        expect(not args.out.resolve().is_relative_to((ROOT/"content").resolve()) and not args.out.resolve().is_relative_to((ROOT/"site").resolve()),"Never build into source")
        build(ROOT,args.out.resolve())
    except (ValueError,TypeError,KeyError,OSError) as e:
        print(f"Build failed: {e}",file=sys.stderr);sys.exit(1)
if __name__=="__main__":main()
