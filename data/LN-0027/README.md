# LN-0027 公开汇总数据说明

`benchmarks.csv` 为聚合评测指标（不含题目或回答正文），涵盖：
- `quality`：相对 bf16 原版的 WikiText-2（16×1024）、中文维基（16×1024）KL / top-1 及 12 条聊天 teacher-forced 一致率（1,109 token）。
- `nodraft_mac`：Mac mini M6 32 GB 无草稿预填、解码、SMC 整机/净能耗（空载 8.2 W）与整机内存增量峰值。
- `call_scaling`：M6 空闲下 ANE 1/2/4/8/12 行单次调用耗时。
- `mtp_mac_chat` / `mtp_mac_long`：M6 上 ANE vs GPU MLX 开启 MTP 草稿的短聊天与约 1,700 token 长提示速度与净能耗。
- `iphone_nodraft` / `iphone_mtp`：iPhone 17 Pro Max 上 ANE C vs MLX Swift GPU 及 ANE + MTP 树形草稿的速度、App 内存峰值与拔线净能耗。
- `prefix_lookup`：1,800 token 前缀缓存 TTFT（Mac 与 iPhone）与原文查找草稿对比。
