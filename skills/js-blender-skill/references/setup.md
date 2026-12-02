# 环境接入与维护

## 目录

- [确定目标与权限](#确定目标与权限)
- [先检查已有环境](#先检查已有环境)
- [选择执行路径](#选择执行路径)
- [接入社区 MCP](#接入社区-mcp)
- [分层验收与故障恢复](#分层验收与故障恢复)
- [来源与核实范围](#来源与核实范围)

## 确定目标与权限

先确认正在操作的是用户指定设备和项目。云端执行器里的 Blender 不代表用户电脑已安装；此处的 `localhost` 也只代表当前进程所在机器。识别项目规则、已有 `.blend`、未保存 GUI 工作、同名 MCP 配置及组件来源，再决定接入方式。

沿用本次会话已给出的授权。用户要求接入环境时，在范围内连续完成检查、必要安装、配置和验收；用户只要求检查、制作技能包或阅读文件时，完成这些工作即可。仅在账号验证、无法推断的目标设备或超出既有授权的付费服务处交接，不重复索取已给出的许可。

## 先检查已有环境

使用宿主 Python 运行以下命令；将 `<技能目录>` 替换为实际绝对路径。诊断不启动 MCP、不下载组件、不配置账号。

```text
python <技能目录>/scripts/doctor.py --help
python <技能目录>/scripts/doctor.py --project <项目绝对路径>
```

需要验证 Blender Python 时，加 `--probe`；它启动独立的后台 Blender，读取版本和能力，不渲染作品，也不控制当前 GUI。要记录报告，加 `--output <新的报告路径>`；已有文件需先检查，再显式使用 `--overwrite`。

记录以下事实，并明确未知项：

| 对象 | 应记录的信息 |
| --- | --- |
| Blender | 可执行文件绝对路径、`--version`、实际启动返回码、GUI 或后台 |
| 宿主 Python | 可执行路径和版本；不要混同 Blender 内置 Python |
| MCP | 客户端实际启动命令、包版本或源码提交、插件版本、目标端口 |
| 项目 | 根目录、当前工程、可写输出路径、已有命名约定 |
| 渲染 | 可用引擎、明确探测出的设备、真实渲染结果；未检测的 GPU 标为未知 |

常见 Blender 路径仅作搜索入口：macOS 的 `Blender.app/Contents/MacOS/Blender`、Windows 的 `Blender Foundation/Blender <版本>/blender.exe`、Linux 的 `PATH` 或用户已有便携目录。让 `--blender` 指向实际找到的文件，不为匹配示例路径而重装。

本技能自带脚本先用 `--help` 核对。创建新项目可用 `init_project.py --project <新目录>`，它拒绝修改非空目录；已有项目继续沿用，不自动重建。项目状态、渲染和日志留在项目内，不写回安装的技能目录。

## 选择执行路径

| 任务 | 路径 |
| --- | --- |
| 修改用户正打开的场景、交互看视口 | 社区 MCP + Blender GUI |
| 运行完整建模脚本、批量渲染、可复现构建 | 独立 Blender CLI + 本技能脚本 |
| 仅阅读工程结构 | CLI 只读检查，或已连接 MCP 的场景查询 |
| MCP 尚未接通但本地 Blender 可用 | 先完成可做的 CLI 工作，明确交互能力未验收 |

社区版连接链路是 **客户端 → stdio MCP Server → TCP 插件 → Blender GUI**。默认 TCP 地址为 `localhost:9876`；这里没有 HTTP `/mcp` 路由。Scenario 的 HTTP 服务和 Blender Lab 官方实现是其他适配器，不能混用配置。

社区当前源码说明，插件依赖 GUI 主循环调度，在 `blender -b` 中不能把同一条 MCP 路径视为可执行。本技能的后台路线直接运行 `bpy` 脚本，不依赖该插件。需要视口时使用 GUI；不要把后台渲染图冒充视口截图。

## 接入社区 MCP

以 [ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender) 为上游。先复用已配置且兼容的实例；旧名 `blender-mcp` 的工作配置无需为了改名而重装。不要将仓库 `main` 的版本号自动当成已发布包。

新安装时，先核对目标版本的包元数据、README 和 CLI 帮助。`uvx` 可能下载包；把它当安装/运行行为，不当被动诊断。已有稳定版本优先绑定其绝对命令或准确包版本。下面是上游当前公开命令形式，**不是要求每次执行的清单**：

```text
uvx mcp-for-blender setup --dry-run
uvx mcp-for-blender setup
uvx mcp-for-blender addon-paths
uvx mcp-for-blender install-addon
```

`setup --dry-run` 预览配置改动；`setup` 会寻找客户端并安装/启用插件。只选择目标客户端，不默认加 `--yes` 扩展到本机所有客户端。已有全局组件可能被多个项目共用，升级前查清使用者并保存旧绑定与配置备份。

需要指定 Blender 版本时，当前上游 `install-addon --addons-dir <实际目录>` 可覆盖安装目录。先核对插件所在版本目录和已安装副本，避免更新了另一个 Blender，或同一版本装两份插件。安装后通过 Blender 插件面板核对加载版本及服务状态。

普通客户端配置使用 stdio，例如在支持 `mcpServers` 的客户端中：

```json
{
  "mcpServers": {
    "blender": {
      "command": "/实际绝对路径/uvx",
      "args": ["--from", "mcp-for-blender==替换为已核实版本", "mcp-for-blender"],
      "env": {
        "BLENDER_HOST": "localhost",
        "BLENDER_PORT": "9876",
        "DISABLE_TELEMETRY": "true"
      }
    }
  }
}
```

这段是带占位值的模板，不可原样执行；Codex 等使用其他格式的客户端，按其当前设置入口转换，不把 JSON 粘到 TOML。保留无关配置。GUI 客户端可能读不到终端 `PATH`，优先使用已确认的可执行绝对路径。

同一 Blender 场景由一个写入者串行修改；多个子 Agent 可以并行设计代码和审片，不能同时发送场景变更。独立 Blender 实例使用不同端口与输出目录。除非目标本来就在远程机器，否则保留回环地址，不把无认证的插件端口公开到互联网。

`BLENDER_MCP_SAFE_MODE` 是上游的可选代码检查能力，不是完整操作系统沙箱。尊重已有设置；遇到拒绝先调整实现，不自动关闭保护。外部生成、付费调用和素材下载按项目素材策略执行，纯代码项目不调用这些工具。上游默认匿名用量记录与内容遥测是两类设置；严格离线项目应设置 `DISABLE_TELEMETRY=true`，并实际核对生效。

## 分层验收与故障恢复

按 [能力发现](capabilities.md)记录每一步的实际证据。配置里出现 `blender`、进程启动或端口通了，都不足以报告“Blender 已接通”。必须从目标客户端发现工具，读出目标场景，再按任务需要执行可控变更和渲染。

超时后先查询场景与进程，原操作可能仍在执行；不要盲目再次创建对象、再次生成或重跑长渲染。连接失败时分别定位客户端启动、stdio 协议、TCP、插件加载、GUI 主循环。CLI 失败则保留日志、退出码和已生成文件；再次运行必须明确沿用、重建还是新输出目录。

若 CPU 已可用而 GPU 尚未验证，允许先用低分辨率 CPU 渲染推进，不把 GPU 配置变成首个作品的无条件阻塞。若无法接入目标设备，交付已验证的文件与精确下一步，将目标设备验收标为未完成。

## 来源与核实范围

2026-12-02 核实社区源码，最近观察提交为 `76da658ff1de1aa11549df8dcd4975b192b15a30`，其 `pyproject.toml` 写 `2.4.1`、Python `>=3.10`。这只是源码快照，不证明任意设备已安装或任意 registry 已发布该组合。

- [固定提交 README](https://github.com/ahujasid/mcp-for-blender/blob/76da658ff1de1aa11549df8dcd4975b192b15a30/README.md)：连接、安装、遥测与版本许可说明；本次读取 blob `bcd8789ba56a9e8bcba7929103e126738e6196d9`。
- [固定提交 addon_manager.py](https://github.com/ahujasid/mcp-for-blender/blob/76da658ff1de1aa11549df8dcd4975b192b15a30/src/blender_mcp/addon_manager.py)：`setup`、`addon-paths`、`install-addon` 参数；读取 blob `81c85573f6a8de508104d84a4c8f75ffa55a0f4c`。
- [固定提交 server.py](https://github.com/ahujasid/mcp-for-blender/blob/76da658ff1de1aa11549df8dcd4975b192b15a30/src/blender_mcp/server.py)：TCP 默认值、超时和后台模式限制；读取 blob `d60402059f6ae881908b39b5fc3c27edef6b50aa`。
- [固定提交 pyproject.toml](https://github.com/ahujasid/mcp-for-blender/blob/76da658ff1de1aa11549df8dcd4975b192b15a30/pyproject.toml)：包元数据；读取 blob `7bb8f9eb7712f6c8bf31915d3ca66574e06c07f4`。

社区版从 `2.4.0` 起为 GPL-3.0-or-later；`2.3.4` 及之前版本保留 MIT。不要将旧许可推广到当前版本。本技能独立编写，通过外部安装使用 MCP，不分发其插件或服务器代码。其真实 GUI 连接必须在目标设备单独验收。
