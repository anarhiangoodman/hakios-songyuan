# 无人值守实时调试

## 1. 通道事实

上游使用两种不同的通道：Android 上是 ADB；iOS 内核运行时是驻留 xnuloader 的 Fastboot USB、kernel_live 命令邮箱与 annsh。原生 USB/adbd 没有在这个基线实现，不能用 Android 的 adb shell 冒充 iOS 运行态调试。

本仓库保留上游 rsh 的命令序列与输出结束标记。新基线内核和 annsh 已在 songyuan 接通；runtime 阶段支持命令邮箱、进程清单、线程回溯和内存映射诊断。stage1 继续拒绝运行态命令。

## 2. 本机配置与独占传输

```sh
export ANDROID_SERIAL='你的 Android 序列号'
python3 tools/inspect-root.py --output local/device/root-preflight.json
python3 tools/debug.py status
python3 tools/debug.py log --seconds 30
python3 tools/debug.py screenshot
```

真实序列号、本地路径、原始日志、截图和配置仅保存在 local/，不提交。transport.py 对同一工作区持有传输锁，命令有超时；不同终端或其他自动化不要同时访问手机。

Android 上可用 `python3 tools/debug.py android-shell getprop ro.product.device`。iOS 上计划用 `python3 tools/debug.py shell 'ps'`，它只在 loader 明确宣告 runtime 阶段后调用上游 annsh 工具。命令正文最多 119 UTF-8 字节；未适配阶段不会尝试注入或伪造成功。

## 3. RAM 自动往返

```sh
python3 tools/cycle-loader.py --image local/images/boot-songyuan-stage1-recovery.img --report local/rounds/stage1-recovery --return-android
```

工具先从 Android 只读核对设备代号、32 GiB 容量、SHNGROOT v2 四条目和两个 APFS 首块，再核对镜像哈希。随后只执行 reboot bootloader 与 fastboot boot，等待 xnuloader，读取 product、platform、stage、version、result 和屏幕几何，校验只读命令限制，最后可选择回到 Android 并再次比较根卷清单。

工具没有 flash、erase、set_active、分区或 GPT 写入路径。阶段镜像拒绝下载内核、运行未移植驱动和任意设备 shell。一次 reset 返回 OKAY 只代表命令收到，恢复成功必须由后续 Android 重新枚举及只读核对确认。

**PSCI 修正版已完成完整自动往返真机验收。** Android 重新上线后，根卷清单及两个 APFS 首块预检与启动前一致。首次 UEFI 冷复位镜像曾失联，不应继续使用。看门狗失联兜底尚未单独故障注入验证。失败报告保留各已通过步骤、错误和恢复状态，不用“loader 查询通过”代替“整个循环通过”。

## 4. 软件恢复边界

USB 切换中的短暂离线按固定截止时间轮询，不立即再发一次 reset。已发送复位时不重复复位。查询无应答、Android 未重枚举或恢复超时时，停止设备操作、保留报告并转离线分析；不会自动改变槽位或刷入 K90 镜像。

本轮设备在首次内核预检之前已不在 ADB/Fastboot 列表，尚未进行新内核启动。由于没有人操作设备，不安排依赖按键的下一轮测试，也不把尚未上机的恢复代码当作保障。新候选见 [运行态构建](BUILD-RUNTIME.md)。

## 5. 驻留 loader 连续载荷测试

cycle-runtime.py 的 --keep-loader 在正常 returned 且 GPU service stop PASS 后保留 xnuloader，不发送 reboot。下一版使用 --resume-from 指向前一轮报告目录，核对镜像摘要、前轮资源释放结果、当前 loader result 与平台后直接 stage/run。继承首次 Android 根卷预检，结果明确保留 root_postflight_pending；本批结束回 Android 才能完成根卷后检。修改 loader/UEFI 仍须重新临时加载镜像，held、超时或资源归还失败不允许续跑。

```sh
python3 tools/cycle-runtime.py --image local/images/runtime-data.img --payload local/images/runtime-data.bin \
  --persistent-data --budget 240 --keep-loader --report local/rounds/data-a
python3 tools/cycle-runtime.py --image local/images/runtime-data.img --payload local/images/runtime-data-next.bin \
  --persistent-data --budget 240 --resume-from local/rounds/data-a --keep-loader --report local/rounds/data-b
```

## 6. 无定时载荷与连续启动边界

用户要求实时分析后主动切换载荷时，build-runtime-payload.py 使用 --budget 0，完全不生成 loader_return_after 参数；validate-runtime-offline.py 核对该参数确实不存在。观察脚本的主机超时仅结束本次读取，不代表要求内核返回或重启。需要换载荷时先 oem stop，并取得实际 returned 与资源释放证据；不在运行中直接覆盖载荷。

首次驻留 loader 二次 stage/run 的无定时载荷出现 USB 失联并回 Android，原因尚未确认；不能把先前单轮资源释放通过写成连续启动已验收。相同载荷从全新 RAM loader 可进入用户态且日志正常，因此后续需专门验证 loader 重用生命周期。当前暂停盲目连续启动，但保留无定时运行方式，不以重新加入返回计时器处理此故障。
