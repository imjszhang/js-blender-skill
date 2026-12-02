---
name: js-blender-skill
description: 接入并维护 Blender 代码创作能力，检查本机环境与社区 MCP，编写和执行 bpy 脚本，完成建模、材质灯光、动画镜头、真实渲染审片、局部修正及可复现工程交付。用于创建或修改 Blender 场景、制作代码视频、接续已有 .blend 项目、配置或诊断 Blender 创作环境；按任务使用 MCP 或 Blender CLI。
---

# JS Blender

围绕用户的作品目标和现有项目开展工作。用 Blender 执行创作，用实际画面判断效果，把源代码、工程和审片依据留在项目中。技能提供接入方法、工作流程和小型辅助脚本；不承担常驻服务或任务调度。

## 先确定工作对象

1. 读取项目规则、已有源代码、`.blend`、参考图和交付约定。继续已有项目时先识别当前版本与用户修改，不重新初始化、不清空现场。
2. 明确交付是静帧、动画、模型还是可编辑工程；记录比例、时长、风格、资产来源约束和可接受的渲染预算。仅补问会实质改变作品且无法推断的信息。
3. 区分 Agent 所在机器与用户设备。当前容器中发现的 Blender 不代表用户电脑已安装；不能从远程会话直接访问用户机器的 `127.0.0.1`。
4. 将 `<技能目录>` 替换为本次实际安装路径。先读相关脚本的 `--help`；普通 Python 脚本在宿主执行，依赖 `bpy` 的脚本在 Blender 内执行。

## 按意图选择入口

| 用户目标 | 读取 | 第一项实际工作 |
| --- | --- | --- |
| 安装、接入、升级、连接故障 | [setup.md](references/setup.md) | 只读检查已有组件及其来源，复用兼容安装 |
| 了解现在能做什么 | [capabilities.md](references/capabilities.md) | 分别核实工具、场景读写和渲染，报告未知项 |
| 创建场景或视频 | [workflow.md](references/workflow.md) | 写简短 brief，生成能看见的第一版 |
| 继续已有工程 | [workflow.md](references/workflow.md)、[delivery.md](references/delivery.md) | 核对源文件、当前场景与旧证据，另存工作副本 |
| API 不确定、版本不匹配 | [context.md](references/context.md) | 查对应版本官方 API，做最小运行验证 |
| 建模、比例、几何节点 | [modeling.md](references/modeling.md) | 先建立可读轮廓和尺度，再添加细节 |
| 材质、风格、灯光 | [materials-lighting.md](references/materials-lighting.md) | 按真实参考和目标色彩检查材质与光比 |
| 人物动作、摄影机、分镜 | [animation-camera.md](references/animation-camera.md) | 检查接触与动作节奏，获取多个时间点 |
| 渲染与性能 | [rendering.md](references/rendering.md) | 先低成本预览，再用目标设置输出 |
| 检查效果、优化画面 | [visual-review.md](references/visual-review.md) | 打开真实渲染图，逐条记录可见问题 |
| 导出、打包、交付 | [delivery.md](references/delivery.md) | 重开工程并验证最终输出和依赖 |

只加载当前任务需要的参考资料；不要一次读完整知识库。

## 执行通道

- **社区 MCP**：适用于打开的 Blender 界面、场景读写、视口反馈。先读取该连接实际暴露的工具及参数，再调用；不从旧文档猜工具名。
- **Blender CLI**：适用于可重建脚本、隔离验证、批量渲染。使用准确 Blender 路径、绝对输入路径和项目内独立输出目录。
- 工具名称、端口可达或进程存在都不能证明创作链路已接通。MCP 的 stdio 进程与 Blender 插件的 TCP 端口是不同层；不要把社区插件当成 Scenario 的 HTTP MCP。
- 同一活跃 Blender 场景只允许一个写入者。其他 Agent 可并行研究、写独立模块或审片；并行执行使用独立 Blender 进程及不同输出目录。
- 缺少 MCP 时可继续走已就绪的 CLI；缺少 Blender 时完成可做的设计和脚本，明确标记未执行，不以模拟图片代替渲染证据。

