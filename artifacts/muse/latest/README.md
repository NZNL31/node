# Muse 云端实测快照

该目录由 GitHub Actions 自动生成；Muse 直接消费，不需要连接节点。

- 生成时间：`1796027278`
- Muse 目标：`https://muse.ai/api/consent/status`
- 候选数：2822
- 实测节点数：2312
- 最终通过：220
- 类型：{"hysteria2": 2, "ss": 117, "vless": 87, "vmess": 14}
- 出口：{"CA": 12, "GB": 17, "JP": 40, "SG": 26, "US": 125}

`muse_reach.json` 已包含每条通过节点的 `exit_ip`；ipquality 应直接对该字段
做新鲜打分，不应从无法连接节点的虚拟机再次进入代理。
