# 文档入口

## 1. 当前操作与进度

- [当前状态](STATUS.md)：新旧基线分开记录，所有未验收项明确标注。
- [移植计划](plan/PORTING.md)：从只读 loader 到内核、SHNGROOT、桌面与外设。
- [构建](BUILDING.md)：固定依赖、补丁、loader 和参考固件打包。
- [无人值守调试](DEBUGGING.md)：Android ADB、xnuloader/Fastboot、annsh 边界及恢复。
- [首次验证](progress/2026-12-12-bootstrap.md)：平台与 USB 通过，回 Android 恢复失败。

## 2. 上游资料

- [上游文档总览](analysis/UPSTREAM.md)：适用性、冲突与阅读边界。
- [323 个文档文件的索引](analysis/upstream-documents.json)：固定提交、路径、哈希、标题及索引状态。
- [K90 原始完整文档](../upstream/k90-workspace/docs/README.md)：保持原样，不将历史轮次结论视作本机结果。
- [设备参数](../devices/songyuan/board.json)与[源码版本锁](../sources.lock.json)。
