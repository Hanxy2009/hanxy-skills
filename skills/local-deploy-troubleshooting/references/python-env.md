# Python 环境与依赖问题

## ModuleNotFoundError 包名映射（本机高频）
| 报错 | 实际安装 |
|---|---|
| No module named 'cv2' | opencv-python |
| No module named 'moviepy.editor' | moviepy（新版 API 变化，2.x 需改 import 路径）|
| No module named 'PIL' | pillow |
| No module named 'edge_tts' | edge-tts（pip 名用连字符）|
| No module named 'sklearn' | scikit-learn |
| No module named 'Matcha-TTS' | 非 pip 包——仓库子模块，`sys.path.append('third_party/Matcha-TTS')` |
| fish_speech.models.dac 缺失 | 补全 `fish_speech/models/dac/` 目录文件 |

## 多版本 Python 并存
本机有：系统 Python 3.11、3.12、workbuddy skills venv、项目自带 venv。
- **始终用绝对路径**：`C:\Program Files\Python311\python.exe`；venv 用 `<venv>\Scripts\python.exe`
- `python`/`pip` 裸命令命中哪个取决于 PATH，跨 shell（Git Bash/PowerShell）可能不同
- 新项目惯例：项目目录下 `python -m venv venv` 隔离

## 模型加载极慢（>10 分钟）
**案例**：Matcha-TTS 经 `matcha.utils.__init__` 导入 lightning/torchmetrics 极慢。
**方案**：绕过重框架初始化，手动加载模型权重——10+ 分钟降到 ~40 秒。通用思路：加载慢先 profile import 链（`python -X importtime -c "import xxx"`），砍掉非必需重型导入。

## 推理返回 error 但无堆栈（TTS 类）
- 缺参考音频或格式不对：必须 wav 格式 + 对应文本
- instruct 模型文本格式错误：必须以 `<|endofprompt|>` 结尾等特定格式（CosyVoice instruct2 案例）

## venv 里装了包仍 ImportError
- 确认运行的解释器 == 安装的解释器（`python -m pip install` 而非裸 `pip install`）
- Jupyter/notebook 场景需重启 kernel 才能重新解析
