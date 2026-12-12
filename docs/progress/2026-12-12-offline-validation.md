# SystemOS 修正版离线校验

## 1. 结论

仅进行离线校验，未发送 ADB/Fastboot 命令，未启动手机。固定上游提交、runtime 补丁及 92 项 Apple XNU 补丁在新目录完整应用通过；loader、stage0/init、annsh、输入服务与 SpringBoard 兼容库重新编译通过。本轮没有重新全量编译 XNU，使用此前编译的内核，并核对载荷内核摘要。

## 2. 挂载点与镜像

直接从打包后的 APFS 读取并确认 /Cryptexes/OS、/Cryptexes/App 和早期 /System/Library/xpc 均存在。切根将 md0 根移到 /private/preboot，因此正确的 SystemOS 目标来自 md0 根下的 Cryptexes/OS；仅在 md0/private/preboot 下建目录不够。旧故障镜像被校验器以缺少 /Cryptexes 准确拒绝。

两个 RAM APFS 镜像均通过独立 apfsck 的结构检查，内核实际 apfs_lib 的主机版本逐文件读取比对通过：boot 16 条、helper 647 条，内容、类型、权限、长度及内容摘要一致。545 个 launchd 配置、annsh 路径、28,932 字节 RAM Data 模板、Mach-O 架构和严格代码签名检查通过。完整 XNUP 的边界、组件摘要、V54 身份、单核及只读启动参数匹配清单，未开启待验证外设。

## 3. 发现并修正

新目录从 git archive 导出时，两份 launchd plist 带组可写权限 0664。打包工具现在统一为 0644，校验器拒绝组或其他用户可写的 launchd plist。归一后新构建的 boot/helper APFS 与前一份修正版逐字节一致。loader 新编译仅 PE 时间戳有两个字节变化，执行内容一致，不声称 EFI 逐字节可复现。

相关 9 项仓库测试、8 项 annsh 邮箱检查、OS/SystemOS 切根成功/失败场景及 RAM Data 挂载失败和变异测试通过。离线挂载场景使用主机桩，不替代手机上实际 APFS graft、内核返回或 iOS 桌面验证。

## 4. 产物与后续边界

私有完整报告：local/OFFLINE-VALIDATION.json；镜像：local/images/boot-songyuan-offline-validated.img；载荷：local/images/root-userland-offline-validated.bin。所有原始资源及日志保持忽略，不提交。SystemOS 真机挂载、原生 launchd、桌面以及 RAM Data 服务所有权仍待下一轮验证，本次不启动设备。

可复用校验命令：`python3 tools/validate-runtime-offline.py --userland USERLAND_TREE --stage0 STAGE0_DIRECTORY --payload PAYLOAD.bin --output local/validation.json`。该命令只读本地产物，检查 manifest、APFS 和切根契约；APFS 独立结构/逐文件检查另按上游 tools/apfs/check-image.py 执行。
