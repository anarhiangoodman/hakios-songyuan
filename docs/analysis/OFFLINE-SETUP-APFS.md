# songyuan 离线故障审计（2026-12-12）

## 1. 本轮范围与结论

本轮没有调用 ADB/Fastboot，没有启动手机、写入 Data 或系统卷、修改 GPT，也没有推送仓库。依据已保存的运行日志、匹配系统共享缓存及当前固定源码审计。0017 修补了可复现的 APFS 映射记账缺陷，已编译和主机测试；不能据此声称真机超时已消失。Setup 白屏根因尚未闭环，已补齐下一轮需要的定向日志；没有跳过 Setup、伪造激活或强行显示桌面。

## 2. Setup 场景

上一轮 SpringBoard 完成 startup、成为 screen owner 并移除 BootUI；照片只有状态栏、Home 指示条和白色主体。Setup 进程存在，其主线程在正常事件运行循环；一个工作线程处于 DeviceManagement/Catalyst 中断回调的日志等待。该回溯不足以证明主线程死锁，也不足以将白屏归因于 Metal。Keychains 所有权修复后 mobileactivationd 已保持运行，不能继续用此前的 keychain SIGTRAP 解释所有后续症状。

核对启动缓存，mdmd、profiled 和 mobileactivationd 的服务项存在；Setup 并非缓存中的固定 LaunchDaemon，而由系统动态启动。因此只给缓存中的服务增加 OS_ACTIVITY_DT_MODE 不会覆盖 Setup。新增 tools/build-runtime-payload.py 的 --setup-diagnostics 使用现有 kern_exec 支持，设置 applog=1 与 applog_name=Setup,mobileactivationd,mdmd,profiled,dmd,securityd；目标进程得到 OS_ACTIVITY_DT_MODE、ACTIVITY_LOG_STDERR、CFLOG_FORCE_STDERR，标准输出错误转到控制台。没有修改 Setup 的业务状态或生命周期。该参数增加日志开销，不应作为长期性能基准配置。

下一次在线验收应同时取得 Setup 场景连接/中断错误、前台 scene 状态、Setup 和服务端线程、APFS 统计及合成提交；先判断无场景内容还是有内容却未呈现。必须以实际设置页面或桌面图像验收，不能只看 SpringBoard PID。诊断候选尚未执行，所以当前没有新的场景错误码可用于确定性修复。

## 3. APFS 写回候选修复

审计 apfs_vnop_blockmap 与 XNU vfs_cluster.c：cluster 取得映射之后仍可能按向量容量和页边界缩短本次 I/O；原实现却提前登记完整请求范围，可能把没有实际提交的尾部永久留在 wm_map。此前真机日志出现少量一块的剩余映射，并伴随 17 次慢速排空和提交失败，与此类问题相容，但尚不能排除其他路径。

0017-songyuan-apfs-mapping-bounds.patch 将写映射限制在当前 VM 页剩余范围，分配、返回长度和待提交登记使用相同上限。登记表满时先保留容量再分配，超时返回 EBUSY，保留所有未完成记录；移除了原先直接忘记一条未送出映射的行为。未提高超时、未忽略错误、未改变只读 OS/SystemOS 窗口。满表等待仍有固定上限；若其他未提交路径存在，仍会正确报错而非假装提交成功。

新增 tests/test_apfs_mapping.py 从实际补丁后的生产源码提取 reserve/add 与范围表达式编译运行，使用 ASan/UBSan 检查满表拒绝时记录未丢失，并验证不同偏移和大小不跨 VM 页。15 项测试通过，完整内核构建成功，候选启动契约校验通过。仍需真机验证映射最终清零、sync/rename/unlink/WAL 写回、重启后一致性以及吞吐影响；不把主机测试称为 APFS 全面正确性证明。

## 4. 触控审计

当前是 songyuan 的 FocalTech 0x5883 SPI/GPI 候选，不是 K90 Goodix：QUP4 SE0 0x01a80000，面板坐标 1200×2608，事件归一化到 0–65535。报告缓冲区按最多 10 个触点分配，触点数量和 ID 有边界检查。格式 2 与旧格式的解释仍需本机报告核对，不能仅凭数组有界认定协议已正确。

驱动线程持续轮询，尚无完整的线程退出、SPI/GPI DMA 停止和资源归还契约；因此默认编译门禁与启动参数门禁继续关闭。touch_poll_us 未限制极值，也是实验入口的待修项。当前 payload 不含 songyuantouch 参数。需要先实现并验证 quiesce，再测试按下、移动、抬起、多点、坐标缩放和返回 loader；离线无法验收触感或误触。

## 5. GPU 与 Metal 审计

A840v2 已有本机芯片与固件路径、SMMU、GMU、提交与停止逻辑，先前真机通过原生 Metal blit/readback 和 backboardd 合成；这些不是本轮新增实测。当前仍是保守 OPP、单核运行和 GOP 显示，不代表 Android 的最高 GPU 频率或 120 Hz 已启用。已有 GPU 归还故障注入测试不等于所有场景下都可复用 loader。

线性 IOSurface/关闭 Medina 压缩是当前策略；ASTC、所有纹理和 render pipeline、壁纸扩展、应用冷启动以及资源回收并未完整验收。Setup 白屏尚无证据证明 GPU fence 是阻塞点，不应盲改频率、强制更多特性或把 Metal blit 成功当成完整兼容。后续需在真实 Setup 场景中分别核对 drawable 内容、present、fence、格式与 IOSurface 生命周期。

## 6. 三个仓库的提交方式更新

用户随后要求直接提交 kernel/userland，不再导出源码作为交付。现已将累计本机修改直接提交到各自 songyuan 分支，并更新父仓库子模块指针和 sources.lock.json；上游基线另存为 upstream_commit。patches/ 是历史记录，prepare-runtime.py 识别集成提交后不再重复应用，stage1 仍从原始基线准备。TrollStore 没有混入无关修改，审计结论仍是尚未移植/编译，其系统应用替换式持久化与当前只读 OS 布局不兼容。

TrollStore 审核覆盖顶层构建流程、TrollStore/Makefile、RootHelper/Makefile、RootHelper/main.m 与 ChOma 依赖声明，不代表逐行审完全部源文件。当前 app/helper 默认 arm64、SDK 16.5/min 14，需要独立检查 arm64e 与 26.6.2 私有 API。ChOma 未初始化、Theos 未准备，不能靠 DISABLE_SIGNING 声称已适配。

## 7. 后续触控工作

旧版触控参考、已提交源码、PRAM 校验、离线编译与剩余真机验收详见 [触控记录](../progress/2026-12-12-touch.md)。本次不发送 stage、不重启手机。预算为零的触控候选不含定时返回；通用 loader 二次启动故障没有被宣称修复。
