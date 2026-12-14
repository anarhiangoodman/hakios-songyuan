# 新基线运行态候选构建

## 1. 验证边界

当前内核、loader、init、annsh、输入服务与两个 RAM APFS 卷已编译。新运行态尚未真机启动。设备在本轮启动预检时已不在 ADB/Fastboot 列表；预检失败发生在 reboot bootloader 之前，没有进行这轮 RAM 启动。此前 stage1 正常 PSCI 往返通过的结论保留，但不外推为新内核恢复通过。

内核沿用上游 BCM2837 构建配置的通用 ARM64/非 Apple 平台入口，实际 MPIDR、GIC、显示和 I/O 参数由 songyuan loader 的 DeviceTree 提供。ARM64 内核启用上游 arm64e 用户态支持；不能把产物称为原生 arm64e 内核构建。

## 2. 准备固定源码

更新：kernel/userland 已直接集成本机修改并提交到各自 songyuan 分支。实际源码可直接在 hackios-xnu-kernel 与 hackios-xnu-userland 查看、构建，无须导出。下方 prepare-runtime 命令仅用于可选的隔离构建与回归检查，已集成提交会跳过重复打补丁；不能手工再次叠加 runtime.series。最新触控构建与验收范围见 [触控记录](progress/2026-12-12-touch.md)。

```sh
python3 tools/prepare-runtime.py --out local/builds/runtime-new
cd local/builds/runtime-new/hackios-xnu-kernel
bash xnu26/apply.sh
bash xnu26/deps-macos.sh --stage1
NO_WIFI=1 bash xnu26/build-macos.sh MAKEJOBS=--jobs=8 exporthdrs installhdrs
bash xnu26/deps-macos.sh --stage2
NO_WIFI=1 KERNEL_BUILD_DATE='Sat Dec 12 00:00:00 CST 2026' \
  KERNEL_BUILD_OBJROOT='songyuan-k90-port/DEVELOPMENT_ARM64_BCM2837' \
  KERNEL_UUID=dda281ba-4ab8-427e-8303-22b1bf5d0e45 \
  bash xnu26/build-macos.sh MAKEJOBS=--jobs=8
```

需要 Xcode iPhoneOS SDK、系统 make、clang，以及 loader 使用的 lld-link。工具不会修改固定子模块；XNU 的 Apple 标签提交由 apply.sh 检查。上游库按原版脚本准备，songyuan 的变化全部在补丁层。runtime.series 是独立的完整候选补丁，**不要先应用 stage1 的 series 再叠加 runtime.series**。

## 3. 匹配现有系统卷身份

现有本地系统资源为 iPhone18,2 / 23G90，使用 V54；K90 默认的 iPhone18,3 / V57 与它不匹配。候选增加独立 V54 身份，芯片 ID 0x8150、板 ID 0x0e 来自匹配 IPSW 的 BuildManifest。身份只决定 iOS 资源选择，不作为手机硬件驱动地址，也不表示 Apple 激活、SEP 或基带能力可用。

```sh
python3 tools/build-identity.py --ipsw /path/to/iPhone18,2_26.6.2_23G90_Restore.ipsw \
  --kernel local/builds/runtime-new/hackios-xnu-kernel --report local/identity-v54
cd local/builds/runtime-new/hackios-xnu-kernel
EXTRA_CFLAGS=-DSONGYUAN_PORT LOADER_VERSION=songyuan-runtime bash xnuloader/build.sh
```

生成器只读取 IPSW 清单与小型 DeviceTree 组件，使用 macOS libcompression 解压。原始 DeviceTree、IPSW 和根卷不提交。匹配组件 SHA-256 为 `89d10bf2ea98a0e0b68ea585c8e4d10898fd09aa2f2568dcb6d97b8935c0e6d3`；生成头文件 SHA-256 为 `4b9e7b7089fadb3206a57e712d8005dc67f9519c61eef3c471e07dd81b56fbf3`。

## 4. RAM 启动卷与用户态

回到仓库根目录。OS_ROOT 必须是从同版原厂 OS 提取的资源目录，不能指向手机个人 Data。系统镜像本身继续使用已有 unixnu，不重新制作或写入。

在 23G90 上测试壁纸时，可给下方的 build-stage0.py 加上 `--poster-registration`。该选项编译注册工具并加入 rc.jobs，启动时会尝试补登记缺失的扩展，可能更新 Data 上的 LaunchServices 数据库。默认关闭。核对日志中 MercuryPoster 和 GradientPosterExtension 各自的 `linked=1`，再单独验收扩展启动和锁屏显示。关联成功仅表明系统能枚举扩展。

```sh
python3 tools/build-stage0.py \
  --userland local/builds/runtime-new/hackios-xnu-userland \
  --kernel local/builds/runtime-new/hackios-xnu-kernel \
  --os-root /path/to/stock-os-root --out local/builds/stage0-new
python3 tools/build-runtime-payload.py \
  --source local/builds/runtime-new/hackios-xnu-kernel \
  --kernel local/builds/runtime-new/hackios-xnu-kernel/xnu-src/xnu-12377.121.6/BUILD/obj/DEVELOPMENT_ARM64_BCM2837/mach.development.bcm2837 \
  --stage0 local/builds/stage0-new --budget 180 --out local/images/root-new.bin
python3 tools/pack-loader.py --reference local/inputs/verified-songyuan-loader.img \
  --loader local/builds/runtime-new/hackios-xnu-kernel/xnuloader/loader.efi \
  --stage runtime-ready --output local/images/runtime-new.img
```

