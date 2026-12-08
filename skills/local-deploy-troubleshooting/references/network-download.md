# 网络与下载问题（最高频类）

## HuggingFace 连接超时
**症状**：
```
requests.exceptions.ConnectTimeout: HTTPSConnectionPool(host='huggingface.co', port=443):
Max retries exceeded ... Connection to huggingface.co timed out.
```
**根因**：HuggingFace 被墙，直连不可达。
**方案**（已验证）：
```python
import os
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
os.environ["HF_HOME"] = r"i:\AI\files\whisper-models"   # 缓存放 I 盘
```
- 大模型优先 modelscope.cn（国内直连、无需梯子）
- GGUF 权重：`wget https://hf-mirror.com/<org>/<repo>/resolve/main/<file>`

## curl.exe / Invoke-WebRequest 不可用（Schannel）
**症状**：
```
curl.exe ... SEC_E_NO_CREDENTIALS（或连接重置）
Invoke-WebRequest : 请求被中止: 连接被意外关闭。
```
**根因**：Windows curl 与 PowerShell 走 Schannel TLS 栈，对本机网络环境下多数境外源握手失败。
**方案**：
1. 下载一律 **Python urllib**（走 OpenSSL），带 UA 头 + Range 断点续传：
```python
import urllib.request
req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
with urllib.request.urlopen(req, timeout=60) as r, open(out, "ab") as f:
    f.write(r.read())
```
2. GitHub / hf-mirror 仓库整体下载用 `git clone`（git 协议可达）
3. 确需 HTTP 客户端时：`git bash curl`（mingw 版走 OpenSSL）通常可用，但优先 Python

## pip 安装慢/超时
```
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple <pkg>
```
- 离线场景：先在有网机器 `pip download -d wheels/`，再拷贝过来 `pip install --no-index --find-links=wheels/`
- Conda 同理用清华镜像；CondaHTTPError 时换镜像并 `--insecure` 不推荐，优先 pip

## 下载大文件中断续传
- Python urllib 检查本地已有字节数，请求头加 `Range: bytes=<n>-`
- git clone 大仓库断开：`git fetch --depth=1` 浅克隆减少体积
