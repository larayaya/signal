#!/usr/bin/env python3
"""
SIGNAL Daily Digest Generator
Fetches AI builder feeds, uses Claude to analyze + translate to Chinese,
outputs structured JSON for the website and WeChat push.
"""

import json
import os
import sys
from datetime import datetime, timezone, timedelta

import anthropic
import requests

# ── Config ────────────────────────────────────────────────────────────────────
FEED_X   = "https://raw.githubusercontent.com/zarazhangrui/follow-builders/main/feed-x.json"
FEED_POD = "https://raw.githubusercontent.com/zarazhangrui/follow-builders/main/feed-podcasts.json"

CST = timezone(timedelta(hours=8))
TODAY = datetime.now(CST).strftime("%Y-%m-%d")
OUT_PATH = f"data/{TODAY}.json"

CLAUDE_MODEL = "claude-opus-4-6"

# ── Fetch Feeds ────────────────────────────────────────────────────────────────
def fetch_feeds():
    print(f"[1/3] Fetching feeds for {TODAY}...")
    rx = requests.get(FEED_X, timeout=20)
    rp = requests.get(FEED_POD, timeout=20)
    rx.raise_for_status()
    rp.raise_for_status()
    return rx.json(), rp.json()


# ── Claude Analysis ────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """你是 SIGNAL 的首席编辑，专注于 AI Builder 生态的中文深度报道。

你的任务：将英文 AI builder 动态翻译并分析，生成结构化 JSON digest。

写作风格：
- 敏锐、独立、有判断力——不是新闻稿，是有观点的编辑分析
- 中文简洁有力，避免翻译腔
- 每条分析提炼核心洞察（不只是复述内容）
- 保持原文链接，让读者能跳转查看原文

输出严格按照指定 JSON schema，不要输出任何其他内容。"""


def build_prompt(feed_x: dict, feed_pod: dict) -> str:
    # Pick top builders by likes
    builders = feed_x.get("x", [])
    top = sorted(
        builders,
        key=lambda b: max((t.get("likes", 0) for t in b.get("tweets", [])), default=0),
        reverse=True
    )[:8]

    builder_lines = []
    for b in top:
        tweets = sorted(b.get("tweets", []), key=lambda t: t.get("likes", 0), reverse=True)
        tw = tweets[0] if tweets else {}
        builder_lines.append(
            f"- {b['name']} (@{b['handle']}, {b.get('role','')}):\n"
            f"  原文: {tw.get('text','')}\n"
            f"  链接: {tw.get('url','')}\n"
            f"  点赞: {tw.get('likes',0)}"
        )

    pods = feed_pod.get("podcasts", [])[:2]
    pod_lines = []
    for p in pods:
        pod_lines.append(
            f"- 节目: {p.get('name','')} | 标题: {p.get('title','')}\n"
            f"  摘要: {p.get('transcript','')[:400]}\n"
            f"  链接: {p.get('url','')}"
        )

    stats = feed_x.get("stats", {})

    return f"""今日日期：{TODAY}
监测数据：{stats.get('xBuilders', len(builders))} 位 builder，{stats.get('totalTweets', 0)} 条推文

## Builder 动态（按影响力排序）
{chr(10).join(builder_lines)}

## 播客更新
{chr(10).join(pod_lines) if pod_lines else '暂无播客更新'}

---
请生成以下 JSON 结构（严格遵守，字段不能缺失）：

{{
  "date": "{TODAY}",
  "stats": {{
    "builders": <number>,
    "signals": <number>,
    "episodes": <number>
  }},
  "keywords": {{
    "zh": ["关键词1", "关键词2", ...],  // 6-8个中文关键词，反映今日主题
    "en": ["Keyword1", "Keyword2", ...]   // 对应英文
  }},
  "overview": {{
    "zh": "<今日整体趋势分析，2-3句，有洞察有判断>",
    "en": "<English version of the overview>"
  }},
  "podcast": [
    {{
      "show": "<节目名>",
      "guest_zh": "<嘉宾中文名/身份>",
      "guest_en": "<Guest name/role>",
      "title_zh": "<中文标题>",
      "title_en": "<English title>",
      "summary_zh": "<中文摘要，3-4句，提炼核心观点>",
      "summary_en": "<English summary>",
      "quote_zh": "<最值得引用的金句，中文>",
      "quote_en": "<Key quote in English>",
      "platform_zh": "<技术栈/平台信息>",
      "platform_en": "<Tech stack / platform info>",
      "platform_label_zh": "技术栈",
      "platform_label_en": "Tech Stack",
      "team_zh": "<团队背景一句话>",
      "team_en": "<Team background>",
      "url": "<原文链接>"
    }}
  ],
  "builders": [
    {{
      "name": "<英文名>",
      "handle": "<twitter handle，不含@>",
      "role_zh": "<职位中文>",
      "role_en": "<Role in English>",
      "analysis_zh": "<中文分析，2-3句，翻译+洞察>",
      "analysis_en": "<English analysis>",
      "original_zh": "<原推文中文翻译>",
      "original_en": "<原推文英文原文>",
      "url": "<推文链接>",
      "likes": <点赞数>
    }}
  ]
}}"""


def generate_digest(feed_x: dict, feed_pod: dict) -> dict:
    print("[2/3] Calling Claude API to analyze and translate...")
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    prompt = build_prompt(feed_x, feed_pod)

    response = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}]
    )

    raw = response.content[0].text.strip()

    # Strip markdown code fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    digest = json.loads(raw)
    digest["generatedAt"] = datetime.now(timezone.utc).isoformat()
    return digest


# ── Save Output ────────────────────────────────────────────────────────────────
def save_digest(digest: dict):
    print(f"[3/3] Saving digest to {OUT_PATH}...")
    os.makedirs("data", exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(digest, f, ensure_ascii=False, indent=2)

    # Also write a latest.json pointer for the website
    with open("data/latest.json", "w", encoding="utf-8") as f:
        json.dump({"date": TODAY, "path": OUT_PATH}, f, ensure_ascii=False)

    print(f"✓ Digest saved: {OUT_PATH}")
    return digest


# ── Main ───────────────────────────────────────────────────────────────────────
def main():
    # Check if already generated today
    if os.path.exists(OUT_PATH) and "--force" not in sys.argv:
        print(f"✓ Digest for {TODAY} already exists. Use --force to regenerate.")
        return

    feed_x, feed_pod = fetch_feeds()
    digest = generate_digest(feed_x, feed_pod)
    save_digest(digest)

    print("\n── Digest Preview ──────────────────────────────")
    print(f"  Date:     {digest['date']}")
    print(f"  Builders: {len(digest.get('builders', []))}")
    print(f"  Keywords: {', '.join(digest.get('keywords', {}).get('zh', []))}")
    print(f"  Overview: {digest.get('overview', {}).get('zh', '')[:80]}...")
    print("────────────────────────────────────────────────")


if __name__ == "__main__":
    main()
