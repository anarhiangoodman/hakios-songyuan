# songyuan 适配进度

## 1. 当前结论

更新时间：2026-12-13。已按用户授权完成独立 darwin 16 GiB / darwin_var 32 GiB / darwin_nvram 32 MiB 重划，Android 保留约 418 GiB；系统与 Data 全分区 SHA-256 读回匹配。新布局真机通过只读 OS/SystemOS、根切换、32 GiB Data 可写挂载与原生 launchd/SpringBoard/backboardd；尚在白苹果进度条，未进入桌面。A840v2 原生 Metal blit/合成及软件 SPI 触控 DOWN/MOVE 到 input26 已验证；GPI TX 复位、APFS 写回超时、Setup 场景仍待解决。

## 2. 分层状态

| 层 | 旧恢复基线 | 新 K90 基线 |
| --- | --- | --- |
| 原厂硬件清单 | SM8850、MPIDR、GIC、1200×2608 已核对 | 配置已整理，平台补丁已编译 |
| UEFI | songyuan 固件曾 RAM 启动成功 | 本轮复用已验证 FD，未移植 K90 的 annibale UEFI |
| loader/USB | 日志与载荷上传可用 | 平台、屏幕、日志、只读命令限制真机通过 |
| 自动恢复 | 旧 loader 曾可回 Android | PSCI 修正版真机往返通过；看门狗失联兜底未单独验收 |
| SHNGROOT 根卷 | 现有 unixnu 的 OS/SystemOS 只读挂载和切根通过 | OS 切根、SystemOS graft 与共享缓存绑定真机通过 |
| Data | 旧 unixnu 尾部 16 GiB 已验证持久化 | 新独立 32 GiB 已部署、摘要校验、真机可写挂载；写回超时未解决 |
| launchd/桌面 | 原生用户态已运行 | 新布局 launchd/SpringBoard/backboardd 运行，迁移中白苹果，桌面未验收 |
| GPU/Metal | 历史 840v2 接入未达预期 | 本机原生 Metal blit/readback 与系统合成通过，完整兼容/120 Hz 未验收 |
| 触摸 | 历史 FocalTech 8 字节点解析 | 软件 SPI/PRAM/真实 DOWN/MOVE 到 input26 通过；GPI TX 复位、UI/多指待验收 |
| Wi-Fi/音频/相机/基带 | 不作完成声明 | 全部关闭，待独立识别与移植 |
| TrollStore | 未验收 | 固定源码，未构建或安装 |
| 实时 shell | 旧日志通道不能代替 shell | annsh ps 真机完成并返回 exit 0 |

## 3. 现有设备存储

当前为 darwin/sda35 16 GiB、darwin_var/sda36 32 GiB、darwin_nvram/sda37 32 MiB，旧 unixnu 已删除。系统盘内部保留已校验 SHNGROOT v2 OS、SystemOS、OS.vroot、SystemOS.vroot；Data 新建空白 APFS。主备 GPT、F2FS 段数与新分区容量已核对，Android 正常重启。详情见 [独立分区记录](plan/SEPARATE-DISKS.md)。旧 unixnu 尾部部署工具不适用于当前布局。

## 4. 当前阻塞与下一步

1. **P0 自动恢复**：stage1 → Android 往返已通过，前后根卷预检一致；失联看门狗兜底仍待独立验证。恢复失败仍停止下发命令，保留现场。
2. **P1 SoC 平台**：按 SM8850 移植 XNU 平台、中断、CPU/返回 loader 与安全的设备关闭路径，先单核、帧缓冲验证。
3. **P2 根卷与调试**：新基线接入 unixnu/SHNGROOT 的 OS/SystemOS 只读窗口，接通 annsh 实时命令邮箱，再移植启动用户态和 RAM Data。
4. **P3 桌面与外设**：定位原生框架契约，再逐项适配触摸、A840v2 图形及其余外设。120 Hz、壁纸和应用兼容性分别验收。

早期设备离线时，首次内核预检曾在任何重启或载荷传输之前停止。离线候选和复现步骤见 [运行态构建](BUILD-RUNTIME.md) 与 [本轮记录](progress/2026-12-12-runtime-candidate.md)。

SystemOS 挂载点修正版已通过新目录补丁应用、loader/用户态重建、两个 APFS 独立结构及逐文件校验，未再次启动设备。详见 [离线校验记录](progress/2026-12-12-offline-validation.md)。

随后三轮限时真机测试已通过 SystemOS 与原生用户态启动，目前阻塞为 WindowServer 无法初始化 Metal/OpenGLES；本批结束已返回 Android，详见 [用户态定位](progress/2026-12-12-native-userland.md)。早期候选失败记录保留，以上述后续结果为当前状态。

详细边界见 [移植计划](plan/PORTING.md)，首轮实测见 [阶段记录](progress/2026-12-12-bootstrap.md)。

## 5. A840v2 图形路径（2026-12-12）

已根据本机 Android DT 和 sysfs 证据整理 SM8850 Adreno 840v2 后端：GPU 节点为 `qcom,kgsl-3d0@3d00000`，芯片 ID `0x44050a01`，固件命名沿用本机匹配的 `gen80200_*` 清单。新增 `0003-songyuan-a840v2-probe.patch`，把历史 A840v2 代码拆成小于 1200 行的片段并接入 XNU 文件清单；编译通过。

初始补丁只允许 `adreno=1 adreno_return=1` 的只读 L1 探针。它读取 cmd-db、GCC 状态和 GPUCC 识别信息，不主动打开时钟、不加载 GMU、不启用 DMA、不注册 Metal 服务；`adreno>1`、`gpu=1` 仍拒绝。A830 的多上下文接口尚未冒充为 A840v2 能力，提交、SMMU、GMU、cache/fence 和停机归还仍需逐项验证。

