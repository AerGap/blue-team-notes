# 20-网安技术

专题笔记与实验记录。**实验代码与环境放 `C:\Work\lab`，本目录只放笔记与结论**。

## 目录结构

```
20-网安技术/
├── day1-*.md ~ day4-*.md      ← Obsidian 源文件（编辑这里）
├── _notes/                     ← Jekyll 发布副本（由脚本生成，勿手改）
├── assets/images/             ← 截图
├── assets/css/style.css
├── _layouts/                  ← default.html / note.html
├── scripts/
│   ├── build_notes.py         ← 源文件 → _notes/ 转换
│   └── check_site.py          ← 站点完整性校验
├── _config.yml
└── .github/workflows/pages.yml
```

## 写作流程

1. 在根目录编辑 `dayN-主题.md`（Obsidian 格式，图片用 `![[Pasted image xxx.png]]`）
2. 运行转换脚本：

   ```bash
   python scripts/build_notes.py
   ```

3. 校验：

   ```bash
   python scripts/check_site.py
   ```

4. 提交并推送，GitHub Actions 自动构建发布。

## 文件命名

`dayN-主题.md`，`N` 从 1 开始，与 front matter 里的 `day:` 字段保持一致。

front matter 必填：

```yaml
---
title: 标题
date: 2026-12-01
day: 1
summary: 一句话摘要
---
```

## 为什么根目录和 _notes/ 两套文件

- **根目录 `dayN-*.md`** —— 用 Obsidian 编辑，图片用 `![[...]]` 内链，本地可以直接预览。
- **`_notes/dayN-*.md`** —— Jekyll 发布用，图片转成 `<figure>` + `relative_url`。

根目录的源文件已在 `_config.yml` 的 `exclude` 里排除，不会参与构建。

**不要手改 `_notes/` 里的文件**，下次跑脚本会被覆盖。

## GitHub Pages

推送到 `main` 后 `.github/workflows/pages.yml` 自动构建发布。

首次启用时，在仓库 **Settings → Pages → Build and deployment** 把 **Source** 设为 **GitHub Actions**。

## 主题规划（可增删）

- Web 漏洞原理（SQLi / XSS / SSRF / 反序列化）
- 内网横向（Kerberos / NTLM / 隧道）
- 应急响应（Windows/Linux 取证、内存分析）
- 代码审计（Java / PHP / Go 常见漏洞模式）
- 云与容器安全

每个专题：原理 → 复现条件 → 检测方法 → 修复建议。
