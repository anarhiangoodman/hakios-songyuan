# 2026-12-12：新基线首次 USB loader 验证

## 1. 输入与范围

基于 sources.lock.json 的 K90 固定版本，应用 songyuan 的平台识别和只读 stage1 补丁。使用此前已验证的 songyuan FD/BootShim，通过 Android → Fastboot → fastboot boot 临时启动，不刷写、不切槽、不重分区。

OS/SystemOS 数据仍来自现有 unixnu（sda35、32 GiB）。上机前 Android 只读检查确认 SHNGROOT v2 的四条目、容量和 APFS 首块有效，设备序列号和原始日志留在 local/。

## 2. 已验证结果

| 项目 | 真机结果 |
| --- | --- |
| product | xnuloader |
| platform | songyuan |
| songyuan-stage | usb-readonly-1 |
| version-bootloader | songyuan-stage1 |
| build-id | unknown，修改后源码不冒用上游提交 |
| result | idle 0 0 |
| screen | 1200 2608 4800 bgra |
| 日志 | 包含平台识别和只读 stage1 标记 |
| 危险命令 | oem probe 在分派前被拒绝，无写入发生 |

本轮没有启动新基线内核，没有声称出现 iOS 桌面或 runtime shell。

## 3. 恢复失败与修正

首次 stage1 的 reboot 走 UEFI 冷复位。Fastboot 返回 OKAY 后，Android 未重新枚举，xnuloader 查询也无应答，主机只残留 USB 身份。主机脚本同时存在把切换瞬间离线误判为失败的缺陷，导致多发一次重启；第二次 USB 写入失败。后续固定时限轮询仍未恢复，已停止设备操作。

主机等待现在容忍切换中的离线，但截止时间不延长；已发送 reset 时不再重复发送。镜像中的复位已改为 PSCI_SYSTEM_RESET，补回此前 SM8850 有证据的虚拟看门狗 SMC，复位失败不继续喂狗；120 秒无主机命令也停止喂狗。

修正版只完成离线编译和镜像结构校验，未上机。自动往返仍为失败，不把 loader 部分成功写成整体成功。下一轮必须先有可靠的软件或外部恢复条件。

## 4. 旧基线最后一轮

旧恢复目录在切换基线前，已运行到 OS/SystemOS 挂载、原生 launchd 和临时 RAM Data。RAM Data 使用旧 init 的 ramfs 与 145 个目录，内容不持久化；随后 watchdogd 退出引发 panic。这个结果证明 RAM Data 遗漏已补，但不证明桌面完成，也不能代替新 K90 内核验收。

旧源码、镜像和原始日志保留为本地对照，不混入本仓库的源码提交。

## 修正版真机往返验收

设备恢复在线后，仅进行一轮 RAM 临时启动。镜像 SHA-256：`6c00308588cfcda9ac29d8b9807b41b970df7ddbe7544060c4779a310fa32db9`。平台为 songyuan，阶段为 usb-readonly-1，屏幕 1200×2608、stride 4800；日志读取及拒绝测试均通过。发送 reboot 后 Android ADB 自动重新上线。

前后只读预检完全一致：unixnu 容量 34359738368 字节、SHNGROOT 四条目摘要/范围、OS/SystemOS APFS 首块检查。没有改槽、刷写或重写根卷；该比较不是全盘内容哈希。私有报告保存在 `local/rounds/stage1-recovery-verified/`。8 项相关测试及工作区校验通过。

此次通过的是正常 PSCI 重启路径，不证明看门狗失联兜底成功，也未启动新基线 XNU、挂载新内核根卷或进入桌面。下一阶段为 SM8850 最小内核平台和安全设备关闭路径。