Android 侧已复核设备为 `songyuan` / `Adreno840v2`，频率表最高 1.2 GHz，DT 芯片 ID 与内核常量一致。新增 `--gpu-probe` 载荷选项和离线参数校验；随后完成一次限时 RAM 启动：L1 PASSED，GCC cfg_ahb=`0x08000001`，GPUCC cx_gdscr=`0x0222f801`，未开启 GMU/DMA。内核返回 loader（`returned 26357 0`），Android 重新枚举且根卷清单前后一致；未修改 unixnu、GPT 或持久化数据。

## 6. CX 电源往返验证（2026-12-12）

新增独立 `0004-songyuan-cx-power-probe.patch`。`adreno=2` 只测试 CX GDSC 上电与回滚，不执行历史 L2 的 GMU/SMMU 重置，不打开分支时钟，不加载固件，不启用 DMA。上电前要求继承电源域关闭且分支投票空闲；首次写入前标记所有权，回滚失败时返回 held reason 14，禁止将资源按普通返回释放。

真机首轮上电 PASS（gdscr `0xfa22f800`、hw `0x82000202`），回滚 PASS（hw `0x2600000a`）；内核返回 `returned 26409 0`。设备已重新枚举为 Android，SHNGROOT 清单与启动前一致。仅证明 CX 电源循环，不能外推为 GMU、SMMU、提交或 Metal 已工作；高于 L2 的阶段继续关闭。

离线检查包括新目录补丁应用、完整内核编译、载荷/APFS 契约检查和 10 项测试。新增实际探针 C 代码的 ASan/UBSan 故障注入，覆盖正常回滚、上电超时回滚、继承投票拒绝及回滚失败保留资源。下一阶段需验证本机固件、GMU/SMMU 停机与新 AnnibaleGPU 接口契约。

## 7. GMU 固件边界（2026-12-12）

本地 gen80200 GMU、SQE、AQE、ZAP 四个文件与恢复基线 SHA-256 一致；GMU 23 个记录完整结束，无尾部残片。修复 GMU 加载器拒绝截断头部和跨 TCM 窗口的数据，保留真实固件的单字节版本元数据。补丁 0005 已编译，检查工具不复制或分发固件。GMU 上电、SMMU DMA 与 Metal 仍未验证，不能用文件校验代替启动成功。

## 8. GMU/SMMU 寄存器真机识别（2026-12-12）

新增 0006 独立寄存器探针，CX 上电后临时打开 AHB/SMMU 分支，只读寄存器，不释放 CM3 复位、不配置转换、不加载固件。GMU reset=`0x1`，version=`0x6a2e98bd`（仅记录读值，不据此认定运行固件版本）；SMMU ID0=`0x4c017e18`、ID1=`0x40000015`、ID2=`0x00005511`。分支投票恢复、CX 回滚 PASS，返回 `returned 26518 0`，Android 重新枚举与根卷清单一致。手机停留在早期 loader 画面后回 Android 是本轮主动返回的行为，尚未进行桌面测试。

首次主机预检把 ADB daemon 启动提示混入设备代号，因而在重启前停止；transport 已分离 ADB 标准输出与诊断输出并保留原始日志。下一阶段为 SMMU 上下文所有权/归还、GMU 固件加载与真实 fence，不跳过这些契约启用 Metal。

## 9. SMMU 资源归还修复（2026-12-12）

0007 补丁修复旧后端忽略 TLB 同步结果的问题：解绑 SMR/S2CR、关闭上下文及 TLB 同步都成功才清除 active；失败保留所有权、电源和 loader 内存。初始化不再重置继承的活动上下文，首次寄存器写入前标记所有权。完整 XNU 编译与新目录补丁应用通过；实际 teardown C 代码以 ASan/UBSan 注入 TLB 超时、寄存器写入失败和 MMIO 缺失，验证失败不释放。此轮仅离线修复，没有新增设备启动；GMU/DMA 仍关闭。

## 10. GMU SMMU 上下文往返（2026-12-12）

本机 DT 确认 GMU SID 5；0008 在 CM3 保持复位时创建 bank 1 / slot 2 上下文，仅映射一页测试内存。真机 SCTLR 读回 `0x67`，SMR `0x80000005`，S2CR `0x1`；软件页表遍历匹配物理地址，上下文关闭、TLB 同步和 CX 回滚通过。返回 `returned 26771 0`，Android 重新枚举，根卷清单未变。ID0 的 ATOSNS=1，不支持非安全 ATS 查询；没有执行该查询，也不宣称硬件 DMA 转换已验收。下一步须在匹配固件加载后以真实 GMU 访问验证，当前不启用 Metal 服务。

## 11. GMU 固件与 HFI（2026-12-12）

三轮限时 RAM 测试通过：复位中加载 gen80200，TCM 读回 bad=0，版本 `0x50030027`；GMU 启动 fw_init=`0x100`、HFI status=`0x1`；18 个 GPU/4 个 GMU 性能档、带宽表、CORE_FW_START、START 和 PREPARE_SLUMBER 均获响应。三轮均完成上下文解绑、电源回滚、Android 重新枚举和根卷清单对比。最终返回值分别为 `returned 26804 0`、`returned 26994 0`、`returned 27433 0`。

新增经摘要核验的 RAM 固件辅助卷构建工具，不分发固件。A840v2 单上下文 AnnibaleGPU ABI 已编译接入：实际 scratch fence 和 RPTR 供完成/进度判断，map commit 执行 TLB 同步，未验证的抢占、中断及恢复不作支持声明，图形服务继续关闭。下一批验证 GX 与 CP，然后接入用户态 Metal。

