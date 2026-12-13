# 图形、显示与外设参考核对

## 1. 阅读范围与固定提交

下面记录用户指定仓库的已核对文件及适用边界，仅表示这些文件已阅读，不表示整仓库逐篇精读或其硬件结果已在 songyuan 复现。原始源码和 GitHub 树索引保存于 local/research，不纳入固件或个人数据。当前仍以本机 23G90、A840v2 原生 Metal、独立 APFS Data 为基线。

| 来源 | 固定提交 | 已核对范围 | 对本机的用途与边界 |
| --- | --- | --- | --- |
| [dodge](https://github.com/wuxianlin/hakios_devices_dodge) | a13be6fe2fc40fbb902229fea040fef010f9b9d7 | README、device.conf、kernel-common.patch 的 IOSurface 表回收及 vibrant 改动、Mesa K90 修补文件索引 | iOS16.5/A830 GL 路线；4096 项 LRU 表及非绘制目标回收解决该 GL 实现的容量问题，不能直接套到本机原生 Metal 对象管理。Wi-Fi revision/MHI 租约逻辑需先匹配实际芯片 |
| [xuanwu](https://github.com/hchyhchyxh/hakios-arm64e-xuanwu) | 45fec237ffc005188432fd00e3b89611564b1d27 | README、fresh-clone 指南、inject26.c 壁纸创建和扩展注册、redwoodmetal.m/eagl.c 渲染路径检索 | 同为 iOS26，原生 PosterBoard 扩展初始化时序可对照；其状态表仍把 Metal 内核设备接口列为未完成，不能当作更成熟的整体 GPU 替换 |
| [UniXNU-pudding](https://github.com/daisukiKaffuChino/UniXNU-pudding) | 6571dfc1220614027e09e4a82239955628343cc5 | README、board.toml、pudding_dpu.c、pudding_gpu.c 的显示与提交相关路径 | SM8850/A840v2，DPU v13 地址和布局接近本机；1220×2656 面板参数、时序、SID/上下文仍须本机验证。iPadOS17 ABI 不直接替换 iOS26 用户态 |
| [data-a-live](https://github.com/ShueiTsuki/data-a-live) | d2c7089b0a2e6da2b1e7e843337b503ec032b2c5 | README、pandora_dpu.c、pandora_gpu.c 的相关路径、PandoraThermalHID.cpp | 参考同代 DPU、GPU 栅栏及温控；温度策略有其自身未完成项，不能只照搬过高阈值。保留本机已部署分区，不采用其 boot_b 菜单 |
| [UniXNU-myron](https://github.com/zg7681/UniXNU-myron) | b3ce4ca3c0411078ba5897633b7b1440acd678bf | README.zh-CN、check-host-metal-fences.py | 参考 host Metal 栅栏验证要求；该 README 的实测描述指向 sheng/A740，不能从 myron 仓库名推断 A840v2 硬件支持 |
| [NativeAdreno-myron](https://github.com/zg7681/NativeAdreno-myron) | 26220f1ab79fec643517336fbd81574bd1e0d05a | README、NativeAdrenoSubmit.cpp、NativeAdrenoMemory.cpp、test_submit.cpp | 明确为 Adreno740 驱动；借鉴任务持有 BO、完成后释放、非法/超时栅栏处理与测试思路，不复制 A740 初始化寄存器 |

## 2. DPU 地址澄清与移植前提

pudding 与 data-a-live 源码均定义 MDSS 物理基址 0x09800000、映射长度 0x1c8800；0xd0000000 是 qcom,sde-hw-version 的 DPU13 版本编码，不是基址。这与本机原厂设备树匹配。它们的 CTL 为 MDP+0x1f000 起，INTF 为 MDP+0x18d000 起，SSPP 使用 v13 REC0/REC1 布局，不能只把 K90 v12 基址替换成 0x09800000。

候选零拷贝链必须逐项验证：发现实际读 ABL 帧缓冲的 CTL/SSPP；保持原扫描输出直至新映射可用；仅使用显示自身 SMMU 上下文且不借用 UFS/GPU 上下文；确认源格式、行距、尺寸和 IOSurface 生命周期；等待对应 GPU 提交完成后再让 DPU 锁存；读回 SC_CURRENT0/帧计数并检查 SMMU fault；失败恢复原路径。启用 120 Hz CoreAnimation 属性只是软件节拍，不替代这些验收。

## 3. 已产生的本机候选

已编译 SMC 空表枚举修正及 --display-hz 120 软件节拍候选。另依据 xuanwu 的原生提供者初始化路径，userland 17b4b07 增加 songyuan_poster_recover=1：仅允许 23G90，30 秒后通过原生 _dataStoreWithError: 取得 store，检查 knownExtensions；仅在为空时补初始化 provider 并异步刷新，最多三轮，无同步等待回调、不使用硬编码 ivar 锁偏移，不创建伪造配置或覆盖已有海报。

该候选只修正扩展初始化缺口，不承诺它已经补齐空角色的首次海报创建；后续依据日志决定是否需要在原生配置 API 上继续修正。没有合入临时时钟标签、渐变背景、iOS16 GL 兼容层或另一套 NativeMetal ABI。

载荷 local/images/payload-songyuan-poster120-smc.bin 与 helper 已完成构建和离线校验，31 项主机测试通过；尚未真机运行。当前设备上轮返回 returned-held，必须等用户手动回到 Android 后再测试，不能继续访问或覆盖资源仍被占用的 loader。

## 4. iDroid PR 对照（2026-12-14）

[#1048](https://github.com/tiann/iDroid/pull/1048) 在 iDroid 修复壁纸图库一直加载的问题。图库的壁纸建议依赖 duetexpertd，后者初始化资源库时又依赖 mobileassetd。本机辅助卷里同样缺少这两个任务，23G90 原厂缓存和系统卷均有匹配定义和程序。已移植按需启动方案到 RAM 辅助卷，保留原厂 MachServices，移除主动启动条件。图库和默认壁纸需要分别实测。

[#1375](https://github.com/tiann/iDroid/pull/1375) 涉及 StandBy 时钟扩展的反复崩溃、纹理大小查询和 framebuffer fetch。本机证据是 Mercury 已注册但未启动，暂不适用 StandBy 数据迁移。保留该 PR 作为绘制正确性和命令开销的参考。

[#1451](https://github.com/tiann/iDroid/pull/1451) 将 iDroid 的 Android GPU host 完成消息合批，减少多个线程争抢同一把锁。本机直接运行 XNU 与 A840v2，适合借鉴区分 GPU 实际完成和完成通知延迟的测量方式。其宿主进程实现没有对应的直接移植点。

[#1480](https://github.com/tiann/iDroid/pull/1480) 按 Vulkan 能力选用有光栅顺序保证的附件读取路径。[#1374](https://github.com/tiann/iDroid/pull/1374) 优化 Vulkan 管线缓存及屏障。[#1502](https://github.com/tiann/iDroid/pull/1502) 支持采样 PVRTC1，针对另一种游戏纹理错误。这些 PR 可供后续适配 metal2vulkan 或排查对应渲染问题，不涉及 SM8850 的 DPU 扫描输出。

## 5. A840v2 图形栈对照（2026-12-14）

| 环节 | 参考实现 | songyuan 本轮结果 |
| --- | --- | --- |
| GMU、GPU MMU、CP 提交 | pudding 的 Gen8 启动和固定寄存器流程 | 本机现有后端已含同源提交与内存管理代码，并通过本机 GMU 初始化及 A840v2 真机读回验证。当前接口使用一个序列化上下文和 GPU scratch fence。 |
| 帧缓冲读取与浮点目标混合 | pudding 使用 A8XX 的 overlap-and-overwrite 模式 | 对 Mesa 26.2.5 的 Freedreno 应用同样的排序，并在混合状态变化时重发模式。新的 arm64e AIR 已打包、加载并通过 Metal 填充读回。 |
| 完成通知与动态调频 | data-a-live 用 GPU 完成中断驱动等待，pudding 有独立 GMU 调频线程 | 本机仍轮询实际完成值。接入 IRQ 需要核对本机中断路由与唤醒语义。调频涉及 HFI 持锁及 loader 归还顺序，需先能安全停止所有 GMU 投票。 |
| Metal 前端 | data-a-live 使用 NativeMetal、metal2vulkan 和 Turnip | 当前本机插件使用 AnnibaleGPU/AIR。完整迁移仍需适配 NativeAdreno 的 BO、上下文、提交和共享事件 ABI。 |
| 显示输出 | data-a-live 用 GPU 完成栅栏后提交到 DPU | 本机验证了 REC 地址、格式、stride 和双 VIG 几何。DPU 仍扫描 ABL 缓冲，直接读 IOSurface 需要显示 SMMU 映射、缩放和扫描退役。 |

Mesa 参考 [pudding 的 A840v2 提交](https://github.com/SiLeDeAnSha/hakios-xnu-kernel-pudding/commit/2030fa847674dce2367e4e04f366080a840de7f6)。完成通知和扫描输出参考 [data-a-live 固定版本](https://github.com/ShueiTsuki/data-a-live/tree/d2c7089b0a2e6da2b1e7e843337b503ec032b2c5)。
