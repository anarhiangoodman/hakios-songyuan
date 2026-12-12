# APFS 写回提交、完成通知与排空等待

## 1. 问题与改动

独立 darwin_var 32 GiB 仍出现 APFS 排空超时，分区拆分本身不能修复提交协议。此次保留现有系统和 Data，不重分区、不格式化、不写 boot；使用无定时返回的 RAM 载荷验证。

kernel/songyuan 的 acdd5e0 为每笔写入分配独立完成上下文，保存原完成函数及其参数，不再占用 buf_fsprivate；完成时记录实际完成数、首个 I/O 错误和短写，唤醒等待者，并链回原回调。分配失败走 buf_biodone 错误完成，不让调用方永久等待。完成错误即使发生在最后一笔写入，也必须阻止成功提交。

排空等待使用真实 I/O 完成推进两秒无进展期限，新提交本身不能延期；未发送映射等待时释放挂载锁，并在睡眠前重查状态避免丢唤醒。保留三十秒总上限及失败返回，不丢弃映射、不将超时当成功、不提前写 checkpoint。

首版真机早期 84 次提交、1955 次完成均无失败，但后续迁移流量仍产生一次 traffic deadline：1811 次提交、20062 次完成、1 次失败，错误码与最终待提交数均为零。这说明首版只处理停滞和回调契约，还存在持续写入加入导致排空无法收敛的问题，不能标为已修好。

kernel/songyuan 的 f78f9ea 加入两阶段排空：有未发送映射时放锁，让 blockmap/strategy 推进；映射全部发送后保留挂载锁阻止新 blockmap，等待现有 I/O 完成后提交。strategy 与本次完成过滤器仅依赖 wm_spin，不需要挂载锁；不能对仍未发送的映射套用这个路径。真实停滞、设备错误和总期限继续返回错误。

第二版四线程真机压力测试失败，出现多次 no I/O progress，fsync 返回 ETIMEDOUT，测试进程最终由 annsh 限时结束（exit 137）。不能以第二版通过启动为修复结论。继续核对 XNU buf_strategy 发现非 B_CLUSTER 的 UPL 外层会递归 cluster_bp 并再次 BLOCKMAP；若先把外层计为在途且消费映射，排空会保留挂载锁等待外层，子 I/O 却等待同一锁，形成循环等待。47d263e 在 wrapper 路径只转发，不提前计数/消费映射；真正 B_CLUSTER 子 I/O 才装完成过滤器。不支持的非 cluster、无 UPL 写入明确错误完成，不能静默跳过数据屏障。新增测试编译生产 strategy，验证 wrapper/child/read/不支持路径及计数次数。第三版仍复现超时，因此 wrapper 修正不是充分修复。9c115f8 将 cluster UPL 的 buf_map 放在计数和消费映射之前，显式把地址交给底层 strategy；设备完成时先恢复原地址并解除映射，再进行通知和原回调，避免底层重复映射。该轮单独验证，不把前版失败归零。

## 2. 离线验证

25 项主机测试通过，内核完整构建及带触控、原生 Metal、独立 Data 的载荷离线契约通过。test_apfs_drain.py 编译生产排空和完成代码，使用 ASan/UBSan 验证超过两秒但有持续完成、真正停滞、总期限、睡前完成、最后一笔错误、短写、回调私有状态，以及映射放锁与睡前状态重查。初次全套测试因正在修改的 kernel 与固定版本不符而拒绝；提交源码并更新锁文件后重跑通过，未绕过检查。

新增 tools/diagnostics/apfs-writeback.c，仅在全新独占临时目录创建文件，覆盖四线程不对齐 pwrite、fsync、F_FULLFSYNC、共享 mmap/msync、rename、读回及 unlink，并留存小型 marker 供后续启动核验。同一启动读回可能命中缓存，不能代替重新启动后的持久化验证。程序不操作分区设备、不覆盖用户文件；真实断电与设备故障注入尚未覆盖。

## 3. 真机证据

第一轮原始证据位于忽略目录 local/rounds/songyuan-apfs-progress；第二轮位于 local/rounds/songyuan-apfs-admission，第三轮位于 local/rounds/songyuan-apfs-cluster，复盘后的第四轮位于 local/rounds/songyuan-apfs-map-admission。运行态策略禁止 oem push，因此测试程序随 RAM helper 打包，不修改 loader 的命令限制。更换载荷前显式 stop，确认 returned 后重启到 Android，等待重新枚举并核对现有根卷，再从全新 RAM loader 启动；没有设置自动返回计时器。第四轮复现固定 1 mapping / 0 writes，早期统计 31 commits / 16 failed；测试线程内核栈经符号化为 fsync_common → VNOP_FSYNC → apfs_wcommit → apfs_wcommit_locked → apfs_wio_drain。APFS_TEST ALL PASS 未出现，没有 marker 可做重启读回验收。该轮证明预映射实验不成立，不能继续部署或写作已修好。

fb3ac04、c6510bb 已明确撤回 UPL 预映射和持锁排空实验；最终 c6510bb 保留独立完成上下文、真实进度/错误诊断与 wrapper 计数修正，等待阶段全部释放挂载锁。三十秒总期限仍可能在持续负载下失败，尚未解决提交收敛和未发送映射生命周期。主机测试通过不等于真机压力测试通过。最终撤回组合已重新构建，但未再次上机；不继续重复失败探针。

四轮均未设置返回计时器；结束失败实验时显式 stop，确认 returned 后才 reboot。设备已重新枚举为 Android，sys.boot_completed=1，独立分区与根卷头部只读复核通过。没有格式化 Data、重写根卷或修改 GPT。下一步需要对每个映射的创建、分割、strategy 消费及失败取消建立可追踪所有权，结合阻塞线程栈定位，不能直接删除 wm_map 或放行 checkpoint 来隐藏超时。

## 4. 重现

按 sources.lock.json 固定 kernel/songyuan；0022 至 0026 是已集成源码的历史补丁，不重复应用。生产文件是 xnu/files/bsd/miscfs/apfs/apfs_vfsops_write.inc、apfs_vnops_write.inc 与 apfs.h，按 BUILD-RUNTIME.md 构建内核。测试程序可用 iPhoneOS SDK clang 的 arm64e 目标编译、ad-hoc 签名，放入 RAM helper 的 bin/apfs-writeback-test 并重新生成 helper.apfs/manifest 后封装载荷；不得替换 Data 镜像。

通过 annsh 执行 /annibale/bin/apfs-writeback-test，等待 APFS_TEST ALL PASS 与命令退出码，再读取 sysctl kern.apfs_wstats。保存 marker 路径，后续启动执行 /annibale/bin/apfs-writeback-test --verify 路径核验。仅把实际完成的项目标为通过；单次正常启动不代表 APFS 全面正确，也不代表 Setup、桌面或 Metal 性能已验收。
