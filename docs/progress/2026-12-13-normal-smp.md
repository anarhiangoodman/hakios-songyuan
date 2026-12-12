# 用户指定多核正常启动

## 1. 配置与边界

按用户指示从 bootcpu=7 cpus=1 ufs=2 改为 bootcpu=7 cpus=8 ufs=2，保留 ufs_native=0、现有 darwin/darwin_var、软件 SPI 触控及原生 Metal。无定时返回、不执行压力测试、不格式化、不修改 GPT、不刷 boot。当前单核轮显式 stop 后确认 returned，重启 Android 重新枚举后从全新 RAM loader 启动多核轮。

打包工具新增显式 --cpus 8，默认仍为 1；manifest 固定 CPU 数，离线校验要求参数与声明严格匹配，旧清单缺省按单核处理。使用 kernel/songyuan 4b2bcf4 的源码重新编译，25 项测试及本轮完整载荷离线校验通过。

## 2. 第一轮证据

本轮请求 cpus=8，但 GenericARMPE 与 hw.activecpu 实测均为 7 个处理器。kern.annibale.cpus 输出的物理 MPIDR 为 0x10100、0x10000、0x500、0x400、0x300、0x200、0x100。不能把命令行 8 写成实际八核全部上线；保留 loader 核心占用与 CPU0 分配核对项。

原生 annsh 在首段采样即上线；较此前单核轮启动明显更快，但使用的是已经多次迁移过的同一个 Data，不能从这一次对照给出严格速度比。首个写回统计为 8311 次提交、232849 个元数据块写出、33151 次数据完成、0 failed / 0 slow drains / 0 data error，最长排空 485 ms。截图仍为白苹果进度条，没有进入桌面，正常启动验收继续。

## 3. 截图与观察

用户要求每隔五分钟截图到电脑，已在本会话创建五分钟截图心跳，截图按上海时间命名并保存到忽略目录 local/rounds/songyuan-normal-smp/screenshots。截图采用 xnuloader 运行态屏幕读回，按实际 1200×2608、4800 字节 stride、BGRA 转 PNG；保留全分辨率，不需要手机触摸操作。观察与截图逐次短暂持有 Device 锁，休眠期间释放，禁止多进程并行传输。截图任务不重启、不 stage、不触发压力测试；设备离线或确认进入可操作桌面后暂停。

原始证据位于 local/rounds/songyuan-normal-smp。进度条尚未完成、APFS 当前零失败、SpringBoard 进程存在是不同层次的事实；后续必须查看实际屏幕和交互结果，不能据其中一个指标宣告进入系统。
