#!/usr/bin/env python3
"""把 60s 简报、NewsNow 热榜、Google 快讯转换成 RSS 文件，输出到 docs/。
只用 Python 标准库，GitHub Actions 直接跑，无需安装依赖。
"""
import html
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime
from urllib.parse import parse_qs, urlparse

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs")

# ===== 配置区：改这里就行 =====
NEWSNOW_SOURCES = [
    ("zhihu", "知乎"), ("weibo", "微博"), ("baidu", "百度"), ("douyin", "抖音"),
    ("bilibili", "B站"), ("toutiao", "头条"), ("thepaper", "澎湃"),
    ("cls-telegraph", "财联社"), ("wallstreetcn-quick", "华尔街见闻"),
    ("jin10", "金十"), ("v2ex", "V2EX"), ("github-trending-today", "GitHub"),
    ("tieba", "贴吧"), ("hupu", "虎扑"), ("douban", "豆瓣"),
    ("kuaishou", "快手"), ("ithome", "IT之家"), ("36kr", "36氪"),
]
GOOGLE_ALERTS_FEED = "https://www.google.com/alerts/feeds/14638022904049861865/4291099398732068735"
FULLTEXT_MAX = 10  # 快讯每轮最多抓几条全文，避免跑太久
# ============================


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def esc(s):
    return html.escape(str(s or ""), quote=True)


def write_rss(filename, title, link, items):
    """items: list of dict(title, link, description, pubdate_str, guid)"""
    now = format_datetime(datetime.now(timezone.utc))
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0"><channel>',
        f"<title>{esc(title)}</title>",
        f"<link>{esc(link)}</link>",
        f"<description>{esc(title)}</description>",
        f"<lastBuildDate>{now}</lastBuildDate>",
    ]
    for it in items:
        parts.append("<item>")
        parts.append(f"<title>{esc(it['title'])}</title>")
        parts.append(f"<link>{esc(it['link'])}</link>")
        parts.append(f"<guid isPermaLink=\"false\">{esc(it.get('guid') or it['link'])}</guid>")
        if it.get("pubdate"):
            parts.append(f"<pubDate>{esc(it['pubdate'])}</pubDate>")
        parts.append(f"<description><![CDATA[{it.get('description', '')}]]></description>")
        parts.append("</item>")
    parts.append("</channel></rss>")
    path = os.path.join(OUT, filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
    print(f"wrote {filename}: {len(items)} items")


def gen_60s():
    for base in ("https://60s.crystelf.top", "https://60s.viki.moe"):
        try:
            data = json.loads(fetch(base + "/v2/60s"))["data"]
            break
        except Exception as e:
            print("60s", base, "failed:", e)
    else:
        return
    body = "".join(f"<p>{i + 1}. {esc(n)}</p>" for i, n in enumerate(data["news"]))
    if data.get("tip"):
        body += f"<hr/><p>{esc(data['tip'])}</p>"
    write_rss("60s.xml", "每日简报 · 60秒读懂世界", base, [{
        "title": f"{data['date']} 简报",
        "link": base + "/v2/60s",
        "description": body,
        "guid": "60s-" + data["date"],
        "pubdate": format_datetime(datetime.now(timezone.utc)),
    }])


def gen_newsnow():
    for sid, name in NEWSNOW_SOURCES:
        try:
            j = json.loads(fetch(f"https://newsnow.busiyi.world/api/s?id={sid}&latest"))
            items = []
            for i, it in enumerate(j.get("items", [])):
                info = (it.get("extra") or {}).get("info", "")
                items.append({
                    "title": f"{i + 1}. {it.get('title', '')}",
                    "link": it.get("url", ""),
                    "description": esc(info),
                    "guid": f"newsnow-{sid}-{it.get('id') or it.get('url', '')}",
                })
            write_rss(f"newsnow-{sid}.xml", f"{name}热榜", "https://newsnow.busiyi.world", items)
        except Exception as e:
            print("newsnow", sid, "failed:", e)


def clean_text(fragment):
    t = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", " ", fragment)
    t = re.sub(r"(?is)<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def extract_fulltext(url):
    """抓原文页面，提取段落。失败返回空字符串。"""
    try:
        page = fetch(url, timeout=20)
    except Exception:
        return ""
    paras, seen = [], set()
    for m in re.finditer(r"(?is)<(p|h1|h2|h3)[^>]*>(.*?)</\1>", page):
        t = clean_text(m.group(2))
        if len(t) >= 20 and t not in seen:
            seen.add(t)
            paras.append(t)
        if len(paras) >= 60:
            break
    return "".join(f"<p>{esc(p)}</p>" for p in paras)


def gen_alerts():
    try:
        raw = fetch(GOOGLE_ALERTS_FEED)
    except Exception as e:
        print("alerts failed:", e)
        return
    ns = {"a": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(raw)
    title = root.findtext("a:title", "Google 快讯", ns)
    items = []
    for idx, entry in enumerate(root.findall("a:entry", ns)):
        link = entry.find("a:link", ns).get("href", "")
        # 快讯链接是 google.com/url 跳转，解出真实地址
        qs = parse_qs(urlparse(link).query)
        real = qs.get("url", [link])[0]
        summary = entry.findtext("a:content", "", ns)
        body = extract_fulltext(real) if idx < FULLTEXT_MAX else ""
        if not body:
            body = summary
        items.append({
            "title": clean_text(entry.findtext("a:title", "", ns)),
            "link": real,
            "description": body,
            "guid": entry.findtext("a:id", real, ns),
        })
    write_rss("alerts.xml", title, GOOGLE_ALERTS_FEED, items)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    gen_60s()
    gen_newsnow()
    gen_alerts()
    # 首页列出所有源，方便确认 Pages 是否生效
    files = sorted(f for f in os.listdir(OUT) if f.endswith(".xml"))
    index = "<h1>RSS 源列表</h1><ul>" + "".join(
        f'<li><a href="{f}">{f}</a></li>' for f in files) + "</ul>"
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(index)
    print("done")
