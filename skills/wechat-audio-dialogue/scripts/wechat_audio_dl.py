#!/usr/bin/env python3
"""
从微信公众号文章中提取并下载 mp3 音频。

用法:
    python wechat_audio_dl.py <文章URL> [输出目录]

原理:
    1. 抓取文章 HTML
    2. 提取 <mpvoice> 标签的 voice_encode_fileid 和 name
    3. 通过 https://res.wx.qq.com/voice/getvoice?mediaid=... 下载 mp3
"""

import os
import sys
import re
import urllib.request
import urllib.error
from html import unescape


def fetch_page(url: str) -> str:
    """抓取公众号页面 HTML"""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/120.0 Safari/537.36",
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
        # 微信页面通常是 utf-8
        return data.decode("utf-8", errors="replace")


def extract_audio_info(html: str) -> list:
    """
    从 HTML 中提取 mpvoice 音频信息。
    返回列表: [{"name": ..., "fileid": ..., "play_length": ...}, ...]
    """
    results = []
    # 匹配 <mpvoice ... voice_encode_fileid="..." name="..." play_length="..." ...>
    pattern = re.compile(
        r'<mpvoice[^>]*?voice_encode_fileid="([^"]+)"[^>]*?>',
        re.IGNORECASE
    )
    name_pattern = re.compile(r'name="([^"]+)"', re.IGNORECASE)
    length_pattern = re.compile(r'play_length="([^"]+)"', re.IGNORECASE)

    for match in pattern.finditer(html):
        fileid = match.group(1)
        tag = match.group(0)

        name_match = name_pattern.search(tag)
        name = unescape(name_match.group(1)) if name_match else "audio"

        length_match = length_pattern.search(tag)
        play_length = length_match.group(1) if length_match else ""

        # 清理文件名中的非法字符
        safe_name = re.sub(r'[\\/:*?"<>|]', "_", name)

        results.append({
            "name": safe_name,
            "fileid": fileid,
            "play_length": play_length,
        })

    return results


def download_mp3(fileid: str, output_path: str) -> bool:
    """通过微信语音接口下载 mp3"""
    url = f"https://res.wx.qq.com/voice/getvoice?mediaid={fileid}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/120.0 Safari/537.36",
        "Referer": "https://mp.weixin.qq.com/",
    }
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()

        # 验证是否为有效 mp3（ID3 标签或 MPEG 帧头）
        if len(data) < 10:
            print(f"  警告: 下载文件过小 ({len(data)} bytes)，可能无效")
            return False

        # ID3 标签头
        is_mp3 = data[:3] == b"ID3"
        # 或者 MPEG 音频帧同步字
        if not is_mp3 and len(data) >= 2:
            is_mp3 = (data[0] == 0xFF and (data[1] & 0xE0) == 0xE0)

        if not is_mp3:
            # 可能是错误页面，尝试判断
            try:
                text = data[:200].decode("utf-8", errors="replace")
                if "<html" in text.lower() or "xml" in text.lower():
                    print(f"  错误: 下载的不是音频，而是 HTML 页面")
                    return False
            except:
                pass

        with open(output_path, "wb") as f:
            f.write(data)

        print(f"  下载完成: {output_path} ({len(data)} bytes)")
        return True

    except urllib.error.URLError as e:
        print(f"  下载失败: {e}")
        return False


def main():
    if len(sys.argv) < 2:
        print("用法: python wechat_audio_dl.py <微信文章URL> [输出目录]")
        sys.exit(1)

    url = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else os.getcwd()

    os.makedirs(output_dir, exist_ok=True)

    print(f"正在抓取页面: {url}")
    try:
        html = fetch_page(url)
    except Exception as e:
        print(f"抓取页面失败: {e}")
        sys.exit(1)

    print(f"页面大小: {len(html)} bytes")

    audios = extract_audio_info(html)
    if not audios:
        print("未找到音频")
        sys.exit(1)

    print(f"找到 {len(audios)} 个音频:")
    for i, a in enumerate(audios):
        print(f"  [{i+1}] {a['name']} (fileid: {a['fileid'][:20]}...)")

    downloaded = []
    for i, a in enumerate(audios):
        print(f"\n正在下载 [{i+1}/{len(audios)}]: {a['name']}")
        output_path = os.path.join(output_dir, f"{a['name']}.mp3")
        if download_mp3(a["fileid"], output_path):
            downloaded.append(output_path)

    print(f"\n完成，成功下载 {len(downloaded)}/{len(audios)} 个音频")
    for p in downloaded:
        print(f"  - {p}")

    # 返回第一个下载的路径（供流水线使用）
    if downloaded:
        print(f"\nFIRST_AUDIO={downloaded[0]}")


if __name__ == "__main__":
    main()
