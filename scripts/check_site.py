#!/usr/bin/env python3
"""本地静态校验：模拟 Jekyll 关键行为，检查笔记站点的完整性。

不依赖 Ruby，检查：
1. 每篇 notes/*.md 的 front matter 是否合法（title/date/day/summary）
2. day 是否唯一且连续
3. 引用的图片是否真实存在于 assets/images/
4. 是否有残留的 Obsidian 语法（![[]]）
5. 是否有残留的 LaTeX 箭头（$\rightarrow$）
6. 代码块是否成对闭合
7. _config.yml 中 collections 配置是否覆盖 notes
8. 布局文件是否引用了存在的 CSS

用法：python scripts/check_site.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTES = ROOT / "_notes"
IMAGES = ROOT / "assets" / "images"

errors: list[str] = []
warnings: list[str] = []


def parse_front_matter(text: str) -> dict[str, str]:
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    data: dict[str, str] = {}
    for line in parts[1].splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            data[k.strip()] = v.strip().strip('"').strip("'")
    return data


def main() -> int:
    files = sorted(NOTES.glob("*.md"))
    if not files:
        errors.append("_notes/ 下没有任何 .md 文件")
        report()
        return 1

    seen_days: dict[str, str] = {}
    all_images = {p.name for p in IMAGES.glob("*") if p.is_file()}
    used_images: set[str] = set()

    for f in files:
        text = f.read_text(encoding="utf-8")
        fm = parse_front_matter(text)

        # 1. front matter 必填项（summary 可选）
        for key in ("title", "date", "day"):
            if key not in fm:
                errors.append(f"{f.name}: front matter 缺少 `{key}`")

        # 2. day 唯一性
        day = fm.get("day", "")
        if day:
            if day in seen_days:
                errors.append(f"{f.name}: day={day} 与 {seen_days[day]} 重复")
            else:
                seen_days[day] = f.name
            if not day.isdigit():
                errors.append(f"{f.name}: day 应为数字，实际 `{day}`")

        # 3. 图片引用
        for m in re.finditer(r"<img\s+src=\"\{\{\s*'([^']+)'\s*\|\s*relative_url\s*\}\}\"", text):
            path = m.group(1)
            name = path.rsplit("/", 1)[-1]
            used_images.add(name)
            if name not in all_images:
                errors.append(f"{f.name}: 引用不存在的图片 `{name}`")

        # 4. 残留 Obsidian 语法
        if "[[" in text:
            errors.append(f"{f.name}: 残留 Obsidian 嵌入语法 `[[...]]`")

        # 5. 残留 LaTeX
        if "\\rightarrow" in text or "$\\right" in text:
            errors.append(f"{f.name}: 残留 LaTeX 语法 `\\rightarrow`")

        # 6. 代码块配对
        fences = text.count("```")
        if fences % 2 != 0:
            errors.append(f"{f.name}: 代码块 ``` 数量为奇数（{fences}），存在未闭合代码块")

        # 7. 未转换的 Markdown 图片（在 notes/ 里不该有）
        for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", text):
            errors.append(f"{f.name}: 残留 Markdown 图片语法 `{m.group(1)}`")

    # 8. day 连续性
    if seen_days:
        nums = sorted(int(d) for d in seen_days if d.isdigit())
        expected = list(range(1, len(nums) + 1))
        if nums != expected:
            warnings.append(f"day 序号不连续：实际 {nums}，期望 {expected}")

    # 9. 未使用的图片
    unused = all_images - used_images
    if unused:
        warnings.append(f"有 {len(unused)} 张图片未被引用：{sorted(unused)}")

    # 10. 布局与配置
    cfg = (ROOT / "_config.yml").read_text(encoding="utf-8")
    if "collections:" not in cfg or "notes:" not in cfg:
        errors.append("_config.yml: 未配置 notes collection")
    if "output: true" not in cfg:
        errors.append("_config.yml: notes collection 缺少 `output: true`")

    note_layout = ROOT / "_layouts" / "note.html"
    if not note_layout.exists():
        errors.append("_layouts/note.html 不存在")
    else:
        lt = note_layout.read_text(encoding="utf-8")
        if "page.day" not in lt:
            warnings.append("_layouts/note.html: 未展示 page.day")

    default_layout = ROOT / "_layouts" / "default.html"
    if default_layout.exists():
        dt = default_layout.read_text(encoding="utf-8")
        if "/assets/css/style.css" not in dt:
            errors.append("_layouts/default.html: 未引用 style.css")
    if not (ROOT / "assets" / "css" / "style.css").exists():
        errors.append("assets/css/style.css 不存在")

    # 11. index.html 使用 day 排序
    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    if "sort: 'day'" not in idx and 'sort: "day"' not in idx:
        warnings.append("index.html: 未按 day 排序")

    report()
    return 1 if errors else 0


def report() -> None:
    print("=" * 60)
    if errors:
        print(f"❌ {len(errors)} 个错误：")
        for e in errors:
            print(f"   - {e}")
    else:
        print("✅ 无错误")
    if warnings:
        print(f"\n⚠️  {len(warnings)} 个提示：")
        for w in warnings:
            print(f"   - {w}")
    print("=" * 60)


if __name__ == "__main__":
    raise SystemExit(main())
