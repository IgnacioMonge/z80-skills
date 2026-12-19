# Z80 Skills

![版本 0.11.1](https://img.shields.io/badge/version-0.11.1-2F855A)
![许可证 MIT](https://img.shields.io/badge/license-MIT-blue)
![Skills 11](https://img.shields.io/badge/skills-11-informational)
![宿主](https://img.shields.io/badge/hosts-Codex%20%7C%20Claude%20Code%20%7C%20Gemini%20%7C%20Grok-444)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB)

**语言:** [English](README.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Русский](README.ru.md) · **中文** · [日本語](README.ja.md)

面向 Z80 项目的智能体技能包，专注于使用 z88dk 或 SDCC 编写的 ZX Spectrum 与
ZX Spectrum Next 汇编、C 及混合工程。四个受支持宿主 —— Codex、Claude Code、
Gemini / Antigravity 与 Grok Build —— 均直接共用同一份本地仓库。

套件（`0.11.1`）包含 11 个 skill：可移植的自适应控制平面 `workflow`、轻量 Z80
路由器、8 位工程专家以及受保护的 BridgeZX 传输。此外还包含可选的无值守体积
精简工具 [`shrink-agent`](tools/shrink-agent/README.zh-CN.md)。

## 目录

- [为什么选择 Z80 Skills](#为什么选择-z80-skills)
- [架构](#架构)
- [支持的宿主](#支持的宿主)
- [快速开始](#快速开始)
- [安装](#安装)
- [如何选择 Skill](#如何选择-skill)
- [使用示例](#使用示例)
- [工作原理](#工作原理)
- [可选工具 shrink-agent](#可选工具-shrink-agent)
- [推荐构建产物](#推荐构建产物)
- [安全性与限制](#安全性与限制)
- [仓库结构](#仓库结构)
- [开发与验证](#开发与验证)
- [许可证](#许可证)

## 为什么选择 Z80 Skills

- **证据优先而非经验猜测：** 所有问题定性与字节/周期排序必须锚定于当前源码
  与新鲜构建产物（`.map`、`.sym`、`.lst`、二进制文件），严格区分实测节省、
  估算值与待验证假设。
- **无需深厚 ASM 背景即可使用：** `shrink-z80` 与 `optimize-z80` 内置三级自动
  发现——preflight 自动触发器（`[auto_triggers]`）、在安全通道收益不足时
  自动只读升级至进阶目录，以及在涉及高风险技巧前以通俗语言征求确认。
- **跨宿主委托架构：** 独立控制平面 `workflow` 将 `explorer`、`executor` 与
  `verifier` 角色映射至抽象能力层级（`standard`、`strong`、`max-standard`），
  适配 Codex、Claude Code、Gemini / Antigravity 与 Grok Build。
- **默认只读保护：** 分析阶段绝不修改主工作树；编译与实验均在可销毁的 Git
  worktree 中隔离执行。

## 架构

```mermaid
flowchart LR
    U["自然语言 Z80 / ZX 请求"] --> R["route-z80"]
    R -->|"选定 1 位专家"| S["audit / shrink / optimize / debug / develop / organize / document / port / send"]
    R -->|"常规有界任务"| W["workflow (Light / Medium / Heavy)"]
    S --> W
    W --> E["新鲜 .map / .sym / .lst + 可销毁 worktree"]
```

## 支持的宿主

所有宿主共享同一份规范 `skills/` 目录树，无需手动复制（Codex 在执行
`codex plugin add` 时维护版本化本地缓存）。

| 宿主 | 安装方式 | 显式调用 | 隐式入口 | 状态 |
|---|---|---|---|---|
| Codex | 个人市场插件 | `$route-z80`、`$debug-z80` 等 | `route-z80`、`workflow` | 完整；行为评测在此运行 |
| Claude Code | Junctions（Windows）或符号链接（macOS、Linux） | `/route-z80`、`/debug-z80` 等 | 全部 11 个技能 | 完整 |
| Grok Build | `~/.grok/config.toml` 中的 `[skills].paths` | 通过 Grok 技能目录 | 遵循 Grok 目录；Codex 限制字段可能不生效 | 完整加载技能 |
| Gemini / Antigravity | 通过 `scripts/install-for-gemini.ps1` 注册至 `~/.gemini/config/plugins.json` | 自然语言或目录 | `route-z80`、`workflow` | 完整技能加载与子智能体映射 |

在任何宿主中都可以直接用自然语言描述任务，由 `route-z80` 选择最合适的专家。
Heavy 级别的多智能体协作会自动适配各宿主的子智能体机制与模型目录（参见
[自适应与多智能体执行](#自适应与多智能体执行)）。

## 快速开始

1. 在用户目录下克隆一次仓库：

   ```sh
   git clone https://github.com/IgnacioMonge/z80-skills.git ~/plugins/z80-skills
   cd ~/plugins/z80-skills
   ```

2. 按宿主注册（详细步骤见[安装](#安装)）：

   | 宿主 | 命令 |
   |---|---|
   | Codex | 先执行 `python3 scripts/install_personal_marketplace.py`，再执行 `codex plugin add z80-skills@personal` |
   | Claude Code（Windows） | `pwsh -File .\scripts\install-for-claude.ps1` |
   | Claude Code（macOS 或 Linux） | `sh scripts/install-for-claude.sh` |
   | Grok Build | `pwsh -File .\scripts\install-for-grok.ps1` |
   | Gemini / Antigravity | `pwsh -File .\scripts\install-for-gemini.ps1` |

3. 打开一个**新**任务或会话。技能目录仅在会话启动时加载，已开启的会话不会
   自动刷新。

4. 检查版本并测试一次 Z80 请求：

   ```text
   route-z80 version
   ```

   ```text
   使用 route-z80 为该请求选择专家：128K 构建在 ISR 返回后崩溃。
   ```

## 安装

### 环境要求

- 受支持宿主之一：Codex、Claude Code、Gemini / Antigravity 或 Grok Build。
- Git，用于克隆和更新仓库。
- Python 3.9+ 用于内置脚本（`optimize-z80` 解析 TOML 策略需 3.11+；BridgeZX
  传输需 3.10+；`shrink-agent` 需 3.11+）。Windows 下请用 `python` 或 `py`
  替代 `python3`。
- Windows 下运行 Claude Code、Grok Build 与 Gemini / Antigravity 安装脚本需
  PowerShell（`pwsh`）。
- 仅当工程或实测需要时才需 `z88dk`、`SDCC`、`sjasmplus` 或 `z88dk-ticks`。
  本仓库不含编译器、模拟器或性能分析器。

### Codex

```sh
cd ~/plugins/z80-skills
python3 scripts/install_personal_marketplace.py
codex plugin add z80-skills@personal
```

`install_personal_marketplace.py` 创建或更新
`~/.agents/plugins/marketplace.json`，将 `z80-skills` 指向当前检出目录并保留
其余条目；随后 Codex 安装包含全部 11 个 skill 的插件。

仅 `route-z80` 与 `workflow` 支持隐式触发。其余 9 位专家通过 `$send-bridgezx`、
`$develop-z80`、`$document-z80`、`$port-spectranext`、`$debug-z80`、
`$audit-z80`、`$organize-z80`、`$shrink-z80` 和 `$optimize-z80` 显式调用。
路由完成后 `route-z80` 只加载所选专家，控制上下文体积。

切勿在 `~/.agents/skills/<name>` 或 `~/.codex/skills/<name>` 保留重复副本或
链接，否则会遮蔽插件并丢失 `scripts/run_in_worktree.py` 等包级脚本。请勿手改
`~/.codex/plugins/cache`。

### Claude Code

```powershell
pwsh -File .\scripts\install-for-claude.ps1
```

```sh
sh scripts/install-for-claude.sh
```

安装脚本将全部 11 个 skill 链接至 `~/.claude/skills/<name>`，同时链接
`~/.claude/scripts` 与 `~/.claude/tools`，确保 `../../scripts/...` 与
`../../tools/...` 正常解析。脚本具备幂等性：自动替换失效链接，遇到真实目录时
仅提示而不删除。

Claude Code 可自行加载全部 11 个技能，也可通过 `/develop-z80`、`/optimize-z80`
等直接调用。

### Grok Build

```powershell
pwsh -File .\scripts\install-for-grok.ps1
```

将 `<repo>/skills` 添加至 `~/.grok/config.toml` 的 `[skills].paths`，使 Grok
Build 直接读取仓库目录树，并清理 `~/.grok/skills` 与 `~/.claude/skills` 中
的旧副本，不触及无关个人技能。

若同一台机器同时使用 Claude Code，请加 `-SkipClaudeCleanup`：

```powershell
pwsh -File .\scripts\install-for-grok.ps1 -SkipClaudeCleanup
```

### Gemini / Antigravity

```powershell
pwsh -File .\scripts\install-for-gemini.ps1
```

将本仓库注册到 `~/.gemini/config/plugins.json`（保留原有 `entries` 与
`inherits`），使 Antigravity 直接实时加载全部 11 个 skill 而无需复制文件。由于
Antigravity Language Server 在 Windows 下会跳过 `~/.gemini/config/plugins` 中的
目录 junction，安装脚本会自动解绑旧 junction（传入 `-ReplaceCopy` 也可清理旧
静态副本）。仓库自带 `gemini-extension.json`，且 `workflow` 将多智能体角色
映射至 `invoke_subagent`（详见
[roles](skills/workflow/references/roles.md#host-adapters)）。

### 更新

```sh
cd ~/plugins/z80-skills
git pull --ff-only
```

Claude Code、Grok Build 与 Gemini / Antigravity 会直接读取更新后的目录。Codex
使用版本化缓存副本，拉取新版本后请重新执行：

```sh
python3 scripts/install_personal_marketplace.py
codex plugin add z80-skills@personal
```

更新后请在每个宿主中重新打开新任务或新会话以加载最新元数据。

## 如何选择 Skill

| Skill | 适用场景 | 产出 |
|---|---|---|
| [workflow](skills/workflow/SKILL.md) | 任何工程任务（不限于 Z80），让投入与委派匹配真实风险。 | Light/Medium 直行，或扁平受控的 Heavy 多智能体协同。 |
| [route-z80](skills/route-z80/SKILL.md) | 所有自然语言 Z80 请求（即使意图明显；仅显式点名专家时跳过）。 | 1 位选定专家，或将常规有界修改转给 `workflow`。 |
| [send-bridgezx](skills/send-bridgezx/SKILL.md) | 通过 BridgeZX 向 ZX 或 Next 发送指定文件/目录。 | 先核对 Wi-Fi MAC 或上次已知 IP，再执行受保护传输。 |
| [develop-z80](skills/develop-z80/SKILL.md) | 明确的新产品立项或现有 SDD 档案推进（非日常修补）。 | 概念简报、规格、计划、任务列表、实现与逐条验收证据。 |
| [document-z80](skills/document-z80/SKILL.md) | 新建、重构、审校或同步多语言公共仓库文档。 | 事实可核验的 README 与结构对齐的多语种文档体系。 |
| [port-spectranext](skills/port-spectranext/SKILL.md) | 将现有 ZX 程序移植至 Spectranext 卡带（非 Spectrum Next）。 | 规范入口检查、消费端边界控制、产物门禁与真机交接。 |
| [debug-z80](skills/debug-z80/SKILL.md) | 出现未知原因、证据冲突或回归的实测故障。 | 可证伪的因果解释，并按需提供最小修复补丁。 |
| [audit-z80](skills/audit-z80/SKILL.md) | 预防性正确性审计、变更风险评估（`diff`）或代码工艺评审（`craft` / `craft diff`）。 | 按严重度排序的只读问题清单，或带实测节省量与裁决的工艺报告。 |
| [organize-z80](skills/organize-z80/SKILL.md) | 梳理或迁移模块归属、依赖、内存布局、bank 或 overlay。 | 适度结构图、方案、可逆迁移切片或明确保持现状结论。 |
| [shrink-z80](skills/shrink-z80/SKILL.md) | 必须缩减存储、链接体量、常驻 RAM、BSS/栈、bank 或 overlay 体积。 | 按安全性与证据分级排序的净节省字节数，含 ASM 子程序抽提候选。 |
| [optimize-z80](skills/optimize-z80/SKILL.md) | 在体积、速度、RAM、渲染与延迟间权衡（含 ZX Spectrum Next / Z80N）。 | 最多三项按收益、风险、回滚与验证排列的实验方案。 |

### 套件工具命令（`version` / `changelog`）

`route-z80`、`shrink-z80`、`optimize-z80` 与 `audit-z80` 均支持由
`scripts/bundle_info.py` 提供的 `version` 和 `changelog` 模式。运行
`route-z80 version` 或 `route-z80 changelog` 可直接查看当前版本（`0.11.1`）、
git 提交状态及 [`CHANGELOG.md`](CHANGELOG.md) 最新条目，不加载任何专家手册。

## 使用示例

请写明目标产物、优化指标与已有构建文件。在文本中直接点名 skill，或在 Codex
中使用 `$name`，在 Claude Code 中使用 `/name`。

### 查看版本与更新日志

```text
route-z80 version
```

```text
route-z80 changelog
```

在仓库根目录终端直接调用：

```sh
python3 scripts/bundle_info.py --version
python3 scripts/bundle_info.py --changelog --limit 10
```

### 自适应工作流

```text
以 auto 模式使用 workflow，在保持仓库现有契约的前提下用最小充分级别完成修改。
```

### Z80 领域路由

```text
使用 route-z80 为该 Z80 仓库请求选择唯一合适的专家；若无需 Z80 证据契约，
改用普通 workflow。
```

### BridgeZX 传输

```text
使用 send-bridgezx 通过最近已知的 BridgeZX IP 将 build/game.nex 发送到我的
Spectrum Next 的 GAMES/DEMO 目录。
```

### 仓库文档

```text
使用 document-z80 将 README 重构为主入口页，核实每条构建命令与硬件说明，并
保持所有受支持语言结构一致。
```

### 规格驱动开发

```text
使用 develop-z80 将这个 ZX Spectrum Next 游戏构想从立项推进到已验证实现；
仅在缺少关键产品决策时再提问。
```

### Spectranext 卡带移植

```text
使用 port-spectranext 继续将该 ZX 程序移植到 Spectranext 卡带；从规范准入
检查开始，严格维持消费端接口边界。
```

### 根因调试

```text
使用 debug-z80 定位为何 128K 构建从 ISR 返回后崩溃。未通过鉴别性检查锁定
根因前禁止改代码。
```

### 审计

```text
以 auto 模式使用 audit-z80 审查该 ASM/C 混合项目（重点检查 ABI、ISR 与内存），
并在结束时执行 craft 工艺审查。
```

```text
以 diff 模式对比 main 运行 audit-z80，检查此次 C/ASM 修改是否破坏被调用方
保留寄存器、共享状态或内存映射。
```

```text
对 src/overlay 和 asm/overlay 运行 audit-z80 craft 模式：量化冗余开销，给出
专家级 Z80/SDCC 替代写法与明确裁决。
```

### 结构整理

```text
以 design 模式运行 organize-z80 测绘模块归属与 bank 布局，只提出理由最充分的
最小边界调整方案。
```

```text
仅对本次已批准步骤以 apply 模式运行 organize-z80，保持符号作用域、内存图、
ABI 与回滚点完整。
```

### 体积精简

```text
以 scan 模式运行 shrink-z80，在不改变行为前提下至少回收 512 字节 CODE/DATA，
严格区分精确字节与估算值。
```

```text
以 compress 模式运行 shrink-z80，对比 ZX0/Salvador、TramaZX、ZX1、ZX2、
Exomizer 3 与 UPKR 在这些资源上的净节省与解压峰值 RAM。
```

[TramaZX](tools/tramazx/README.md) 在 PC 上压缩，用 Z80 汇编代码解压。
指南说明何时保留 ZX0、改用 Compact 或使用共享字典。
如需缩小共享字典，请降低字节数上限并尝试 `--train-best`。
对于最终素材，可尝试耗时更长的 `--train-max` 搜索，并通过 `--dict` 复用之前的字典。

### 多目标优化

```text
以 Triage 模式运行 optimize-z80 识别瓶颈（若面向 ZX Spectrum Next 则覆盖 Z80N
指令路径），返回排序后的前三项实验建议。
```

```text
以 Measurement 模式运行 optimize-z80，在可销毁 worktree 中采集干净基线，不
改动主工作树。
```

## 工作原理

### 本地证据高于经验传闻

- 仅当前源码及匹配同一修订版的新鲜构建产物才能确认结论或节省量。
- `.map`、`.sym`、`.lst`、编译器生成的 ASM 与二进制文件必须对应相同版本、
  编译标志与目标平台。
- 扫描器、外部检索与子智能体只提出候选方案，不直接作为最终证明。
- 过期产物会显式拉低可信度标签（`NEEDS BUILD`、`SPECULATIVE`）。
- 多目标工程中，仅当所有配置目标都满足各自上限（`resident_ceiling`、
  `stack_gap_floor`）时才允许晋升。

### 自动发现与通俗确认机制

不熟悉 Z80 汇编细节的用户也不会因不知命令行参数而错过关键收益：

1. **Preflight 自动触发：** `shrink-z80`（`preflight_scan.py` 输出
   `[auto_triggers]`）与 `optimize-z80`（`preflight.py` 输出
   `recommended_references`）自动识别 z88dk CRT/clib pragma、SDCC 体积标志、
   Z80N Next 特性及可压缩资源。
2. **受阻自动加深：** 分析默认从安全路径（`SAFE`）出发；若达不到目标或无高价值
   发现，自动只读扩展至进阶参考（`size-playbook-extended.md`、
   `size-blackbook.md`、`asm-micro.md`、`demoscene-math.md`、
   `generated-rendering.md`）。
3. **通俗语言确认（Opt-in）：** 绝不静默应用 `AGGRESSIVE`、`DANGEROUS`、
   `EXPERIMENTAL` 或带风险标签的技术（`undocumented`、`smc`、`sp_abuse`、
   `interrupt_windows`、`rom_dependency`），必先用通俗语言说明收益、风险及
   所需验证。

### 按需渐进加载

每个 `SKILL.md` 均保持精简调度器结构，仅加载硬性契约及当前问题相关的手册，避免
无用资料挤占上下文窗口。

### 确定性脚本工具

随附的 Python 分析工具（大多仅依赖标准库）可画像工程、解析 z88dk/SDCC 映射、
排序高收益优化家族与 ASM 重复序列外提候选（`winner_census.py`
`[outline_candidates]`）、检查 ABI 边界、核验产物新鲜度及查询套件版本
（`bundle_info.py`）。

### 自适应与多智能体执行

独立 `workflow` 技能负责统一执行调度：

| 级别 | 策略 |
|---|---|
| **Light** | 主线程直接完成边界清晰的小型任务。 |
| **Medium** | 主线程顺序推进单条多步骤任务流。 |
| **Heavy** | 主线程采用扁平拓扑协调多个相互独立的有界子智能体。 |

派发前，`workflow` 将工作面划分为 `primary-tree read-only`、
`disposable-worktree-only` 或 `authorized primary-tree mutation`。Heavy 委派
通过宿主实时 schema 将 `explorer`、`executor`、`verifier` 映射到
`standard`、`strong`、`max-standard` 档位（参见[宿主适配器](skills/workflow/references/roles.md#host-adapters)）。
另请参见[授权策略](skills/workflow/references/authorization.md)。

### 定向外部检索

仅当本地源码与产物存在实质性疑点时触发（编译器缺陷、未公开硬件细节、ABI/
固件边界或压缩算法考据）。检索只使用脱敏后的最小签名——绝不上传私有代码或项目
标识——且所有候选都必须在本地重新验证。

## 可选工具 shrink-agent

[`tools/shrink-agent`](tools/shrink-agent/README.zh-CN.md) 是面向 z88dk 工程的
无值守应用型配套工具。它在隔离的 git worktree 分支中，通过所配置的 LLM 提供商
（`anthropic`、`openai` 或 `openai-compatible` 接口）逐个函数提出精简改动，
重新编译全部目标，检验总体积缩减与测试通过，可选运行 `z88dk-ticks` 确定性向量
等价检验（`[[verify.ticks]]`），并在独立模型审查通过后为每个函数生成单独的可回滚
提交。

需 Python 3.11+、独立安装配置（Anthropic 可运行 `python3 tools/shrink-agent/install.py`，
或配置 OpenAI 兼容节点），并受 `--max-usd`（默认 `$2`）上限保护。执行
`/shrink-z80 agent` 时会先运行统计普查并请求确认后再启动。

## 推荐构建产物

| 产物类型 | 作用 |
|---|---|
| `.asm`、`.s`、`.c`、`.h` | 当前语义、ABI 边界、代码惯用法与可达性。 |
| `.map`、`.sym` | 段分布、内存 bank、库依赖拉取、符号位置与栈余量。 |
| `.lst` 或编译器生成的 ASM | SDCC/sccz80 真实代码生成及窥孔优化代价。 |
| 二进制、`.tap`、`.nex`、资源文件 | 精确字节占用、可压缩性及体积差值实证。 |
| 构建脚本与编译标志 | 可复现性以及生效中的工具链/目标开关。 |
| 目标预算与策略文件 | 各目标内存上限、禁用技法清单与排序权重。 |

## 安全性与限制

- 默认分析均为只读；构建与实验在临时 git worktree 中隔离运行。
- `workflow` 绝不放宽领域技能或项目策略声明的权限边界。
- `develop-z80`、`organize-z80`、`debug-z80`、`document-z80` 与
  `port-spectranext` 仅在各自明确门禁下才可写入主树。
- `send-bridgezx` 绝不自动重发状态不明的传输，并在发送前核对设备 Wi-Fi MAC。
- 本地分析工具离线运行（显式触发外部搜索或 `shrink-agent` API 调用除外）。
- 本套件不是编译器、逐周期硬件分析器或形式化验证器；自修改代码（SMC）、`SP`
  栈指针技巧、`DI`/`EI` 中断窗口及未公开操作码必须带风险标签并在目标机验证。

## 仓库结构

- `skills/<name>/`：`SKILL.md`、宿主元数据、参考文档及分析脚本。
- `scripts/`：宿主安装器、`bundle_info.py`、`run_in_worktree.py`、
  `validate_skills.py`、`run_behavior_evals.py` 及测试套件。
- `tools/shrink-agent/`：可选的多提供商自动体积精简工具与 `verify_ticks.py`。
- `evals/`：路由、证据与策略评测数据集及夹具；结果写入被 git 忽略的 `evals/results/`。
- `agent_docs/`：受 [AGENTS.md](AGENTS.md) 约束的选择性项目上下文。
- `.codex-plugin/plugin.json`、`plugin.json`、`gemini-extension.json`：版本均对齐
  为 `0.11.1` 的宿主清单文件。

详见[仓库结构图](agent_docs/project_structure.md)与 [CHANGELOG.md](CHANGELOG.md)。

## 开发与验证

安装校验器与测试依赖：

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r scripts/requirements-validation.txt pytest
```

在 Windows PowerShell 中使用 `.venv\Scripts\Activate.ps1` 激活，并将 `python3`
替换为 `python`。

在仓库根目录运行完整本地校验：

```sh
python3 scripts/validate_skills.py
python3 -m pytest -q
python3 skills/audit-z80/scripts/smoke_test.py
python3 skills/shrink-z80/tests/run_smoke.py
python3 scripts/bundle_info.py --version
```

`validate_skills.py` 检查全部 11 个 skill 且不修改文件。`pytest` 覆盖
`scripts/`、`optimize-z80`、`send-bridgezx`、`shrink-agent`、多语言文档校验
（`scripts/test_docs_parity.py`）与 `bundle_info.py`。

### 行为评测（仅限 Codex）

行为评测通过隔离的只读 Codex CLI 会话单独执行：

```sh
python3 scripts/run_behavior_evals.py --dry-run
python3 scripts/run_behavior_evals.py --check-installed
python3 scripts/run_behavior_evals.py --suite evals/routing.jsonl
python3 scripts/run_behavior_evals.py --suite evals/evidence.jsonl
python3 scripts/run_behavior_evals.py --suite evals/policy.jsonl --dry-run
```

真实评测要求已安装的 Codex 插件版本及文件哈希与 `.codex-plugin/plugin.json`
一致。参见[策略评测说明](evals/POLICY.md)。`evals/baseline.json` 仅保留历史基线记录。

运行器会在任意 marketplace 中自动识别已启用的 `z80-skills` 安装。若启用了多个，
请用 `--plugin z80-skills@marketplace-name` 指定其一。

## 许可证

本项目基于 [MIT 许可证](LICENSE) 开源。

Copyright © 2026 M. Ignacio Monge García.
