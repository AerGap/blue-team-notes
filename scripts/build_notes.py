#!/usr/bin/env python3
"""
把根目录的 dayN-*.md（Obsidian 格式）生成为 notes/dayN-*.md（Jekyll 格式）。

- 保留 YAML front matter（title / date / day / summary）
- ![[Pasted image xxx.png]]  ->  <figure class="note-image"><img ...></figure>
- 普通 Markdown 图片同理
- 输出目录：notes/

用法：python scripts/build_notes.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Jekyll 的 collection `notes` 从 _notes/ 目录读取，下划线前缀是必需的
NOTES_DIR = ROOT / "_notes"

# Obsidian 图片嵌入：![[Pasted image 20261201212851.png]] 或 ![[20261201212851.png]]
OBSIDIAN_IMG = re.compile(r"!\[\[(?:Pasted image )?([^\]|#]+?)(?:\|[^\]]*)?\]\]")
# 普通 Markdown 图片：![alt](path)
MD_IMG = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")


def figure(filename: str) -> str:
    """生成 Jekyll figure 标签。"""
    name = filename.strip().replace("\\", "/").split("/")[-1]
    return (
        '<figure class="note-image">'
        f'<img src="{{{{ \'/assets/images/{name}\' | relative_url }}}}" '
        f'alt="{name}"><figcaption>{name}</figcaption></figure>'
    )


def convert(body: str) -> str:
    body = OBSIDIAN_IMG.sub(lambda m: figure(m.group(1)), body)
    body = MD_IMG.sub(lambda m: figure(m.group(2)), body)
    return body


def split_front_matter(text: str) -> tuple[str, str]:
    if not text.startswith("---"):
        return "", text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return "", text
    return parts[1].strip("\n"), parts[2].lstrip("\n")


def main() -> int:
    sources = sorted(ROOT.glob("day*-*.md"))
    if not sources:
        print("未找到 dayN-*.md 源文件", file=sys.stderr)
        return 1

    NOTES_DIR.mkdir(exist_ok=True)
    # 清理旧的生成文件
    for old in NOTES_DIR.glob("day*-*.md"):
        old.unlink()

    for src in sources:
        text = src.read_text(encoding="utf-8")
        fm, body = split_front_matter(text)
        if not fm:
            print(f"跳过（无 front matter）：{src.name}", file=sys.stderr)
            continue

        out = NOTES_DIR / src.name
        out.write_text(
            f"---\n{fm}\n---\n\n{convert(body).rstrip()}\n",
            encoding="utf-8",
        )
        imgs = len(OBSIDIAN_IMG.findall(text)) + len(MD_IMG.findall(text))
        print(f"  {src.name}  ->  _notes/{out.name}  ({imgs} 张图)")

    print(f"\n完成，共 {len(sources)} 篇")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
