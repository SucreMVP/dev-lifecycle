# Dev Lifecycle

[![CI](https://github.com/SucreMVP/dev-lifecycle/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/SucreMVP/dev-lifecycle/actions/workflows/test.yml) · [1.1.0](https://github.com/SucreMVP/dev-lifecycle/releases/tag/1.1.0) · [MIT License](LICENSE)

A portable Git workflow for AI coding agents. Reuse one checkout, coordinate writers, review CI before merging, and audit branches and free disk percentages. Requires Python 3.10+ and Git 2.31+. No third-party Python packages.

一套给 AI 编程助手用的 Git 开发协作规则和本机工具。每个项目保留一个常驻工作目录，日常改动在同一目录开短分支，合入后回到开发基线。它能检查工作树、分支、stash 和磁盘余量，也能让协作中的智能体登记写入者。

**默认只预览。** 安装只复制四个技能文件，不改业务仓库、GitHub 设置、全局 Git 配置或定时任务。巡检不联网、不删文件。需要 Git 和 Python 3.10+，没有额外 Python 依赖。请只在信任的仓库运行脚本。

## 给 GPT、Codex 和其他智能体

把以下内容和本仓库的链接或本地路径一起交给智能体即可。

> 请阅读 https://github.com/SucreMVP/dev-lifecycle/blob/1.1.0/README.md ，按 1.1.0 版本操作。先检查运行环境、安装目标和源码，再为我安装到当前用户的技能目录。校验安装，在我指定的开发仓库做一次只读巡检。保留已有配置，不替我合并、推送或删除任何内容。返回来源提交、安装路径、校验结果、分区剩余百分比和待处理项。如果你无法访问我的电脑，请给出适合我系统的命令，不要宣称已经安装。

**Agent instructions in English.** Use a trusted local checkout of tag `1.1.0` or the pinned clone command below. The checkout will be in detached HEAD mode for installation. No branch or commit is needed. Inspect the source and prerequisites. Use the same Python interpreter and destination for preview, install and verification. If authorized, run the commands below. Audit only trusted checkouts named by the user. Report the source revision, destination, verification state, free percentages and findings. Do not overwrite files, enable schedules, change Git settings, merge, publish or delete as part of setup. Without local access, provide commands and state what remains unverified.

### 1. 获取源码并确认环境

已在项目根目录时，跳过克隆和切换目录。否则使用下面固定到 1.1.0 的命令，选择一个尚不存在的目标目录。使用已审阅的提交，记录完整 SHA。如果使用 ZIP 或无 Git 元数据的本地副本，跳过 Git 克隆和提交查询，记录已知来源、版本和预览返回的四个文件摘要。无法核实时将提交标为未知。

```sh
git clone --branch 1.1.0 --depth 1 https://github.com/SucreMVP/dev-lifecycle.git dev-lifecycle
cd dev-lifecycle
git rev-parse HEAD
git --version
python --version
```

按标签克隆后 Git 提示 detached HEAD 属于预期行为。安装无需创建分支。在 [发布页](https://github.com/SucreMVP/dev-lifecycle/releases/tag/1.1.0) 核对来源提交和技能文件摘要。

下文统一写 `python`。Windows 也可用 `py -3`，macOS 和 Linux 可用 `python3`。要求 Git 2.31+。安装前审阅 [install.py](install.py) 和 [技能目录](skills/dev-lifecycle/)，确认没有重名技能。无需管理员权限。不要通过远程管道直接执行脚本。

### 2. 安装并校验

默认目标为用户目录下的 `.agents/skills/dev-lifecycle`。在工具仓库根目录执行。第一条只预览，确认路径和四个文件的 SHA-256 后再进行已授权的安装。

```sh
python -B install.py
python -B install.py --apply
python -B install.py --verify
```

首次安装期望依次返回 `preview`、`installed`、`verified`。相同内容再次执行会返回 `verified`。校验比较已安装副本与本地源码，来源可信度仍需单独确认。遇到已有文件差异、额外内容或链接冲突时停止，保留原目录。

- **Codex** 内置技能发现支持用户级和项目级目录。新开会话后尝试 `$dev-lifecycle`。若列表未刷新，重启客户端再查。参考 [Codex 技能文档](https://developers.openai.com/codex/skills/)。
- **指定目录** 时，在三条命令后都加 `--skills-dir "<skills-parent>"`，传入可信的父目录。程序会追加 `dev-lifecycle`。只希望项目生效时可选该项目的 `.agents/skills`，这会在项目内新增文件。只安装一份。
- **其他智能体** 若支持 `SKILL.md`，选择其约定的技能父目录。否则可直接让它阅读 [SKILL.md](skills/dev-lifecycle/SKILL.md) 并运行脚本。支持项目指令的工具还可经授权把 [协作模板](AGENTS.template.md) 中适用的条目合并到现有项目约定。保留原规则，参阅 [AGENTS.md 指南](https://developers.openai.com/codex/guides/agents-md/)。
- **纯聊天窗口** 只能指导操作。文件校验通过和客户端实际发现技能是两项独立验收。

### 3. 运行第一次只读巡检

把 `<repo>` 替换为可信 Git 工作目录的绝对路径。未指定业务项目时，若本工具来自独立 Git 克隆，可使用 `.`。ZIP 解压目录没有 Git 元数据时，请指定另一个可信 Git 仓库。自定义安装路径时用上一步返回的 `path` 替换技能目录。PowerShell 示例

```powershell
python -B "$HOME/.agents/skills/dev-lifecycle/scripts/audit.py" --repo "<repo>"
```

macOS 和 Linux 示例

```sh
python3 -B "$HOME/.agents/skills/dev-lifecycle/scripts/audit.py" --repo "<repo>"
```

安装后可在一个新会话中说「用 `$dev-lifecycle` 只读检查当前仓库，告诉我当前分支、额外工作树、stash 和分区剩余百分比」。核对实际脚本路径和 JSON 输出。若客户端无法发现技能，先用安装路径直接读取 `SKILL.md`。

| 选项 | 行为 |
| --- | --- |
| `--repo <path>` | 可重复指定。默认检查当前目录。默认开发基线取本地缓存的 origin/HEAD，缺失时用 main，可用 `--base <name>` 指定 |
| `--disk <directory>` | 追加已存在的目录，可重复。默认检查用户主目录和工作树所在文件系统，按设备去重。可补充 Docker 数据或缓存所在分区 |
| `--warn 20 --critical 10` | 剩余比例低于 20% 提醒，低于 10% 紧急。恰好 20% 正常，恰好 10% 提醒。按原始比例判断，显示保留至多三位小数 |
| `--stash-days 3` | 按 stash 提交时间估算，满三天提醒复核。年龄不决定是否删除 |
| `--strict` | 有待复核项或空间告警时返回 1。正常返回 0，参数错误或检查失败返回 2 |

剩余比例按当前用户可用字节除以文件系统总字节计算。仅检查所选文件系统，虚拟磁盘内部、Docker 缓存可回收量和宿主机余量需分别评估。自定义示例为 `--warn 25 --critical 12`。参数仅对本次执行生效，长期偏好可写入本机任务配置。

`remote_checked: false` 表示只看本地缓存。空仓库尚无首次提交时会出现 `no_initial_commit`，此时分支列表可能为空。找不到主线或远端缓存时会出现 `base_comparison_unavailable`。这些状态会让严格模式返回 1，无需为了消除提醒创建提交或添加远端。工作树 `clean` 不含被忽略文件的审查。即使没有告警，也没有证明远端同步、PR 已合入、CI 通过或可以清理。JSON 含本机路径、分支名和提交号，对外分享前请脱敏。

## 选择分支模式

1.1.0 保留 1.0.0 的单分支行为和原有输出字段。双长期分支适合需要先集成验收、再单独决定稳定版本的项目。在可信仓库根目录提交以下 `.dev-lifecycle.json`，并将 [协作模板](AGENTS.template.md) 的可选段落调整为本仓约定。配置只声明角色，不授予写入权限。

```json
{
  "integration": "dev",
  "stable": "main"
}
```

也可临时运行 `python -B scripts/audit.py --repo "<repo>" --base dev --stable main`（在已安装技能目录下）。配置来自每个工作目录内的普通 UTF-8 文件，两个键必须完整、不可重复，分支名必须互异。命令行与文件冲突时停止。未配置且没有指定稳定分支时，沿用单分支模式。旧分支中缺少配置时，先核实最新开发基线和授权；不得据此扩大权限。

- `base` 指日常集成分支。保留原有 `ahead` 和 `behind`。`comparisons` 分别列出本地分支与 origin 缓存间的差距。只检出 dev 时允许本地没有 main，但必须有稳定分支的远端缓存。
- `cached_gap` 记录两端的缓存 SHA、仅在集成分支历史中可达的提交数 `integration_only`、最早待合入提交的年龄 `oldest_pending_days` 和待回同步的提交数 `stable_only`。年龄按提交时间估算，无待合入内容时为 null。比较按 Git 可达关系计算，不判断补丁等价性或上线状态。浅克隆、历史不相连或缓存缺失时不推断差异。
- 集成分支领先属于正常状态。稳定分支有独有提交、仅有的工作目录停留在稳定分支或者缓存不同步时提示复核。另行只读核对远端、PR、CI、冲突与迁移风险，列出待合入功能、验收状态、依赖及最近联调证据。只读巡检不触发同步、合并或删除。
- 日常任务只向 dev 提 PR，完成后回到 dev。两条长期分支都不得清理。只有用户对指定仓库和本批内容明确授权时才向 main 发起 PR。锁定两端提交与范围，排除未授权内容，候选变化重新验证，范围变化重新授权。完整回归与 CI 通过后整批采用保留历史的合并提交，复验 main 并及时将稳定修复同步回 dev。正式发布和部署单独决定。
- 迁移时同步更新仓库授权、CI 的 PR 与推送触发条件、默认分支策略、保护规则和备份。检查平台是否自动删除 PR 来源分支。旧工作目录可能仍带旧授权，采用新约定前先核对已批准的策略。

## 日常开发和收尾

| 阶段 | 智能体应做什么 | 何时暂停 |
| --- | --- | --- |
| 开工 | 确认唯一写入者，优先复用当前任务分支，在常驻目录从最新开发基线开短分支。说明 localhost 当前运行版本 | 工作区有未知改动、主线分叉或已有写入者 |
| 开发 | 复用热更新环境。高风险迁移或确需并行时才增加隔离工作树，记录负责人、用途和退出条件 | 额外环境可能接触真实数据或占用原服务端口 |
| 合入 | 只提交本批文件和验证记录。用 PR 检查准确提交、评审、兼容性和 CI。跨仓先兼容提供方，再接入调用方 | 缺少授权、当前候选未验、检查失败或主线变化使结论失效 |
| 收尾 | 核对落地结果，常驻目录只做快进，复验运行版本与热更新。只清理授权且确认已合入的任务分支和临时资源 | squash 后改动未核实、分支有新提交、工作树有独有资料或归档未验证 |

详细流程见 [SKILL.md](skills/dev-lifecycle/SKILL.md)。这些约定依靠参与者执行。需要强制约束时，请由仓库管理者另行配置主线保护、必需检查与推送权限。生产部署、发布版本、删除真实数据及覆盖未知改动均需独立授权。

### 可选的写入登记

对采用这套约定的会话，在同一 Git 仓库共用的元数据目录中登记。只读检查不用登记。在安装返回的技能目录下执行，使用唯一且不含秘密的任务编号。

```sh
python -B scripts/writer.py claim --repo "<repo>" --owner task-123
python -B scripts/writer.py release --repo "<repo>" --token -
```

第一条在开始写入前执行，私下保留返回的 token。第二条仅在收尾或交接时执行，从标准输入提供 token。重复登记和错误 token 会被拒绝。此机制不能阻止未参与的编辑器或其他克隆修改代码，也不授予权限。进程中断时先核对 `git rev-parse --path-format=absolute --git-common-dir` 下的 `dev-lifecycle.writer` 与 `dev-lifecycle.writer.busy`，联系原负责人，确认无活动写入后人工处理。不可按时间抢占。

## 更新、回退与测试

- 先完成正在执行的任务并释放登记。保留旧版来源提交，检查本地差异。将已确认路径下的旧技能目录完整移到技能搜索路径以外，再安装新版本并校验。回退时移走新版、还原旧目录。卸载时移出搜索路径并重开会话，单独复核自己添加的项目指令。
- 在源码根目录执行 `python -B -m unittest discover -s tests -v`。测试在临时目录模拟安装、Git 改动、写入冲突及磁盘阈值，不需要 GitHub 凭据。