## 12. GX 与 CP 真机自检（2026-12-12）

本批三轮：GX 222 MHz 上电、idle 和休眠关闭通过；首次 CP_ME_INIT 消费 ring 但 RBBM 忙，停止自检并完整回 Android；单独加入本机 SCM GPU_INIT_REGS（st=0、ans=0）后，CP_ME_INIT 与真实 CP_MEM_WRITE=`0xc0ffee00` 通过。GPU context bank 0 / slot 3 / SID 0 与 SQE 装载通过；CP bus halt、GPU/GMU 上下文解绑、休眠、GX 关闭和 CX 回滚均通过。最终返回 `returned 28403 0`，各轮 Android 重新枚举且根卷清单一致。GPLL0 仅恢复本轮 GPU 投票位，不覆盖其他用户。下一批验证非安全提交与 fence，再接图形服务。

## 13. 非安全提交与 fence（2026-12-12）

未认证时非安全 CP 写入失败，停机后回 Android；按本机 DT 的 ZAP reserved region `0x9959a000+0x2000` 核验 ELF 段并执行 PAS_INIT_IMAGE、MEM_SETUP、AUTH_AND_RESET 后，各调用 st=0、ans=0，非安全写入 `0x5ec0ff00` 通过，间接 IB 写入 `0x1b000012` 通过，framed BR/BOTH fence 1/2 与对应内存字均通过。PAS 错误不再当作已认证，所有段在写入前检查范围；没有跳过安全模式检查。设备各轮成功恢复 Android，根卷未变。下一步为完整寄存器初始化、图形服务及 Metal 用户态。

## 14. AnnibaleGPU 运行态（2026-12-12）

完整 A840 寄存器初始化读得 slices=7、chip ID=`0x44050a31`，初始化后 BR/BOTH fence 仍通过。AnnibaleGPU 服务注册成功，保持运行直到原生 launchd 与 annsh 启动；90 秒预算结束后 service stop PASS（slumber ACK），返回 `returned 419869 0`。Android 与根卷清单复核通过。WindowServer 仍无法初始化 Metal/OpenGLES；该辅助卷还没有 AIR/Metal 库，下一批补齐。

## 15. 原生 Metal 首次渲染（2026-12-12）

固定 Mesa 26.2.5 经摘要核验、严格补丁应用后使用 arm64e SDK 构建 AIR；AnnibaleMetal bundle 与其库加入 RAM helper。真机 MTLCreateSystemDefaultDevice 成功，Metal blit fill/readback PASS（status=4），backboardd 打开 AnnibaleGPU 并提交多批渲染。当前新阻塞为 CoreAnimation 请求 &BGA lossless IOSurface，被线性 BGRA 导入检查拒绝；没有将压缩格式伪装成线性格式。后续候选提前在 RAM Data 发布 CAEnableIOSurfaceCompression=false，并延后截图捕获。桌面未验收。

## 16. 系统合成第一帧与剩余 BootUI（2026-12-12）

在 RAM Data 的 root/mobile 偏好中于 launchd 前设置 CAEnableIOSurfaceCompression=false 后，&BGA 拒绝循环消失，backboardd 使用线性 BGRA 表面连续提交并完成数千个 command buffer，完成错误为 0。MiniIOMobileFramebuffer 在约 22 秒显示 first_frame，收到真实 1125×2436 系统 swap 并输出到本机 GOP；照片确认系统白苹果与进度条。当前尚未进入桌面，BootUI 日志为 No explicit screen owner。90 秒限时运行结束正常 service stop PASS，返回 `returned 477864 0`，Android 与根卷检查通过。下一轮收集 SpringBoard 线程等待点，继续定位启动依赖。

SpringBoard 线程诊断轮已获取主线程与工作线程回溯，主线程等待在共享缓存调用链中；backboardd 保持渲染，尚未出现桌面。原始地址、线程与进程清单仅保存 local/rounds/songyuan-boot-threads，下一步按匹配共享缓存符号定位调用链。测试中的 transport 单元用例已隔离 flock，避免与正在运行的设备测试争锁。

## 17. SpringBoard 等待链定位（2026-12-12）

只读复制当前 SystemOS 到 local 并提取匹配共享缓存，解析 SpringBoard 主线程：FBSystemShellInitialize → BackBoardServices → BoardServices → 同步 XPC。backboardd 对应工作线程停在 DataMigration 的 _DMPerformMigration 与同步 XPC，日志确认 DMPerformMigrationIfNeeded 尚在执行。因此 BootUI 未接管的直接阻塞在迁移服务，而不是 GPU fence。com.apple.datamigrator 与迁移插件进程仍存活；下一步收集其线程与插件状态，修复真实依赖，不跳过迁移或屏幕登记。缓存、用户态地址与原始日志仅保留忽略目录。

迁移服务诊断轮返回 `returned 725620 0`，Android 与根卷复核通过。datamigrator 工作线程同步等待插件，com.apple.migrationpluginwrapper 的执行线程在私有插件映像中等待信号量；其余迁移工作排队等待。已扩展诊断记录插件 maps，以便将插件 PC 对应实际文件；尚未修改迁移行为。

## 18. 系统应用迁移与资源限制（2026-12-12）

插件映射确认 SystemAppMigrator，等待点为取消 App Store 请求的约 45 秒信号量等待；延长运行后迁移继续并出现应用登记失败，最终 RAM Data 达到默认 1536 MiB 上限、SQLite 报满。0013 新增显式 songyuan_ramdata_mb 实验参数，容量最多为物理 RAM 一半，默认仍为四分之一。3 GiB 候选完整编译与补丁应用通过，实测迁移推进后进入更多图形工作，但出现大量 IOSurface（约 1 GiB）、GPU VA 无空闲跨度及内存压力，未进入桌面。该容量参数不默认启用，不能称为已解决。两轮 240 秒测试均正常停机返回 Android，根卷清单一致。下一步需定位新迁移图形工作及表面生命周期，不能以增加内存或跳过迁移替代正确实现。

