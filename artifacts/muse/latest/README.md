# Muse 云端实测快照

该目录由 GitHub Actions 自动生成；Muse 直接消费，不需要连接节点。

- 生成时间：`1795937461`
- Muse 目标：`https://muse.ai/api/consent/status`
- 候选数：2890
- 实测节点数：2400
- 最终通过：234
- 类型：{"ss": 127, "vless": 92, "vmess": 15}
- 出口：{"AU": 2, "CA": 15, "GB": 15, "JP": 46, "SG": 29, "US": 127}

`muse_reach.json` 已包含每条通过节点的 `exit_ip`；ipquality 应直接对该字段
做新鲜打分，不应从无法连接节点的虚拟机再次进入代理。
