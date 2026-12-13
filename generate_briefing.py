import difflib
import html
import json
import os
import re
import smtplib
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.header import Header
from email.mime.text import MIMEText
from pathlib import Path

FEEDS = [
    {
        "category": "国际娱乐新闻",
        "layout": "hero",
        "max_items": 8,
        "sources": "Variety / Hollywood Reporter / The A.V. Club / TMZ / Open Culture",
        "urls": [
            ("Variety", "https://variety.com/feed/"),
            ("Hollywood Reporter", "https://www.hollywoodreporter.com/feed/"),
            ("The A.V. Club", "https://www.avclub.com/rss"),
            ("TMZ", "https://www.tmz.com/rss.xml"),
            ("Open Culture", "https://www.openculture.com/feed"),
        ],
    },
    {
        "category": "美国电影/电视剧",
        "layout": "cinema",
        "max_items": 8,
        "sources": "TVLine / IndieWire / Collider / Deadline / Bleeding Cool TV",
        "urls": [
            ("TVLine", "https://tvline.com/feed/"),
            ("IndieWire", "https://www.indiewire.com/feed/"),
            ("Collider", "https://collider.com/feed/"),
            ("Deadline", "https://deadline.com/feed/"),
            ("Bleeding Cool TV", "https://www.bleedingcool.com/tv/feed/"),
        ],
    },
    {
        "category": "日本女优娱乐",
        "layout": "spotlight",
        "max_items": 10,
        "is_av_section": True,
        "sources": "新片番号(AVBase/JavBus/JavTrailers/1Pondo) + 港台暗黑娱乐 + 日文榜单综艺",
        "urls": [
            ("暗黑娱乐速递", "https://news.google.com/rss/search?q=%22AV%E5%A5%B3%E5%84%AA%22+OR+%22%E6%9A%97%E9%BB%91%E7%95%8C%22+OR+%22%E7%95%AA%E8%99%9F%22&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"),
            ("榜单与新作", "https://news.google.com/rss/search?q=(%22FANZA%22+OR+%22%E3%82%BB%E3%82%AF%E3%82%B7%E3%83%BC%E5%A5%B3%E5%84%AA%22)+(%E3%83%A9%E3%83%B3%E3%82%AD%E3%83%B3%E3%82%B0+OR+%E3%82%A2%E3%83%AF%E3%83%BC%E3%83%89+OR+%E5%8F%97%E8%B3%9E+OR+%E6%96%B0%E4%BD%9C+OR+%E3%83%87%E3%83%93%E3%83%A5%E3%83%BC)&hl=ja&gl=JP&ceid=JP:ja"),
            ("综艺与节目", "https://news.google.com/rss/search?q=(%22%E3%82%BB%E3%82%AF%E3%82%B7%E3%83%BC%E5%A5%B3%E5%84%AA%22+OR+%22%E5%85%83%E3%82%BB%E3%82%AF%E3%82%B7%E3%83%BC%E5%A5%B3%E5%84%AA%22)+(%E3%83%90%E3%83%A9%E3%82%A8%E3%83%86%E3%82%A3+OR+%E7%95%AA%E7%B5%84+OR+%E5%87%BA%E6%BC%94+OR+YouTube+OR+%E5%86%99%E7%9C%9F%E9%9B%86)&hl=ja&gl=JP&ceid=JP:ja"),
        ],
    },
    {
        "category": "脱口秀",
        "layout": "stage",
        "max_items": 8,
        "sources": "Chortle / r/StandUpComedy / 欧美脱口秀 / 华语喜剧动态",
        "urls": [
            ("Chortle", "http://www.chortle.co.uk/rss/"),
            ("StandUpComedy", "https://www.reddit.com/r/StandUpComedy/hot/.rss"),
            ("欧美脱口秀", "https://news.google.com/rss/search?q=(%22stand-up+comedy%22+OR+%22Netflix+comedy+special%22+OR+%22Late+Night%22)+comedian&hl=en-US&gl=US&ceid=US:en"),
            ("单口喜剧", "https://news.google.com/rss/search?q=%E8%84%B1%E5%8F%A3%E7%A7%80+OR+%E5%8D%95%E5%8F%A3%E5%96%9C%E5%89%A7&hl=zh-CN&gl=SG&ceid=SG:zh-Hans"),
        ],
    },
    {
        "category": "国际重大新闻",
        "layout": "broadsheet",
        "max_items": 8,
        "sources": "BBC World / The Guardian / NPR / Al Jazeera / NYT World",
        "urls": [
            ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml"),
            ("The Guardian", "https://www.theguardian.com/world/rss"),
            ("NPR News", "https://feeds.npr.org/1004/rss.xml"),
            ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
            ("NYT World", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml"),
        ],
    },
    {
        "category": "科技与 AI",
        "layout": "bento",
        "max_items": 8,
        "sources": "VentureBeat AI / MIT AI News / MarkTechPost / Google Research / IEEE / BBC Tech",
        "urls": [
            ("VentureBeat AI", "https://venturebeat.com/category/ai/feed/"),
            ("MIT AI News", "https://news.mit.edu/rss/topic/artificial-intelligence2"),
            ("MarkTechPost", "https://www.marktechpost.com/feed/"),
            ("Google Research", "https://research.google/blog/rss/"),
            ("IEEE Spectrum", "https://spectrum.ieee.org/feeds/feed.rss"),
            ("BBC Tech", "https://feeds.bbci.co.uk/news/technology/rss.xml"),
        ],
    },
    {
        "category": "哲学与思想",
        "layout": "essay",
        "max_items": 8,
        "sources": "Aeon / Daily Nous / The Philosophers' Magazine",
        "urls": [
            ("Aeon", "https://aeon.co/feed.rss"),
            ("Daily Nous", "https://dailynous.com/feed/"),
            ("Philosophers' Mag", "https://philosophersmag.com/feed"),
        ],
    },
    {
        "category": "脑科学与生物前沿",
        "layout": "lab",
        "max_items": 8,
        "sources": "Nature Neuroscience / Quanta / ScienceDaily / Scientific American",
        "urls": [
            ("Nature Neuroscience", "https://www.nature.com/neuro.rss"),
            ("Quanta Magazine", "https://www.quantamagazine.org/feed/"),
            ("ScienceDaily", "https://www.sciencedaily.com/rss/top/health.xml"),
            ("ScienceDaily All", "https://www.sciencedaily.com/rss/all.xml"),
            ("Scientific American", "https://www.scientificamerican.com/platform/syndication/rss/"),
        ],
    },
    {
        "category": "战争与地缘冲突",
        "layout": "dispatch",
        "max_items": 8,
        "sources": "Bellingcat / Defense News / 国际冲突追踪",
        "urls": [
            ("Bellingcat", "https://www.bellingcat.com/feed/"),
            ("Defense News", "https://www.defensenews.com/arc/outboundfeeds/rss/?outputType=xml"),
            ("冲突防务动态", "https://news.google.com/rss/search?q=(war+OR+conflict+OR+military+OR+ceasefire)+when:2d&hl=en-US&gl=US&ceid=US:en"),
        ],
    },
    {
        "category": "国内新闻事件",
        "layout": "china",
        "max_items": 8,
        "sources": "BBC 中文 / 德国之声中文 / 纽约时报中文网 / 联合早报检索",
        "urls": [
            ("BBC 中文", "https://feeds.bbci.co.uk/zhongwen/simp/rss.xml"),
            ("德国之声中文", "https://rss.dw.com/atom/rss-chi-all"),
            ("纽约时报中文", "https://cn.nytimes.com/rss/"),
            ("海外中文中国", "https://news.google.com/rss/search?q=%E4%B8%AD%E5%9B%BD+(site:zaobao.com.sg+OR+site:bbc.com+OR+site:dw.com)&hl=zh-CN&gl=SG&ceid=SG:zh-Hans"),
        ],
    },
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "ja,zh-CN;q=0.9,en;q=0.8",
}


def normalize_url(url: str) -> str:
    try:
        p = urllib.parse.urlparse(url)
        return f"{p.netloc.lower()}{p.path.rstrip('/')}"
    except Exception:
        return url.strip().lower()


def normalize_title(title: str) -> str:
    t = re.sub(r"[^\w\u4e00-\u9fff\u3040-\u30ff]+", " ", (title or "").lower()).strip()
    return re.sub(r"\s+", " ", t)


def is_similar_title(t1: str, t2: str) -> bool:
    if not t1 or not t2:
        return False
    if t1 == t2:
        return True
    return difflib.SequenceMatcher(None, t1, t2).ratio() >= 0.62


def load_recent_history(data_dir: Path, today_str: str, days: int = 3):
    seen_urls = set()
    seen_titles = []
    if not data_dir.exists():
        return seen_urls, seen_titles
    for p in sorted(data_dir.glob("*.json"), reverse=True):
        if p.stem in ("manifest", today_str):
            continue
        if len(seen_titles) > 600:
            break
        try:
            secs = json.loads(p.read_text(encoding="utf-8"))
            for sec in secs:
                for it in sec.get("items", []):
                    seen_urls.add(normalize_url(it.get("url", "")))
                    seen_titles.append(normalize_title(it.get("title", "")))
        except Exception:
            pass
        days -= 1
        if days <= 0:
            break
    return seen_urls, seen_titles


def clean_html(raw: str, max_len: int = 180) -> str:
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = html.unescape(re.sub(r"\s+", " ", text)).strip()
    return text[:max_len] + ("..." if len(text) > max_len else "")


def is_mostly_chinese(text: str) -> bool:
    if not text:
        return True
    zh_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
    return zh_chars / max(len(text), 1) > 0.35


def translate_free(text: str) -> str:
    if not text or is_mostly_chinese(text):
        return text
    try:
        q = urllib.parse.quote(text)
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=zh-CN&dt=t&q={q}"
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return "".join(seg[0] for seg in data[0] if seg and seg[0])
    except Exception:
        return text


def translate_sections_to_zh(sections: list) -> list:
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if gemini_key:
        try:
            payload_items = []
            for s_idx, sec in enumerate(sections):
                for i_idx, item in enumerate(sec["items"]):
                    if not (is_mostly_chinese(item["title"]) and is_mostly_chinese(item["summary"])):
                        payload_items.append({"s": s_idx, "i": i_idx, "title": item["title"], "summary": item["summary"]})
            if payload_items:
                prompt = (
                    "请将以下 JSON 数组中的每条内容 title 和 summary 翻译为自然、准确的简体中文"
                    "（严格保留番号如 SSIS-123、FC2-PPV 等代号和女优/人名，summary 控制在 80 字以内），"
                    "严格返回同结构的 JSON 数组，不要加任何多余说明：\n"
                    + json.dumps(payload_items, ensure_ascii=False)
                )
                req_body = json.dumps({
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json"},
                }).encode("utf-8")
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}"
                req = urllib.request.Request(url, data=req_body, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=75) as resp:
                    res = json.loads(resp.read().decode("utf-8"))
                txt = res["candidates"][0]["content"]["parts"][0]["text"]
                for row in json.loads(txt):
                    item = sections[row["s"]]["items"][row["i"]]
                    item["title"] = row.get("title", item["title"])
                    item["summary"] = row.get("summary", item["summary"])
                return sections
        except Exception as e:
            print(f"[WARN] Gemini translation failed, falling back: {e}")

    for sec in sections:
        for item in sec["items"]:
            item["title"] = translate_free(item["title"])
            item["summary"] = translate_free(item["summary"])
    return sections