## 19. unixnu 持久化 Data 候选（2026-12-12）

用户授权后，完整备份并确认 unixnu 16–32 GiB 尾部全零，原系统卷清单不变。已建立独立 16 GiB APFS Data 镜像，完成可写检查；0014 内核/loader 与用户态 0002 增加固定范围写入、flush 错误传播、读回校验及显式 Data 挂载。候选编译、补丁复现和离线启动契约检查通过，既有 14 项测试通过。Data 已写入独立尾部并通过全量 SHA-256 读回验证，原根卷清单与首块不变；真机持久化启动仍在验收，不代表进入桌面；细节见 docs/plan/PERSISTENT-DATA.md。

## 20. Data 部署与剩余 APFS 安装阻塞（2026-12-12）

独立 16 GiB Data 已成功部署，完成全量读回摘要与原根卷复核。三轮限时启动正常返回 Android，检查目录跨启动保留，Data 不再使用 RAM，运行中约 4.8–5 GiB 可用内存。尚未进入桌面；安装迁移停于 IXPlaceholder/InstallCoordination，多个 rmdir/unlink 等待同一内核对象，同时出现 APFS 两个 blockmap 映射未送出导致提交超时。下一项应修复删除/cluster 写回的真实生命周期，不能跳过迁移、丢弃映射或将早期零失败统计当作整轮无故障。原始证据保留 local/rounds/songyuan-persistent-data-*。

## 21. 长轮迁移推进与 MDM 等待（2026-12-12）

900 秒长轮正常结束、GPU stop PASS、Android 与根卷复核通过。后期 APFS 约 1.69 万次提交，采样为 0 失败及 0 慢速排空。内核栈证明安装阶段仍在实际写入，不能认定此前删除等待是死锁。插件 PC 重新按映射核对，当前停在 MCMDM 的 migrateMDMWithContext:completion: 同步调用；AccessibilityDataMigration 仅为同时加载的插件。mdmd/profiled 已存在，正在收集它们于请求发生时的线程。0015 为按需睡眠线程内核栈诊断，不修改迁移或存储语义。

## 22. mobileactivationd 迁移退出修复（2026-12-12）

0016 退出诊断捕获 SIGTRAP 与 Migration failed → Failed to query keychain。原厂 APFS 元数据确认 Keychains 应为 UID 64、GID 0、0755，模板却生成 root:root，securityd 无法建立数据库。用户态 0003 修复新建模板及既有 Data 目录所有权；真机已生成 keychain-2.db/WAL/SHM，mobileactivationd PID 64 保持运行，未再见原迁移陷阱。当前无定时返回并保持运行，桌面尚未验收；APFS 统计另见 6 次提交失败/慢速排空，仍待修复。14 项测试、离线契约与补丁应用通过。

## 23. SpringBoard 接管屏幕与 Setup 白屏（2026-12-12）

Keychains 权限修复后，同轮日志确认 SpringBoard 完成启动、成为屏幕 owner 并移除 BootUI。用户照片出现状态栏和 Home 指示条，但主体白屏；进程清单有 Setup，尚无桌面图标，不能验收桌面。Setup 主线程在运行循环，另有 DeviceManagement/Catalyst 的中断回调日志等待；还需查清设置向导场景。APFS 统计累计 17 次慢速排空/提交失败，存在少量 blockmap 范围未送出，不得将数据写回视为已修复。最后一次 ps 命令 USB 超时，停止写入与复位尝试，保留原始证据于 local/rounds/songyuan-keychain-owner。

## 24. 离线 APFS 与 Setup 审计（2026-12-12）

本轮无设备访问。0017 限制写 blockmap 登记到 VM 页边界，满表预留失败返回 EBUSY 而不再忘记未完成记录；完整内核编译、15 项主机测试及 payload 离线契约检查通过，尚未上机确认写回超时消失。Setup 动态启动未被 LaunchDaemon 日志覆盖，新增 --setup-diagnostics 定向接入现有 exec 日志能力；白屏根因仍待场景错误和服务回溯闭环。三个源码副本可离线导出，明确区分已应用 kernel/userland 补丁与尚未移植/编译的 TrollStore；触控继续关闭，完整 Metal、120 Hz 未验收。详见 [离线审计](analysis/OFFLINE-SETUP-APFS.md)。

## 25. 触控恢复与源码直接提交（2026-12-12）

按旧版 hakios-arm64e-songyuan 恢复核对 FocalTech PRAM/THP/报告链路，新增固件打包、显式触控开关、异常报告处理、GPI 停止和 SMMU 所有权/归还候选。内核编译及 18 项主机测试通过，触控 payload 离线校验通过；未访问设备，真实触控和归还尚未验收。按用户要求，累计本机修改已直接提交到 kernel/userland 各自 songyuan 分支，父仓库固定新提交并防止重复打补丁，没有推送。详见 [触控记录](progress/2026-12-12-touch.md)。

## 26. 触控首批真机失败与对照（2026-12-13）

