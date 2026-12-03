---
title: 手动复现与排查"注册表与计划任务持久化"
date: 2026-12-02
day: 2
summary: 复现 Run、RunOnce、计划任务和启动文件夹持久化，并用原生命令与 Autoruns 做交叉验证。
---

# 1. 3 种常见持久化

## 1.1 注册表 Run/RunOnce 键持久化

```CMD
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "SecurityUpdate" /t REG_SZ /d "C:\Windows\System32\calc.exe" /f
```

（思考点：对比把 HKCU 换成 HKLM 时，权限要求和生效范围有什么区别）

- **`HKCU`（HKEY_CURRENT_USER）：** 只需**当前普通用户权限**即可写入，仅在**该特定用户登录**时触发。如果攻击者未提权，只能写在这里。
- **`HKLM`（HKEY_LOCAL_MACHINE）：** 必须具备**管理员权限（High Integrity）**才能写入，一旦写入，机器上**任意用户登录**都会触发，权限覆盖面更广。

## 1.2 计划任务（schtasks）持久化

```CMD
schtasks /create /tn "Microsoft\Windows\UpdateCheck" /tr "C:\Windows\System32\calc.exe" /sc onlogon /ru System /f
```

（注：故意把任务路径伪装在 `Microsoft\Windows\` 目录下，是实战中常见的隐匿手法）

## 1.3 启动文件夹（Startup Folder）持久化

```CMD
copy C:\Windows\System32\calc.exe "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\SysHelper.exe"
```

# 2. 不依赖安全设备进行原生排查

## 2.1 命令行排查

- **查注册表**：用 `reg query` 分别查询 `HKCU` 和 `HKLM` 下的 `Software\Microsoft\Windows\CurrentVersion\Run` 及 `RunOnce`，观察输出结果里的键值名和指向路径。

```CMD
reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Run"
reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\RunOnce"
reg query "HKLM\Software\Microsoft\Windows\CurrentVersion\Run"
reg query "HKLM\Software\Microsoft\Windows\CurrentVersion\RunOnce"
reg query "HKLM\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"
```

<figure class="note-image"><img src="{{ '/assets/images/20261202113427.png' | relative_url }}" alt="20261202113427.png"><figcaption>20261202113427.png</figcaption></figure>

- **查计划任务**：运行 `schtasks /query /fo LIST /v`。

  不使用过滤的情况下，由于系统存在大量默认任务导致的噪音，因此需要配合管道输出到文本或配合 `findstr` 过滤关键词。

```CMD
schtasks /query /fo LIST /v | findstr /i "calc.exe AppData Temp Public powershell cmd"
```

<figure class="note-image"><img src="{{ '/assets/images/20261202113757.png' | relative_url }}" alt="20261202113757.png"><figcaption>20261202113757.png</figcaption></figure>

找到可疑任务名后，单独调取它的完整详情：

```CMD
schtasks /query /tn "Microsoft\Windows\UpdateCheck" /fo LIST /v
```

<figure class="note-image"><img src="{{ '/assets/images/20261202114116.png' | relative_url }}" alt="20261202114116.png"><figcaption>20261202114116.png</figcaption></figure>

**观察与验证**：重点核对输出中的 `Task To Run`（实际执行的程序路径）、`Run As User`（是否为 `SYSTEM` 高权限）以及 `Author`（任务创建者，伪装成微软目录的任务往往在 Author 字段会暴露真实创建账户名）。

- **查启动目录**：用 `dir /a` 检查当前用户目录（`%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup`）和全局所有用户目录（`C:\ProgramData\Microsoft\Windows\Start Menu\Programs\StartUp`），注意隐藏文件属性。

<figure class="note-image"><img src="{{ '/assets/images/20261202140657.png' | relative_url }}" alt="20261202140657.png"><figcaption>20261202140657.png</figcaption></figure>

<figure class="note-image"><img src="{{ '/assets/images/20261202140720.png' | relative_url }}" alt="20261202140720.png"><figcaption>20261202140720.png</figcaption></figure>

**观察与验证：** 在第一条命令的输出中能看到 `SysHelper.exe`。注意观察它的**文件大小**和**修改时间**——虽然名字改成了 `SysHelper.exe`，但它的文件大小与 `System32\calc.exe` 完全一致，这种"系统白文件改名搬运"是驻场排查时识别伪装程序的重要线索。

## 2.2 Autoruns 对比验证

Autoruns 并没有单独叫"Registry（注册表）"的标签页，因为它是按**触发时机与功能模块**（如登录时 `Logon`、资源管理器 `Explorer`、服务 `Services`、计划任务 `Scheduled Tasks`）来分类的，而不是按"注册表"或"文件夹"这种存储介质来分类的。

**Logon**

<figure class="note-image"><img src="{{ '/assets/images/20261202142401.png' | relative_url }}" alt="20261202142401.png"><figcaption>20261202142401.png</figcaption></figure>

**默认过滤盲区（LOLBins）：** Autoruns 默认开启 `Hide Windows Entries` 和 `Hide Microsoft Entries`。当持久化直接调用原版系统白文件（如 `calc.exe`、`powershell.exe`、`rundll32.exe`）时，**必须手动关闭 `Hide Windows Entries`**，否则相关注册表或计划任务会被默认隐藏，导致漏报。
