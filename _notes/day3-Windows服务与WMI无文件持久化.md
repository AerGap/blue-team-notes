---
title: Windows 服务与 WMI 无文件持久化
date: 2026-12-03
day: 3
summary: 通过服务、ServiceDll 与 WMI 事件订阅理解无文件持久化的植入方式和排查路径。
---

# 1. 植入服务与 WMI 无文件后门

使用管理员权限通过 CMD 窗口和 PowerShell 窗口执行操作。

## 1.1 创建一个伪装的 Windows 服务

```CMD
sc create "WinDefendSvc" binPath= "C:\Windows\System32\calc.exe" start= auto DisplayName= "Windows Defender Network Inspection"
```

**底层知识点（为什么真木马很少直接把 `binPath` 指向普通 `.exe`？）：** 尝试执行 `sc start WinDefendSvc` 时，程序虽然能短暂拉起，但 30 秒后命令行会报错 `1053: 服务没有及时响应启动或控制请求`。因为标准 Windows 服务必须遵循服务控制管理器（SCM）的接口规范，普通 `.exe` 无法回复心跳会被系统强杀。因此，实战中高级木马通常会注册为共享服务进程（`svchost.exe -k netsvcs`），再通过篡改注册表里的 **`ServiceDll`** 加载恶意 DLL，寄生在合法的 `svchost.exe` 进程中。

## 1.2 创建 WMI 事件订阅持久化

WMI 持久化由三个核心对象拼装而成：**事件过滤器（触发条件） + 事件消费者（执行动作） + 绑定关系**。信息直接写入系统 WMI 数据库（CIM Repository），磁盘无自启动文件落地。

以下 PoC 实现：**"只要系统启动记事本（`notepad.exe`），后台自动触发持续 2 分钟的 `ping` 进程"**：

```PowerShell
# 1. 创建事件过滤器（Filter）：每 5 秒轮询一次，监测 notepad.exe 的创建事件
$FilterArgs = @{
    Name = 'SysHealthFilter'
    EventNameSpace = 'root\cimv2'
    QueryLanguage = 'WQL'
    Query = "SELECT * FROM __InstanceCreationEvent WITHIN 5 WHERE TargetInstance ISA 'Win32_Process' AND TargetInstance.Name = 'notepad.exe'"
}
$Filter = Set-WmiInstance -Namespace 'root\subscription' -Class '__EventFilter' -Arguments $FilterArgs

# 2. 创建事件消费者（Consumer）：定义触发后执行的命令（必须写绝对路径）
$ConsumerArgs = @{
    Name = 'SysHealthConsumer'
    CommandLineTemplate = 'C:\Windows\System32\cmd.exe /c ping -n 120 127.0.0.1'
}
$Consumer = Set-WmiInstance -Namespace 'root\subscription' -Class 'CommandLineEventConsumer' -Arguments $ConsumerArgs

# 3. 创建绑定（Binding）：将"触发条件"与"执行动作"关联
$BindingArgs = @{
    Filter = $Filter
    Consumer = $Consumer
}
Set-WmiInstance -Namespace 'root\subscription' -Class '__FilterToConsumerBinding' -Arguments $BindingArgs
```

- **实操避坑记录：**

    1. **Session 0 隔离特性：** WMI 消费进程运行在无桌面的 Session 0 会话中，Win11 的现代 UWP 应用（如 `calc.exe`）在该会话下会因缺少图形宿主而瞬间退出，测试时需使用后台命令行程序（如 `cmd.exe` / `ping.exe`）。

    2. **绝对路径限制：** `CommandLineEventConsumer` 后台执行时不自动检索环境变量，可执行文件必须写完整路径（`C:\Windows\System32\cmd.exe`）。

    3. **更新绑定机制：** 删除 `Consumer` 时不会自动级联删除 `__FilterToConsumerBinding`，修改配置前需先移除旧绑定，否则会报 `Object or property already exists`。

- **验证效果：** 打开记事本等待 5 秒，在 Process Explorer 中展开 `wininit.exe` → `services.exe` → `svchost.exe`，可清晰看到 **`WmiPrvSE.exe` 下派生出 `cmd.exe` → `PING.EXE`** 的异常父子进程树。

<figure class="note-image"><img src="{{ '/assets/images/20261202164445.png' | relative_url }}" alt="20261202164445.png"><figcaption>20261202164445.png</figcaption></figure>

# 2. 命令与工具深度排查

## 2.1 异常进程树研判要点（Process Explorer）

- **黄金异常特征：** 正常系统中的 `WmiPrvSE.exe` 属于"光杆司令"，底下**绝不应挂载任何子进程**。一旦在其下方发现 `cmd.exe`、`powershell.exe` 或 `mshta.exe`，即可实锤 WMI 无文件后门或横向移动。

- **多进程重复触发：** Win11 新版记事本启动时会同时拉起主进程与渲染子进程，均匹配 `notepad.exe`，因此会同时触发两条 `cmd.exe -> PING.EXE` 调用链。

## 2.2 排查异常服务与 `ServiceDll` 劫持（管理员 CMD）

```CMD
:: 1. 查询所有自启动服务的二进制路径（重点关注伪装名称及非常规目录）
wmic service where "StartMode='Auto'" get Name,DisplayName,PathName,State

:: 2. 深挖 ServiceDll 劫持（排查寄生在合法 svchost.exe 下的恶意 DLL）
reg query "HKLM\SYSTEM\CurrentControlSet\Services" /s /v ServiceDll
```

**研判标准：** 正常系统服务的 `ServiceDll` 均位于 `%SystemRoot%\System32\` 目录下；若出现指向 `C:\ProgramData\`、`AppData` 或临时目录的 DLL 路径，直接判定为服务 DLL 劫持。

## 2.3 排查 WMI `root\subscription` 命名空间（管理员 PowerShell）

干净系统下该命名空间几乎为空，直接查询三类核心对象即可定位全部无文件订阅：

```PowerShell
# 1. 查看事件过滤器（触发条件）
Get-WmiObject -Namespace root\subscription -Class __EventFilter | Select-Object Name, Query

# 2. 查看命令行事件消费者（执行载荷）
Get-WmiObject -Namespace root\subscription -Class CommandLineEventConsumer | Select-Object Name, CommandLineTemplate

# 3. 查看脚本型事件消费者（部分 APT 会将 VBScript/JScript 直接嵌入数据库）
Get-WmiObject -Namespace root\subscription -Class ActiveScriptEventConsumer | Select-Object Name, ScriptingEngine, ScriptText

# 4. 查看绑定关系
Get-WmiObject -Namespace root\subscription -Class __FilterToConsumerBinding | Select-Object Filter, Consumer
```

## 2.4 Autoruns 可视化对照

- 切至 **`Services`** 标签页核对伪装服务 `WinDefendSvc`。

- 切至最右侧 **`WMI`** 标签页，可同屏查看 `SysHealthFilter` 与 `SysHealthConsumer` 的对应关系（注意取消勾选 `Hide Windows Entries` 以防调用系统原生程序时被默认过滤）。
