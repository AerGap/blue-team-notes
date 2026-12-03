# 20-网安技术

专题笔记与实验记录。**实验代码与环境放 `C:\Work\lab`，本目录只放笔记与结论**。

建议主题（可增删）：
- Web 漏洞原理（SQLi / XSS / SSRF / 反序列化）
- 内网横向（Kerberos / NTLM / 隧道）
- 应急响应（Windows/Linux 取证、内存分析）
- 代码审计（Java / PHP / Go 常见漏洞模式）
- 云与容器安全

每个专题：`YYYY-MM-DD-主题.md`，包含「原理 → 复现条件 → 检测方法 → 修复建议」。

## GitHub Pages

仓库根目录已经包含一个 Jekyll 静态站点：

- 原始学习笔记继续保留在根目录，便于本地编辑和归档。
- 用于发布的文章副本放在 `notes/`，文件开头的 front matter 用于标题、日期和摘要。
- 推送到 `main` 后，`.github/workflows/pages.yml` 会自动构建并发布到 GitHub Pages。

首次启用时，在 GitHub 仓库的 **Settings → Pages → Build and deployment** 中将 **Source** 设为 **GitHub Actions**。以后新增文章时，复制一份到 `notes/`，补上 `title`、`date` 和 `summary` 即可。
