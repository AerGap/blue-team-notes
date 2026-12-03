---
title: Windows 核心安全日志实战关联
date: 2026-12-04
day: 4
summary: 开启进程创建审计，把账户、服务、计划任务和命令行事件串成一条攻击时间线。
---

## 1. 前置配置：开启进程创建与命令行审计

> **注意：** Windows 默认不记录进程创建事件（4688），且默认不记录启动参数。必须以**管理员权限（CMD）** 执行以下两条命令开启完整审计。

```CMD
:: 1. 开启进程创建成功与失败审计（对应组策略：Audit Process Creation）
auditpol /set /subcategory:"Process Creation" /success:enable /failure:enable

:: 2. 修改注册表，强制在 4688 日志中记录完整命令行参数（CommandLine）
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System\Audit" /v ProcessCreationIncludeCmdLine_Enabled /t REG_DWORD /d 1 /f
```

## 2. 模拟攻击时间线

模拟**建影子账号、提权、建恶意服务、建计划任务、同行清场杀进程及登录验证**：

```CMD
:: 1. 建立影子账号并加入本地管理员组
net user svc_backup P@ssw0rd2026! /add
net localgroup Administrators svc_backup /add

:: 2. 创建自启动服务与计划任务持久化
sc create "WinAuditHost" binPath= "C:\Windows\System32\cmd.exe /c whoami" start= auto
schtasks /create /tn "EdgeUpdateCheck" /tr "C:\Windows\System32\calc.exe" /sc onlogon /ru System /f

:: 3. 模拟"银狐"样本强杀竞品进程（触发命令行特征）
cmd.exe /c taskkill /IM "DongchaYan.Agent.Services.exe" /T /F
cmd.exe /c taskkill /IM "MIT.Agent.Watchdog.exe" /T /F

:: 4. 触发一次登录验证（生成 4624 成功登录日志）
runas /user:svc_backup "cmd.exe /c exit"
```

## 3. 日志关联与时间线还原

### 3.1 核心日志通道与事件 ID 对照

按 `Win + R` 输入 `eventvwr.msc` 打开事件查看器，点击右侧 `筛选当前日志...` 按以下结构定位：

<figure class="note-image"><img src="{{ '/assets/images/20261203110141.png' | relative_url }}" alt="20261203110141.png"><figcaption>20261203110141.png</figcaption></figure>

### 3.2 高阶取证

- **`net.exe` 派生 `net1.exe` 的底层机制：**

    - 在 `4688` 日志中，`net localgroup Administrators svc_backup /add` 的创建者是 `net.exe`，但实际执行提权的 `新进程名称` 是 **`net1.exe`**。

    - **狩猎要点：** 红队常直接调用 `net1.exe` 绕过针对 `net.exe` 的规则，蓝队监控必须同时覆盖 `net.exe` 与 `net1.exe`。

- **用 `登录 ID`（Logon ID）串起同一会话的全部动作：**

    - `4688` 日志中 `创建者主题` 下的 **`登录 ID`（如 `0x2D9C35`）** 是当前管理员终端会话的唯一标识。在海量日志中搜索该 ID，可一次性捞出攻击者在本次登录期间敲过的所有命令。

- **跨日志通道旁证（防日志清除）：**

    - 即使攻击者事后清除了 `Security` 日志里的 `4720` 建号记录，**`应用程序`（Application）日志**中由 `Search-ProfileNotify` 生成的 **事件 ID 5**（提示 `Windows Search 服务已为新用户创建默认配置`）依然会暴露出新建账号的准确时间戳。

### 3.3 PowerShell 批量提取攻击时间线

在真实应急现场，使用 `Get-WinEvent` 解析 XML 字段可秒级过滤出可疑命令行：

```PowerShell
Get-WinEvent -FilterHashtable @{LogName='Security'; Id=4688} -MaxEvents 50 | ForEach-Object {
    $xml = [xml]$_.ToXml()
    $cmd = ($xml.Event.EventData.Data | Where-Object { $_.Name -eq 'CommandLine' }).'#text'
    $parent = ($xml.Event.EventData.Data | Where-Object { $_.Name -eq 'ParentProcessName' }).'#text'

    if ($cmd -match 'net |net1|sc |schtasks|taskkill|runas') {
        [PSCustomObject]@{
            Time        = $_.TimeCreated
            Parent      = $parent
            CommandLine = $cmd
        }
    }
} | Format-Table -AutoSize
```

## 4. 实验环境清理命令

```CMD
net user svc_backup /delete & sc delete "WinAuditHost" & schtasks /delete /tn "EdgeUpdateCheck" /f
```
