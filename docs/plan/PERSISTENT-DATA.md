# unixnu 持久化 Data 方案

## 1. 已核对布局

现有 unixnu 容量 34359738368 字节，SHNGROOT image_bytes 为 15154020352，四个 OS/SystemOS/vroot 条目位于此前范围。该清单以外的尾部尚未证明没有其他用途，不能仅凭 image_bytes 就视为可格式化空间。

## 2. 候选范围

候选 Data 窗口为分区相对偏移 17179869184（16 GiB）至 34359738368（32 GiB），大小 16 GiB；与原四条目不重叠。保留原 SHNGROOT 头部和四条目不变，以独立且带版本/摘要/边界检查的 Data 配置暴露块窗口。配置的具体位置须在尾部检查后确定。无需修改 GPT、Android /data、槽位或刷 boot。

## 3. 实现与验收顺序

先只读核对在线布局，调查并备份候选区域和元数据，离线创建并检查 APFS Data 镜像。loader 与内核只允许 Data 窗口范围内写入，拒绝越界及 OS/SystemOS 写入；接通 mailbox write、flush/FUA 和失败处理后再部署。不能只把 init 的 ramfs 换成 APFS 而不实现底层写入。

init 将 Data 卷挂载到 /private/var，首次从原厂模板初始化，后续保留迁移结果、数据库及应用数据；RAM 保留 loader、内核、stage0 和辅助驱动卷。启动时 Data 缺失或损坏须停止并输出诊断，不自动格式化。APFS 崩溃一致性、断电恢复和多轮启动需单独验收。

## 4. 当前状态

仅完成既有清单和候选范围分析，尚未检查候选区内容、创建文件系统或执行设备写入。当前系统存储路径是只读，仍需实现可写 Data 窗口。本方案可消除 RAM Data 容量限制并保留迁移成果，但不能保证同时解决 IOSurface 生命周期或 SpringBoard 的其他启动依赖。

## 5. 部署准备（2026-12-12）

用户已授权使用 unixnu 内部 Data 窗口、制作镜像并写入该窗口。分区改名没有技术必要，因此保持 unixnu 和 GPT 不变。不能据此覆盖整块 unixnu 或重写已有系统卷。

已离线制作空白 16 GiB、Data role 0x40 的 APFS 候选镜像，apfsck 与 apfs-tool writable 检查通过。复现工具为 tools/build-data-image.py，仅生成本地镜像，不操作设备。镜像暂未部署：ADB/Fastboot 均无设备，尾部备份在首个身份查询前停止；且受限写入窗口、flush 错误传播及 init Data 挂载仍需接通。不能将离线镜像检查视为设备持久化验收。