触控候选两次在早期 XNU 启动后失去 USB，用户确认自动返回 Android。首次 Android 重启原因仅为 bootloader，pstore 为空，尚无可定位 panic。中间同内核/helper 仅关闭 songyuantouch 的对照可进入 launchd，并持续 backboardd/Metal 合成及 USB 日志；该轮由主机显式 stop，确认 returned 且资源释放后才重启 Android。最后触控轮仅取得早期内核日志，没有 IC/GPI 初始化日志。证据将范围收敛到触控启用路径，但不足以确定具体寄存器；本批三轮后停止设备操作，不再重复 boot。触控状态为真机失败待定位，不能标为支持；原始证据在 local/rounds/songyuan-touch-live、songyuan-touch-control、songyuan-touch-capture。

## 27. 软件 SPI 已接通真实触控到 input26（2026-12-13）

分段真机确认供电、时钟、SE、GPI/SMMU 和环初始化可运行；首笔 TX doorbell 后复位仍未修复。新增显式 touch_gpio=1，绕开 GPI/SMMU DMA，以旧工程软件 SPI 回退读出 ROM 0x5883、加载 PRAM、进入固件 0x36 并退出 THP。真实格式 2 报告及变化坐标已到 input26-service（DOWN/MOVE），主屏 digitizer 注册成功；页面仍在进度条，backboardd 设检测模式 0xff，尚未验收 UI、多指/延迟及完全运行后的归还。当前设备保持运行，未设置定时返回。19 项测试、内核编译和离线契约通过，代码直接提交 kernel/songyuan；APFS 同轮仍有 5 次失败/慢速排空。详见 [真机触控记录](progress/2026-12-13-touch-live.md)。

## 28. 用户授权删除 unixnu 并迁移独立分区（2026-12-13）

已按用户要求删除旧 unixnu，F2FS 在线缩容并重写 GPT 为 darwin 16 GiB、darwin_var 32 GiB、darwin_nvram 32 MiB。主备 GPT 与 F2FS 段数读回通过，Android 已正常重启、新节点容量核对通过、/data 正常挂载。系统 16 GiB/Data 32 GiB 已写入且全分区 SHA-256 读回匹配，NVRAM 已清零；首次输入流异常写入未通过校验，已改用校验临时文件与设备本地 dd 重写通过。新布局首次真机启动已通过根切换、SystemOS graft、32 GiB 可写 Data 和原生 launchd/annsh；用户确认白苹果进度条，未进入桌面，APFS 早期统计有 4 次失败/慢速排空，后续 599 次提交时累计 14 次，仍待修复。kernel 直接提交独立分区支持与本机离线规划器，loader/内核编译及 22 项测试通过；原系统内部保持 SHNGROOT v2 四条目，不直接套 K90 的 V57 原始镜像偏移。详见 [独立分区记录](plan/SEPARATE-DISKS.md)。

## 29. APFS 写回排查与失败实验撤回（2026-12-13）

已直接提交 kernel/songyuan 的完成上下文、真实进展计数/错误屏障、睡前重查与 UPL wrapper/cluster 子 I/O 计数修正。25 项主机测试通过。四轮真机未完成压力验收：首版持续迁移仍触发总期限；持锁排空及预映射方案均复现 fsync 超时，最后固定为 1 个未发送映射、0 在途 I/O，线程栈位于 apfs_wio_drain。已通过 fb3ac04/c6510bb 撤回这两个阻塞实验，保留完成通知和诊断修正，不将超时当成功、不丢弃待写映射。最终源码 c6510bb，APFS 超时仍未解决，持久化读回未验收；没有重分区、格式化 Data 或刷 boot。详见 [写回记录](progress/2026-12-13-apfs-writeback.md)。

## 30. GitHub 契约核对与旧版桌面对照（2026-12-13）

核对 Apple XNU 与 K90 APFS 源码，修正待发送映射重复登记/重复扣减为区间集合运算（013bb0b）；随机参考模型及 25 项测试通过，内核已构建。相同持久化 Data 压力测试仍有 6 次超时，尚未解决；没有删映射或跳过屏障。触控延时替换 IOSleep 的实验经核对发现语义等价，已撤回（最终 kernel 4b2bcf4）。旧 hakios-arm64e-songyuan 使用 ramfs Data，并有 SpringBoard 激活/拒绝 Setup 钩子，因此历史桌面、图标与设置可用不代表当前原生引导和持久化 APFS 已通过；用户的历史桌面实测保留为有效对照，不能因恢复树后来编译失败而否定。详见 [源码对照](analysis/APFS-BLOCKMAP-CONTRACT.md)。

## 31. 用户指定 cpus=8 正常启动（2026-12-13）

已按用户要求使用 bootcpu=7 cpus=8 ufs=2 从全新 RAM loader 启动，无返回计时、不做压力测试。系统实际报告 7 个活动 CPU，不能标为八核全部上线。首段 APFS 8311 次提交、33151 次数据完成、0 失败/慢速排空，屏幕仍为进度条，尚未验收桌面；保留运行并按用户要求每五分钟保存截图。工具新增显式 CPU 数及参数/清单一致性校验，25 项测试、内核构建与本轮载荷离线校验通过。详见 [正常多核启动](progress/2026-12-13-normal-smp.md)。

## 32. Setup 服务及空闲/按键离线候选（2026-12-13）

用户确认已显示系统白色 Setup 窗口，但正文为空；诊断定位 com.apple.dmd 因缓存任务未导出而丢失，已补回原生服务。下一候选加入本机 SPMI v8 PMK8850 电源键与触控空闲报告门控，关闭全量刷屏日志；UniXNU 完成偏好已改成本机 23G90 的显式检查/应用工具，尚未改手机 Data。内核和载荷离线校验通过，实际白屏、温度与电源键仍待验收。GPU device 14 停止失败未修复，只新增失败阶段诊断；用户已手动返回 Android，本轮不自动再启动，截图自动化暂停。详见 [离线候选记录](progress/2026-12-13-setup-idle-buttons.md)。