def enrich_from_r18dev(code: str) -> dict:
    clean_code = re.sub(r"[^A-Za-z0-9]", "", code or "").lower()
    if not clean_code:
        return {}
    try:
        url = f"https://r18.dev/videos/vod/movies/detail/-/dvd_id={clean_code}/json"
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        actresses = [a.get("name_kanji") or a.get("name_romaji") for a in data.get("actresses", []) if a]
        return {
            "actress": " / ".join(actresses[:3]),
            "title": data.get("title_ja") or data.get("title_en") or "",
            "date": data.get("release_date", ""),
            "image": data.get("jacket_full_url", ""),
            "maker": (data.get("maker") or {}).get("name_ja") or "",
        }
    except Exception:
        return {}


def fetch_av_releases(limit: int = 6) -> list:
    releases = []
    seen_codes = set()

    def add_release(source, code, actress, title, date_str, url, image):
        norm_code = re.sub(r"[^A-Z0-9]", "", (code or "").upper())
        if not norm_code or norm_code in seen_codes:
            return
        if not actress or not image:
            meta = enrich_from_r18dev(code)
            actress = actress or meta.get("actress", "")
            image = image or meta.get("image", "")
            date_str = date_str or meta.get("date", "")
        seen_codes.add(norm_code)
        actor_prefix = f"【{actress}】" if actress else ""
        releases.append({
            "source": f"新片番号 · {source}",
            "time": date_str or "近期发售",
            "title": f"{actor_prefix}[{code}] {title}".strip(),
            "summary": f"番号：{code}" + (f" ｜ 出演女优：{actress}" if actress else "") + (f" ｜ 发售日：{date_str}" if date_str else ""),
            "url": url,
            "image": image,
        })

    # 1. JavBus (有码/无码每日新片)
    for jb_url in ("https://www.javbus.com/", "https://www.javbus.com/uncensored"):
        if len(releases) >= limit:
            break
        try:
            req = urllib.request.Request(jb_url, headers={**HEADERS, "Cookie": "existmag=all"})
            with urllib.request.urlopen(req, timeout=12) as resp:
                page = resp.read().decode("utf-8", errors="ignore")
            blocks = re.findall(r'<a class="movie-box" href="([^"]+)"[^>]*>.*?<img src="([^"]+)" title="([^"]+)".*?<date>([^<]+)</date>\s*/\s*<date>([^<]+)</date>', page, re.S)
            for link, img, title, code, rel_date in blocks[:4]:
                if img.startswith("/"):
                    img = "https://www.javbus.com" + img
                add_release("JavBus", code.strip(), "", html.unescape(title.strip()), rel_date.strip(), link, img)
        except Exception as e:
            print(f"[WARN] JavBus fetch failed: {e}")

    # 2. JavTrailers (海外英文新片库)
    if len(releases) < limit:
        try:
            req = urllib.request.Request("https://javtrailers.com/videos", headers=HEADERS)
            with urllib.request.urlopen(req, timeout=12) as resp:
                page = resp.read().decode("utf-8", errors="ignore")
            cards = re.findall(r'<a[^>]+href="(/video/[^"]+)"[^>]*>.*?<img[^>]+src="(https?://[^"]+)"[^>]*alt="([^"]+)"', page, re.S)
            for path, img, alt in cards[:4]:
                m = re.match(r"([A-Z0-9-]+)\s+(.*)", alt.strip())
                code = m.group(1) if m else path.split("/")[-1].upper()
                title = m.group(2) if m else alt.strip()
                add_release("JavTrailers", code, "", html.unescape(title), "最新上架", "https://javtrailers.com" + path, img)
        except Exception as e:
            print(f"[WARN] JavTrailers fetch failed: {e}")

    # 3. 1Pondo 官方无码新作 JSON
    if len(releases) < limit:
        try:
            req = urllib.request.Request("https://www.1pondo.tv/dyn/phpauto/movie_lists/list_newest_0.json", headers=HEADERS)
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            for row in data.get("Rows", [])[:3]:
                mid = row.get("MovieID", "")
                actor = row.get("Actor", "")
                title = row.get("Title", "")
                rel = row.get("Release", "")
                img = row.get("ThumbHigh") or row.get("ThumbUltra") or ""
                if mid:
                    add_release("1Pondo无码", mid, actor, title, rel, f"https://www.1pondo.tv/movies/{mid}/", img)
        except Exception as e:
            print(f"[WARN] 1Pondo fetch failed: {e}")

    return releases[:limit]


