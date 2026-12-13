# shrink-agent

**语言:** [English](README.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Русский](README.ru.md) · **中文** · [日本語](README.ja.md)

[← 返回 Z80 Skills 主 README](../../README.zh-CN.md)

面向 z88dk 工程的无值守、证据门控二进制体积精简工具，由可配置 LLM 提供商
（Anthropic 或 OpenAI 兼容接口）驱动。它是只读技能 `shrink-z80` 的自动化
执行配套：技能负责发现与排序节省点，本工具则按函数逐一尝试修改，只保留通过
所有门禁的更改。

## 运行流程

1. 基于新建分支 `shrink/auto-<timestamp>` 创建可销毁 Git worktree，绝不改动主
   工作区。
2. 构建所有配置目标并记录各自的链接体量（来自 map 的 `size_symbol - origin`，
   或 overlay/bank 文件大小）。
3. 从首个目标的 map（`code_compiler` 与 `code_user`，如配置也含 overlay
   `.map`）按体量降序排列可编辑函数。
4. 最多处理 `--iterations` 个函数（默认 `5`；每次生成请求前检查
   `--max-usd`，默认 `2`）：
   - 将函数源码、反汇编代码（若目标配置了 `binary` 则调用 `z88dk-dis`）、项目
     约束与 `shrink-z80` / `optimize-z80` 指南发送给提议模型
     （`proposer_model`，Anthropic 或 OpenAI 兼容），返回精确搜索替换补丁或
     放弃。
   - 应用补丁并重新编译**全部**目标。
   - 按顺序校验门禁：全部目标编译通过；总字节数下降且无任何目标膨胀；配置
     的 `tests` 全部通过；若启用 `[[verify.ticks]]`，在 `z88dk-ticks` 中比对
     基线与候选测试向量完全一致；独立复核模型（`reviewer_model`）判定为
     `EQUIVALENT`。
   - 通过：为该函数单独提交一次 commit，记录各目标字节变化与 `HW PENDING`。
     失败：重置 worktree 并将失败反馈回传提议模型，最多重试 `max_rounds` 轮。
5. 结束后清理 worktree。分支保留已采纳提交（若为空则删除），不自动推送或合并。

模型复核仅属启发式过滤，不构成形式化等价证明。逐函数独立提交便于真机出现回归
时快速定位与回滚。

编辑在写入前解析真实目标路径。指向 worktree 之外的链接、指向不可编辑文件的
别名以及存在多个硬链接的文件都会被拒绝，整批编辑均不应用。

