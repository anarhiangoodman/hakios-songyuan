# 桌面后的显示、壁纸与空闲负载

## 1. 已验证与本轮边界

用户确认真实触控操作及电源键锁屏、唤醒正常，记录为本机用户实测；多指边界和长期稳定性尚未量化。用户报告画面刷新明显偏低、主屏无壁纸，静置发热比上一版下降但仍明显温热。本轮继续按图形与显示、电池温控、TrollStore、声音触感、无线的顺序推进，不把 K90 的实测表直接作为本机支持表。

## 2. 刷新节拍与本机显示控制器

当前已上机载荷没有 fb_hz/fb_ca_hz，MiniIOMobileFramebuffer 默认按 60 Hz 节拍运行。新增 --display-hz 60/120，成对设置帧提交节拍和 CoreAnimation 刷新间隔，清单与离线校验严格匹配。120 Hz 候选只改变软件节拍，不宣称改变面板物理模式或达到 120 fps；需测真实交互帧间隔、GPU 编码与提交等待及面板锁存。

[K90 的同版本实测基线](https://github.com/iola1999/hackios-redmi-k90-annibale/blob/main/docs/analysis/2026-12-09-ui-gestures-120hz-baseline.md)区分桌面、资源库、通知栏和控制中心，并同时观察跟手和松手动画，本机后续采用同口径。本机原厂设备树 MDSS 位于 0x09800000，DSI0 位于 0x09ac0000、INTF 为 0x0998f000；K90 翻页源码使用 0x0ae00000，不能直接开启 fb_flip=2。当前仍为启动帧缓冲路径，显示活动查询没有本机硬件锁存统计，不能由帧计数冒充物理刷新率。

## 3. 壁纸链路证据

PosterBoard 正常存在，PRBPosterExtensionDataStore/61 的目录和数据库校验已成功，不能称整个存储缺失。SpringBoard 壁纸层树及快照 UIImageView 均无内容，未观察到 MercuryPosterExtension 进程。接下来定位原生配置选择、扩展注册/启动与快照链；不能将色块背景当作原生壁纸修复，也不能仅凭扩展尚未出现就修改着色器。

旧 lsprobe 只统计应用容器，遗漏本机实际打开的 mobile/Library/Application Support 共享存储。userland 64479a0 增加共享版本、扩展目录计数与数据库尺寸，只读观察。新 helper 包含 lsprobe 和 anntouch，两者不会在启动时自动运行。尝试在线推送诊断工具被 loader 命令白名单拒绝，未放宽权限或重试绕过。

## 4. SMC 枚举造成的空闲 CPU 负载

PerfPowerServices 的一条低优先级线程持续占用接近一个 CPU；三秒采样 2351 次，其中 2253 次在用户态。热点符号映射到 PowerlogLiteOperators 循环调用 libSMC 的 SMCGetKeyFromIndex。对本机 23G90 反汇编确认：SMC 操作 8 使用命令偏移 0x2a，状态偏移 0x28；返回 0xb8 才映射为 -4 并退出枚举，其他非零状态映射为 -3，调用方继续递增索引。

原 AnnibaleSMC 对所有键操作均返回 0x84，因此空表永不结束。kernel a36e789 将操作 8 返回值改为 0xb8，其余缺失键仍返回 0x84，没有伪造任何传感器数据。主机测试验证空表首个请求即可结束、其他 255 个命令保持原语义；完整 31 项测试、内核构建和候选离线校验通过。尚未真机验证 CPU/温度下降；sharingd 同样有显著累计 CPU 消耗，需继续排查，不能称待机功耗已修复。

## 5. 本轮切换与恢复阻塞

候选 local/images/payload-songyuan-display120-smc.bin 包含 SMC 修正、120 Hz 软件节拍与显示诊断 helper，保留已通过的触控及按键。尝试有序停止现运行内核后返回 returned-held，device 14（GPU）释放失败，未 stage 新候选、未发 reset。按工作约定停止设备命令并请求用户手动返回 Android。GPU 精确失败阶段未从本次 loader 返回摘要取得，仍不能宣告归还修复。

## 6. Dodge 对照与后续顺序

新增参考 [hakios_devices_dodge](https://github.com/wuxianlin/hakios_devices_dodge)，固定研究提交 a13be6fe2fc40fbb902229fea040fef010f9b9d7。其 README 描述 SM8750/Adreno830、iOS16.5 的 GL/Mesa 路线及 WCN7850 loader MHI 租约交接；本机是 SM8850/A840v2、23G90 原生 Metal，先比对通用生命周期修复及实际设备标识，不直接套 adreno8=23 gl=1 或 peach 固件。

| 顺序 | 验收项 | 当前边界 |
| --- | --- | --- |
| 1 | 原生壁纸、桌面/资源库帧率、通知栏/控制中心合成 | 桌面图标已显示；软件节拍候选未上机，MDSS 翻页待本机移植 |
| 2 | 空闲 CPU、温度、充电/电量、动态调频 | SMC 枚举候选已编译；电池温度返回无效占位，不能据此判断安全温度 |
| 3 | TrollStore 安装并启动测试应用 | 仓库已固定，安装器与应用执行尚未验收 |
| 4 | 双扬声器、音量、麦克风、触觉 | 需逐项核对本机 codec、功放、DSP 与 PMIC/马达证据 |
| 5 | Wi-Fi 重连、SIM 注册、后续通信 | 先核对实际无线芯片、PCIe/MHI、固件和校准数据，再启用设备路径 |

## 7. 用户补充参考与壁纸初始化候选

已核对用户补充的 dodge、xuanwu、pudding、data-a-live、UniXNU-myron 和 NativeAdreno-myron 的指定源码范围，固定提交和适用边界见 [图形参考核对](../analysis/GRAPHICS-REFERENCES.md)。pudding/data-a-live 证实 0xd0000000 为 DPU13 版本编码，实际 MDSS 基址与本机同为 0x09800000。NativeAdreno-myron 明确针对 A740，不作为 A840v2 的寄存器来源。

已编译 userland 17b4b07 的显式原生 PosterBoard 扩展提供者重试候选，并打包 local/images/payload-songyuan-poster120-smc.bin。仅对 23G90 且 knownExtensions 为空时走原生 provider/update 路径，限制次数，不使用 xuanwu 的固定 ivar 锁偏移或临时背景覆盖。尚未真机验证，不能宣称壁纸修复。此前的 GPU returned-held 恢复边界继续有效。

## 8. 120 Hz/SMC/壁纸候选首次上机

用户再次授权实机测试，已发现 Android 正常在线，从全新 RAM loader 启动 poster120-smc 候选，无刷写、无返回计时。屏幕截图确认设置的“关于本机”正常绘制，持久化 Data 与 Setup 完成标记跨启动保留。内核日志确认 IOMFBDisplayRefresh 120 Hz、frames paced at 120；这是节拍配置生效，不是硬件 120 fps 验收。当前没有本机 DPU 锁存计数，五秒混合静置/绘制窗口不得用作手势 FPS。

SMC 首版修正未消除 PerfPowerServices 热循环：五秒进程采样其累计 CPU 增长约 4.33 秒，sharingd 增长约 3.56 秒。再次采样仍见 libSMC/Powerlog 枚举路径，需补实际 user-client 返回值诊断；保留真实失败结果，不能宣称温控修复。主机算法测试通过不足以证明真机整个协议调用成功。

PosterBoard 扩展刷新回调已完成，但 knownExtensions 首次为 0；lsprobe 确认共享存储版本 61、Extensions 目录 6 项、数据库 49152 字节。存储子目录存在不等于提供者已完成注册，壁纸仍待进一步定位。当前 APFS 2179 次提交、67124 次数据完成，0 失败/慢速排空、无待映射/在途 I/O；不据此扩大为全部压力场景已修复。

用户建议参考 UniXNU Metal GPU 驱动。下一阶段优先核对 NativeMetal 后端契约、BO/IOSurface 生命周期、命令提交/完成和 GPU→DPU 栅栏，保留已能进入系统的基线作对照。当前 AIR/Mesa 为 GPU 执行的着色器转换路径，不等同 CPU 软件渲染；NativeMetal 也需要把 Apple 着色器适配到目标 GPU，不能仅按“原生/转译”名字预判性能。迁移以实际提交等待、编译耗时、逐帧结果和显示拷贝读数决定，不整体照搬 A740 驱动。

## 9. 壁纸工作线程与 SMC 协议观测候选

继续读取现运行内核，result 为 running 0 0。壁纸恢复仍只有启用日志，没有进入后续查询的诊断，因此不能将缺失输出当作成功刷新或已证实死锁。userland c571c1f 将显式恢复候选的有界定时任务移至全局工作队列，增加进入原生存储查询前的日志；继续使用原生方法自己的同步，不引入私有 ivar 偏移，也不生成替代壁纸。该修改待真机验收。

kernel 438bfd0 增加 kern.annibale.smc_protocol 只读统计，计数总调用、拒绝参数、索引终止响应、缺失键、最后 selector/command 与输入输出大小，避免每次请求刷屏。其目的是核对上轮 SMC 修正为何未消除 Powerlog 热循环，不把新增计数误报为功耗修复。34 项主机测试、内核编译、helper 与载荷离线校验通过。

候选 local/images/payload-songyuan-poster-worker.bin 已打包。准备切换时首次 getvar result 查询 20 秒超时，stop_sent=false、staged=false，未发 reset，按约定停止设备命令并请求用户手动恢复 Android。原始记录位于 local/rounds/songyuan-poster-worker。DPU 零拷贝和 NativeMetal 前端迁移仍未完成，不将这次诊断候选当作图形性能改善。

## 10. 原生壁纸角色观测与扫描页导出（2026-12-14）

继续离线实现，userland 3b050a2 在原生扩展发现后报告 supportedRoles 与每个角色的 posterConfigurationsForRole:error:，限制最多八个角色；只读区分“没有扩展”和“扩展已注册但没有海报”，不创建替代背景或覆盖用户设置。工作线程恢复候选仍未取得新一轮真机证据，壁纸未解决。

kernel 7ba00e1 实现已持有 IOSurface 的真实 4 KiB 物理页导出，供下一阶段显示 SMMU 导入，详见 Native Scanout 计划。内核和用户态已编译，载荷 local/images/payload-songyuan-native-pages.bin 离线校验通过。没有访问设备、重启或修改 Data；上轮 USB 查询无应答后的恢复边界继续有效。NativeMetal 替换、DPU 零拷贝与实际 120 fps 均保持未完成状态。

## 11. 最新候选实机：扩展发现仍为空，SMC 原假设被否定（2026-12-14）

设备 Android 在线后，从全新 RAM loader 启动 native-pages 候选成功，截图确认桌面正常但壁纸仍黑。壁纸工作线程执行、三轮 updateExtensionsAndNotifyWhenComplete 回调完成，attempt 0..3 的 knownExtensions 始终为 0；因此问题已收敛到原生扩展注册/提供者发现，尚不能通过重试消除。共享存储版本 61、Extensions 子目录六项、数据库 49152 字节仍可读取，磁盘目录存在不代表运行态扩展已注册。lsprobe 的 poster_service 查询为 absent/1102，仅代表其自身 bootstrap 查询结果，不等同 PosterBoard 进程不存在。

关键反证：两次 kern.annibale.smc_protocol 的 calls、malformed、index_end、missing 均为 0，而 PerfPowerServices 在约三秒内累计 CPU 增长约 3.42 秒。先前“错误枚举终止状态导致当前高 CPU”的因果判断被实机否定：libSMC 热路径并没有到达这个 AppleSMCUserClient。下一步检查服务匹配、打开连接与用户客户端创建失败，不能继续把 0xb8 返回值修正写成已解决发热。已有首版候选保留为失败实验记录。

DPU 仍读到约 120 Hz 扫描，但本轮 tear 差值异常回绕，不能用该值推算刷新率或将其作故障结论；后续探针应核实该寄存器语义。零拷贝仍关闭。APFS 1749 次提交、46764 次完成、0 失败/慢速排空，无待映射/在途 I/O。设备保留 running，未 stop 或重启，原始记录位于 local/rounds/songyuan-native-pages。

## 12. 壁纸扩展注册链的最新实测（2026-12-14）

最新候选载荷进入桌面，截图仍无壁纸。PosterBoard 工作线程确实进入原生 store lookup，执行 attempt 0..3；每次 updateExtensionsAndNotifyWhenComplete 回调成功返回，但 knownExtensions 仍为 0。共享 launchd cache 中确实保留 AppExtensions 733 项和 SystemLibraryTreeState 3157 项，且缓存包含 MercuryPosterExtension.appex 的 bundle 信息（com.apple.MercuryPoster、PRSupportedRoles=PRPosterRoleLockScreen、EXExtensionPointIdentifier=com.apple.posterkit.provider）以及 extensionkitservice 条目。因此缺口已从“缓存丢失”收敛到运行态 ExtensionKit/PlugInKit 注册或服务启动，不再继续盲目重试。

尝试重启 extensionkitse 的 annsh 命令未完成，已中止；没有继续重启 lsd、PosterBoard 或复位设备。当前设备仍运行，设备命令暂停。下一步应增加 ExtensionKit service 的 bootstrap/launch failure 诊断，核对 extensionkitservice 的 job 是否能执行其 OS cryptex 路径，再决定是否补一个严格匹配原缓存的 XPC 服务入口。不能把写入 AppExtensions plist 或手动伪造 knownExtensions 当作修复。

## 13. LaunchServices 重建时序探针与当前边界（2026-12-14）

共享 launchd cache 的 AppExtensions/SystemLibraryTreeState 保持完整，但运行态 PosterBoard knownExtensions 为空；init_mount.inc 只有在 OS cryptex graft 首次完成且 `/private/var/db/.annibale-cryptex-grafted` 不存在时，才删除每个移动用户容器中的 LaunchServices `.csstore` 让 lsd 重建。新增 lsprobe 只读报告该 marker 及 InternalDaemon 缓存目录，下一轮用它区分“marker 过早保留/缓存未重建”和“ExtensionKit service 注册失败”。没有自动删除缓存或重启 lsd，避免破坏持久化 Data。

NativeMetal/DPU：AdrenoMetal 的 bridge/scanout 契约已用于对照；本机已具备 GPU fence 等待和 IOSurface 4 KiB 页导出，仍未写 display SMMU/SSPP，未启用 zero-copy。当前设备命令在读取运行态目录时卡住，已停止继续查询，保留桌面运行状态。

## 14. 校正注册假设并加入独立 Mercury 查询（2026-12-14）

继续离线核对发现，com.apple.lsd.system 是原缓存中的任务，但受 LaunchServices/system_session_lsd feature flag 控制；目标原厂 LaunchServices flags plist 未提供该开关。不能从 helper 缺少该任务推断需要强制启用，也不能从注册为空直接认定 cryptex marker 错误。此前两项均保留为假设，没有删除数据库、改 feature flag 或额外启用 lsd。

userland 3f00010 新增 lsprobe --wallpaper-registry，专门校验 Mercury 原生 bundle/executable/extension point，并调用 LSPlugInKitProxy 的 plugInKitProxyForIdentifier: 查询实际注册对象。该 selector 已从目标 23G90 CoreServices 字符串确认；调用前校验运行态方法签名，用 NSInvocation 避免未经确认的 ABI。单独命令不输出全应用列表，可区分磁盘存在与注册缺失，并保留查询开始、缺失 API、异常和代理结果。该命令只读，尚未真机运行，不能宣称注册修复。

kernel 5defc64 修正子表面的扫描页导出边界，额外要求导出尺寸不超过 backingLength；父描述符更大也不允许导出相邻区间。实际生产函数测试覆盖该拒绝路径。新载荷 local/images/payload-songyuan-mercury-registry.bin 已构建并离线校验，NativeMetal 前端与 DPU 写入仍未接通。本轮未访问设备，沿用上轮命令无应答后的停止边界。

## 15. Mercury 独立查询首次实机与 APFS 复发（2026-12-14）

用户确认已回 Android 后，从全新 RAM loader 启动 mercury-registry 候选，annsh 和日志可用，result 为 running 0 0。独立查询确认 Mercury 的 Info.plist、可执行文件、bundle ID com.apple.MercuryPoster 和扩展点 com.apple.posterkit.provider 存在；随后报告 proxy_api=unavailable-or-signature-mismatch，退出 1。该结果不表示代理不存在：仅有 selector 字符串不足以确认公开类方法及签名，后续必须输出实际 class/selector/signature 再决定调用，不能据此宣布注册缺失。

本轮 APFS 复发：1328 次提交时累计 136 failed、136 slow drains，最长数据等待 30001 ms，日志多次出现未发送映射与零在途写入/no I/O progress；采样结束 pending maps/I/O 为 0、data error=0，不抹去已失败提交。此前若干正常运行轮次的零失败不能扩大为彻底修复。暂不删除缓存、重建注册或更换图形后端，以免把存储阻塞当成单一壁纸故障。设备保留运行，没有 stop/reset、格式化或重写 Data。证据位于 local/rounds/songyuan-mercury-registry。

## 16. 壁纸发现与实际帧率（2026-12-14）

已比较 K90 工作区 8ea9488、内核 1f184a6d 和用户态 bd79f16。内核 1f184a6d 修正新增 ESP 补丁在清单中的路径。此批内核和用户态差异主要涉及蜂窝、QTEE、发布打包及 K90 的载荷地址。G37、G38 仍是上游跟踪项。本机维持已知构建基线，仅复用与本轮显示相关的 Mercury Metal 注册和立即呈现方案。[K90 v0.3.0 发布记录](https://github.com/iola1999/hackios-redmi-k90-annibale/blob/8ea948825a58239b7565528f780cff44a99c214b/docs/progress/2026-12-13-release-v0.3.0.md)

前版尝试的 LSPlugInKitProxy 类方法在真机不存在。改用经 ABI 校验的 LSApplicationWorkspace 插件查询后，真机返回 1 条 com.apple.MercuryPoster 记录。新 RAM 辅助卷通过离线校验，真机 init 已加载 Mercury 专用 Metal 注册配置。PosterBoard 列表仍为空，进程列表尚无壁纸扩展，主屏截图黑底。后续需定位 PosterBoard 与 ExtensionKit 之间的发现和启动失败。原生壁纸端到端尚未验收。[K90 Mercury 渲染记录](https://github.com/iola1999/hackios-redmi-k90-annibale/blob/8ea948825a58239b7565528f780cff44a99c214b/docs/analysis/2026-10-31-mercury-wallpaper.md)

本轮 GPU 工作在 222 MHz 档位。候选 `fb_beat=0` 后，取样窗口的软件节拍等待为零。滑动附近日志的 5.028 秒窗口呈现 193 帧，平均 GPU 等待 5.6 ms、呈现处理 1.1 ms。该窗口包含非连续滑动和过渡，不能作为 120 fps 验收。由本机原厂设备树核对 578 MHz、RPMh 档 0x80 和总线档 3，已生成只改变 GPU OPP 的对照 RAM 载荷。持续调频、终端帧率、DPU 零拷贝和 NativeMetal 替换仍待验收。[K90 提交时序对照](https://github.com/iola1999/hackios-redmi-k90-annibale/blob/8ea948825a58239b7565528f780cff44a99c214b/docs/analysis/2026-11-02-120hz-after-gpu-clock.md)

最新载荷通过 36 项主机测试和镜像离线校验，实机 RAM 启动进入桌面。快照时 Data 累计 1319 次提交且无失败、慢速排空或待完成写入。该快照仅证明本轮未复现此前故障。运行态 USB inbox 已用八次合成滑动验证。停止后 loader 返回 returned-held，设备 14 的 GPU 资源仍被保留。尚未发送第二个载荷，需从 Android 重新启动对照版。
