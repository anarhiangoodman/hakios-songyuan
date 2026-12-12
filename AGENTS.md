# hakios-songyuan 工作约定

## 1. 范围

这是独立的 songyuan/SM8850 移植工作区。上游版本由 sources.lock.json 固定，用户已要求 kernel/userland 的本机修改直接提交到各自 songyuan 分支，保持已提交的子模块干净；sources.lock.json 固定这些集成提交并保留上游基线。patches/ 留作历史复现，不能重复应用到已集成源码；local/ 仅放构建产物。先读 README.md、docs/STATUS.md、docs/plan/PORTING.md 和 docs/DEBUGGING.md。上游文档固定在 upstream/k90-workspace，不把其 K90 实测结论写成 songyuan 已支持。

## 2. 设备与存储

当前已按用户授权迁移 GPT 为 darwin/sda35 16 GiB（SHNGROOT v2 四条目）、darwin_var/sda36 32 GiB、darwin_nvram/sda37 32 MiB，旧 unixnu 已删除。以 docs/plan/SEPARATE-DISKS.md 和最新部署报告为准，不继续套用旧 unixnu 偏移。通常禁止自动重新缩容、创建分区、格式化、重写根卷、切槽、修改 GPT 或刷 boot。2026-12-13 用户明确要求删除 unixnu 并重划为 darwin 16 GiB、darwin_var 32 GiB 的 K90 式布局；本次授权包括所需 /data 缩容、GPT 修改及新系统/Data 初始化，执行前须全量备份验证旧 unixnu、核对实时 GPT/F2FS，并使用本机规划。未授权刷 boot 或切槽。新增硬件路径必须有本机证据。任何持久化写入都需要用户另行明确授权。

设备命令带明确序列号，序列号通过 ANDROID_SERIAL 提供，不写入跟踪文件。无人值守命令有固定超时和退出条件；同时只允许一个传输进程。收到 reset 的 OKAY 不代表 Android 已恢复，必须等待并验证重新枚举。软件恢复失败后停止设备命令，保存证据并继续离线分析，不盲目连续复位。每批至多三轮，不靠重复相同探针堆结果。

## 3. 调试与验收

Android 使用 ADB；iOS 使用与上游一致的 xnuloader/Fastboot 命令邮箱、annsh 和日志。没有原生 adbd 时不得声称支持 iOS adb shell。stage1 只允许查询、日志、截图及明确的复位，不启动未适配内核，不维护槽位/GPT，不启用 K90 外设驱动。

功能状态区分上游实现、旧基线验证、新基线编译、新基线实测和未实现。修复底层契约，不用 UI 强改、伪造成功或跳过签名检查掩盖问题。构建日志写 local/，测试报告明确记录失败与恢复结果。

## 4. 文档与隐私

文档一段一行，二级标题连续编号，路径使用项目相对路径。原始日志、截图、固件、IPSW、根卷、GPT 备份、设备身份及绝对本机路径留在忽略目录，不提交。只提交必要且去标识的结论，保留第三方许可证和来源。索引不等于逐篇人工精读，文档覆盖状态必须准确。

## 5. 搜索与验证

先使用 git ls-files 列举源码，再在指定源码目录 git grep；未跟踪产物仅按已知路径列举和读取单个文件。禁止递归扫描大产物目录，禁止将大于 50 MB 的镜像整文件读入内存。新增可复用工具单文件不超过 1200 行。改动后运行 tests/ 中相关测试、补丁应用检查和 docs 中记录的构建检查。除非用户明确要求，不推送或发布仓库。
