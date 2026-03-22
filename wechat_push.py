#!/usr/bin/env python3
"""
SIGNAL WeChat Push
Formats daily digest as WeChat MP article and publishes via MP API.

Required env vars:
  WECHAT_APP_ID      - 公众号 AppID
  WECHAT_APP_SECRET  - 公众号 AppSecret
"""

import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

import requests

CST = timezone(timedelta(hours=8))
TODAY = datetime.now(CST).strftime("%Y-%m-%d")
TODAY_DISPLAY = datetime.now(CST).strftime("%Y年%m月%d日")
WEEKDAY_ZH = ["周一","周二","周三","周四","周五","周六","周日"]
WEEKDAY = WEEKDAY_ZH[datetime.now(CST).weekday()]


# ── WeChat Token ───────────────────────────────────────────────────────────────
def get_access_token() -> str:
    app_id = os.environ["WECHAT_APP_ID"]
    secret = os.environ["WECHAT_APP_SECRET"]
    r = requests.get(
        "https://api.weixin.qq.com/cgi-bin/token",
        params={"grant_type": "client_credential", "appid": app_id, "secret": secret},
        timeout=15
    )
    data = r.json()
    if "access_token" not in data:
        raise RuntimeError(f"WeChat token error: {data}")
    return data["access_token"]


# ── Format Article HTML ────────────────────────────────────────────────────────
def format_article(digest: dict) -> tuple[str, str]:
    """Returns (title, html_content)"""

    builders = digest.get("builders", [])
    podcast = digest.get("podcast", [])
    keywords = digest.get("keywords", {}).get("zh", [])
    overview = digest.get("overview", {}).get("zh", "")

    # Title
    title = f"SIGNAL · {TODAY_DISPLAY} {WEEKDAY} | AI Builder 今日热点"

    # Build HTML — WeChat MP supports a subset of HTML + inline styles
    sections = []

    # ── Header ─────────────────────────────────────────────────────────────────
    sections.append(f"""
<section style="background:#F7F4EE;padding:32px 20px 20px;text-align:center;border-bottom:2px solid #4A7A50;">
  <p style="font-size:11px;letter-spacing:4px;color:#4A7A50;margin:0 0 8px;">DAILY INTELLIGENCE</p>
  <h1 style="font-size:28px;font-weight:700;color:#1A2E1C;margin:0 0 4px;font-family:serif;">AI Builder 今日热点</h1>
  <p style="font-size:13px;color:#7A8C7D;margin:0;">{TODAY_DISPLAY} {WEEKDAY}</p>
</section>
""")

    # ── Overview ───────────────────────────────────────────────────────────────
    stats = digest.get("stats", {})
    sections.append(f"""
<section style="background:#fff;padding:20px;border-left:3px solid #4A7A50;margin:16px 0;">
  <p style="font-size:11px;color:#4A7A50;letter-spacing:2px;margin:0 0 8px;">今日概览</p>
  <p style="font-size:15px;color:#1A2E1C;line-height:1.8;margin:0 0 12px;">{overview}</p>
  <p style="font-size:11px;color:#7A8C7D;margin:0;">
    监测 {stats.get('builders','–')} 位 builder · {stats.get('signals','–')} 条动态 · {stats.get('episodes','–')} 期播客
  </p>
</section>
""")

    # ── Keywords ───────────────────────────────────────────────────────────────
    kw_tags = "".join(
        f'<span style="display:inline-block;border:1px solid #C8C2B6;padding:3px 10px;'
        f'font-size:11px;color:#3D5240;margin:3px;border-radius:2px;">{k}</span>'
        for k in keywords
    )
    sections.append(f"""
<section style="padding:16px 20px 8px;">
  <p style="font-size:11px;color:#7A8C7D;letter-spacing:2px;margin:0 0 10px;">今日关键词</p>
  <div>{kw_tags}</div>
</section>
""")

    # ── Podcast ────────────────────────────────────────────────────────────────
    if podcast:
        p = podcast[0]
        sections.append(f"""
<section style="background:#F0ECE4;padding:20px;margin:16px 0;">
  <p style="font-size:10px;letter-spacing:3px;color:#4A7A50;margin:0 0 6px;">{p.get('show','')} · {p.get('guest_zh','')}</p>
  <h2 style="font-size:18px;font-weight:700;color:#1A2E1C;margin:0 0 12px;font-family:serif;">{p.get('title_zh','')}</h2>
  <p style="font-size:14px;color:#3D5240;line-height:1.85;margin:0 0 14px;">{p.get('summary_zh','')}</p>
  <blockquote style="border-left:2px solid #4A7A50;padding:10px 16px;margin:0 0 14px;background:#fff;font-style:italic;font-size:15px;color:#3D5240;line-height:1.7;font-family:serif;">
    {p.get('quote_zh','')}
  </blockquote>
  <p style="font-size:12px;color:#7A8C7D;margin:0 0 10px;">{p.get('platform_zh','')}</p>
  <p style="font-size:12px;color:#7A8C7D;margin:0 0 14px;">{p.get('team_zh','')}</p>
  <a href="{p.get('url','')}" style="font-size:11px;color:#4A7A50;letter-spacing:1px;">→ 收听原节目</a>
</section>
""")

    # ── Builders ───────────────────────────────────────────────────────────────
    sections.append('<section style="padding:16px 20px 0;"><p style="font-size:11px;color:#7A8C7D;letter-spacing:2px;border-bottom:1px solid #DDD8CE;padding-bottom:10px;margin:0 0 0;">BUILDER 动态</p></section>')

    for i, b in enumerate(builders):
        bg = "#fff" if i % 2 == 0 else "#F7F4EE"
        sections.append(f"""
<section style="background:{bg};padding:18px 20px;border-bottom:1px solid #DDD8CE;">
  <p style="font-size:12px;font-weight:700;color:#1A2E1C;margin:0 0 2px;">{b.get('name','')}
    <span style="font-size:10px;color:#7A8C7D;font-weight:400;"> · {b.get('role_zh','')}</span>
  </p>
  <p style="font-size:10px;color:#6A9870;margin:0 0 10px;">@{b.get('handle','')}</p>
  <p style="font-size:13.5px;color:#3D5240;line-height:1.82;margin:0 0 8px;">{b.get('analysis_zh','')}</p>
  <p style="font-size:12px;color:#7A8C7D;line-height:1.7;margin:0 0 10px;font-style:italic;">{b.get('original_zh','')}</p>
  <p style="margin:0;">
    <span style="font-size:11px;color:#7A8C7D;">♥ {b.get('likes',0):,}</span>
    &nbsp;&nbsp;
    <a href="{b.get('url','')}" style="font-size:10px;color:#4A7A50;letter-spacing:1px;">→ 查看原推文</a>
  </p>
</section>
""")

    # ── Footer ─────────────────────────────────────────────────────────────────
    sections.append(f"""
<section style="background:#1A2E1C;padding:20px;text-align:center;margin-top:16px;">
  <p style="font-size:14px;letter-spacing:4px;color:#EDE7D7;margin:0 0 6px;font-family:serif;">SIGNAL</p>
  <p style="font-size:10px;color:#7A8C7D;letter-spacing:1px;margin:0;">AI BUILDER INTELLIGENCE · {TODAY}</p>
</section>
""")

    html = "\n".join(sections)
    return title, html


