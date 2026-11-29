# Muse 云端实测快照

该目录由 GitHub Actions 自动生成；Muse 直接消费，不需要连接节点。

- 生成时间：`1795984503`
- Muse 目标：`https://muse.ai/api/consent/status`
- 候选数：2812
- 实测节点数：2312
- 最终通过：202
- 类型：{"hysteria2": 1, "ss": 108, "vless": 80, "vmess": 13}
- 出口：{"AU": 1, "CA": 17, "GB": 14, "JP": 22, "SG": 20, "US": 128}

`muse_reach.json` 已包含每条通过节点的 `exit_ip`；ipquality 应直接对该字段
做新鲜打分，不应从无法连接节点的虚拟机再次进入代理。
