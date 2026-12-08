"""GLM-5.4 多角色验收：信息查找 / 逻辑推理 / 调研综述 / 游戏设计。"""
import json
import os
import re
import time

from glm_client import GLMClient
from glm54_agent import ROLES, EXTRA, build_prompt, pick_mode

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests")
os.makedirs(OUT, exist_ok=True)

TASKS = [
    {
        "id": "lookup",
        "mode": "research",
        "net": True,
        "prompt": (
            "查一下截至 2026 年 12 月，智谱 GLM-5.4 的官方 API 价格、上下文长度和最大输出，"
            "给出来源和日期。只要确定的事实，不确定的标注推断。"
        ),
    },
    {
        "id": "logic",
        "mode": "logic",
        "net": False,
        "prompt": (
            "四个人 A、B、C、D 从左到右排成一排。已知：\n"
            "1) A 不在两端；\n"
            "2) B 在 C 的左边（不一定相邻）；\n"
            "3) D 紧挨着 A 的右边；\n"
            "4) C 不在最右边。\n"
            "问从左到右的顺序。请给结论、推理和自查。"
        ),
    },
    {
        "id": "synthesis",
        "mode": "research",
        "net": True,
        "prompt": (
            "做一页简报：对比 GLM-5.4、Kimi K3.1、Qwen3.8 的开源许可、上下文长度、"
            "多模态能力和最适合的场景。事实与推断分开，注明来源；不确定的直接说不确定。"
        ),
    },
    {
        "id": "design",
        "mode": "game-design",
        "net": False,
        "prompt": (
            "设计一个 4X 策略游戏的资源经济闭环：选 3 种核心资源，给出产出/消耗公式、"
            "通胀控制点、最小可落地版本（MVP）和三个最可能导致崩盘的点。"
        ),
    },
]


def checks(tid, text):
    c = {}
    if tid == "lookup":
        c["price_in"] = bool(re.search(r"8\s*元|8\s*RMB|\$1\.?1", text))
        c["price_out"] = bool(re.search(r"28\s*元|28\s*RMB|\$4", text))
        c["context"] = bool(re.search(r"1M|100\s*万|1,000,000", text, re.I))
        c["output"] = bool(re.search(r"128K|12\.8\s*万|128,000", text, re.I))
        c["sources"] = len(re.findall(r"【turn\d+search\d+】|https?://", text))
    elif tid == "logic":
        c["answer"] = "BCAD" in text
        c["selfcheck"] = "自查" in text
        c["steps"] = text.count("\n") > 8
    elif tid == "synthesis":
        c["license"] = "许可" in text
        c["context"] = "上下文" in text
        c["multimodal"] = "多模态" in text
        c["sources"] = len(re.findall(r"【turn\d+search\d+】|https?://", text))
        c["long"] = len(text) > 1000
    elif tid == "design":
        c["formula"] = bool(re.search(r"公式|产出|消耗", text))
        c["mvp"] = "MVP" in text.upper()
        c["risks"] = "风险" in text or "崩" in text
        c["long"] = len(text) > 800
    return c


def main():
    client = GLMClient()
    client.refresh()
    summary = []
    for t in TASKS:
        prompt = build_prompt(t["prompt"], [], t["mode"])
        t0 = time.time()
        try:
            out = client.chat(prompt, effort="max", networking=t["net"],
                              human=True, role=ROLES[t["mode"]])
            text = out.get("text", "")
            err = ""
        except Exception as e:
            text, err = "", str(e)
        dt = round(time.time() - t0, 1)
        path = os.path.join(OUT, f"{t['id']}.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        rec = {
            "id": t["id"], "mode": t["mode"], "net": t["net"],
            "seconds": dt, "chars": len(text), "models": out.get("models") if not err else None,
            "error": err, "checks": checks(t["id"], text) if not err else {},
        }
        summary.append(rec)
        print(json.dumps(rec, ensure_ascii=False))
    with open(os.path.join(OUT, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