# ── Upload & Publish ───────────────────────────────────────────────────────────
def create_draft(token: str, title: str, content: str) -> str:
    """Create a draft article in WeChat MP and return media_id."""
    url = f"https://api.weixin.qq.com/cgi-bin/draft/add?access_token={token}"
    payload = {
        "articles": [{
            "title": title,
            "author": "SIGNAL",
            "content": content,
            "content_source_url": "",
            "digest": f"AI Builder 今日热点 | {TODAY_DISPLAY} {WEEKDAY}",
            "show_cover_pic": 0,
            "need_open_comment": 0,
        }]
    }
    r = requests.post(url, json=payload, timeout=20)
    data = r.json()
    if data.get("errcode", 0) != 0:
        raise RuntimeError(f"Draft creation failed: {data}")
    media_id = data["media_id"]
    print(f"✓ Draft created: media_id={media_id}")
    return media_id


def publish_draft(token: str, media_id: str):
    """Trigger mass-send publish of the draft."""
    url = f"https://api.weixin.qq.com/cgi-bin/freepublish/submit?access_token={token}"
    r = requests.post(url, json={"media_id": media_id}, timeout=20)
    data = r.json()
    if data.get("errcode", 0) != 0:
        raise RuntimeError(f"Publish failed: {data}")
    print(f"✓ Published to WeChat MP subscribers")


# ── Main ───────────────────────────────────────────────────────────────────────
def main():
    digest_path = f"data/{TODAY}.json"
    if not os.path.exists(digest_path):
        print(f"✗ No digest found at {digest_path}. Run generate_digest.py first.")
        sys.exit(1)

    with open(digest_path, encoding="utf-8") as f:
        digest = json.load(f)

    print(f"[1/3] Formatting WeChat article for {TODAY}...")
    title, content = format_article(digest)

    print(f"[2/3] Getting WeChat access token...")
    token = get_access_token()

    print(f"[3/3] Creating draft and publishing...")
    media_id = create_draft(token, title, content)
    publish_draft(token, media_id)

    print(f"\n✓ WeChat push complete: {title}")


if __name__ == "__main__":
    main()
