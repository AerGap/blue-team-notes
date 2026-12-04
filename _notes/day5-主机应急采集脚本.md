---
title: 主机应急采集脚本
date: 2026-12-04
day: 5
---

# 一、今日目标与实现功能

仅查阅 Python 官方文档，使用标准库 `winreg` 和 `subprocess` 独立编写了一个轻量级主机排查脚本（Registry.py）。脚本实现的核心功能：

1. 自动读取当前用户（HKEY_CURRENT_USER）和系统级（HKEY_LOCAL_MACHINE）下 Run 键的所有开机自启动项名称与程序路径。
2. 调用系统原生 `tasklist` 命令采集当前运行的完整进程列表。
3. 将采集到的自启动项与进程快照自动汇总输出到本地 `check_report.txt` 报告文件中。

```Python
import winreg
import subprocess

KEY_User = r"Software\Microsoft\Windows\CurrentVersion\Run"
KEY_Machine = r"SOFTWARE\Microsoft\Windows\CurrentVersion\RUN"

# 打开指定注册表路径，返回一个句柄
UKey = winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY_User, 0, winreg.KEY_READ)
Mkey = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, KEY_Machine, 0, winreg.KEY_READ)

# 查询该注册表项的基本信息，返回三元素元组
Uinfo = winreg.QueryInfoKey(UKey)
Minfo = winreg.QueryInfoKey(Mkey)
Ulines = []
Mlines = []

print("---HKEY_CURRENT_USER---")
for i in range(Uinfo[1]):
    # 元组解包
    name, path, _ = winreg.EnumValue(UKey, i)
    print(f"{name} : {path}\n")
    Ulines.append(f"{name} : {path}\n")
print("---HKEY_LOCAL_MACHINE---")
for j in range(Minfo[1]):
    name, path, _ = winreg.EnumValue(Mkey, j)
    print(f"{name} : {path}\n")
    Mlines.append(f"{name} : {path}\n")

# 释放句柄
winreg.CloseKey(UKey)
winreg.CloseKey(Mkey)

# 执行系统命令并直接获取字符串格式的标准输出
result = subprocess.check_output("tasklist", shell=True, text=True, errors="ignore")

with open("check_report.txt", "w", encoding="utf-8") as f:
    for line in Ulines:
        f.write(line)
    for line in Mlines:
        f.write(line)
    f.write(result)
```

# 二、核心标准库与 API 笔记

## 1. winreg 库（操作 Windows 注册表）

`winreg` 底层封装了 Windows 原生注册表 API，工作逻辑类似于"打开文件夹抽屉 → 数条数 → 按编号取出 → 关抽屉"：

- `winreg.OpenKey(根键, 子键路径, 0, 权限常量)`

  打开指定注册表路径，返回一个句柄（Handle）。排查时由于只读不写，因此权限使用 `winreg.KEY_READ` 即可。

- `winreg.QueryInfoKey(句柄)`

  查询该注册表项的基本信息，返回一个三元素元组，其中索引 `[1]` 代表当前路径下包含的键值（Values）总数。

- `winreg.EnumValue(句柄, 索引编号)`

  配合 `for i in range(数量)` 循环逐条枚举，每次返回 `(键值名称, 键值数据, 数据类型)` 三元素元组。可用 `name, path, _ = winreg.EnumValue(...)` 进行元组解包提取前两项。

- `winreg.CloseKey(句柄)`

  读取完毕后释放注册表句柄（进阶写法可用 `with winreg.OpenKey(...) as key` 自动管理关闭）。

## 2. subprocess 库（调用系统原生命令）

使用 `subprocess.check_output("tasklist", shell=True, text=True, errors="ignore")` 执行系统命令并直接获取字符串格式的标准输出。加上 `errors="ignore"` 可防止中英文字符编码混杂导致的解码报错。

# 三、实战记录

在手敲和调试过程中连续遇到并解决了 4 个典型问题：

