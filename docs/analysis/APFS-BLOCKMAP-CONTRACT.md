# APFS blockmap 契约与旧版对照

## 1. 资料与范围

本轮未改动旧恢复树；其现存未提交修改保持原样。本轮核对 Apple XNU xnu-12377.121.6 的 bsd/vfs/vfs_cluster.c、bsd/vfs/vfs_bio.c，以及 iola1999/hackios-xnu-kernel k90-port 的 apfs_vfsops_write.inc 与 apfs_vnops_write.inc。GitHub 来源：[Apple cluster](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/bsd/vfs/vfs_cluster.c)、[Apple buffer](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/bsd/vfs/vfs_bio.c)、[K90 APFS](https://github.com/iola1999/hackios-xnu-kernel/blob/k90-port/xnu/files/bsd/miscfs/apfs/apfs_vfsops_write.inc)。远端分支会变化，本地下载副本仅用于比对，不直接替换锁定源码；Apple 文件使用与构建一致的标签。

## 2. 具体缺陷与修正

cluster_io 在 VNOP_BLOCKMAP 后仍按 UPL 向量限制、事务边界等调整 io_size，不能把映射查询次数当作互不重叠的写入次数。原 wm_map 用 left 计数，但不更新已发送的区间边界：同一范围重复查询会重复登记；重复部分 I/O 会再次扣 left，可能错误消费其他未发送部分，也可能在裁剪/重查后留下重复映射。

013bb0b 将待发送范围改为物理区间集合：同文件重叠查询先合并，实际 strategy 对覆盖范围求差，前缀/后缀缩短，中间写入分裂成两段；重复发送同一部分不再次消费其他范围。容量不足在改动前返回 EBUSY，不遗忘映射；错误仍阻止 checkpoint。满表 blockmap 预检仍可返回 EBUSY，尚未以丢映射解决容量问题。

测试直接编译生产函数，以 100 轮、每轮 100 次随机区间操作与位图参考模型比较，并检查重复查询、重复完成、部分写、分裂及满表失败不改变状态。25 项主机测试和内核构建通过；真机结果另记，不能因参考模型通过就声称 APFS 修复完成。

区间候选真机仍失败：270 次提交、6 次 failed/slow drains，9724 次完成，采样时 0 pending maps / 2 pending I/O，没有设备错误，最长排空约 35 秒。因此区间记账修正不能标成 APFS 超时已修复。同轮压力程序四个工作线程的 state 为 4（TH_RUN），提示需要区分 CPU 调度迟延与设备等待；单次采样不能确定全时段因果。

曾怀疑触控 poll_us 延时持续忙等，试改 IOSleep（163a282），随后核对 XNU osfmk/kern/clock.c 和 iokit/Kernel/IOLib.cpp：IOSleep 同样调用 delay_for_interval，后者依据 ml_delay_should_spin、抢占层级和中断状态选择忙等或 assert_wait_deadline/thread_block。因此这个替换不是调度修复，已经撤回，不能用该轮证明 CPU 饥饿或 APFS 因果。调度线索尚待实际等待链与运行时间证据。

## 3. 为什么旧版可进桌面不代表新 APFS 已通过

本机旧 hakios-arm64e-songyuan 的 userland/userland/src/init.c mount_writable 使用 ramfs 挂载 /private/var，未经过当前持久化 APFS 的事务、映射排空和设备写回路径。其 inject26.c 的 springboard_fixes 包含激活状态覆盖与拒绝 Setup 的钩子，初始化时在 SpringBoard 中调用。这说明旧源码存在不同的启动策略；不能把该源码与已经删除的历史运行二进制视为逐字相同。用户确认历史版本曾显示桌面、图标并进入设置，应保留为历史实测，不用恢复树 README 中后来一次重编译失败来否定它。

当前版本的新增风险是持久化 Data、原生迁移/引导与不同图形实现的组合；这些路径必须逐项验收。不能用旧版 RAM Data 的桌面截图证明持久化正确，也不能把新基线早期启动成功称作已追平旧版。后续对照应固定 OS/SystemOS、输入配置及图形栈，每次只变一个路径；不通过强制 UI 或伪造状态隐藏存储故障。

## 4. 本轮结束状态

区间候选原始证据在 local/rounds/songyuan-apfs-interval；等价延时实验在 local/rounds/songyuan-apfs-yield，后者启动期同样出现待发送映射停滞，没有继续重复压力探针。换载荷/结束实验均显式 stop 并确认 returned 后 reboot，不设置定时返回、不刷 boot、不修改 GPT、不格式化或重写 Data。最终源码仅保留区间运算修正；源码版本与已测候选关系明确，未声称进入桌面或 APFS 全部通过。