## 33. 原生语言列表出现并跳过 Setup 进入桌面（2026-12-13）

本轮正常启动后，用户照片确认原生 Setup 语言列表已经显示；随后依用户要求备份并应用三个完成偏好，重载用户界面会话。主机截图确认桌面图标及 Dock 实际绘制，设备保持运行。APFS 当前 1776 次提交、0 失败/慢速排空、无待发送映射及在途 I/O；PMK8850 v8 observer 初始化通过。触控交互、按键实际锁屏唤醒、空闲温度、壁纸及 GPU 停止仍未验收，不能标为全部支持。详见 [本轮真机结果](progress/2026-12-13-setup-idle-buttons.md#6-本轮真机结果)。

## 34. 触控按键用户验收及显示/功耗候选（2026-12-13）

用户确认触控、电源键锁屏唤醒正常，静置仍明显温热、画面低帧率且无壁纸。已定位 60 Hz 默认软件节拍及 SMC 索引枚举不终止造成的 Powerlog 热循环，修正候选通过内核构建、31 项测试及离线载荷校验。壁纸服务/数据库可打开，但壁纸层及快照为空、未见 Mercury 扩展，尚未修复。切换前有序 stop 再次因 GPU device 14 返回 returned-held，未加载新候选，停止设备命令并请求手动恢复 Android。详见 [显示与功耗记录](progress/2026-12-13-display-power.md)。

## 35. 120 Hz 候选首次真机结果（2026-12-13）

已从 Android 全新 RAM 启动候选，设置页面正常绘制且持久化 Setup 标记保留。120 Hz CoreAnimation/软件节拍发布成功，但实际硬件帧率尚未通过；SMC 首版未消除 PerfPowerServices 高 CPU，壁纸原生扩展刷新已回调但仍缺内容，均保留为未解决。APFS 本轮 2179 次提交、0 失败/慢速排空。用户要求优先参考 UniXNU NativeMetal，后续按本机 A840v2 的提交/完成、IOSurface 和 DPU 栅栏契约评估迁移，详见 [真机结果](progress/2026-12-13-display-power.md#8-120-hzsmc壁纸候选首次上机)。

## 36. NativeMetal/零拷贝第一阶段契约（2026-12-13）

用户反馈 120 Hz 配置没有改善，实际高刷新率继续记为未通过。已实现 kernel 1a63713 的显式 DPU v13 只读拓扑/SMMU/扫描计数探针及严格表面栅栏交接，编译和离线载荷校验通过；NativeMetal 前端尚未替换，DPU 零拷贝尚未接通。取得已更名 AdrenoMetal 的固定 NativeMetal 源码，确认其仍经 metal2vulkan/Turnip，按接口契约评估接入。准备实机切换时首次 xnuloader getvar result 查询 20 秒无应答，未发送 stop 或 stage，按工作约定停止设备命令并请求用户手动返回 Android。详见 [NativeMetal 与零拷贝计划](plan/NATIVE-SCANOUT.md)。

## 37. 本机 DPU v13 拓扑与面板扫描已读取（2026-12-13）

native-scanout-probe 从全新 RAM loader 实机启动、截图确认桌面。读取 CTL0→INTF1、VIG0+VIG1、显示 SMMU bank2；100009 微秒内 INTF 增加 12 帧，表明面板扫描约 120 Hz，但实际新画面帧率仍未达标。零拷贝未启用，壁纸/空闲高 CPU 仍待修复。本轮 APFS 1673 次提交、0 失败/慢速排空。设备保留运行，详见 [首次实机结果](plan/NATIVE-SCANOUT.md#7-首次实机拓扑读取)。

## 38. 剩余白屏/空闲负载诊断候选（2026-12-13）

已提交壁纸原生恢复工作线程及 SMC 实际协议计数，内核构建、34 项测试和载荷校验通过；尚未真机运行，壁纸与高 CPU 仍未解决。切换前首次 loader 状态查询超时，没有发送 stop、stage 或 reset，请求用户手动返回 Android。DPU 零拷贝及 NativeMetal 替换继续作为未完成项。详见 [后续候选记录](progress/2026-12-13-display-power.md#9-壁纸工作线程与-smc-协议观测候选)。

## 39. 原生扫描页导入基础与壁纸角色诊断（2026-12-14）

已直接提交 kernel 的 IOSurface 4 KiB 真实页导出及 userland 的原生壁纸角色查询，补充碎片内存/越界拒绝测试；内核与用户态编译、载荷离线校验通过。候选未真机运行。NativeMetal 前端尚未替换，DPU 映射、缩放、锁存与退役仍待实现，实际高帧率和壁纸未解决，未访问设备。详见 [页导出与接口边界](plan/NATIVE-SCANOUT.md#8-iosurface-页导出与前端接入边界2026-12-14)。

## 40. 壁纸注册链与 SMC 热循环反证（2026-12-14）

最新候选已实机进入桌面，壁纸工作线程与三轮刷新完成，但原生 knownExtensions 始终为 0，壁纸未解决。SMC 客户端计数两次均为 0、PerfPowerServices 仍持续高 CPU，否定此前把本轮热循环归因于客户端枚举终止码的判断，后续检查服务匹配/连接建立。APFS 本轮 1749 次提交、0 失败/慢速排空，设备保持运行；NativeMetal 替换、DPU 零拷贝及高帧率仍未完成。详见 [本轮反证](progress/2026-12-13-display-power.md#11-最新候选实机扩展发现仍为空smc-原假设被否定2026-12-14)。

## 41. 壁纸缺口收敛到运行态 ExtensionKit 注册（2026-12-14）

最新实机确认原生壁纸扩展刷新回调执行四次但 knownExtensions 仍为 0；共享 launchd cache 保留 AppExtensions、SystemLibraryTreeState、MercuryPosterExtension 与 extensionkitservice 条目。问题从缓存缺失收敛到运行态 ExtensionKit/PlugInKit 注册或服务启动，已停止盲目重试；一次 restart extensionkitse 命令未完成并已中止，未重启 lsd/PosterBoard。NativeMetal 和 DPU 零拷贝仍按计划推进。详见 [壁纸注册链实测](progress/2026-12-13-display-power.md#12-壁纸扩展注册链的最新实测2026-12-14)。

## 42. LaunchServices 时序探针与 NativeMetal边界（2026-12-14）

壁纸问题收敛到 cryptex graft 后 LaunchServices 缓存重建与 ExtensionKit 注册时序，新增只读 marker/cache 探针；没有删除 Data 缓存或重启服务。NativeMetal/DPU 仍只完成 fence 和物理页导出基础，未启用硬件零拷贝写入。当前运行态目录命令卡住，设备操作暂停。详见 [时序探针记录](progress/2026-12-13-display-power.md#13-launchservices-重建时序探针与当前边界2026-12-14)。

## 43. Mercury 独立注册查询与扫描子区间修正（2026-12-14）

新增只读 lsprobe --wallpaper-registry，直接查询目标原生 LSPlugInKitProxy，区分磁盘 bundle 与实际注册；修正子 IOSurface 导出不得越过 backingLength。35 项测试、内核及用户态构建通过，新载荷离线校验通过，未上机。撤回将 lsd.system 缺失或 cryptex marker 直接视作根因的推断，二者尚未证明，不改 feature flag、不删除 Data 缓存。壁纸、流畅度和 NativeMetal 替换仍未解决。详见 [注册查询记录](progress/2026-12-13-display-power.md#14-校正注册假设并加入独立-mercury-查询2026-12-14)。

## 44. 注册查询未通过 ABI 检查，APFS 再次复发（2026-12-14）

最新候选 RAM 启动成功，Mercury bundle/可执行文件/扩展点存在，但代理 API 或签名检查未通过，不能判断已注册与否。本轮 APFS 1328 次提交累计 136 次失败/慢速排空、最长等待 30 秒，需重新定位存储阻塞，不能延用前轮零失败作完整修复结论。未重建缓存或写图形硬件，设备保持运行。详见 [首次独立查询结果](progress/2026-12-13-display-power.md#15-mercury-独立查询首次实机与-apfs-复发2026-12-14)。

## 45. Mercury 已注册，扩展启动仍阻塞（2026-12-14）

已修正壁纸查询，并补齐 MercuryPosterExtension 的 Metal 注册库。真机 Workspace 返回 1 条 Mercury 记录，PosterBoard 原生列表仍为空，桌面截图显示黑底，进程列表未见 Mercury。以 120 Hz 软件节拍启动并移除提交后的额外等待后，滑动附近 5.028 秒日志窗口仅呈现 193 帧，平均 GPU 等待 5.6 ms。缓存、扫描输出和提交速率仍需分别验收。578 MHz 对照载荷通过离线校验，当前 loader 以 GPU 设备 14 返回 held，尚未上机。[本轮记录](progress/2026-12-13-display-power.md#16-壁纸发现与实际帧率2026-12-14)

## 46. 578 MHz 对照与壁纸图库服务候选（2026-12-14）

578 MHz 档位已真机生效。唤醒后滑动附近的 5.018 秒窗口呈现 204 帧，平均等待 GPU 3.6 ms。此前 222 MHz 的近似窗口呈现 193 帧，平均等待 5.6 ms。窗口混有过渡帧，实际滑动仍未达到高刷验收。Data 快照计 1480 次提交，0 次失败或慢速排空。桌面仍为黑底。停止时再次返回 GPU 设备 14 held。

已对照 iDroid 恢复壁纸图库所需的两个按需启动服务。候选辅助卷新增两条 23G90 原厂任务，保留原有 546 个任务和其他缓存内容。36 项测试和候选镜像离线校验通过，待 Android 恢复后 RAM 上机，分别检查图库和桌面壁纸。[iDroid PR 对照](analysis/GRAPHICS-REFERENCES.md#4-idroid-pr-对照2026-12-14)

## 47. 壁纸图库服务已在真机启动（2026-12-14）

壁纸服务候选已从原厂 Fastboot 临时启动。确认 duetexpertd 和 mobileassetd 均在运行，LaunchServices 仍返回一条 Mercury 记录。进入设置的「添加新墙纸」后，间隔 21 秒的两张截图均显示空白内容区。桌面为黑底，进程列表未见 Mercury，PosterBoard 首轮已知扩展列表仍为空。iDroid 的按需服务方案已接通本机服务链，图库渲染和默认壁纸仍未通过。Data 快照计 2957 次提交、0 次失败或慢速排空。设备保留在 iOS 运行状态。

## 48. PosterBoard 降采样纹理修正候选（2026-12-14）

真机日志显示 PosterBoard 的 downsample_4_frag_lph 从未带 ShaderRead 用途的纹理采样，AIR 拒绝该次绘制并将命令缓冲标为失败。驱动现在在 PosterBoard 的兼容单采样二维颜色纹理分配时请求采样绑定，涵盖独立纹理、缓冲区纹理和直接导入 IOSurface 三条路径。保留原描述符用途、原有格式与绑定校验，排除 memoryless 和 framebuffer-only 纹理。图库回调仍有一条重复提交当前图库对象的错误，和绘制拒绝的关系待真机确认。

新 arm64e Metal bundle 已编译，RAM 载荷通过离线校验。切换前查询 xnuloader 状态超时，未发送 stop 或新载荷。设备状态未知，待原厂 Fastboot 重新枚举后复查降采样错误及图库和桌面实际内容。

## 49. A840v2 绘制修正与壁纸真机验收（2026-12-14）

新版已从 Android 经原厂 Fastboot 和 xnuloader 临时启动 iOS 桌面，无返回定时器。启用 pudding 的 A8XX 帧缓冲读取与浮点混合顺序修正，真机 Metal 填充和读回测试通过。DPU v13 两条 VIG 的 REC0 实测同址、行距 4800、每条 600×2608，第二条的 x 偏移为 600。INTF1 在 100.848 ms 内扫描了 12 帧。本轮未测得实际高刷交互帧率，NativeMetal 前端和 DPU 零拷贝仍待接入。[图形栈对照](analysis/GRAPHICS-REFERENCES.md#5-a840v2-图形栈对照2026-12-14)

主屏和锁屏仍是黑底，「添加新墙纸」只有标题。23G90 的 PosterBoard 数据库能成功打开，扩展刷新有回调但列表仍为空。晚启动的独立 LaunchServices 查询能看到 Mercury，重启 PosterBoard 后它仍看不到可用扩展，原生壁纸创建分支未执行。Data 本轮采样 2383 次提交，零失败、零慢速排空。设备保持在本轮 iOS，产物为 local/images/payload-songyuan-gpu-pudding.bin。

## 50. SpringBoard 壁纸预热复测（2026-12-14）

第一版停止时 GPU 归还通过。直接 stage 预热版后 USB 在内核接手后断开，未收到用户态日志。手机回到 Android 后，从新的 RAM loader 启动同一预热版成功，实际进入 SpringBoard 桌面，Metal 填充读回再次通过。

SpringBoard 发出原生 PRSService 预热并收到回调。PosterBoard 的 ExtensionKit 查询返回零条，后续三次原生刷新仍报告零个已知扩展。同一轮 LaunchServices 独立查询返回一个 Mercury，主屏保持黑底。故障收敛到 PosterBoard 的 ExtensionKit 查询及角色初始化，预热和重复刷新均未补齐这段链路。Data 快照有 2070 次提交、零失败、零慢速排空。设备保持 iOS 运行，最新载荷为 local/images/payload-songyuan-gpu-pudding-prewarm.bin。

## 51. 185 Hz 与壁纸/图库扩展适配进展（2026-12-14）

本轮围绕壁纸扩展启动、图库预览与 185 Hz 显示刷新率推进，当前已按用户要求暂停 HakiOS 线调试并提交三仓库代码：

1. **内核与工具链**：
   - `MiniSandbox` 新增 `type 1`（Mach）扩展支持（`test-minisandbox-issue.py` 348 项检查通过），实机消除 `extensionkitservice` `type 1 flags 0x30000` `ENOTSUP`。
   - `MiniAMFI` 为 `com.apple.runningboard.posterkit.host` / `com.apple.springboard.*` 注入 `com.apple.posterkit.provider` 到 `com.apple.extensionkit.host.extension-point-identifiers`，实机消除 `Host with PID is missing entitlements` 与 `Bootstrapping failed`，`PosterBoard` 可原生发现 19 个扩展。
   - `tools/build-runtime-payload.py` 与 `tools/validate-runtime-offline.py` 放行 `--display-hz 185`，实机确认 `UIScreen.maximumFramesPerSecond=185` 与 `IOMFBDisplayRefresh: 185 Hz (frames paced at 185: fb_hz)`。
2. **用户态壁纸与图库修复**：
   - `inject_posterboard.c` 新增 `pb26_seed_ui_running_extension()`，消除 `_EXRunningUIExtension` 类型转换 abort；扩展启动不再崩溃。
   - 修正 `PBFBasicPosterGalleryLayoutProvider` 在构造函数阶段未加载导致 `bl=0` 的问题（在 `pb26_hook_gallery_init()` 懒加载挂载，兼容 `handlePosterDescriptorsDidChange:withCompletion:` 与 `setPosterDescriptorsByExtensionBundleIdentifier:`，实机确认 `gc=1 bl=1 ip=1 ds=1`）；移植 `PBFInitialPosterHelper` 兜底；放行 `com.apple.runningboard.extensionkit`，消除 `RBEntitlements denied`。
   - `sb_metal_experiment.m` 适配 `pure_native_metal` 的 `NativeBridgeMetalDevice`（不再依赖已移除的 `libannibaleair.dylib`），实机确认 `MercuryPosterExtension` 成功拿到 `NativeBridgeMetalDevice(Adreno (TM) 840 (raytracing disabled))`（`apple3=1`、`registration device=1`）。
3. **暂停时剩余阻塞**：
   - `MercuryPosterExtension`（无论 `type=1` 还是 `type=8`）仍在 `process-launch` 阶段卡住 20 秒并被 `SpringBoard` Watchdog（`0x8BADF00D`）终止，锁屏/图库预览保持黑框（`Poster scene is not ready: no content` / `PosterUIFoundation.errorDomain 8: timeout hit`）。
   - 重启后首次进入桌面期间，因 `MercuryPosterExtension` 与 `gpsd` 反复重试、Metal pipeline 编译及 185 Hz 渲染，大核长期运行在 `2880 MHz`（温度 ~70°C），造成首次进桌面卡顿与发热。
   - 已在 `inject_posterboard.c` 的 `install_mercury()` 植入 4s/10s 主线程栈采样器（`pb26_mercury_sampler`），编译与 `test-sb-metal-inject.py` 均已通过，待后续恢复时可直接上机定位卡死调用栈。
