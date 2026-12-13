# A840v2 NativeMetal 与零拷贝扫描输出

## 1. 当前结果与实现范围

用户确认 120 Hz 参数没有带来可感知改善，实际高刷新率验收记为未通过。不能再以 IOMFBDisplayRefresh=120 代替实际帧率。保留可进入系统的当前 Metal 路径作为对照，按软件接口、真实 GPU 完成、DPU 拓扑、显示 SMMU、零拷贝锁存依次接入。

第一阶段 kernel 1a63713 已实现本机 DPU v13 只读探针及严格表面栅栏接口；内核编译、主机协议/拒绝路径测试和载荷离线校验通过。NativeMetal 前端尚未替换，本机 DPU 零拷贝尚未实现或验收，不能把这次提交称为原生 120 fps 完成。

## 2. NativeMetal 固定源码和接口边界

已取得 myron 子模块固定的 bcbbc707cf112026ace2a11fa0ed62260b4e16b0 源码，仓库已更名为 [AdrenoMetal](https://github.com/UniXNU/AdrenoMetal/tree/bcbbc707cf112026ace2a11fa0ed62260b4e16b0)。README 和 NativeAdrenoMetalPlugin.mm 明确这个版本使用 metal2vulkan、Turnip、NativeAdreno；它不是无需着色器转换的直通 Apple GPU。GpuScanoutPresenter.h 通过 GPU blit 把表面复制到固件扫描缓冲，避免 CPU 像素复制，但仍不同于 DPU 直接读 IOSurface 的零拷贝。

NativeMetalBridge/NativeBridgeMetalFrontend、NativeAdreno 用户客户端与 NativeGOPWire 需要分别适配，不能只把 AnnibaleMetal.bundle 换名字。当前本机是 msm 风格 AnnibaleGPU ABI 和 A840v2 后端；myron 的 NativeAdreno 提交实现针对 A740。后续 NativeMetal 接入必须核对 BO 导入/引用、队列编号、着色器目标、共享事件、提交与完成错误及表面退役；不使用 A740 寄存器初始化 A840v2。

## 3. 本机只读 DPU 拓扑探针

原厂 live DT 已核对 MDSS 0x09800000/0x1c8800、版本 0xd0000000、CTL 0x20000 起、SSPP 0x2c000/0x35000 起、INTF 0x18e000 起；apps-smmu 位于 0x15000000/0x100000，handoff stream 0x800 mask 2，ACTLR 条目值 1。探针读取开机实际活跃 CTL/SSPP、REC0/REC1 源地址和行距、显示流匹配及上下文状态，并以 100 ms 有界休眠观察 INTF1 帧/tear 计数。

songyuan_dpu_probe=1 默认关闭；硬件版本不符即停止后续访问。探针不写控制器、时钟、中断或 SMMU 寄存器，不分配页表、不切换扫描缓冲。kern.annibale.songyuan_dpu 只读报告探测结果，scanout_enabled 始终为 0。主机 MMIO 快照测试执行实际探针并验证整段寄存器镜像不变，且验证关闭、错误版本及重复调用的拒绝路径。

## 4. 表面到显示的栅栏契约

MiniIOSurfacePrepareScanout 是后续原生扫描输出的交接接口：调用者必须持有表面并保持到 DPU 确认退役；最多等待 100 ms，不触碰或同步 CPU 像素缓存。它在 GPU 锁下验证 A840v2 单上下文 fence 已提交，拒绝 0、未来或半圈歧义的序号；等待真实 GPU scratch 完成后再检查表面 drawn 是否变化，变化返回 Busy，不发布旧写入的完成结果。出错输出 fence 保持 0。

songyuan_scanout_fence=1 显式开启严格显示候选：等待超时或写入变化时保留旧面板帧，不将未完成表面按“现有内容”绘制。该阶段仍调用原有 CPU 呈现路径，不宣称已经消除拷贝。主机测试执行实际接口，覆盖等待成功、未来 fence、超时、并发新写入、GPU 不可用、非法参数与锁配对。

## 5. 零拷贝后续接入条件

先读取本机实际 pipe、CTL、源格式/行距及显示上下文；随后仅在显示自身上下文建立 4 KiB 映射，保留全部 ABL 活跃源的原映射和可回退扫描输出。表面格式、大小、裁剪、旋转或缩放不满足硬件条件时使用现有呈现路径，不能对 1125×2436 逻辑表面套用其他面板的尺寸。

直接扫描的每个 IOSurface 映射必须保持到对应硬件锁存及后继帧取代它之后，等待 GPU 完成后才能写 SSPP 地址；超时、SMMU fault 或锁存错误必须保留表面和映射直至确认硬件不再访问，不能在仍可能 DMA 时释放。完成后才验收零 CPU 拷贝、零 fault、真实 INTF 周期、桌面跟手帧率和空闲温度，再评估整体切换 NativeMetal 前端。

## 6. 构建产物和恢复边界

第一阶段载荷为 local/images/payload-songyuan-native-scanout-probe.bin，无定时返回，使用相同持久化 Data、已通过的触控与按键、120 Hz 软件节拍。没有重分区或刷 boot。首次实机读取前必须成功释放旧 GPU 资源；returned-held 状态不允许 stage 或连续复位。原始构建、校验、日志留在 local/builds 和 local/rounds/songyuan-native-scanout-probe。

本轮准备切换时，首次 fastboot getvar result 查询 20 秒超时；尚未发出 stop，也没有 stage 新载荷。与此前明确 returned-held 不同，这次只能确认命令通道无回应，不能推断内核 panic、自动回 Android 或 GPU 归还结果。已停止进一步设备命令，请求用户手动恢复 Android 后再读本机 DPU 状态。

## 7. 首次实机拓扑读取

用户授权后 Android 重新枚举，从全新 RAM loader 启动 native-scanout-probe 候选成功，annsh 就绪，截图确认桌面图标和 Dock 绘制。DPU 实机版本 d0000000，CTL0 的 INTF mask=2、fetch=0x30000，两条 VIG REC0 均读 0xfc800000、pitch=4800，当前地址读回一致。显示流 0x800 匹配 slot2、SMR=0x80020800、S2CR=2、bank2、SCTLR=0xe0；FSR=0x400 是格式字段，不将其误报为 translation fault。

INTF1 在 100009 微秒内增加 12 帧、tear 计数无变化，说明开机面板扫描约 120 Hz；该读数只是一段短窗口，不等于长期稳定扫描或新画面 120 fps。探针保持 scanout_enabled=0，没有硬件写入。两次合成滑动的主机采样混合等待/动画窗口 5.2 秒内帧计数增加 115，不能作精确跟手 FPS，但明确没有证明 120 fps；需后续逐帧栅栏及锁存关联测量。

APFS 本轮采样 1673 次提交、33847 次完成、0 失败/慢速排空、无待映射及在途 I/O。PerfPowerServices 仍有显著 CPU 累计，壁纸仍为黑色。设备保持 running 0 0，未发送 stop/reboot 或加载第二个载荷。真机结果仅验收第一阶段只读拓扑路径及桌面仍可绘制，不宣告 NativeMetal 替换、DPU 零拷贝或性能改善。

## 8. IOSurface 页导出与前端接入边界（2026-12-14）

kernel 7ba00e1 新增 MiniIOSurfaceScanoutPages，供 NativeMetal/显示后端导入已持有 IOSurface 的物理页。按 backing、client、内建 memory 选择实际描述符及偏移，每 4 KiB 查询真实物理段，支持不连续内存；校验描述符范围、对齐、容量、40 位地址边界及每段至少一页。失败 count 保持 0，已写页项清零；不安装 SMMU 映射、不拷贝像素、不触发 DPU。持有 surface 的责任继续由调用方承担，且必须延续至扫描退役。

主机测试执行实际导出函数，覆盖碎片页、backing 偏移、越界、短物理段、容量不足及非法地址。此接口尚未被硬件扫描输出调用，不能宣称零拷贝完成。当前全屏逻辑分辨率 1125×2436 与物理面板 1200×2608 不同，完整扫描输出还需要本机 v13 QSEED 缩放或按面板尺寸重新合成；仅重定向源地址会得到错误的几何形状。

NativeMetal 前端仍未替换：当前固定 AdrenoMetal 依赖 NativeAdreno 用户客户端和 NativeMobileDisplay 的 NGP 完成协议。已有本机接口仅提供实际 fence 交接和页导出；后续需实现 ABI 适配、显示映射/退役与输出格式验证，再对原生 Metal smoke、共享表面、跨进程提交及 UI 逐帧输出验收。不能仅创建空插件或改 MetalPluginName 冒充已接通。
