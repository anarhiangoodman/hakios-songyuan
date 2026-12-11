# 上游资料与适配边界

## 1. 覆盖方式

固定上游主仓库、内核、用户态和 TrollStore 后，对 Git 跟踪的 Markdown、RST 和 TXT 建立全文索引，合计 323 个文档文件。索引逐项记录提交、路径、文件摘要、大小和标题，原文通过对应子模块查看。教程地址与本次快照摘要保存在 sources.lock.json。

已重点核对 README、文档入口、AGENTS、开发指南、PORTING、架构、真机调试、USB 调试、根文件系统和 UEFI/loader 构建说明，并按启动、调试、存储与图形提取跨文档线索。其余历史分析、实测记录、AIR 生成报告和第三方声明目前为全文索引状态，不能声称逐篇完成技术精读；遇到对应阶段时继续核对并更新索引。原始资料均可从固定提交追溯，不用摘要替代原文。

## 2. 可复用与不能照搬

| 内容 | 复用方式 | 本机边界 |
| --- | --- | --- |
| 工作区与工具 | 固定子模块、补丁层、构建清单、测试和进度分层 | 不复制上游“已支持”功能表 |
| loader | USB 协议、日志、命令邮箱及生命周期设计 | SM8850 GIC/GOP/MPIDR；先禁用槽位/GPT/存储/内核启动 |
| 用户态与 APFS | 原生契约、可写 Data、服务与图形的实现参考 | 现有分区是 unixnu/SHNGROOT，必须保留，不换成 K90 布局 |
| Metal/AIR/Mesa | 通用翻译器、格式和渲染修复 | A830 与 A840v2 的寄存器、固件、SMMU 和提交路径独立移植 |
| 外设 | 框架接口和验证方法 | K90 Goodix、PMIC、无线、相机、音频不能直接启动 |
| TrollStore | 应用安装器的 iOS 26 分支 | 先有稳定 Data、LaunchServices、签名契约，再验收 |

## 3. 已发现的重要冲突

- 上游默认 Android 在 B、loader 在 A，并自动维护槽位与 GPT GUID；本机只允许 RAM 临时启动，不能执行这些假设下的安装/恢复脚本。
- 上游原生系统卷是 darwin，Data 为 darwin_var；本机是 unixnu 中 SHNGROOT v2 的 OS/SystemOS 加两个 vroot 对象。条目映射不是分区重命名。
- 部分历史 rootfs 文档仍含 ANNFS 方案，而当前上游说明与代码已采用原生可写 APFS。不能以历史教程代替当前实现。
- 上游运行态实时调试使用 Fastboot 命令邮箱和 annsh，不是原生 adbd。Android 的 ADB 仅负责启动准备、信息与固件读取。
- 教程早于当前仓库版本，教程中的进度和性能属于作者设备和当时版本，不是 songyuan 的基准或承诺。
- 旧恢复基线能跑到 launchd/RAM Data，只能作为硬件和启动证据；不能据此将新基线未构建的 SM8750 驱动标记为可用。

## 4. 原始入口

- [K90 工作区](https://github.com/iola1999/hackios-redmi-k90-annibale)
- [内核 k90-port](https://github.com/iola1999/hackios-xnu-kernel/tree/k90-port)
- [用户态 k90-port](https://github.com/iola1999/hackios-xnu-userland/tree/k90-port)
- [TrollStore k90-port](https://github.com/iola1999/TrollStore/tree/k90-port)
- [作者开发记录](https://678234.xyz/2026/11/10/HackiOS-Redmi-K90-iOS26/)
