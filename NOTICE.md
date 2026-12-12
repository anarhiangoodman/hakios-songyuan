# 来源与许可证

顶层部分工具和移植组织方式参考 iola1999/hackios-redmi-k90-annibale，原项目顶层 MIT 许可证保留于 LICENSE。内核、用户态及 TrollStore 子模块的许可证、版权和第三方声明均保留在各自仓库中，不被顶层 MIT 许可证替代。patches/kernel 是相应上游源码的修改，遵循该源码的 APSL 2.0 许可证；许可证原文见 hackios-xnu-kernel/LICENSE。

参考教程：https://678234.xyz/2026/11/10/HackiOS-Redmi-K90-iOS26/ 。上游提交、文档与教程快照身份见 sources.lock.json 和 docs/analysis/upstream-documents.json。原有 HakiOS、Apple XNU、Mu-Silicium 及第三方项目署名不作更改。

仓库不分发 Apple IPSW、系统盘、设备身份、GPT 备份或本机原厂固件。上游子模块中已有的可再分发固件沿用其原有许可与声明。

A840v2 探针补丁的 Gen8 后端与寄存器定义来自本地恢复的 pre-UniXNU HakiOS songyuan 适配源码（原文件 hakios_songyuan_gpu.c、gen8_regs.h、cmd_db.h、scm.h、kernel.h），保持源文件署名和上游许可证；本补丁仅做新基线编译接入、分段和探针限制，不将历史支持状态作为新基线实测结论。
