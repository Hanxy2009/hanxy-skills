"""GLM-5.4 通用重推理子代理包装器（清言通道）。

覆盖：信息查找（联网）、高难度逻辑推理、调研/综述、设计/方案、游戏策划、评审。
默认拟人措辞 + 串行限速，降低清言账号风控。

用法：
  python glm54_agent.py --task brief.md --context gdd.md --mode review --effort max --out out.md
  python glm54_agent.py --task "查一下 GLM-5.4 最新 API 价格" --mode auto
  python glm54_agent.py --task "逻辑题：..." --mode logic --no-net
"""
import argparse
import json
import os
import re

from glm_client import GLMClient

ROLES = {
    "research": (
        "我在做一份资料调研，想请你帮我把情况查清楚。"
        "事实和推断要分开，能给来源就给来源，不确定的地方直接说不确定。"
    ),
    "logic": (
        "我遇到一个挺绕的逻辑题，想请你认真推一遍。"
        "先给结论，再给推理过程，最后自己把关键约束回代检查一遍。"
    ),
    "design": (
        "我有个设计方案想请你帮我把关并补全。"
        "按目标、约束、方案、取舍、风险、落地步骤来说，能落地比漂亮重要。"
    ),
    "game-design": (
        "我最近在做一款游戏，想请你以资深游戏策划和系统设计师的身份帮我把关。"
        "不用客套，直接说问题和可落地的改法；涉及数值/公式的地方请给具体数。"
    ),
    "review": (
        "我这边有一份稿子/方案，想请你以评审的身份挑毛病。"
        "按严重程度排序，每条给证据和具体改法，别写空话。"
    ),
    "general": (
        "我有个问题想听听你的意见，尽量说具体、给可执行的建议。"
    ),
}

EXTRA = {
    "research": "最后请列出你用到的来源（站点/标题/日期），没有来源的判断标注为推断。",
    "logic": "最后单独写一行：自查：把每条约束逐条回代，确认结论唯一。",
    "design": "最后给一个最小可落地版本（MVP）和三个主要风险。",
    "game-design": "最后给核心循环图（文字版）、数值表和三个可能导致崩盘的点。",
    "review": "最后按 P0/P1/P2/P3 汇总，每条一行。",
    "general": "",
}

NET_DEFAULT = {"research": True, "logic": False, "design": False,
               "game-design": False, "review": False, "general": False}


def pick_mode(task: str) -> str:
    t = task
    if re.search(r"游戏|关卡|数值|经济|策划|玩法|GDD", t):
        return "game-design"
    if re.search(r"评审|挑错|review|找问题|把关", t):
        return "review"
    if re.search(r"查一下|查查|搜一下|搜索|最新|新闻|价格|发布|资料|来源", t):
        return "research"
    if re.search(r"逻辑|推理|证明|解题|谜题|约束|排成一排|真假", t):
        return "logic"
    if re.search(r"设计|方案|架构|系统|规划|流程", t):
        return "design"
    return "general"


def build_prompt(task, contexts, mode):
    parts = []
    if contexts:
        parts.append("先给你一些背景资料：")
        for name, text in contexts:
            parts.append(f"【{name}】\n{text.strip()}")
    parts.append("我想请你处理的事情是：")
    parts.append(task.strip())
    if EXTRA.get(mode):
        parts.append(EXTRA[mode])
    return "\n\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True, help="任务文件路径，或直接一段文字")
    ap.add_argument("--context", nargs="*", default=[], help="背景资料文件")
    ap.add_argument("--out", default="", help="结果写入文件")
    ap.add_argument("--mode", default="auto",
                    choices=["auto"] + list(ROLES.keys()))
    ap.add_argument("--model", default="glm-5.4")
    ap.add_argument("--effort", default="max")
    ap.add_argument("--conv", default="", help="复用会话 id")
    ap.add_argument("--net", action="store_true", help="强制联网")
    ap.add_argument("--no-net", action="store_true", help="强制不联网")
    ap.add_argument("--raw", action="store_true", help="不做拟人化改写")
    a = ap.parse_args()

    task = open(a.task, encoding="utf-8").read() if os.path.exists(a.task) else a.task
    contexts = []
    for p in a.context:
        if os.path.exists(p):
            contexts.append((os.path.basename(p), open(p, encoding="utf-8").read()))

    mode = pick_mode(task) if a.mode == "auto" else a.mode
    role = ROLES[mode]
    prompt = build_prompt(task, contexts, mode)
    networking = (not a.no_net) and (a.net or NET_DEFAULT.get(mode, False))

    c = GLMClient()
    c.refresh()
    out = c.chat(prompt, model=a.model, effort=a.effort, networking=networking,
                 conversation_id=a.conv, human=not a.raw, role=role)
    text = out.get("text", "")
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(json.dumps({"out": a.out, "mode": mode, "models": out.get("models"),
                          "networking": networking,
                          "conversation_id": out.get("conversation_id"),
                          "chars": len(text)}, ensure_ascii=False))
    else:
        print(text)


if __name__ == "__main__":
    main()
