# hakios-songyuan

基于 iola1999 的 K90 HakiOS 项目，为 **Redmi K100 Pro Max（songyuan、SM8850、Adreno 840v2）** 建立的独立移植工作区。按阶段推进，不将 K90 的功能直接视为本机可用。

## 1. 当前进度

- 上游主仓库、内核、用户态、TrollStore 已固定提交，文档索引覆盖 323 个文件；关键构建、移植、USB 和存储指南已核对，其余文档的精读状态保留在索引中。
- 新基线的 songyuan 平台描述、只读 USB stage1 loader 已编译，并在真机确认平台、1200×2608 几何、日志及命令限制。
- 首次 UEFI 冷复位失联已改用 PSCI 复位；修正版已完成 Android → RAM loader → Android 真机往返，根卷清单及 APFS 首块预检结果一致。看门狗失联兜底尚未单独注入故障验证。
- 旧恢复基线曾验证 OS/SystemOS 挂载、根切换、launchd 及 RAM 可写 Data。它不代表新 K90 基线的内核或桌面已经运行。
- 新基线内核、SHNGROOT 只读窗口、RAM Data 和 annsh 已真机验证；A840v2 原生 Metal blit/readback 与 backboardd 系统合成已运行。Data 已部署到 unixnu 独立尾部并验证跨启动保留，桌面仍受系统迁移等待阻塞，尚未验收。方案与当前验证范围见 [持久化 Data](docs/plan/PERSISTENT-DATA.md)。FocalTech 软件 SPI 回退已真机验证 ROM/PRAM/格式 2 报告及 DOWN/MOVE 到 input26；UI 尚待启动完成验收，GPI 首笔 TX 复位未修复，默认仍关闭。

新基线的复现入口见 [运行态构建](docs/BUILD-RUNTIME.md)，详情见 [运行态阶段记录](docs/progress/2026-12-12-runtime-candidate.md)。

Setup 白屏、APFS 写回及三个源码仓库的最新离线核对见 [离线审计](docs/analysis/OFFLINE-SETUP-APFS.md)。

当前事实集中在 [进度表](docs/STATUS.md)，下一步见 [移植计划](docs/plan/PORTING.md)，调试入口见 [实时调试](docs/DEBUGGING.md)。

## 2. 当前独立分区布局

2026-12-13 按用户授权删除旧 unixnu，重划为 `darwin` 16 GiB 系统盘、`darwin_var` 32 GiB Data、`darwin_nvram` 32 MiB。Android userdata 约保留 418 GiB。系统盘内部保留当前已校验的 SHNGROOT v2 OS/SystemOS/vroot 内容；Data 为新空白 APFS。部署与读回状态见 [独立分区记录](docs/plan/SEPARATE-DISKS.md)。仍用 RAM loader，未刷 boot 或切槽。

后续不得直接套用历史 unixnu 16–32 GiB Data 窗口工具，也不得重复执行划分或格式化。硬件与存储参数见 [设备配置](devices/songyuan/board.json)。

## 3. 源码布局

| 路径 | 内容 |
| --- | --- |
| hackios-xnu-kernel | 已提交到 songyuan 分支的本机内核、loader 与 Metal 实现 |
| hackios-xnu-userland | 已提交到 songyuan 分支的启动用户态、AIR/Mesa 工具 |
| TrollStore | K90 分支安装器源码，尚未验收 songyuan |
| upstream/k90-workspace | 原始说明、完整文档和调试工具，保持原样 |
| devices/songyuan | 本机板级参数、存储约束 |
| patches/kernel | songyuan 补丁，按 series 应用 |
| tools | 本机适用的构建、只读检查和无人值守调试入口 |
| docs | 本机的进度、适配边界、分析与操作说明 |
| local | 忽略的本地配置、源码准备树、日志和镜像 |

kernel/userland 本机改动已直接提交到各自 `songyuan` 分支，不需要导出后才能看到修改。`patches/` 保留历史复现，不能再次应用到已集成分支；构建隔离工具会自动识别这一状态。触控使用与旧工程一致的私有 PRAM 固件，见 [触控记录](docs/progress/2026-12-13-touch-live.md)。

子模块来源与提交见 [sources.lock.json](sources.lock.json)，版权说明见 [NOTICE.md](NOTICE.md)。

## 4. 准备与检查

```sh
git submodule update --init --recursive
python3 tests/test_tools.py
python3 tools/prepare-loader.py --out local/builds/stage1-new --build
```

构建需要 clang、lld-link；macOS 使用匹配 LLVM 工具目录加入 PATH。`prepare-loader.py` 校验固定提交、要求上游子模块干净，并把补丁应用到新的本地源码副本，不修改子模块。修改后的 loader 不冒用上游提交作为 build-id，构建清单同时记录上游提交、补丁哈希与产物哈希。

打包 stage1 需要已经在 songyuan 验证过的 UEFI/BootShim 参考镜像；它属于本地输入，不纳入仓库。见 [构建说明](docs/BUILDING.md)。

## 5. 无人值守调试

```sh
export ANDROID_SERIAL='你的 Android 序列号'
python3 tools/inspect-root.py --output local/device/root-preflight.json
python3 tools/debug.py status
python3 tools/debug.py log --seconds 30
```

设备实际处于 iOS/loader 时通过 Fastboot 与 `xnuloader` 通信；Android 阶段使用 ADB。`debug.py shell` 保留上游 annsh 协议入口，但在新内核与 annsh 未接通之前会明确拒绝，不能把旧 loader 的日志通道当作运行态 shell。

stage1 修正版完整自动往返已通过；不要重跑旧 UEFI 冷复位镜像。具体结果见 [首轮记录](docs/progress/2026-12-12-bootstrap.md)。
