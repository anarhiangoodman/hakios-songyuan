# FocalTech 真机分段定位与软件 SPI 回退

## 1. 已证实的故障边界

初版 songyuantouch=1 早期复位，关闭触控的同内核可运行。新增显式 touch_phase 阶段门禁后，按批次对照验证：映射/RPMh ID、L4I_E0 1.8V/AVDD、QUP4 时钟/SPI 引脚/SE、GPI 空闲状态、SMMU 配置及 DMA 环初始化均能运行。阶段门禁只结束触控线程，系统继续启动；不设置返回计时器。阶段成功轮使用显式 stop，在 returned 且未 held 后重启 Android，已确认重新枚举；它们不是自动崩溃返回。

首笔传输 touch_trace 真机日志显示缓冲区准备和 RX doorbell 后 USB 仍可读，最后标记为 TX doorbell，随后失联并自行回 Android。关闭 GPI IRQ 掩码不能消除此复位。因此“DMA 环初始化成功”不能写成“DMA 数据传输可用”，根因仍可能涉及描述符、地址转换或固件权限。现将轮询模式中的 GPI 中断源关闭，失败不再原地重置可能活跃的 DMA 环；未宣称修复硬件 DMA。

本机 Android DT 确认 QUP4 SE0 spi@1a80000、focaltech_ts@0、GPI reg 0x1a00000/size 0x60000、EE offset 0x10000、可用掩码 0x1e、静态保留掩码 0x1，以及 GPI SID 0x536。GPII 地址公式与 [Linux GPI 驱动](https://github.com/torvalds/linux/blob/master/drivers/dma/qcom/gpi.c) 的 ee_base 减 offset 及 GPII 寄存器偏移交叉核对，不能仅凭节点名更改地址。原始 DT 读取结果仅保留 local。

## 2. 已恢复的实际输入链路

从旧 hakios-arm64e-songyuan 的软件 SPI 回退实现移植 touch_gpio=1，使用 GPIO48/49/50/51 的 mode 0、MSB first 通信，保留 EGPIO 配置位，不启用 GPI/SMMU、不分配 DMA。它是显式慢速诊断/回退路径，不能代表最终 SPI 性能；触控功能本身仍默认关闭；显式启用 songyuantouch=1 后，默认选这条已验证的软件 SPI 路径。

真机依次读取 Boot ROM ID 0x5883，上传校验一致的 153276 字节 PRAM，进入固件 0x36，确认寄存器 0x9e=0（退出 THP）。随后得到格式 2 的真实单指报告和变化坐标。日志进一步确认 input26-service 从 /dev/annibale-touch 收到 type 1 DOWN 与 type 2 MOVE，backboardd 已注册主屏 digitizer。这是本轮真实验证，不是主机注入或自动滑动。

用户照片仍为白苹果进度条，之后反馈缓慢推进。backboardd 此时设置 TouchDetectionMode=0xff，输入服务按上游逻辑接收但不向场景转发触控事件；没有强制开启它来绕过启动状态。真实 UP、多指、坐标旋转与页面点按、长轮延迟、完全 polling 后的 loader 归还仍未全部验收。不能把“真实采集到 input26”写成“首次设置页面可正常操作”。当前运行保留，不为收尾而重启。

## 3. 同轮启动与存储状态

同轮原生 launchd、SpringBoard/backboardd、迁移插件和 Metal 合成运行，Setup 尚未成为前台页面。用户确认进度条缓慢加载，没有因此清空 Data 或重装系统。APFS 采样仍有 5 次失败/慢速排空，0017 尚未完全解决写回问题；触控工作不掩盖该结论。原始日志和镜像均在 local，不提交用户信息。

## 4. 代码、构建和复现

内核修改直接提交到 hackios-xnu-kernel/songyuan，0019 仅保存历史增量。父仓库 sources.lock.json 同步固定提交，prepare-runtime 不重复应用已集成补丁。userland 无需新改协议，沿用既有 input26-service。保留原来的软件 SPI 实现来源和各仓库许可证，不提交 PRAM 二进制。

完整内核编译通过；19 项主机测试通过，包括新增的生产软件 SPI 函数测试（位序、返回数据、片选/时钟收尾、空/超长请求和停机拒绝），以及触点解析和 DMA 归还故障注入。真机所用 GPIO payload 离线契约校验通过。所有主机测试只证明相应软件契约，不取代本节列出的待验收硬件项。

```sh
python3 tools/build-runtime-payload.py \
  --source hackios-xnu-kernel \
  --kernel /path/to/mach.development.bcm2837 \
  --stage0 local/builds/stage0-touch \
  --out local/images/payload-songyuan-touch-gpio.bin \
  --budget 0 --gmu-stage 14 --persistent-data --touch --touch-gpio
```

当前候选为 local/images/payload-songyuan-touch-gpio.bin，证据目录为 local/rounds/songyuan-touch-gpio。touch_trace 只用于一次传输诊断，含短暂观测停顿，不包含返回/重启计时器；性能验收不得打开。分段候选 phase3/5/8/12/13/9 以及失败的 polling/trace 轮分别保存，批次复盘后才继续新条件测试，没有重复同一失败探针。

GPI 后续实验必须显式 --touch-dma-probe，并带 --touch-phase 或 --touch-trace；普通 --touch 默认 touch_gpio=1，避免误入已知复位路径。此默认值调整没有重启当前手机。
