# 沙箱限制与绕过（agent 执行环境）

## pip 安装 wheel 被沙箱阻止
**症状**：`pip install` 报权限/拒绝，或安装后 import 仍失败。
**根因**：agent 命令在沙箱内执行，禁止写 site-packages。
**方案**（VibeVoice 案例已验证）：
1. 把依赖解压到项目内目录：`I:\AI\files\<项目>\py_deps\`
2. 运行时 `PYTHONPATH=I:\AI\files\<项目>\py_deps python script.py`
3. triton/flash-attn 这类编译型依赖绕过（用兼容模式运行）

## 写系统位置被拒
**症状**：安装 skill 到用户目录、写注册表、C:\Program Files 等失败。
**方案**：
- 需用户授权后在沙箱外执行（明确说明将写的路径）
- 或改写到工作区/项目内路径

## 沙箱 Python 是精简版
**症状**：`ModuleNotFoundError: tkinter`（标准库也缺）。
**根因**：沙箱自带精简 Python；系统完整安装的 Python 不缺。
**方案**：GUI 类需求改用系统 Python 绝对路径执行，或改无 GUI 实现。

## Android SDK 沙箱内为空
**症状**：`I:\Android\Sdk` 在沙箱内看不到内容，gradle 构建失败。
**方案**（已验证）：沙箱内临时下载 SDK（platforms;android-34 + build-tools;34.0.0），`local.properties` 指向沙箱路径完成构建验证，结束后恢复 `sdk.dir=I:\Android\Sdk`；用户机上原 SDK 直接可构建。

## 退出码 1 但结果已保存
**症状**：基准测试/长任务跑完、产物落盘成功，但进程 exit code 1。
**根因**：沙箱阻止解释器关闭时写 .pyc。
**方案**：**不要重跑**——校验产物文件完整性即可判定成功。

## 环境变量预设（防卡死，源自 VibeVoice 优化）
```
HF_HUB_OFFLINE=1
TRANSFORMERS_OFFLINE=1        # 离线加载已下载权重，防 processor 联网卡死
NUMBA_CACHE_DIR=<可写目录>     # 防 librosa/numba JIT 缓存卡死
```
`torch._inductor.config.use_static_cuda_launcher = False`（防 torch.compile 指针溢出）
