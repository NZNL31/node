# Muse 云端实测快照

该目录由 GitHub Actions 自动生成；Muse 直接消费，不需要连接节点。

- 生成时间：`1795896462`
- Muse 目标：`https://muse.ai/api/consent/status`
- 候选数：2813
- 实测节点数：2292
- 最终通过：220
- 类型：{"ss": 110, "vless": 98, "vmess": 12}
- 出口：{"AU": 1, "CA": 14, "GB": 14, "JP": 38, "SG": 25, "US": 128}

`muse_reach.json` 已包含每条通过节点的 `exit_ip`；ipquality 应直接对该字段
做新鲜打分，不应从无法连接节点的虚拟机再次进入代理。
