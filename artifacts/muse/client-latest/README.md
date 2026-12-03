# Muse 客户端实测快照

- 生成时间：`2026-12-03 23:39:41 +08:00`
- 验证目标：`https://muse.ai/api/consent/status`
- 验证方式：本机 TCP 预筛 + `sing-box check` + 真实 VLESS/Reality 代理握手 + Muse API 200 + 出口国家校验
- 输入：`artifacts/muse/latest/v2_muse_ok.txt`
- 结果：`5/5` 条最终复测通过，出口全部为 `US`

该目录是**客户端网络视角**的紧急快照，只包含当前机器能真实完成代理握手的节点。
它不同于 `artifacts/muse/latest/`：后者证明 GitHub runner 能连，不能证明中国大陆
本机或 Muse 所在虚拟机也能连。节点会失效；导入前应以本目录的时间和报告为准。

订阅：`v2_local_ok.txt`

逐节点结果：`muse_reach.json`
