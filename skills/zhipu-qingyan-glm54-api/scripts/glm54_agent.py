"""GLM-5.4 游戏策划/设计子代理包装器（清言通道）。

角色定位：等同于 opus5.5 级别的重推理/评审子代理，但强项是游戏方案规划与设计。
默认对提示词做拟人化改写，降低清言账号风控风险。

用法：
  python glm54_agent.py --task brief.md --context gdd.md ref.md --out review.md
  python glm54_agent.py --task "帮我把这个经济系统的通胀问题找出来" --effort max
"""
import argparse
import json
import os
import sys

from glm_client import GLMClient

ROLE_DESIGN = (
    "我最近在做一款游戏，想请你以资深游戏策划和系统设计师的身份帮我把关。"
    "不用客套，直接说问题和可落地的改法；涉及数值/公式的地方请给具体数。"
)
ROLE_REVIEW = (
    "我这边有一份游戏设计稿，想请你以主策/评审的身份挑毛病。"
    "重点看系统闭环、数值、玩家动机和实现成本，按严重程度排序。"
)
ROLE_GENERAL = (
    "我有个游戏相关的问题想听听你的意见，尽量从设计和可实现性两方面说。"
)


def build_prompt(task, contexts):
    parts = []
    if contexts:
        parts.append("先给你一些背景资料：")
        for name, text in contexts:
            parts.append(f"【{name}】\n{text.strip()}")
    parts.append("我想请你处理的事情是：")
    parts.append(task.strip())
    return "\n\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True, help="任务文件路径，或直接一段文字")
    ap.add_argument("--context", nargs="*", default=[], help="背景资料文件")
    ap.add_argument("--out", default="", help="结果写入文件")
    ap.add_argument("--mode", choices=["design", "review", "general"], default="design")
    ap.add_argument("--model", default="glm-5.4")
    ap.add_argument("--effort", default="max")
    ap.add_argument("--conv", default="", help="复用会话 id，保持连续对话")
    ap.add_argument("--net", action="store_true")
    ap.add_argument("--raw", action="store_true")
    a = ap.parse_args()

    if os.path.exists(a.task):
        task = open(a.task, encoding="utf-8").read()
    else:
        task = a.task
    contexts = []
    for p in a.context:
        if os.path.exists(p):
            contexts.append((os.path.basename(p), open(p, encoding="utf-8").read()))

    role = {"design": ROLE_DESIGN, "review": ROLE_REVIEW, "general": ROLE_GENERAL}[a.mode]
    prompt = build_prompt(task, contexts)

    c = GLMClient()
    c.refresh()
    out = c.chat(prompt, model=a.model, effort=a.effort, networking=a.net,
                 conversation_id=a.conv, human=not a.raw, role=role)
    text = out.get("text", "")
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(json.dumps({"out": a.out, "models": out.get("models"),
                          "conversation_id": out.get("conversation_id"),
                          "chars": len(text)}, ensure_ascii=False))
    else:
        print(text)


if __name__ == "__main__":
    main()