def extract_image(item_el, raw_html: str, link: str) -> str:
    for attr_tag in ("media:content", "media:thumbnail", "enclosure"):
        for el in item_el.iter():
            if el.tag.endswith(attr_tag.split(":")[-1]):
                url = el.attrib.get("url", "")
                if url.startswith("http"):
                    return url
    img_match = re.search(r'<img[^>]+src=["\'](https?://[^"\']+)["\']', raw_html or "", re.I)
    if img_match:
        return img_match.group(1)
    try:
        req = urllib.request.Request(link, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=8) as resp:
            page = resp.read(65536).decode("utf-8", errors="ignore")
        og = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\'](https?://[^"\']+)["\']', page, re.I)
        if og:
            return og.group(1)
    except Exception:
        pass
    return ""


def fetch_feed(source_name: str, url: str, limit: int = 5):
    results = []
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            root = ET.fromstring(resp.read())
        items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
        for el in items[:limit]:
            title = (el.findtext("title") or el.findtext("{http://www.w3.org/2005/Atom}title") or "").strip()
            link = (el.findtext("link") or "").strip()
            if not link:
                link_el = el.find("{http://www.w3.org/2005/Atom}link")
                if link_el is not None:
                    link = link_el.attrib.get("href", "")
            pub = (el.findtext("pubDate") or el.findtext("{http://www.w3.org/2005/Atom}updated") or "").strip()
            desc = el.findtext("description") or el.findtext("{http://purl.org/rss/1.0/modules/content/}encoded") or ""
            if title and link:
                results.append({
                    "source": source_name,
                    "time": pub[:22] if pub else "今日",
                    "title": html.unescape(title),
                    "summary": clean_html(desc),
                    "url": link,
                    "image": extract_image(el, desc, link),
                })
    except Exception as e:
        print(f"[WARN] {source_name} failed: {e}")
    return results


