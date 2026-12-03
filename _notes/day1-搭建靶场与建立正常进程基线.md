---
title: 搭建靶场与建立"正常进程基线"
date: 2026-12-01
day: 1
summary: 从干净的 Windows 11 靶机出发，建立进程树、启动项与服务的正常观察基线。
---

在本地虚拟机准备一台干净的 Windows 11 靶机，安装 Process Explorer。

<figure class="note-image"><img src="{{ '/assets/images/20261201212851.png' | relative_url }}" alt="20261201212851.png"><figcaption>20261201212851.png</figcaption></figure>

实战排查时，看进程不能只看名字，必须同时核对 **"父进程是谁 + 路径在哪 + 启动权限"**：

- **`System (PID 4)` → `smss.exe`（会话管理器）**：正常情况下 `smss.exe` 的父进程必须是 `System`，且只存在于 `C:\Windows\System32\smss.exe`。如果看到系统里同时跑着多个常驻的 `smss.exe`，或者父进程不对，直接判定异常。

- **`wininit.exe` → `services.exe` → `svchost.exe`**：

    - 所有 `svchost.exe` 的**唯一合法父进程**必须是 `services.exe`，路径必须是 `C:\Windows\System32\svchost.exe`，且命令行参数一定带有 `-k`（用来指定加载哪个服务组）。如果看到没有 `-k` 参数、或者父进程是 `explorer.exe`/`cmd.exe` 的 `svchost.exe`，100% 是木马伪装。

    - **`WmiPrvSE.exe`**：正常挂载在 `svchost.exe`（DcomLaunch 组）下，且本身**不应该有子进程**。一旦它下面派生出 `cmd.exe` 或 `powershell.exe`，基本可以实锤 WMI 无文件攻击或内网横向移动。

- **`explorer.exe`（桌面主进程）**：正常启动后它的父进程往往显示不存在（因为创建它的 `userinit.exe` 启动完就退出了）。用户双击打开的所有常规软件都应该挂在它下面。

安装 Autoruns，逐个标签页建立基线。

**Logon**

<figure class="note-image"><img src="{{ '/assets/images/20261201212936.png' | relative_url }}" alt="20261201212936.png"><figcaption>20261201212936.png</figcaption></figure>

**Scheduled Tasks**

<figure class="note-image"><img src="{{ '/assets/images/20261201213006.png' | relative_url }}" alt="20261201213006.png"><figcaption>20261201213006.png</figcaption></figure>

**Services**

<figure class="note-image"><img src="{{ '/assets/images/20261201213047.png' | relative_url }}" alt="20261201213047.png"><figcaption>20261201213047.png</figcaption></figure>

- **正常状态特征：** 在干净的 Win11 靶机里，开启"隐藏微软签名项"并校验签名后，`Logon`、`Scheduled Tasks`、`Services` 三个标签页里除了 VMware Tools 之外几乎为空。

- **重点盯防的"寄生盲区"：**

    - `Logon` 里的 `Active Setup\Installed Components` 和 `SafeBoot\AlternateShell`（截图里已经抓出来了），系统每次新用户登录或进安全模式都会自动执行，高隐蔽木马极爱往这里写值。

    - `Scheduled Tasks` 里重点看触发器（Triggers）和执行路径，合法任务绝不会直接指向 `C:\Users\Public\`、`C:\ProgramData\` 或 `%TEMP%` 目录。

    - `Services` 里除了看二进制路径，后续还要关注注册表里的 `ServiceDll` 参数（很多木马不新建 exe 服务，而是篡改现有合法服务的 DLL 路径）。
