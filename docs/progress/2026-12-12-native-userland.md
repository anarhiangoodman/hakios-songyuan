# 原生用户态与白苹果定位

## 1. 本批真机结果

本批共三轮 RAM 测试，均限时返回 loader、PSCI 重启到 Android，并确认根卷预检前后一致。未刷写、切槽、修改 GPT 或重写 unixnu。第一轮使用离线校验后的修正版，SystemOS graft、共享缓存别名及 RAM Data 均通过，init 15 项检查零失败，原生 launchd 早期启动完成。SpringBoard 加载兼容库，annsh 就绪。

## 2. 后续两轮诊断

第二轮补齐上游已有的空 persona.kb，仅存 RAM Data，加入 SpringBoard/backboardd/usermanagerd 日志。annsh 的 ps 命令真实完成，exit 0，列出 launchd、SpringBoard、backboardd 和 usermanagerd。日志确认系统界面连接已建立，但 backboardd 在 CoreAnimation 创建 SILManager 时 abort，反复重启。

第三轮加入上游初始化的 com.apple.coreanimation.plist：CAEnableMedina=false，仍仅存 RAM。此轮未再观察到 SILManager abort，backboardd 与 SpringBoard 建立连接，WindowServer 明确报告 Failed to initialize Metal or OpenGLES contexts。截图仍为启动覆盖层，用户也观察到白苹果，不能验收为进入桌面。第三轮结束后自动回 Android，根卷预检一致。

## 3. 当前阻塞

新基线启动链已推进到原生 iOS 用户态及实时命令，但图形上下文尚未接通。当前构建关闭 K90 A830 驱动且未打包 Metal/OpenGLES 实现，因此继承 GOP 只能显示 framebuffer/启动界面，不能完成原生合成。下一阶段需为 SM8850/A840v2 接通驱动、匹配用户态图形库和提交/完成契约；不能把 K90 A830 固件和 MMIO 地址直接启用，也不能隐藏白苹果来宣称桌面成功。

其余系统服务仍有 RAM Data/权限/缺失目录相关错误，persona 清单与 Medina 配置修正不代表所有服务稳定。原生壁纸、120 Hz、应用兼容性和 Metal 性能仍未验收。原始日志、截图、命令记录保存在忽略的 local/rounds 下。
