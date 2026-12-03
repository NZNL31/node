# Muse 云端实测快照

该目录由 GitHub Actions 自动生成；Muse 直接消费，不需要连接节点。

- 生成时间：`1796282825`
- Muse 目标：`https://muse.ai/api/consent/status`
- 候选数：3013
- 实测节点数：2472
- 最终通过：259
- 类型：{"ss": 139, "vless": 101, "vmess": 19}
- 出口：{"AU": 2, "CA": 13, "GB": 17, "JP": 54, "MX": 1, "SG": 31, "US": 141}

`muse_reach.json` 已包含每条通过节点的 `exit_ip`；ipquality 应直接对该字段
做新鲜打分，不应从无法连接节点的虚拟机再次进入代理。
