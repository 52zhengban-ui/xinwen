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
        "category": "日本女优娱乐",
        "sources": "榜单排名 / 新作动态 / 综艺节目 / 奖项",
        "urls": [
            ("榜单与新作", "https://news.google.com/rss/search?q=(%22FANZA%22+OR+%22%E3%82%BB%E3%82%AF%E3%82%B7%E3%83%BC%E5%A5%B3%E5%84%AA%22)+(%E3%83%A9%E3%83%B3%E3%82%AD%E3%83%B3%E3%82%B0+OR+%E3%82%A2%E3%83%AF%E3%83%BC%E3%83%89+OR+%E5%8F%97%E8%B3%9E+OR+%E6%96%B0%E4%BD%9C+OR+%E3%83%87%E3%83%93%E3%83%A5%E3%83%BC)&hl=ja&gl=JP&ceid=JP:ja"),
            ("综艺与节目", "https://news.google.com/rss/search?q=(%22%E3%82%BB%E3%82%AF%E3%82%B7%E3%83%BC%E5%A5%B3%E5%84%AA%22+OR+%22%E5%85%83%E3%82%BB%E3%82%AF%E3%82%B7%E3%83%BC%E5%A5%B3%E5%84%AA%22)+(%E3%83%90%E3%83%A9%E3%82%A8%E3%83%86%E3%82%A3+OR+%E7%95%AA%E7%B5%84+OR+%E5%87%BA%E6%BC%94+OR+YouTube+OR+%E5%86%99%E7%9C%9F%E9%9B%86)&hl=ja&gl=JP&ceid=JP:ja"),
        ],
    },
    {
        "category": "国际重大新闻",
        "sources": "BBC World / The Guardian",
        "urls": [
            ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml"),
            ("The Guardian", "https://www.theguardian.com/world/rss"),
        ],
    },
    {
        "category": "国际娱乐新闻",
        "sources": "Variety / Hollywood Reporter",
        "urls": [
            ("Variety", "https://variety.com/feed/"),
            ("Hollywood Reporter", "https://www.hollywoodreporter.com/feed/"),
        ],
    },
    {
        "category": "科技与 AI",
        "sources": "VentureBeat AI / MIT AI News",
        "urls": [
            ("VentureBeat AI", "https://venturebeat.com/category/ai/feed/"),
            ("MIT AI News", "https://news.mit.edu/rss/topic/artificial-intelligence2"),
        ],
    },
    {
        "category": "哲学与思想",
        "sources": "Aeon / Daily Nous",
        "urls": [
            ("Aeon", "https://aeon.co/feed.rss"),
            ("Daily Nous", "https://dailynous.com/feed/"),
        ],
    },
    {
        "category": "脑科学与生物前沿",
        "sources": "Nature Neuroscience / Quanta Magazine",
        "urls": [
            ("Nature Neuroscience", "https://www.nature.com/neuro.rss"),
            ("Quanta Magazine", "https://www.quantamagazine.org/feed/"),
        ],
    },
    {
        "category": "战争与地缘冲突",
        "sources": "Bellingcat / Defense News",
        "urls": [
            ("Bellingcat", "https://www.bellingcat.com/feed/"),
            ("Defense News", "https://www.defensenews.com/arc/outboundfeeds/rss/?outputType=xml"),
        ],
    },
]

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; DailyBriefingBot/1.0)"}


def clean_html(raw: str, max_len: int = 180) -> str:
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = html.unescape(re.sub(r"\s+", " ", text)).strip()
    return text[:max_len] + ("..." if len(text) > max_len else "")


def translate_free(text: str) -> str:
    if not text:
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
                    payload_items.append({"s": s_idx, "i": i_idx, "title": item["title"], "summary": item["summary"]})
            prompt = (
                "请将以下 JSON 数组中的每条新闻 title 和 summary 翻译为自然、准确的简体中文"
                "（保留专有名词、番号/作品代号或人名，summary 控制在 80 字以内），"
                "严格返回同结构的 JSON 数组，不要加任何多余说明：\n"
                + json.dumps(payload_items, ensure_ascii=False)
            )
            req_body = json.dumps({
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json"},
            }).encode("utf-8")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}"
            req = urllib.request.Request(url, data=req_body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=45) as resp:
                res = json.loads(resp.read().decode("utf-8"))
            txt = res["candidates"][0]["content"]["parts"][0]["text"]
            translated = json.loads(txt)
            for row in translated:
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


def fetch_feed(source_name: str, url: str, limit: int = 3):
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
    sections = []
    for group in FEEDS:
        items = []
        for s_name, s_url in group["urls"]:
            items.extend(fetch_feed(s_name, s_url, limit=3))
        sections.append({
            "category": group["category"],
            "sources": group["sources"],
            "items": items,
        })

    sections = translate_sections_to_zh(sections)

    data_dir = Path("site/data")
    data_dir.mkdir(parents=True, exist_ok=True)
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
          <p>{f'<a href="{site_url}">点击打开完整中文图文简报站（支持往期回溯）↗</a>' if site_url else '今日简报已生成'}</p>
          <ul>{top_lines}</ul>
        </div>
        """
        msg = MIMEText(body, "html", "utf-8")
        msg["From"] = gmail_addr
        msg["To"] = "52zhengban@gmail.com"
        msg["Subject"] = Header(f"每日简报 {today_str} · 7大板块已更新", "utf-8")
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
            s.login(gmail_addr, gmail_pass)
            s.sendmail(gmail_addr, ["52zhengban@gmail.com"], msg.as_string())


if __name__ == "__main__":
    main()
