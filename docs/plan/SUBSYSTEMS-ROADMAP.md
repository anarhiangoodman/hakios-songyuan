# Redmi K100 Pro Max（songyuan / SM8850）外设适配与验收

2026-12-14 离线批次使用原厂 Android 保存的实时 FDT（`local/device/power-key-stock/live.json`），以其中的板级覆盖层为准。内核候选包含 GPU/IOSurface 修改 `a9410d1` 和音量加键修改 `be47dfe`，使用 RAM Data、8 核、120 Hz、双 VIG 零拷贝及纯 NativeAdrenoMetal。39 项主机测试通过，重新打包后的 XNUP、APFS、launchd 和壁纸配置通过结构及摘要校验。本轮未连接手机。两小时循环日志、每轮详细结果和载荷位于 `local/rounds/offline-2026-12-14/`。

## 1. GPU 与显示合成

上次真机反馈是双 VIG 零拷贝打开后高频切页偶发撕裂。内核现在从 SwapEnd 入队开始增加 IOSurface 使用计数，DPU 锁存时独立持有，退役后解除。保留 `TU_DEBUG=sysmem` 以减少变量。离线回归覆盖 GPU fence 等待失败、surface 复用、离散物理页导出和 DPU 几何边界。真机分别跑两组相同的高频切页动作，比较原生 scanout 打开和回退复制时的视频、`kern.annibale.songyuan_scanout`、fence 超时和帧时间。并检查单边 VIG 锁存超时后仍占用的槽位。稳定后再单独评估 GMEM。

对照本地 `data-a-live-selected/wsl/pandora_dpu.c` 的双管线提交与完成验证、`UniXNU-pudding-selected/scripts/pudding_dpu.c` 的板级探针。沿用各自的验证顺序，寄存器值以本机为准。

## 2. CPU 调频与温控

FDT 为 6+2 集群。CPUCP SCMI 的 TX 和 RX 共享区为 `0x1d838000` 和 `0x1d838200`，mailbox phandle 指向 `qcom,cpucp-v2`，主窗口 `0x18830000`，DT 列出通道 0 和 2，CPU 节点使用 SCMI clock protocol `0x14`。板上 TSENS v2 有七个实例。现有 K90 `annibale_cpufreq.c` 写死 `0x17b4e000` 和 `0x17830000`。先实现 CPUCP v2 传输与超时清理，匹配 DT 里的两个 clock domain，查询协议版本和频点并对照 Android cpufreq。验证完成再逐域应用频率投票，核对频率反馈和 TSENS，并按原厂热区映射比对温升。温控框架可参考 `data-a-live-selected/wsl/PandoraThermalHID.cpp`。

## 3. 原生壁纸

历史查询可见 MercuryPoster bundle 和 `com.apple.posterkit.provider` 声明。候选验证了 `duetexpertd`、`mobileassetd` 的按需 Mach 服务注册及 MercuryPosterExtension 的 Metal 注入清单。优先由 `lsd` 同一次启动记录 PosterKit 在 SystemOS 或 Cryptex 的实际路径、LaunchServices provider record、extension point 查询与枚举结果。用 RAM Data 对比全新建库和既有缓存结果，查清扫描可见性、路径和权限。ExtensionKit 返回 provider 后，再查扩展进程、资源加载、快照生成及设为锁屏和主屏后的实际像素。参考 K90 的 [Mercury 壁纸追踪](../../upstream/k90-workspace/docs/analysis/2026-10-31-mercury-wallpaper.md) 和本地 `xuanwu-selected/userland/userland/src/inject26.c` 的进程注入方式。

## 4. 扬声器和系统声音

FDT 指向 `remoteproc-adsp@03000000`，固件为 `adsp.mdt` 与 `adsp_dtb.mdt`，ADSP GLINK 有 GPR 端口和 SPF core、audio-pkt、Q6PRM 子服务。先用原厂固件与 PAS 启动 ADSP，核对保留内存、GLINK 握手和 GPR 服务枚举，再从 Android mixer 路由与功放驱动绑定确认实际 speaker FE/BE、SoundWire slave 和增益。XNU 侧复用 AudioReach 的图管理，先开单路低音量 PCM，验证完成回调、关路和复位后的再次播放。参考 K90 的 [音频与音量分析](../../upstream/k90-workspace/docs/analysis/2026-11-02-audio-and-volume.md) 及 `annibale_adsp*.c` 和 `annibale_audio_reach.c`。