**问题 1：Windows 路径反斜杠转义隐患**

最初写成 `"Software\Microsoft..."`，在 Python 中反斜杠默认是转义符，一旦路径出现 `\t` 或 `\n` 会直接损坏字符串。

解决：Windows 注册表或文件路径字符串前面一律加 `r` 声明为原始字符串，即 `r"Software\Microsoft..."`。

**问题 2：权限申请过大导致拒绝访问（WinError 5）**

最初使用了 `winreg.KEY_ALL_ACCESS`（完全控制权限），在非管理员或受限权限下读取 HKEY_LOCAL_MACHINE 会直接触发 `PermissionError` 拒绝访问。

解决：遵循最小权限原则，排查脚本统一改用只读权限 `winreg.KEY_READ`。

**问题 3：句柄提前关闭与 f.write() 类型不匹配**

最初在循环打印后直接 `CloseKey`，导致后面写文件时再次调用 `EnumValue` 报错（WinError 6 句柄无效）；此外，直接将 `EnumValue` 返回的元组或列表传给 `f.write()` 会触发 `TypeError`（write 只接受 str 字符串）。

解决：在第一次遍历注册表时，直接用 f-string 将解包后的结果拼接成带换行符的字符串（`f"{name} : {path}\n"`）存入列表，随后立刻 `CloseKey`；最后在 `with open(...)` 中遍历列表逐行写入文件。

**问题 4：变量名大小写拼写错误**

定义句柄时使用了 `Mkey`，循环读取时误写为 `MKey`，触发 `NameError`。Python 严格区分大小写，修正后顺利跑通。

<figure class="note-image"><img src="{{ '/assets/images/20261204195408.png' | relative_url }}" alt="20261204195408.png"><figcaption>20261204195408.png</figcaption></figure>

# 四、进阶思考

## 1. 意外捕获的三层父子进程链

- 在生成的 `check_report.txt` 末尾进程列表中，直接抓到了脚本自身运行时的进程轨迹：`python.exe (PID: 10624)` → `cmd.exe (PID: 8548)` → `tasklist.exe (PID: 10740)`
- 原因分析：在 `subprocess.check_output` 中传入了 `shell=True`，导致 Python 在底层先拉起了一个 `cmd.exe` 壳进程，再由 `cmd.exe` 去执行 `tasklist.exe`。
- 优化方向：当执行的命令不需要管道符或重定向时，可将命令写成列表形式并去掉 `shell=True`（如 `subprocess.check_output(["tasklist"])`），直接由 `python.exe` 拉起目标进程，减少一层 `cmd.exe` 进程噪音，同时杜绝命令注入风险。

<figure class="note-image"><img src="{{ '/assets/images/20261204195520.png' | relative_url }}" alt="20261204195520.png"><figcaption>20261204195520.png</figcaption></figure>

## 2. 为什么木马偏好用 winreg 写持久化？

- 攻击者如果在木马中调用命令行执行 `reg add` 添加自启动项，必然会产生 `reg.exe` 子进程，极易触发安全日志 Event ID 4688（进程创建审计）告警。而直接调用 `winreg.CreateKey` 和 `winreg.SetValueEx` 走底层原生 API 写注册表，全程不产生任何多余子进程，实现"零进程噪音持久化"。
- 面对绕过 4688 的 API 级注册表修改，防御端需依赖 Sysmon Event ID 13（注册表值修改监控）、内核态注册表回调机制，以及类似今天编写的周期性全量注册表排查脚本进行兜底。

## 3. 样本特征速判

结合过往遇到的海莲花白加黑（合法签名白程序 + 侧加载黑 DLL + 加密载荷）排查经验，不同编译语言在主机端留下的特征差异巨大：Python 打包木马体积动辄十几 MB 且会释放 MEI 临时目录，特征极其明显；而成熟 APT 核心后门多采用 C/C++ 编写，体积仅几十 KB 且借壳合法进程对外通信。
