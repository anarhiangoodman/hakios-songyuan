# 构建与本地输入

## 1. 固定依赖

```sh
git submodule update --init --recursive
python3 tests/test_tools.py
```

提交身份来自 sources.lock.json；上游主仓库固定三个代码子模块版本。prepare-loader.py 要求上游内核子模块没有修改，补丁应用于新的 local 构建副本。不是把整个 K90 仓库直接替换设备名，也不导入旧恢复树的全部实验。

新基线 XNU、最小启动用户态和运行态 loader 候选已编译；Mesa/Metal、TrollStore 和 K90 UEFI 未为本机构建。复现步骤见 [运行态构建](BUILD-RUNTIME.md)。

## 2. 准备 songyuan loader

```sh
python3 tools/prepare-loader.py --out local/builds/stage1-new --build
```

输出包含 xnuloader/loader.efi、build.log 和 manifest.json。修改后源码没有对应的上游提交身份，所以运行时 build-id 明确为 unknown；清单记录上游提交、补丁哈希和产物哈希，不能拿未修改的上游 commit 冒充新源码身份。

当前 series 加入本机 MPIDR/GIC/GOP、只读 USB 命令限制、禁用日志写盘与 K90 菜单/槽位/存储/内核启动，并加入独立的 PSCI 复位与固件看门狗路径。正常 PSCI 往返已真机通过，看门狗失联兜底待单独验证；状态见 docs/STATUS.md。

## 3. 参考固件打包

```sh
python3 tools/pack-loader.py --reference local/inputs/verified-songyuan-loader.img --loader local/builds/stage1-new/xnuloader/loader.efi --output local/images/boot-songyuan-stage1-new.img
```

参考镜像必须是已在 songyuan 验证的 Android v4、176 字节 BootShim、3 MiB UEFI FD、0xC6900000 加载地址及尾随有效 DTB。pack-loader.py 校验布局，只替换 XNUP 内 loader，保留 FD/DTB，更新 ARM64 image_size 与 Android kernel_size。非空 boot signature 会被拒绝，不能带着旧签名静默替换内容。

FD、原厂 DTB 和 BootShim 参考镜像属于本地输入，不纳入源码仓库。本轮使用既有 songyuan UEFI，而不是 K90 annibale 的 SM8750 固件。后续需要独立固定 songyuan UEFI 源码与固件提取流程。

## 4. 系统卷与验证边界

使用现有 unixnu 的 SHNGROOT v2，不重新生成或写入 userdata-root.img，不执行 K90 的 darwin 分区安装步骤。当前 inspect-root.py 验证实际容量、清单摘要、条目边界及 OS/SystemOS 的 APFS 头；它不读取整个 15.15 GB 系统卷来重新计算每个条目内容哈希。

kernel/用户态阶段需要移植 SHNGROOT 只读窗口和本机外设选择后再构建。旧恢复基线的成功记录仅作为硬件证据，不把旧内核换名放进新仓库充当新基线产物。