## 创作与验收闭环

1. **落实 brief**：参考 [brief.md](assets/templates/brief.md)；用户要求纯代码时，几何、贴图及其他素材都遵守该约束。默认程序化优先，已提供素材或明确授权资产时按任务使用。
2. **小步实现**：先轮廓、主体比例、构图与关键动作，再材质灯光和细节。将制作代码保存为可重跑脚本，记录随机种子和版本。
3. **获取实际证据**：保存候选 `.blend`，从该文件渲染。静态造型检查目标镜头及必要侧背视角；动画抽查起止、动作接触、极值与镜头切换，不只看第一帧。
4. **独立审片**：打开图像或视频并按 brief 判断。能委派时给审片 Agent 真实图像、brief 与约束，不给“这版已经很好”的先验。不能委派时主 Agent 切换到独立审片步骤。
5. **针对问题修正**：优先解决最影响目标的 1–3 个问题；只修改相关模块。默认最多三轮集中修正，提前达标即停止；达到预算后如实交付当前结果和待改项。
6. **核验与交付**：核对 `.blend` 可重新打开、源代码可重跑、输出尺寸与帧段正确、依赖可定位。保存与最终版本一致的证据及审片结论。

执行成功、结构检查通过、渲染产生、视觉验收通过是四种状态，分别报告。不能查看画面时记录 `visual_unverified`；只看抽帧时说明没有验证全部帧的时序质量。不要用“无报错”宣称无穿模、无闪烁或达到照片级质量。

## 辅助脚本

脚本均不负责自动下载软件、连接账号或调用付费模型。宿主脚本仅依赖 Python 标准库（Python 3.10+）；`bpy` 脚本使用 Blender 自带 Python。

| 脚本 | 运行位置 | 用途 |
| --- | --- | --- |
| [doctor.py](scripts/doctor.py) | 宿主 Python | 查 Blender 路径与版本；`--probe` 才启动独立实例探测 bpy |
| [init_project.py](scripts/init_project.py) | 宿主 Python | 仅在新建或空目录中准备项目，拒绝覆盖已有工作 |
| [run_blender.py](scripts/run_blender.py) | 宿主 Python | 以隔离实例运行脚本，保留日志、退出状态和超时记录 |
| [inspect_scene.py](scripts/inspect_scene.py) | Blender Python | 读取场景、物体、摄影机、资源和动画概况 |
| [validate_scene.py](scripts/validate_scene.py) | Blender Python | 做结构与资源检查，不作美术判断 |
| [render_review.py](scripts/render_review.py) | Blender Python | 渲染指定帧和视角，生成可追溯的图像清单 |
| [studio_scene.py](assets/templates/studio_scene.py) | Blender Python | 原创程序化演示场景，用于验证制作到渲染链路 |

先用 `python <技能目录>/scripts/doctor.py --project <项目绝对路径>` 检查环境。已授权新项目时，使用 `init_project.py --project <新目录>`。脚本独立安装后按各自 `--help` 和 [setup.md](references/setup.md) 操作。

项目中使用 [runtime.json](assets/templates/runtime.json) 记录实际环境绑定；使用 [review.json](assets/templates/review.json) 记录证据、发现和结论。模板中的未知字段必须保留未知或由真实结果补全，不能为了通过验收编写成功值。

## 工作边界与交接

沿用用户已给出的目标、授权和偏好，不为普通可逆创作反复请求许可。仅安装技能不启动真实创作、替换环境或调用云端付费服务；已明确授权安装、执行或修复时连续推进到可核验结果。

修改已有场景前保存副本；不运行清场示例覆盖用户项目。失败后先检查日志、进程和已产生文件，不盲目重复有副作用的操作。脚本超时不代表输出没有写入。

交付说明：完成的作品、使用的环境、实际检查的证据、尚未验证的项目及可继续发送的下一句。将本机路径、私密参考和具体业务材料保留在目标项目；公开技能不包含用户素材和密钥。