boot.apfs 是 md0，运行 stage0；helper.apfs 是 md1，挂载到 /annibale 后运行新基线 init。init 只读挂载 /dev/ufs_root_os，切根后将 /dev/ufs_root_systemos 挂载或 graft 到 /private/preboot/Cryptexes/OS，验证 arm64e 缓存并绑定兼容目录。bindfs 的来源检查只沿 backing vnode 核对卷，签名/UBC 状态继续使用打开的 vnode，没有跳过签名验证。

默认 Data 使用 ramfs；显式持久化候选另见第 6 节。var.skel 从原厂 OS 模板生成；当前提取树没有原始 uid/gid 清单，脚本按 root/mobile 分配，其他系统服务的所有权仍待真机验证。这是用户态启动的已知限制。launchd 缓存、annsh 和输入服务置于 RAM 辅助卷；基础辅助卷不包含固件、TrollStore 或 Metal 插件；A840v2 的固件和原生 Metal 另由 add-gpu-firmware.py 与 add-metal-stage0.py 加入，且须使用已验收的 stage 14 服务路径。

## 5. 限时上机与恢复

```sh
export ANDROID_SERIAL='你的 Android 序列号'
python3 tools/cycle-runtime.py --image local/images/runtime-new.img \
  --payload local/images/root-new.bin --report local/rounds/root-new --budget 180
```

首轮应先不传 --stage0，构建 40 秒 kernel-probe，再验证内核的返回链。运行工具核对镜像/载荷摘要与预算，启动前检查根卷，保存实时/最终日志，只有资源已释放才发送 PSCI 重启并验证 Android 与根卷预检。held、USB 超时或恢复失败会停止，不连续复位；一次往返成功也不等于 iOS 桌面成功。

## 6. 持久化 Data 候选

先阅读 docs/plan/PERSISTENT-DATA.md，单独完成固定尾部备份、空白确认、build-data-image.py 生成与 deploy-data-image.py 全量读回验证。禁止覆盖整个 unixnu，也不修改 GPT。当前补丁已含受限 mailbox 写入和保留已有模板文件的 init。重新构建 stage0 后，将固件、Metal 加入辅助卷，manifest 应保留 persistent_data_capable=true。

打包 loader、载荷和运行往返均需显式传 --persistent-data；build-runtime-payload.py 与 --ramdata-mb 互斥。载荷使用 songyuan_persistent_data=1，Data 几何必须为 offset=17179869184、bytes=17179869184。--persistent-data 不会格式化或部署 Data；现场 Data 不存在或不符合要求时 init 失败，不回退为 RAM。

```sh
python3 tools/pack-loader.py --reference local/inputs/verified-songyuan-loader.img \
  --loader local/builds/runtime-new/hackios-xnu-kernel/xnuloader/loader.efi \
  --stage runtime-ready --persistent-data --output local/images/runtime-data.img
python3 tools/build-runtime-payload.py \
  --source local/builds/runtime-new/hackios-xnu-kernel --kernel /path/to/new/mach.development.bcm2837 \
  --stage0 local/builds/stage0-metal-new --gmu-stage 14 --persistent-data --budget 240 \
  --out local/images/runtime-data.bin
python3 tools/cycle-runtime.py --image local/images/runtime-data.img --payload local/images/runtime-data.bin \
  --persistent-data --budget 240 --diagnostics --diagnostics-after 160 --boot-threads \
  --report local/rounds/runtime-data
```

上述仅为候选复现流程；桌面、多轮持久化和异常断电一致性的实际状态以 STATUS 为准。

## 7. 壁纸 Metal 与实际出帧对照

从已启用 AnnibaleMetal 的辅助卷构建。先在固定用户态源码中编译 `lsprobe`、`anntouch`、`libannibale-sb26.dylib` 和 `libannibale-sbmetal-experiment.dylib`。使用 `tools/add-display-diagnostics.py --poster-library --poster-metal` 生成新辅助卷，启用 MercuryPosterExtension 的 Metal 注册。用 `tools/validate-runtime-offline.py` 检查镜像内 dylib、注入配置和载荷参数。

为同一辅助卷构建两份 `--display-hz 120 --frame-pacing-immediate` 载荷。基线使用默认 222 MHz，另一份用 `--gpu-perf 10` 取 578 MHz。两份均使用 `--gmu-stage 14`。固定档位用于短时对照。用相同滑动动作比较实测提交及展示计数、GPU 等待和呈现耗时。验收记录见 [当前进度](STATUS.md)。

## 8. 壁纸图库服务候选

构建第 7 节的辅助卷时加入 `--wallpaper-cache <同版原厂 launchd.plist> --wallpaper-os <23G90 OS.apfs>`。打包器核验原厂缓存及两项服务程序，从同版缓存恢复 duetexpertd 和 mobileassetd 的按需启动定义。离线校验检查两项任务同时存在、匹配各自的 MachServices、镜像中的 plist 与启动缓存一致。上机分别验证设置中的「添加新墙纸」和实际主屏壁纸。

## 9. 更换辅助卷中的 Metal 插件

从固定源码编译 `AnnibaleMetal`，使用 `tools/add-display-diagnostics.py --metal-bundle` 将新插件替换到已有 Metal 辅助卷副本。工具检查 arm64e、代码签名及镜像摘要，离线校验会复核打包后的插件哈希。第 8 节的壁纸任务定义随辅助卷保留。
