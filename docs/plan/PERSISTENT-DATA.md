# unixnu 持久化 Data 方案

## 1. 已核对布局

现有 unixnu 容量 34359738368 字节，SHNGROOT image_bytes 为 15154020352，四个 OS/SystemOS/vroot 条目位于此前范围。该清单以外的尾部尚未证明没有其他用途，不能仅凭 image_bytes 就视为可格式化空间。

## 2. 候选范围

候选 Data 窗口为分区相对偏移 17179869184（16 GiB）至 34359738368（32 GiB），大小 16 GiB；与原四条目不重叠。保留原 SHNGROOT 头部和四条目不变，以固定几何与 APFS NXSB 检查暴露独立 Data 块窗口，原 SHNGROOT 的版本、摘要与所有条目边界先行校验。部署镜像另以全量 SHA-256 读回验证。无需修改 GPT、Android /data、槽位或刷 boot。

## 3. 实现与验收顺序

先只读核对在线布局，调查并备份候选区域和元数据，离线创建并检查 APFS Data 镜像。loader 与内核只允许 Data 窗口范围内写入，拒绝越界及 OS/SystemOS 写入；接通 mailbox write、flush/FUA 和失败处理后再部署。不能只把 init 的 ramfs 换成 APFS 而不实现底层写入。

init 将 Data 卷挂载到 /private/var，首次从原厂模板初始化，后续保留迁移结果、数据库及应用数据；RAM 保留 loader、内核、stage0 和辅助驱动卷。启动时 Data 缺失或损坏须停止并输出诊断，不自动格式化。APFS 崩溃一致性、断电恢复和多轮启动需单独验收。

## 4. 当前状态

仅完成既有清单和候选范围分析，尚未检查候选区内容、创建文件系统或执行设备写入。当前系统存储路径是只读，仍需实现可写 Data 窗口。本方案可消除 RAM Data 容量限制并保留迁移成果，但不能保证同时解决 IOSurface 生命周期或 SpringBoard 的其他启动依赖。

## 5. 部署准备（2026-12-12）

用户已授权使用 unixnu 内部 Data 窗口、制作镜像并写入该窗口。分区改名没有技术必要，因此保持 unixnu 和 GPT 不变。不能据此覆盖整块 unixnu 或重写已有系统卷。

已离线制作空白 16 GiB、Data role 0x40 的 APFS 候选镜像，apfsck 与 apfs-tool writable 检查通过。复现工具为 tools/build-data-image.py，仅生成本地镜像，不操作设备。镜像暂未部署：ADB/Fastboot 均无设备，尾部备份在首个身份查询前停止；且受限写入窗口、flush 错误传播及 init Data 挂载仍需接通。不能将离线镜像检查视为设备持久化验收。

## 6. 在线备份与可写候选（2026-12-12）

设备重新上线后已完整备份候选尾部 16 GiB，非零字节为 0，前后 SHNGROOT 与两个系统卷首块一致。原始备份及 SHA-256 留在 local/persistent-data。0014 内核/loader 与用户态 0002 补丁增加固定 Data 窗口：仅在完整 SHNGROOT 验证通过且 image_bytes 不超过 16 GiB、APFS NXSB 为 4096×4194304 块时发布 darwin_var；所有其他窗口拒绝写入。每次 mailbox 写入同步 flush 并读回 CRC，传播失败。init 使用显式 songyuan_persistent_data 参数挂载，缺失时不自动格式化，模板仅补齐缺失文件。

候选内核、loader、init 已编译，运行态载荷离线契约检查通过，14 项既有测试通过，全部补丁在新的固定源码副本应用成功。tools/deploy-data-image.py 仅接受完整且全零的尾部备份，并在现场复核摘要后初始化固定 16–32 GiB 窗口；使用字节计数避免 USB 管道短读导致 dd 提前结束，部署后全量读回 SHA-256 并复核原根卷。此项不代表持久化启动、桌面或断电一致性已验收。

## 7. Data 部署验收（2026-12-12）

16 GiB Data 已通过 exec-in 写入固定尾部，完成同步刷盘和全量读回 SHA-256 比对，verified=true；原 SHNGROOT 清单与两个系统卷首块复核一致。保留完整全零尾部备份，不重命名分区、不修改 GPT、Android /data 或 boot。首次输入通道选错的进程已停止，重新全量读取确认尾部仍空后才执行成功部署。当前开始首轮限时 RAM 启动，Data 挂载、跨启动保留和桌面尚待实测。

## 8. 持久化真机进展（2026-12-12）