def main():
    tz = timezone(timedelta(hours=8))
    today_str = datetime.now(tz).strftime("%Y-%m-%d")
    data_dir = Path("site/data")
    data_dir.mkdir(parents=True, exist_ok=True)

    seen_urls, seen_titles = load_recent_history(data_dir, today_str, days=3)

    sections = []
    for group in FEEDS:
        raw_items = []
        if group.get("is_av_section"):
            raw_items.extend(fetch_av_releases(limit=6))
        for s_name, s_url in group["urls"]:
            raw_items.extend(fetch_feed(s_name, s_url, limit=5))

        deduped = []
        cap = group.get("max_items", 8)
        for item in raw_items:
            u_norm = normalize_url(item["url"])
            t_norm = normalize_title(item["title"])
            if u_norm in seen_urls:
                continue
            if any(is_similar_title(t_norm, old_t) for old_t in seen_titles):
                continue
            seen_urls.add(u_norm)
            seen_titles.append(t_norm)
            deduped.append(item)
            if len(deduped) >= cap:
                break

        sections.append({
            "category": group["category"],
            "layout": group["layout"],
            "sources": group["sources"],
            "items": deduped,
        })

    sections = translate_sections_to_zh(sections)

    (data_dir / f"{today_str}.json").write_text(json.dumps(sections, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest_path = data_dir / "manifest.json"
    dates = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []
    if today_str not in dates:
        dates.insert(0, today_str)
    manifest_path.write_text(json.dumps(dates[:90], ensure_ascii=False, indent=2), encoding="utf-8")

    gmail_addr = os.environ.get("GMAIL_ADDRESS")
    gmail_pass = os.environ.get("GMAIL_APP_PASSWORD")
    site_url = os.environ.get("SITE_URL", "")
    if gmail_addr and gmail_pass:
        top_lines = "".join(
            f'<li><b>[{sec["category"]}]</b> <a href="{sec["items"][0]["url"]}">{sec["items"][0]["title"]}</a></li>'
            for sec in sections if sec["items"]
        )
        body = f"""
        <div style="font-family:sans-serif;max-width:640px;margin:0 auto;line-height:1.6;">
          <h2>每日多维简报 · {today_str}</h2>
          <p>{f'<a href="{site_url}">点击打开完整中文图文简报站（10大板块 · 支持往期回溯）↗</a>' if site_url else '今日简报已生成'}</p>
          <ul>{top_lines}</ul>
        </div>
        """
        msg = MIMEText(body, "html", "utf-8")
        msg["From"] = gmail_addr
        msg["To"] = "52zhengban@gmail.com"
        msg["Subject"] = Header(f"每日简报 {today_str} · 10大板块已更新", "utf-8")
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
            s.login(gmail_addr, gmail_pass)
            s.sendmail(gmail_addr, ["52zhengban@gmail.com"], msg.as_string())


if __name__ == "__main__":
    main()
