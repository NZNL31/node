# Muse 云端实测快照

该目录由 GitHub Actions 自动生成；Muse 直接消费，不需要连接节点。

- 生成时间：`1796178987`
- Muse 目标：`https://muse.ai/api/consent/status`
- 候选数：3022
- 实测节点数：2450
- 最终通过：282
- 类型：{"ss": 141, "vless": 125, "vmess": 16}
- 出口：{"AU": 3, "CA": 15, "GB": 21, "JP": 58, "MX": 2, "SG": 30, "US": 153}

`muse_reach.json` 已包含每条通过节点的 `exit_ip`；ipquality 应直接对该字段
做新鲜打分，不应从无法连接节点的虚拟机再次进入代理。
