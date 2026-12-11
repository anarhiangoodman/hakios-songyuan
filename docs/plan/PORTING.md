# 分阶段移植计划

## 1. 基线与文档

按 sources.lock.json 固定 K90 主仓库、内核、用户态及 TrollStore。原始文档保留于 upstream/k90-workspace。全量文件索引记录提交、路径、大小、SHA-256、标题和阅读状态；“已索引”不等于逐篇精读或本机实测。

优先顺序为移植接口、架构、开发指南、设备恢复、USB/annsh、根卷、原生 APFS、图形编译、外设，再按当前故障追溯历史进度。旧 ANNFS/早期 boot_a 刷写说明属于历史或 K90 专属，不能替代当前源码与本机约束。

## 2. 阶段 1：平台识别与恢复

交付：只读 USB loader、构建身份清单、Android 只读根卷检查、固定超时的 RAM 往返工具。验收：1200×2608 正确、platform=songyuan、stage 标记正确、危险命令在分派前拒绝、完整 Android 往返后根卷清单不变。

平台识别、命令限制及 PSCI 修正版的完整 Android 往返已真机通过，前后根卷预检一致。首次 UEFI 冷复位失联作为失败记录保留。固件虚拟看门狗 SMC 已编译接入，但失联兜底尚未通过独立故障注入验证。

## 3. 阶段 2：新内核与实时调试

仅移植 CPU MPIDR/GIC/PSCI、时钟基准、帧缓冲、返回 loader 和 USB mailbox 契约。K90 的 native UFS、PMIC、Goodix、A830、相机和无线模块不得自动初始化。按依赖清理编译选择，而非把 annibale 全局替换成 songyuan。

接通新基线 kernel_live 协议、命令邮箱、annsh 和主机 rsh 工具，验证有序 stop、资源归还和读取日志。Android 使用 ADB；iOS 内核运行时通过 xnuloader Fastboot 调试，不实现假的 adb shell。

## 4. 阶段 3：现有 SHNGROOT 系统卷

按 unixnu 分区的真实容量解析 SHNGROOT v2，校验 SHA-256、唯一名称、窗口/对象标志、范围和重叠。OS/SystemOS 映射成只读块窗口；vroot 对象不发布为 APFS。不能要求改成 K90 的 darwin/darwin_var，也不能将容器开头当作 APFS。

原厂 OS/SystemOS 内容保持不变。启动卷负责 stage0/init、固件、驱动和挂载逻辑。先用 RAM Data 验证用户态，再讨论现有 32 GiB 容器内部或其他已经存在的可写区域；没有授权不创建、格式化或写入持久化区域。

## 5. 阶段 4：桌面、图形与应用

以原生 launchd、SpringBoard/backboardd 稳定运行及屏幕证据验收桌面。SM8850 的 SCMI/RPMh、FocalTech 和 Adreno 840v2 使用本机原厂 DT/固件，不能借用 K90 SM8750 地址与 Gen80000 固件。

AIR/Mesa/Metal 的上游通用改进可以复用，但 GPU 识别、固件、SMMU、缓存一致性和提交/完成必须独立验证。壁纸资源、ASTC、应用冷启动、帧时序、温度与触摸分别有验收项。TrollStore 在可写 Data、LaunchServices 和代码签名契约稳定后再接入。

## 6. 批次规则

每轮只改一个明确条件，相关诊断合并；同批最多三轮，之后复盘。恢复失败或枚举不可信时不盲重启，转离线实现。旧目录和设备备份作为对照保留，不并入干净源码仓库，也不上传。
