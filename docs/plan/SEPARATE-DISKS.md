# songyuan 独立系统盘与数据盘（2026-12-13）

## 1. 用户授权与 K90 方案边界

用户明确要求删除旧 unixnu，重新划分为 16 GiB 系统盘与 32 GiB 数据盘，采用 [K90 双系统部署手册](https://github.com/iola1999/hackios-redmi-k90-annibale/blob/main/docs/plan/dual-boot-setup.md) 的 F2FS 在线缩容和 GPT 方案。按同一方案另留 32 MiB darwin_nvram。授权包含缩容、GPT 修改、新 Data 格式化；没有授权切槽或刷 boot。仍以 RAM loader 临时启动。

旧 unixnu 的 32 GiB 没有额外归还 Android，而是和新从 userdata 取得的 16 GiB + 32 MiB 合并重划。Android userdata 约 418 GiB。不存在原 unixnu 仍保留而又额外占用 48 GiB 的情况。原 unixnu 名称与 GPT 条目已删除；旧 Data 不迁移到新数据盘。用户后续表示无需旧分区备份时，32 GiB 全量备份及设备摘要校验已经完成，没有再增加备份步骤。

上游 userdata-dual-carve.py 要求 userdata 是磁盘末尾，不能直接处理本机已有终端 unixnu 的情况。因此新增 kernel/tools/songyuan/repartition-plan.py，仅离线准备 GPT，不自行操作设备；确认旧 unixnu 与 userdata 相邻且为终端 32 GiB，只修改 userdata 与三个新目标项，保留其他分区及主备表各自属性。

## 2. 本机实读与最终几何

磁盘 sda 总计 126528512 个 4096 字节块。userdata 为 sda34，旧 unixnu 为 sda35。Android 当前加密 Data 映射实读为 dm-64，不能套用历史 dm-9 或手册 dm-55。

| 分区 | 节点 | 首 LBA | 末 LBA | 容量 |
| --- | --- | --- | --- | --- |
| userdata | sda34 | 4321792 | 113937151 | 约 418 GiB |
| darwin | sda35 | 113937152 | 118131455 | 精确 16 GiB |
| darwin_var | sda36 | 118131456 | 126520063 | 精确 32 GiB |
| darwin_nvram | sda37 | 126520064 | 126528255 | 精确 32 MiB |

保留原 Android 分区头部和其他 GPT 项，不改变 boot、super 或槽位。新系统盘和数据盘边界按本机几何落在 1 MiB 边界；F2FS 缩容量按 512 块主段对齐。

## 3. 在线缩容与 GPT 实施结果

缩容和写表在同一 Android root 会话连续执行，中途未重启。首次以超级块总块数减容量的请求被 EINVAL 拒绝，脚本停止且未写 GPT。修正为上游的主段边界计算后，F2FS_IOC_RESIZE_FS 目标为 109614592 块，成功移除 8208 个主段；新超级块 block_count 为 109615099，main_segments 为 213502。ioctl 的主段末端参数与超级块 block_count 不同，后者保留原有 507 块尾部差值；两者都在新 userdata 边界内。

缩容成功后写备份表/头、主表/头，逐字节读回两个 GPT 块区与生成物一致，再核对 F2FS 总块数、主段数和分区容量，才重启 Android。Android 已重新枚举，新分区节点容量确认分别为 17179869184、34359738368、33554432 字节；/data 正常 rw 挂载、原用户数据仍在，df 容量约 418 GiB。初次只核对 ioctl 目标与 block_count 相等的主机检查没有通过，已停止重启并进一步确认上述尾部差值及所有边界后才执行重启，没有忽略不一致强行继续。

## 4. 系统盘格式与启动链

本次采用 K90 的独立 GPT 分区布局，但系统盘内部保留当前已校验的 songyuan SHNGROOT v2 四条目 OS/SystemOS/vroot 格式。它不是直接将 K90 的三容器拼接偏移照抄到 V54/23G90。OS/SystemOS 内容从旧分区迁至新的 16 GiB darwin，不改原 Apple 卷内容；两卷及两个 vroot 的原始条目摘要已验证。

loader 优先查找精确 16 GiB darwin 并发布既有 root_os/root_systemos 只读窗口；同时只有在独立 darwin_var 精确 32 GiB、块大小 4096、APFS NXSB/块数一致且非只读时，才开放该分区写入。其他分区和整盘不能写；OS/SystemOS 保持只读。保留旧布局代码用于历史产物回归，但新 GPT 不存在 unixnu 时不会使用它。内核只扩大已授权 darwin_var 的容量检查，不启用尚未适配的本机原生 UFS 控制器，仍由 loader 的 UEFI Block I/O 执行写入、flush、CRC 读回。

darwin_nvram 已创建并清零，但本机写入策略暂未开放 NVRAM bank；不能声称 SEP、持久化身份或 panic 落盘已经实现。RAM 仍只包含 loader、内核、stage0/helper 与固件，系统/Data 位于独立 UFS 分区。

## 5. 镜像初始化与读回要求

32 GiB Data 使用同一 userland mkapfs 引擎生成新的 role=data APFS 容器，apfs-tool writable 检查通过。它是空白新卷，不恢复旧迁移状态、应用或设置；不能把它称为原 Data 无损迁移。设备 Data 先完整清零，再写入已验证所有非零元数据都位于其中的 512 MiB 前缀；最后全分区 SHA-256 必须与完整本地 32 GiB APFS 镜像相同。系统盘亦全量写入 16 GiB 后读回摘要，不能只验证首块。首次 exec-in 输入流在传输末尾未退出，停止主机进程后确认无残留设备 dd；全量读回摘要不匹配，因此没有启动，改为 ADB sync 推送完整临时文件、先验证文件摘要、再设备本地 dd 和全盘校验。失败记录保留，不把它算作成功写入。

当前已完成：系统 16 GiB 与 Data 32 GiB 的设备全分区 SHA-256 均与本地镜像匹配，verified=true；NVRAM 已清零。首次异常输入流写入已由经过临时文件摘要校验的设备本地 dd 重写恢复。实际部署结果、各镜像/设备摘要和本机原始信息保留 local/migration-separate-disks/deployment-result.json。本文件的完成状态以该报告 verified 为准，部署未通过时不得启动。新空 Data 可能重新执行首次迁移，不能据此诊断成系统卷丢失。独立分区不会自动修复此前的 APFS 未提交映射/完成回调超时，仍需实际统计验收。

## 6. 构建与测试

kernel/songyuan 直接提交独立布局支持与离线规划工具，父仓库固定新提交。新增两个 GPT 规划测试验证边界、拒绝非终端旧分区及保留备份属性；生产 loader root_windows 编译测试覆盖独立分区有效/缺失/错误几何/只读/读错误，确保失败不放开 Data 写权限。全套 22 项测试通过，loader 与内核编译成功，分区候选 payload 的离线启动契约校验通过。

pack-loader.py 和 build-runtime-payload.py 新增 --separate-disks 声明 Data 偏移 0、容量 32 GiB。inspect-root.py 自动识别新 darwin 系统盘并核对独立 Data NXSB/容量，旧版本工具的 unixnu-only 检查不适合新布局。system rootdev 和用户态挂载别名保留，避免混入无关启动行为改变。不得把旧 cycle-runtime 的固定 Data 窗口参数直接用于新布局。

## 7. 新布局首次真机启动

loader 实际打印 separate 32 GiB Data partition verified；OS/SystemOS 只读窗口发布、根切换、SystemOS graft/共享缓存绑定成功。新 Data 以 8388608×4096 字节识别并可写挂载 /private/var，annsh 查询 darwin_var_bytes=34359738368。原生 launchd、SpringBoard/backboardd、input26 和迁移服务已启动，用户确认白苹果进度条；没有桌面验收。早期写回统计 100 次提交、1988 块写入、4 次失败/慢速排空，证明重划没有消除原有 APFS 问题。当前不设置定时返回、保留运行；不能将第一次挂载成功当成断电一致性或长期存储稳定性通过。

后续采样增至 599 次提交、13788 块写入、14 次失败/慢速排空；已保存 SpringBoard 与 datamigrator 线程快照。迁移仍在活动但存储错误持续，当前保留运行，不再次划分或格式化。
