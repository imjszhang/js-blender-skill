# js-blender-skill

**让 Coding Agent 接入 Blender，完成代码创作、真实渲染审片与可继续修改的工程交付。**

版本：`0.1.0` · 首版日期：2026-12-02 · 原创技能与辅助代码：MIT

这个 Skill 延续 [js-superagent-skill](https://github.com/imjszhang/js-superagent-skill) 的组织方式：由技能指导 Agent 检查环境、复用组件、完成实际工作并核验结果。Blender 负责运行，社区 MCP 负责交互，作品与记录留在项目中。

![实际 Blender 渲染的程序化轨道雕塑](examples/studio-preview.png)

上图来自包内原创 `studio_scene.py`，在 Blender 4.3.2 / Linux / Cycles CPU 中实际渲染。它是安装链路演示，非生成模型图片；不是所有创作类型的画质承诺。

## 第一版能做什么

| 能力 | 交付或证据 |
| --- | --- |
| 环境检查与接入 | Blender 路径、版本、bpy 探测；按需配置社区 MCP |
| 创建或接续项目 | brief、源脚本、场景、输出、审片记录和运行绑定 |
| Blender 代码创作 | 建模、材质灯光、动画与摄影机的按需参考 |
| 可复现执行 | 独立进程、限定运行时间、日志和退出状态 |
| 场景结构检查 | 物体、摄影机、材质、帧段和外部资源报告 |
| 真实渲染审片 | 多机位、多时间点 PNG，源工程和图像 SHA-256，人工或 Agent 看图判断 |
| 工程交付 | 保存 `.blend`、`.py`、实际媒体与继续修改的说明 |

默认程序化创作，用户可按项目要求使用自己提供的素材。社区 MCP 是可选交互通路；本地有 Blender 时，CLI 路径可独立工作。本版没有常驻服务、付费生成调用或 Film 运行时，也不自动替项目接入 js-superagent。

## 安装 Skill

解压后，只复制整个 `skills/js-blender-skill/`，保留目录内相对路径。

| 使用环境 | 项目内目录 |
| --- | --- |
| Codex | `.agents/skills/js-blender-skill/` |
| Claude Code | `.claude/skills/js-blender-skill/` |
| 集中管理技能的项目 | 放入已有维护源，再按项目规则生成入口 |

若目标已有同名技能，先比对并保留本地修改。仓库根目录的 README、tests、docs、tools 和示例证据用于维护，不必加入 Agent 的技能上下文。

把下面这段话交给目标设备上的 Agent：

```text
从解压目录的 skills/js-blender-skill/ 安装 js-blender-skill 到当前项目的技能目录。
保留已有同名技能的本地修改，读取技能后，检查当前设备的 Blender 与现有 MCP。
优先复用已有兼容组件，说明哪些能力已验证、哪些尚未验证。
先完成环境检查，再推荐一个适合本项目的首次创作任务。
```

安装技能文件不等于 Blender 或 MCP 已就绪。用户自己的电脑还需检查真实连接；当前会话里的测试不能替代目标设备验收。

## 首次使用

完成接入后，可以直接说：

```text
使用 js-blender-skill 创建一个纯代码的微缩城市镜头。
先在当前项目保存 brief 和制作脚本，完成灰盒、材质灯光和摄影机。
渲染真实画面，从目标镜头与必要侧面检查效果，按发现的问题修正。
最后交付可重新打开的 .blend、可重跑的 Python 脚本、图片和审片记录。
```

继续已有作品：

```text
使用 js-blender-skill 检查这个已有工程，保留现有对象和用户修改。
改善主体比例和光影，另存候选版本；渲染前后对照并说明具体改善与未解决项。
```

## 跑通包内示例

宿主需要 Python 3.10+ 和一个可运行的 Blender。Python helper 只用标准库，不需要 `pip install`。先在仓库根目录运行以下一条命令：

```bash
python tools/smoke.py --blender /实际路径/blender --output /新的绝对路径/blender-demo
```

macOS 的可执行一般在 `Blender.app/Contents/MacOS/Blender`；Windows 用真实 `blender.exe` 路径并为含空格的路径加引号；Linux 可用 `--blender blender`。CLI 合约以 `--help` 为准。`smoke.py` 拒绝非空目标目录，依次完成环境探测、建模、场景检查、校验、两帧渲染、故障用例和证据汇总。真实看图是独立步骤，脚本结束时不会标记视觉通过。

只安装了技能目录时，可以按以下步骤执行（所有占位路径先替换为绝对路径）：

```text
python <技能>/scripts/doctor.py --blender <Blender可执行> --probe
python <技能>/scripts/init_project.py --project <新的项目目录>

python <技能>/scripts/run_blender.py --blender <Blender可执行> --project <项目> --script <项目>/src/studio_scene.py --label build -- --output <项目>/scenes/studio.blend --seed 7

python <技能>/scripts/run_blender.py --blender <Blender可执行> --project <项目> --blend <项目>/scenes/studio.blend --script <技能>/scripts/inspect_scene.py --label inspect -- --output <项目>/review/inspection.json

python <技能>/scripts/run_blender.py --blender <Blender可执行> --project <项目> --blend <项目>/scenes/studio.blend --script <技能>/scripts/validate_scene.py --label validate -- --output <项目>/review/validation.json --require-camera --require-mesh --strict-resources

python <技能>/scripts/run_blender.py --blender <Blender可执行> --project <项目> --blend <项目>/scenes/studio.blend --script <技能>/scripts/render_review.py --label review --timeout 300 -- --output-dir <项目>/review/r01 --frames 1,25 --views camera --width 640 --height 400 --samples 64
```

然后打开 `review/r01/` 里的两张 PNG，对照 brief，把可见发现写进 `review/review.json`。证据 manifest 记录具体文件、源工程哈希、帧、机位、引擎、尺寸和时间。动画抽帧只能验证这些时间点，不能宣称整段流畅无闪烁。

## 为什么保留两条执行路径

| 路径 | 适合的工作 | 首版验证范围 |
| --- | --- | --- |
| 社区 MCP + Blender GUI | 操作当前窗口、视口反馈、现场小步修改 | 当前上游源码与接入流程已核对；未在用户设备完成连接验收 |
| 独立 Blender CLI | 构建、重开、批量渲染、可复现测试 | Linux / Blender 4.3.2 / Cycles CPU 实际跑通 |

社区项目为 [ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender)。其连接是客户端 stdio Server 再连接 Blender 插件 TCP；不要配置成 Scenario 的 HTTP `/mcp`。当前源码快照为 2.4.1，并不代表目标设备已安装该版本。接入时查询实际工具，不把某一版工具名写死为长期契约。

## 关键约定

- **代码执行、结构校验、渲染和视觉验收分别记录。** 没有打开图像就保留 `visual_unverified`。
- **已有项目优先继续。** 示例仅在 factory startup 的独立进程中清理默认物体，拒绝载入已有工程后重建。
- **同一活跃场景只有一个写入者。** 子 Agent 可以研究、写独立模块和审片，并行渲染使用独立进程与输出目录。
- **修正有预算。** 默认最多三轮集中修正，达到目标即停止；预算耗尽给出 best_available 与剩余问题。
- **诊断渲染与最终作品分开。** `render_review.py` 关闭合成器和视频序列编辑器、Cycles 使用 CPU 且关闭降噪；最终后期、GPU 和完整动画另行验证。
- **失败留证据。** 超时保留日志与已产生文件；先检查再重试，不把超时当回滚。

## 维护与验证

```bash
python tools/check.py
python tools/package.py --output-dir /新的绝对路径/dist
```

`check.py` 检查技能结构、Python 语法、JSON 模板、相对链接，并运行行为回归测试，不需要 Blender。`smoke.py` 做真实 Blender 验证。打包生成完整源码 ZIP、独立技能 ZIP、校验和；包内没有 Blender、社区 MCP、第三方模型、账号信息或机器配置。

- [架构与范围](docs/architecture.md)
- [版本与兼容证据](docs/compatibility.md)
- [验证记录](docs/validation.md)
- [开发约定](AGENTS.md)
- [更新记录](CHANGELOG.md)

## 许可与来源

本仓库原创文字和代码采用 [MIT](LICENSE)。外部组件保留各自许可，本包不重新分发它们；Blender 与社区 MCP 不是本技能的组成代码。当前社区 MCP 从 2.4.0 起为 GPL-3.0-or-later，不能沿用旧版本 MIT 判断。[来源记录](THIRD_PARTY_NOTICES.md)

此项目与 Blender Foundation、社区 MCP 或 Scenario 均无官方隶属关系。v0.1.0 是可安装、可验证的首版；尚未实测的平台或创作能力如实保留为未验证。
