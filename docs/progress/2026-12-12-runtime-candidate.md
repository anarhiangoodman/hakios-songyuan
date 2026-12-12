# 新基线内核与 SHNGROOT 候选

## 1. 已完成的离线改动

从固定 K90 提交独立准备源码。新增 SONGYUAN_PORT 构建层，保留已验证的 songyuan MPIDR/GIC/GOP 与 PSCI 路径。运行态绕过 K90 菜单、切槽、GPT 维护与自动日志写盘，允许有限的载荷下载、运行、日志和 annsh 命令。K90 控制器 MMIO/native UFS、PMIC、Goodix、无线、相机、音频与 A830 初始化关闭；返回链也不调用这些未接管设备的 MMIO 清理。

存储改为现有 unixnu 的 SHNGROOT v2：检查 32 GiB 容量、四个准确条目名称、SHA-256、类型、对齐、边界和重叠，再确认 OS/SystemOS 的 NXSB，发布两个只读块窗口。使用本机 UEFI 的 UFS 实现，未声称已完成 SM8850 native UFS 驱动。所有块写请求及内核持久化日志均拒绝。

新基线 init 接入两个系统窗口、共享缓存目录、原生 launchd 配置与 RAM Data。annsh 与 input26-service 编译完成，用户态缓存保留上游按需服务配置。现有 OS 为 V54，新增从同版 IPSW 生成的 V54 身份，避免套用 K90 的 V57 资源。原厂系统卷未修改。

## 2. 本机外设替换

| 项目 | 本机证据与候选 | 本轮边界 |
| --- | --- | --- |
| 存储 | 原厂 DT UFS HC 0x01d84000；现有 UEFI 已能读 unixnu | 新 loader 窗口已编译，等待新内核实测；不启用 K90 HC |
| 触摸 | 原厂 DT QUP4 SPI 0x01a80000、RPMh DRV2 0x18920000；历史 FocalTech 0x5883 / 8 字节节点 | 提取独立 songyuan_touch.c，已编译；GPIO/固件身份和 DMA 归还仍待核对，普通构建禁止开启 |
| CPU/中断 | 本机 MPIDR、GICD 0x17000000、GICR 0x17080000 | 首轮单核 CPU7；SCMI 性能控制尚未接入 |
| 显示 | GOP 1200×2608、stride 4800、0xfc800000 | 仅继承 GOP；K90 DPU12/DSI/亮度路径关闭，未验收刷新率 |
| GPU | SM8850 Adreno 840v2，历史 gen80200 固件线索 | A830 入口关闭，840v2 新基线适配未完成 |
| 音频/无线/相机/基带 | 需要本机供应商节点、固件与传输契约 | K90 初始化关闭，不把关闭写成支持 |

FocalTech 代码来自恢复的前期 HakiOS songyuan 修改，没有引入 UniXNU 后续驱动。其原有 SMMU/GPI 做法缺少可靠的资源归还契约，不能为尽快亮桌面而直接开启。

## 3. 编译与测试

XNU、运行态 loader、init、annsh、输入服务、SpringBoard 兼容库均已编译。两个 RAM APFS 卷各 4 MiB，完整载荷约 28.4 MiB，低于当前传输预算。源码补丁可重新应用，Apple 标签加全部 XNU 补丁已在新目录检查。

验证包含 SHNGROOT 实际 C 解析器的错误摘要、重叠、越界、错误对象类型与名称测试；正常/失败 RAM Data 路径与禁止持久化探测；SHNGROOT 切根、SystemOS 失败和绑定失败；annsh 邮箱协议；既有 stage1 命令限制和打包检查。主机测试不替代手机上的 DMA、APFS 挂载或桌面验收。

## 4. 真机阻塞

本轮准备上机时，Android ADB 已无法找到设备，Fastboot 也没有设备。kernel-probe-1 仅执行了 Android 只读身份查询，未到 reboot bootloader、fastboot boot 或内核载荷上传。因此不能称新内核已经启动或失败，更不能宣称已进入 iOS。随后继续完成离线构建，没有盲复位或刷写。

下一轮需要设备重新枚举，先验证 40 秒单核内核及返回，再运行 180 秒 SHNGROOT 用户态候选，并按日志继续修复到原生 iOS 桌面。完整复现命令见 [运行态构建](../BUILD-RUNTIME.md)。

## 5. 新内核真机首批结果

设备重新上线后完成两轮 RAM 测试，没有进行第三轮。40 秒单核测试在 CPU7 运行新基线 Darwin 25.6.0 内核，发布 OS/SystemOS 两个只读窗口，随后返回 loader 并恢复 Android；根卷预检前后一致。没有 RAM 根卷的探针等待 IOMedia 属于这轮配置的预期边界。

180 秒用户态候选完成 OS 只读挂载、50 个系统应用入口和切根，SystemOS 挂载及共享缓存别名失败，init 在 launchd 前停止。切根后原 RAM 卷位于 /private/preboot，其根目录缺少 Cryptexes/OS；构建工具已补齐该挂载点及早期 xpc 目录，并新增实际挂载错误日志。修正版已编译打包，尚未上机。用户照片与此失败阶段一致，44% 只是 loader 阶段提示，不表示原生桌面已启动。

该失败轮仍由定时返回链回到 loader，PSCI 重启后 Android ADB 曾重新上线，容量、四条目清单及 APFS 首块检查与启动前一致。用户随后要求回 Android，未再发起新启动；再次查询时 USB 已不在 ADB/Fastboot 列表，因此区分“报告已确认恢复 Android”和“当前 USB 未枚举”。

另发现上游 oem log 在返回后重新组合空内核日志，导致报告误记 kernel_log_present=false。运行中的私有 live.log 已记录 Darwin 版本及用户态失败信息；修正主机证据保存和运行态 loader 返回后日志读取，修正版未实测，不篡改原始报告。
