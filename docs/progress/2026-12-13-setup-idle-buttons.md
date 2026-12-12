# Setup、空闲负载与电源键离线候选

## 1. 实测问题与边界

正常多核启动已完成迁移并显示白色 Setup 窗口及状态栏，但正文为空，未确认可操作桌面。正常工作负载累计超过两万次 APFS 提交，采样未出现失败或慢速排空；这不能替代故障注入和重启持久化验收。后续诊断发现 Setup 高频重复连接不存在的 com.apple.dmd，属于明确服务缺失；线程采样同时有高 CPU 消耗，但尚不能认定它解释全部发热。

用户报告空闲严重发热、电源键无效。两次 GPU 停止均失败并保留资源，已停止设备命令，用户手动返回 Android。当前不自动启动 iOS，五分钟截图自动化保持暂停。

## 2. 原生 Setup 服务修正

原系统 launchd 缓存含有 com.apple.dmd，但独立 LaunchDaemons 目录没有该 plist；旧扫描器重建缓存时丢失此任务。userland 5f95891 增加显式请求任务的缓存回退，并验证唯一性、MachServices 和可执行文件。新的 helper 补回原生任务，保留其权限与启动策略；尚未真机验证白屏消失。

## 3. 跳过首次设置参考的适配范围

已阅读固定提交的 [UniXNU 说明](https://github.com/UniXNU/UniXNU/blob/bd127c008cdc584b83cf00eaea269e4f1adf3cc8/docs/zh/guide/skip-setup.md)及其 seed-data-skip-setup.py。原工具处理打包的 APFS Data 种子，不能直接用于本机已部署的持久化 Data。新增 songyuan-setup-prefs 工具只借用完成标记与递归合并规则，针对本机 23G90 校验构建版本，保留未知偏好，并在显式 --apply 时备份、同步和原子替换；--check 不写入。

工具合并 purplebuddy、purplebuddy.notbackedup 和 migration 三个偏好，迁移版本采用本机实际 build。没有修改激活记录、设备身份、云管理策略或 watchdog，也没有使用 --no-auto-dim 禁止休眠。该工具已编译打包，但没有在手机执行，Data 未因此改变。跳过 Setup 与修复原生 Setup 是独立验收项，不能将跳过后的桌面当作原生引导修复。

## 4. 电源键和空闲触控候选

本机 Android 设备树及输入设备证据指向 PMK8850 PON_HLOS、SPMI v8、PPID 0x13；power 为状态位 7，resin 为位 6。kernel 71045bb 使用 observer-only 扩展读，不写 PMIC 配置；校验 arbiter 版本和通道归属，20 ms 阻塞轮询、两次去抖，连续三次读取失败即停止。候选仅启用电源和音量减，音量加未适配。参考 [Linux SPMI arbiter](https://github.com/torvalds/linux/blob/master/drivers/spmi/spmi-pmic-arb.c) 和 [PON 按键驱动](https://github.com/torvalds/linux/blob/master/drivers/input/misc/pm8941-pwrkey.c)，未把其他机型寄存器直接照搬。本机按键尚未验收。

kernel 79f3bc3 提供显式 touch_irq_idle=1：空闲且 GPIO158 中断未置位时，完整 SPI 报告读取由约每 4 ms 一次降至约每 250 ms 看门狗一次；有触点或中断置位恢复原轮询频率。没有改变 PRAM 加载或 SPI 位时序。默认关闭，下一候选显式启用；实际触控延迟、释放事件和温度改善尚未验收。关闭全量内核刷屏日志减少诊断负担，不据此宣告功耗问题解决。

## 5. 离线产物与后续验收

候选 local/images/payload-songyuan-next-idle-buttons.bin 使用 bootcpu=7 cpus=8 ufs=2、持久化 Data、原生 dmd、触控空闲门控及电源键；没有返回计时。内核构建、helper 构建与载荷离线校验通过，hardware_verified 为 false。kernel 固定 79f3bc3，userland 固定 5f95891；源码修改已分别本地提交，不推送。

GPU device 14 停止失败仍未解决，625d797 只增加具体失败阶段日志。下一轮需先验证原生 Setup、空闲 CPU/温度收敛、电源键锁屏唤醒与触控，再评估跳过 Setup。不得在 returned-held 状态再次 stage；软件恢复失败后停止操作，不能靠连续复位继续测试。

## 6. 本轮真机结果

用户授权启动后，从 Android 临时加载全新 RAM loader 和本候选，未刷 boot、未改 GPT、未设置返回计时。原生 dmd 进程正常启动；用户照片确认 Setup 语言选择列表已显示，发生在跳过偏好应用之前，因此白屏已取得实际改善，但完整首次设置流程未验收。

随后按用户明确要求跳过 Setup，工具 --check 确认 23G90 与三个偏好有效，--apply 成功备份并合并。重载偏好进程和用户界面会话后，主机全分辨率截图确认 SpringBoard 桌面、应用图标与 Dock 已绘制。未以进程存在替代截图证据；此结果不代表应用操作、壁纸、触控多指或电源锁屏均已通过。

本轮 PMIC 日志确认 arbiter 0x80000001、2048 通道、PMK8850 GEN3 HLOS APID 465 ready，真实按键效果仍待用户操作确认。截图时 APFS 为 1776 次提交、46151 次数据完成，0 失败、0 慢速排空、0 待映射/待 I/O。空闲温度和 GPU 停止仍未验收；设备保留运行，没有 stop 或再次 stage。证据保存在 local/rounds/songyuan-next-idle-buttons，偏好原件备份位于设备 Data 的 songyuan-setup-pref-backup 目录。
