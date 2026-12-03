# Muse 客户端实测快照

- 生成时间：`2026-12-04 00:08:20 +08:00`
- 验证目标：`https://muse.ai/api/consent/status`
- 验证方式：本机 TCP 预筛 + `sing-box check` + 真实代理握手 + Muse API 200 + 出口国家校验
- 输入：新鲜候选池 6761 条（扩展上游后），以及此前 5321 条候选
- 结果：`23/23` 条最终复测通过；重复测试后仍稳定
- 协议：VLESS 19、SS 3、VMess 1
- 出口：US 7、NL 5、DE 5、CH/EE/FI/FR/SE/SG 各 1

该目录是**客户端网络视角**的实测快照，只包含当前机器能真实完成代理握手和
Muse API 请求的节点。它不同于 `artifacts/muse/latest/`：后者证明 GitHub runner
能连，不能证明中国大陆本机或 Muse 所在虚拟机也能连。

订阅：`v2_local_ok.txt`

逐节点结果：`muse_reach.json`

这不是 50 条，也没有用未通过真实握手的节点补位。