## 5. Wi-Fi

本机 DT 有 `pcie@1c00000/pcie_rp/cnss_pci0` 和 WCN786x 家族节点。先从 Android 抓 PCI vendor/device/revision、实际 WLAN 固件和 board data 的选择，以及 CNSS 电源时序。XNU 先验证 RC0 配置空间和链接训练，再按枚举的 ID 选择 MHI BHI/AMSS、QRTR WLFW 和 ath12k 驱动路径。验收顺序为 firmware ready、扫描、关联、DHCP 和重连。参考 K90 的 [CNSS2 与 WLFW 顺序](../../upstream/k90-workspace/docs/analysis/2026-11-01-android-cnss2-wlan-bringup.md)，重点对照 host capability、board data 和掉电恢复。原厂 MAC 继续留在本地输入。

## 6. 电量显示

原厂 FDT 有启用的 `remoteproc-soccp@a3380000` 和 `pmic-glink-rpmsg`，其中通用 `battery-charger` 子节点为 disabled，`mca,business_battery` 为 ok。先在原厂 Android 确认 `/sys/class/power_supply` 对应驱动、MCA 背后的实际 provider 及 SOC、电压、电流、温度的单位。确认 GLINK 服务、消息 owner/opcode 和数据布局后，以查询方式接到 `AnnibaleBattery` / `IOPMPowerSource`，验证状态栏电量、插拔充电、电量更新和断链后的状态失效。K90 Battery 实现供 IOKit 注册及状态更新参考。

## 7. 蜂窝网络

本机为 `remoteproc-mss@04080000`，配套 `modem.mdt`、`modem_dtb.mdt`，IPA/GSI 窗口为 `0x03e00000` / `0x03e04000`，DT `qcom,ipa-hw-ver=0x18`。先核对原厂驱动对应的版本枚举、固件分区与分段镜像，完成 PAS 启动和 QRTR 服务发现。先验证 QMI DMS/UIM/NAS 真实应答，再接 WDS/PDP 和 IPA/GSI 数据通路，最后联调 CommCenter 的注册和实际 IP 流量。参考 [K90 蜂窝遗留问题](../../upstream/k90-workspace/docs/plan/2026-12-08-cellular-weather-followup.md) 的 QMUX→QRTR 路由和恢复问题。验收需要有 SIM 注册、可收发 IP 流量及飞行模式恢复的证据。

## 8. 音量键与音量滑块

`/soc/gpio_keys/vol_up` 指向低电平有效的 TLMM GPIO 101，Android 输入清单也列出独立的 gpio-keys 设备。本轮已接入只读采样，检查输入复用状态，使用三次采样消抖和现有 HID 消费者事件。音量减沿用 PMK8850 RESIN。主机测试覆盖启动时按住、去抖、按下和松开。真机核对两个键各产生一组 HID 事件，随后验证 HUD 和控制中心是否读写同一音量值。23G90 侧按 K90 的 [音量服务分析](../../upstream/k90-workspace/docs/analysis/2026-11-02-audio-and-volume.md) 检查 `audiomxd`、volumecontroller 和 arm64e HAL 默认输出的服务链，再用扬声器实际响度验收。

## 9. 亮度与亮度滑块

现有 `flip_start()` 在 SONGYUAN_PORT 下先返回，K90 的 `dcs_start()` 和硬编码地址 `0x0ae94000` 因此都在该路径之外。原厂 DSI0 和 DSI1 控制器为 `0x09ac0000` 和 `0x09ac3000`。主显示默认 panel phandle 指向 NT37801 FHD+ command，DCS 背光范围 `0x000a..0x0fff`，Android 逻辑亮度上限 `0x1fff`。真机先匹配实际面板身份和继承的 DSI 命令模式，再单独验证 `0x52` 读回。新增 songyuan 板级亮度表，将 CoreBrightness 的逻辑亮度单调映射到 DBV，按面板定义处理零值和最低亮度。通过已知中间值验证 `0x51` 写入与 `0x52` 回读一致后，再接 `AppleARMBacklight`。双 VIG 零拷贝、休眠唤醒和设置/控制中心滑块都要产生一致的面板亮度。参考 [K90 亮度调用链](../../upstream/k90-workspace/docs/analysis/2026-11-02-brightness-control.md) 及 `MiniFramebufferDCS.inc` 的命令和读回代码。