首轮 240 秒启动确认 Data 可写，早期 APFS 统计为 76 次提交、1455 块写入、0 失败；RAM Data 为 0，迁移中可用内存约 4.8 GiB。正常 GPU service stop PASS，返回 Android，原根卷复核一致。第二轮成功重新挂载，首轮建立的检查目录仍存在，早期 29 次提交、844 块写入、0 失败，确认 Data 跨启动保留。桌面仍未接管：SystemAppMigrator 在 IXPlaceholder 系统应用占位安装同步调用等待，下一步检查 installcoordinationd/installd；不能将持久化通过当作桌面已进入。断电恢复尚未验收。

## 9. 安装服务与后续写回问题（2026-12-12）

本批三轮成功限时启动均正常归还 GPU、返回 Android，并复核原根卷清单及首块不变。第三轮取得安装服务线程，installcoordinationd 多个工作线程在 libremovefile 的 rmdir/unlink 系统调用阻塞于同一内核等待对象，installd 工作线程空闲。另发现约 103 秒 APFS 提交报告两个已映射但未送出的数据范围并以超时拒绝提交；早期 0 失败统计不能代表整轮无错误。当前需定位 vnode 删除、cluster/blockmap 与 APFS 待发送映射的生命周期及锁顺序，尚不能认定单一死锁根因，也未修改事务安全门限或丢弃待写映射。Data 基础读写与检查目录跨启动已通过，但完整迁移写入和异常一致性仍未通过；不得称为剩余问题全部修复。

## 10. 等待链修正与长轮采样（2026-12-12）

新增按需、无故障读取且限定栈边界的睡眠线程内核栈诊断。实测安装服务等待栈包含 APFS 提交 → UFS 写请求，其他线程在卷锁及 vnode 回收等待，不能据此断言死锁。900 秒长轮确认迁移继续推进；后期 APFS 约 1.69 万次提交、47.9 万块写入，采样统计为 0 失败、0 慢速排空，按期退出并正常归还 GPU、恢复 Android。后期迁移调用实际落在 MCMDM.migrator 的 migrateMDMWithContext:completion:，不是同进程已加载的 AccessibilityDataMigration；mdmd/profiled 均存在。下一轮应采集此两个后端在迁移请求发生时的线程，不能以加载映像列表代替 PC 归属。

## 11. 后端采样准备（2026-12-12）

短轮在 SystemAppMigrator 阶段结束，profiled 空闲，mdmd 尚未被请求启动，不能用于解释后期 MDM 阻塞。已扩展诊断为 mdmd/profiled/securityd/trustd，等待后期请求时采集。随后长轮在 Android 身份查询阶段因 ADB 未枚举停止，未发送 RAM boot 或执行新的设备写入；已有部署保留。内核诊断补丁与固定预算、多次采样工具已保存，14 项测试及补丁应用检查通过。

## 12. mobileactivationd 退出定位与 Keychains 所有权（2026-12-12）

退出诊断确认信号 SIGTRAP，原厂 main.cold.8 在 performMigration 失败后调用 os_crash。错误上下文为 Migration failed → Data migration failed → Failed to perform data migration task → Failed to query keychain。securityd 已运行（UID 64），但 Data 的 Keychains 目录为空、模板记录为 root:root 0755。只读查询原厂 OS APFS inode 得到 /private/var/Keychains 的 UID 64、GID 0、0755，证明模板生成时丢失了原厂所有权。

用户态 0003 在 init 模板创建后，将该目录按原厂元数据恢复为 64:0、0755，且作用于已经存在的持久化 Data；失败时停止启动，不放宽全局权限，也不删除数据库或伪造查询结果。build-stage0.py 的同一模板条目同步修正。修正版 init、辅助卷与无定时载荷已编译并通过离线契约检查，正在实测 securityd 数据库创建和 mobileactivationd 存活。原始错误对象内容仅留在 local。

实测更新：修复后 securityd 成功生成 keychain-2.db、WAL 和 SHM；mobileactivationd 以 PID 64 保持运行，原 Migration failed 陷阱未再出现。APFS 同轮仍有 6 次慢速排空/提交失败，不能称为完整存储验收。

## 12. 布局已更新（2026-12-13）

本文件此前的 unixnu 尾部方案属于历史。用户已授权删除旧分区并重划独立 darwin 16 GiB、darwin_var 32 GiB、darwin_nvram 32 MiB，GPT 已实际迁移并确认 Android 恢复。后续以 [独立分区记录](SEPARATE-DISKS.md) 及部署读回报告为准，禁止继续调用仅面向旧 unixnu 尾部的部署工具。