预算基于配置的价格。每次提议、复核、修复或提醒前，按最高适用输入单价预留输入
估算值外加 10% 与 1024 token 的余量，并预留最大输出费用。Anthropic 请求使用
提供商的 token 计数；OpenAI 兼容请求以序列化请求的 UTF-8 字节数作为上限。若
剩余预算不足以覆盖预留，运行停止并丢弃待定候选。生成请求不会自动重试；API
响应不确定时运行停止。token 计数与配置价格均为估算，因此这不是提供商强制执行
的计费上限。请保持价格最新，需要严格上限时使用提供商的支出控制。参见
[token counting](https://platform.claude.com/docs/en/build-with-claude/token-counting)。

## 环境配置

### Anthropic（默认 `agent.provider = "anthropic"`）

- 运行 `python3 tools/shrink-agent/install.py`（工具虚拟环境需 Python 3.11+，
  可用 `--python 路径` 指定）。脚本会创建 `~/.z80-skills/venv`，提示输入
  `ANTHROPIC_API_KEY`（及可选 `ANTHROPIC_WORKSPACE_ID`），将凭证写入仓库外的
  `~/.z80-skills/.env` 并联网校验密钥。

  ```text
  ANTHROPIC_API_KEY=sk-ant-...
  ANTHROPIC_WORKSPACE_ID=wrkspc_...   # 可选
  ```

### OpenAI 兼容提供商（`"openai"` / `"openai-compatible"`）

在项目 TOML 中配置 `[agent]`，即可仅依靠 Python 标准库接入 OpenAI、Gemini
OpenAI 兼容接口、DeepSeek、Grok 或本地 Ollama / LM Studio（`agent.base_url`、
`agent.api_key_env`）：

```toml
[agent]
provider = "openai-compatible"
base_url = "https://api.openai.com/v1"
api_key_env = "OPENAI_API_KEY"
proposer_model = "gpt-5"
reviewer_model = "gpt-5"
```

在 `~/.z80-skills/.env` 中保存对应环境变量（如 `OPENAI_API_KEY=...`）。指向
`localhost` 的本地端点无需提供 API 密钥即可运行。

- 确保 `z88dk`（`zcc`、`z88dk-z80asm`、`z88dk-dis`）与项目构建工具位于
  `PATH`（如启用 `[[verify.ticks]]`，还需安装 `sjasmplus` 与 `z88dk-ticks`）。

## 使用方法

在任意受支持宿主中进入 z88dk 工程并调用 `shrink-z80 agent`（会先运行
`winner_census.py` 列出结构性高收益项并询问确认）。命令行手动执行示例：

```powershell
$py = "$HOME/.z80-skills/venv/Scripts/python.exe"   # macOS/Linux: ~/.z80-skills/venv/bin/python
cd C:\dev\z80-skills\tools\shrink-agent

# 计算基线体积与候选清单；不发起 API 请求，不保留分支。
& $py shrink_agent.py --config examples/bitstream.toml --dry-run

# 默认配置运行：最多 5 个函数，费用上限 $2。
& $py shrink_agent.py --config examples/bitstream.toml

# 更大规模运行。
& $py shrink_agent.py --config examples/bitstream.toml --iterations 20 --max-usd 5

# 仅针对指定函数。
& $py shrink_agent.py --config examples/bitstream.toml --routine format_size --routine u32_to_dec
```

每次运行会在 `~/.z80-skills/shrink-runs/<project>-<timestamp>/` 生成日志：

- `shrink.log`：每个函数占一行（结果、字节差、费用与累计统计）。
- `events.jsonl`：完整的提议、审查及各门禁详细输出。

可能结果：`ACCEPT`、`DECLINE`、`BADEDIT`、`NOBUILD`、`NOGAIN`、`TESTFAIL`、
`TICKS-DIFF`、`REVIEW-DIFFERENT`、`REVIEW-UNSURE`、`SKIP`、`ERROR`。

结束后查看已采纳提交，并在真机测试通过后再考虑合并：

```powershell
git -C C:\dev\BitStream log --stat main..shrink/auto-<timestamp>
```

### 通过编程智能体监控运行

可让智能体在后台启动 `shrink-agent` 并定期仅查看 `shrink.log`，避免冗长日志
刷屏。工具达到预算上限、连续失败阈值 `max_consecutive_failures` 或无候选函数时
会自动退出；若因环境问题反复出现 `NOBUILD`，可提前手动终止。

## 配置项

参考 [`examples/template.toml`](examples/template.toml) 与
[`examples/bitstream.toml`](examples/bitstream.toml)。核心字段说明：

| 字段 | 含义 |
|---|---|
| `project.root` | 只读主工作区路径（默认取配置文件所在目录）。 |
| `project.editable` | 允许提议模型修改的文件 glob；请排除强时序驱动源码。 |
| `project.python` | 当构建依赖虚拟环境外的包时，用于替换 `{python}` 的解释器路径。 |
| `project.rules`、`project.toolchain` | 提供给提议与审查模型的约束及工具链信息。 |
| `project.path_map` | 将 map 中生成副本路径前缀映射回可编辑源文件（如 `{ "build/generated/" = "" }`）。 |
| `project.tests` | 体积减少后、模型审查前运行的额外测试命令（支持 `{python}` 展开）。 |
| `[[targets]]` | 需度量的目标（`build`、`map`、`size_symbol`、`origin`、可选 `binary`）。空 `build` 复用上一目标构建；`files = "build/*.OVL"` 逐一守护 overlay/bank，配 `maps` 后亦可优化其内部函数。 |
| `agent.provider` | `"anthropic"`（默认）、`"openai"` 或 `"openai-compatible"`。 |
| `agent.base_url` | OpenAI 兼容接口地址（例如 `http://localhost:11434/v1`）。 |
| `agent.api_key_env` | 从 `--env` 读取的密钥环境变量名（默认 `ANTHROPIC_API_KEY` 或 `OPENAI_API_KEY`；localhost 可省略）。 |
| `agent.*_model` | 提议与审查模型 ID；费率可通过 `[prices]` 覆盖。 |
| `[[verify.ticks]]` | 可选的纯 ASM 叶函数确定性向量校验，借助 `sjasmplus` + `z88dk-ticks` 对比前后运行（`routine`、`vectors`、`check_regs`、`flag_mask`、`max_cycles`、`harness_org`）。 |
| `agent.max_rounds` | 每个函数的“提议 + 修复”最大轮数。 |
| `agent.max_attempts_per_routine` | 单次运行中同一函数的最大重试次数。 |

## 限制

- 函数边界来自链接器 map（截至下一符号前的内联数据与局部标签均计入该函数）；
  在非 sccz80 工具链上请先检查 `--dry-run` 输出。
- 超过 400 行的函数会被自动跳过。
- `[[verify.ticks]]` 适用于自包含的纯 ASM 叶函数；模型审查不能证明硬件等价性。
- 多目标按顺序依次构建，整体耗时主要取决于项目自身编译时间。

## 测试

```powershell
& $py -m pytest -q tools/shrink-agent
```

测试集采用模拟工程与脚本化伪代理，以及在缺少对应工具时自动跳过的真实汇编/
仿真检查。
