# 兼容范围与来源

核实日期：2026-12-02。区分源码文档、实际运行和用户设备状态。

| 项目 | 当前记录 | 结论 |
| --- | --- | --- |
| 宿主 helper | Python 标准库，语法要求 3.10+ | 实测 Python 3.12.16；未逐一跑所有 Python 次版本 |
| Blender CLI | Linux x86_64，Blender 4.3.2，内置 Python 3.13.5 | 实测构建、读取、校验、CPU 渲染 |
| Cycles | 当前 Linux 构建可 CPU 渲染，缺 OIDN | 诊断明确关闭降噪，避免继承场景设置导致失败 |
| Windows / macOS | 提供路径发现及平台分支 | 未运行对应设备实测，不标为已认证兼容 |
| Blender 4.2 / 4.5 / 5.x | 按实际 API 和 helper `--help` 适配 | 本次未实测 |
| Eevee / Workbench / GPU | 可作为目标任务选择；设备探测与渲染分开 | 本次未做实际渲染验收 |
| 社区 MCP | `ahujasid/mcp-for-blender` 固定提交 `76da658ff1de1aa11549df8dcd4975b192b15a30` | 只核实源码；包和 GUI 连接未在用户设备验收 |
| 社区源码版本 | 该提交 pyproject.toml 写 `2.4.1` | 不代表 registry 发布或用户已安装 |
| Codex / Claude Code | 使用独立技能文件夹；按实际客户端发现与配置 | 本次没有运行两个客户端的安装自动化 |

## 社区接入的差异

客户端通过 stdio 启动 MCP Server，Server 连接 Blender GUI 插件 TCP，默认 localhost:9876。它与 Scenario 的 HTTP MCP 不可互换。社区插件依赖 GUI 主循环；CLI 无界面任务直接使用 bpy。

## 核实来源

- [社区 README 固定提交](https://github.com/ahujasid/mcp-for-blender/blob/76da658ff1de1aa11549df8dcd4975b192b15a30/README.md)
- [包元数据](https://github.com/ahujasid/mcp-for-blender/blob/76da658ff1de1aa11549df8dcd4975b192b15a30/pyproject.toml)
- [安装命令实现](https://github.com/ahujasid/mcp-for-blender/blob/76da658ff1de1aa11549df8dcd4975b192b15a30/src/blender_mcp/addon_manager.py)
- [Server 实现](https://github.com/ahujasid/mcp-for-blender/blob/76da658ff1de1aa11549df8dcd4975b192b15a30/src/blender_mcp/server.py)
- [Blender 官方手册](https://docs.blender.org/manual/en/latest/advanced/command_line/index.html)
- [Blender 官方 Python API](https://docs.blender.org/api/current/)

运行时应查自己版本的文档，不将 current 页面当成全部版本的契约。
