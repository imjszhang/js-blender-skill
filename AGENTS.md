# js-blender-skill 维护约定

安装面是 `skills/js-blender-skill/`，其 SKILL.md 仅保留入口和核心约定；具体资料按任务加载。README 面向使用者，docs/test/tools 面向维护。

## 修改原则

- 不内嵌用户真实项目、私密素材、账号或机器绑定。
- 原创 helper 保持 Python 3.10+ 标准库；依赖 bpy 的文件只在 Blender 内运行。
- 查询上游准确版本再写安装指令，记录源码核实与目标设备实测的区别。
- 同一文件或 Blender 场景只有一个写入者。并行工作限定文件归属。
- 保留已有工作；初始化拒绝非空目录，渲染默认拒绝覆盖旧证据。
- 技术成功与视觉成功分开，不通过改报告制造通过结果。
- 本包不包含常驻执行服务，不自动发布仓库、调用付费生成或配置陌生设备。

## 验证

修改宿主脚本运行 `python tools/check.py`。修改 bpy 脚本时还运行 `python tools/smoke.py --blender <准确路径> --output <新目录>`，查看实际 PNG 后写明发现。只有具体风险未解决时扩大测试。

API、命令和参数以真实版本为准。不要把没有 Blender 的静态检查标为端到端通过。新平台只有在对应平台运行过才加入“实测”列表。

## 版本与交付

版本修改同时更新 VERSION、初始化项目元数据、runtime.json、CHANGELOG。打包前运行 tools/package.py，检查 ZIP 成员和 SHA256SUMS。源归档排除运行日志、缓存、.git、密钥与工作中的工程；examples 可保留脱敏的公开验证证据。
