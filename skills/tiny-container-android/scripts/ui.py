#!/usr/bin/env python3
"""小小容器 UI 自动化小工具（依赖 adb + uiautomator dump，Flutter 语义树可读）。

用法:
  python ui.py dump                 # 打印当前页面所有可点节点坐标
  python ui.py tap "文字"           # 点击包含该文字的节点
  python ui.py tapxy 1000 383       # 按坐标点击
  python ui.py sweep [次数]         # 逐屏下滑并打印每屏文本（地图式勘察）
  python ui.py shot 名称            # 截图存 shots/名称.png
  python ui.py tap-suffix "启用"    # 打印所有包含该文字的节点（用于多实例定位）
"""
import os
import re
import subprocess
import sys
import time

ENV = dict(os.environ, MSYS_NO_PATHCONV="1")
SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")
UIXML = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui_last.xml")


def sh(args, binary=False):
    r = subprocess.run(args, env=ENV, capture_output=True)
    return r.stdout if binary else r.stdout.decode("utf-8", "ignore")


def dump():
    sh(["adb", "shell", "uiautomator", "dump", "/sdcard/ui.xml"])
    xml = sh(["adb", "exec-out", "cat", "/sdcard/ui.xml"])
    with open(UIXML, "w", encoding="utf-8") as f:
        f.write(xml)
    out = []
    for n in re.findall(r"<node[^>]*>", xml):
        t = re.search(r'text="([^"]*)"', n)
        cd = re.search(r'content-desc="([^"]*)"', n)
        b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', n)
        lbl = (t.group(1) if t else "") or (cd.group(1) if cd else "")
        if not lbl or not b:
            continue
        x = (int(b.group(1)) + int(b.group(3))) // 2
        y = (int(b.group(2)) + int(b.group(4))) // 2
        chk = 'checked="true"' in n
        out.append({"text": lbl, "x": x, "y": y, "checked": chk, "raw": n})
    return out


def show(nodes):
    for nd in nodes:
        mark = " [ON]" if nd["checked"] else ""
        print(f'({nd["x"]:4d},{nd["y"]:4d}){mark} {nd["text"][:70]}')


def tap(x, y):
    sh(["adb", "shell", "input", "tap", str(x), str(y)])
    time.sleep(2.0)


def tap_text(pat, nth=0):
    ns = [n for n in dump() if pat in n["text"]]
    if len(ns) <= nth:
        print(f"未找到: {pat} (匹配 {len(ns)} 个)")
        return False
    tap(ns[nth]["x"], ns[nth]["y"])
    print(f'已点击: {ns[nth]["text"]} @ ({ns[nth]["x"]},{ns[nth]["y"]})')
    return True


def scroll(y_from=1200, y_to=700, ms=250):
    sh(["adb", "shell", "input", "swipe", "1600", str(y_from), "1600", str(y_to), str(ms)])
    time.sleep(1.2)


def shot(name):
    os.makedirs(SHOTS, exist_ok=True)
    p = os.path.join(SHOTS, name + ".png")
    with open(p, "wb") as f:
        f.write(sh(["adb", "exec-out", "screencap", "-p"], binary=True))
    print(p)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    cmd = sys.argv[1]
    if cmd == "dump":
        show(dump())
    elif cmd == "tap":
        tap_text(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 0)
    elif cmd == "tapxy":
        tap(int(sys.argv[2]), int(sys.argv[3]))
        print("tap ok")
    elif cmd == "shot":
        shot(sys.argv[2])
    elif cmd == "sweep":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 3
        for i in range(n):
            print(f"=========== 第 {i+1} 屏 ===========")
            show(dump())
            shot(f"sweep_{i+1}")
            scroll()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
