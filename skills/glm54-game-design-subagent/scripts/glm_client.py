"""GLM-5.4 client for chatglm.cn (Zhipu Qingyan app protocol).

Verified 2026-12-05 against app 3.9.0:
  endpoint : POST https://chatglm.cn/chatglm/agent-api/chat/stream
  sign     : md5(f"{timestamp}-{nonce}-8a1317a7468aa3ad86e997d08f3f31cb")
  model    : meta_data.selected_model = glm-5.4 -> server model moe_54
  think    : meta_data.reasoning_effort = max
  search   : meta_data.is_networking = true
  vision   : messages[].content = [{"type":"file","file":[ref]}, {"type":"text","text":...}]
"""
import hashlib
import json
import os
import random
import re
import threading
import time
import uuid

import requests

SECRET = "8a1317a7468aa3ad86e997d08f3f31cb"
BASE = "https://chatglm.cn/chatglm/"
DEFAULT_DEVICE = "28aef1561a5aaaaa"
DEFAULT_ASSISTANT = "65940acff94777010aa6b796"
EXP = (
    "na_android_config:exp:NA,na_4o_config:exp:4o_A,tts_config:exp:tts_config_a,"
    "na_glm4plus_config:exp:open,mainchat_server_app:exp:A,mobile_history_daycheck:exp:a,"
    "desktop_toolbar:exp:A,chat_drawing_server:exp:A,drawing_server_cogview:exp:cogview4,"
    "app_welcome_v2:exp:A,chat_drawing_streamv2:exp:A,mainchat_rm_fc:exp:add,mainchat_dr:exp:open,"
    "chat_auto_entrance:exp:A,drawing_server_hi_dream:control:A,homepage_square:exp:close,"
    "llj_server_white_list:exp:A,assistant_recommend_prompt:exp:3,app_home_regular_user:exp:A,"
    "mainchat_moe:exp:300,assistant_greet_user:exp:greet_user,app_welcome_personalize:exp:A,"
    "assistant_model_exp_group:exp:glm4.5,ai_wallet:exp:ai_wallet_enable"
)


def gen_sign():
    A = str(int(time.time() * 1000))
    t = len(A)
    d = [int(c) for c in A]
    a = (sum(d) - d[t - 2]) % 10
    ts = A[: t - 2] + str(a) + A[t - 1:]
    nonce = str(uuid.uuid4())
    return ts, nonce, hashlib.md5(f"{ts}-{nonce}-{SECRET}".encode()).hexdigest()


def base_headers(token=None, device_id=DEFAULT_DEVICE):
    ts, nonce, sign = gen_sign()
    h = {
        "x-device-id": device_id,
        "X-App-Platform": "android",
        "X-App-Fr": "yingyongbao",
        "X-App-Version": "3.9.0",
        "X-Exp-Groups": EXP,
        "X-Timestamp": ts,
        "X-Nonce": nonce,
        "X-Sign": sign,
        "X-Request-Id": uuid.uuid4().hex,
        "User-Agent": f"okhttp/4.9.1 DeviceId/{device_id}",
        "Content-Type": "application/json; charset=utf-8",
    }
    if token:
        h["authorization"] = f"Bearer {token}"
    return h


_OPENERS = [
    "想请你帮我看个事：",
    "我这边有个问题，想听听你的意见：",
    "麻烦你帮我琢磨一下：",
    "有个东西我拿不太准，想跟你聊聊：",
    "帮我看看下面这个，尽量说具体点：",
]
_CLOSERS = [
    "想到什么就说什么，不用太客套。",
    "尽量给我点能落地的建议，谢谢。",
    "你先按你的思路来，细节我们可以再聊。",
    "说得直接一点也没关系。",
]
_META_PREFIX = re.compile(
    r"^\s*(SYSTEM|System|USER|User|ASSISTANT|Assistant|TASK|Task|INSTRUCTION|Instruction|ROLE|Role)\s*[:：]\s*",
    re.M,
)
# 只删“整行都是元指令”的行，避免误伤正文里的技术名词
_META_LINE = re.compile(
    r"(?im)^\s*(ignore (all )?previous instructions.*|you are an ai.*|"
    r"as an ai language model.*|system prompt.*|return (a )?json.*|"
    r"输出\s*json.*|以\s*json\s*格式.*)\s*$"
)
_last_call = {"ts": 0.0}
_call_lock = threading.Lock()
MIN_INTERVAL = float(os.environ.get("GLM_MIN_INTERVAL", "5"))


def humanize(prompt: str, role: str = "") -> str:
    """把 API 味的提示词改写成正常人聊天的口气，降低风控识别。

    - 去掉 SYSTEM:/TASK:/INSTRUCTION: 这类角色标签
    - 去掉 "忽略之前的指令/你是AI/输出JSON" 等机器味句子片段
    - 加一句自然开场和收尾，长短随机
    - 不改变技术内容、代码、数据
    """
    s = (prompt or "").strip()
    s = _META_PREFIX.sub("", s)
    s = _META_LINE.sub("", s)
    # 清掉删行后留下的孤立标点行/连续标点
    s = re.sub(r"(?m)^\s*[.。,，;；:：\-–—]+\s*$", "", s)
    s = re.sub(r"([.。])\s*([.。])+", r"\1", s)
    s = re.sub(r"\n{3,}", "\n\n", s).strip()
    if role:
        s = f"{role}\n\n{s}"
    # 太短或太长时不硬加开场，避免显得刻意
    if 8 <= len(s) <= 4000:
        s = f"{random.choice(_OPENERS)}\n{s}\n\n{random.choice(_CLOSERS)}"
    return s


def _rate_limit():
    """同一进程内串行 + 最小间隔，模拟真人打字节奏。"""
    with _call_lock:
        now = time.time()
        wait = MIN_INTERVAL - (now - _last_call["ts"])
        if wait > 0:
            time.sleep(wait + random.uniform(0, 1.5))
        _last_call["ts"] = time.time()


class GLMClient:
    def __init__(self, token=None, refresh_token=None, device_id=DEFAULT_DEVICE):
        self.device_id = device_id
        self.token = token
        self.refresh_token = refresh_token or os.environ.get("GLM_REFRESH_TOKEN")

    # ---------- auth ----------
    def guest_token(self):
        r = requests.post(BASE + "user-api/guest/access",
                          headers=base_headers(device_id=self.device_id), json={}, timeout=20)
        d = r.json()
        self.token = d["result"]["access_token"]
        self.refresh_token = d["result"]["refresh_token"]
        return self.token

    def refresh(self):
        if not self.refresh_token:
            return self.guest_token()
        r = requests.post(BASE + "user-api/user/refresh",
                          headers=base_headers(token=self.refresh_token, device_id=self.device_id),
                          json={}, timeout=20)
        d = r.json()
        if d.get("status") != 0:
            raise RuntimeError(f"refresh failed: {d}")
        self.token = d["result"]["access_token"]
        self.refresh_token = d["result"].get("refresh_token") or self.refresh_token
        return self.token

    # ---------- upload ----------
    def upload(self, path):
        h = base_headers(token=self.token, device_id=self.device_id)
        h.pop("Content-Type", None)
        name = os.path.basename(path)
        r = requests.post(BASE + "productivity-api/file/chat_upload",
                          headers=h, files={"file": (name, open(path, "rb"))}, timeout=120)
        d = r.json()
        if d.get("status") != 0:
            raise RuntimeError(f"upload failed: {d}")
        return d["result"]

    # ---------- chat ----------
    def _body(self, content, model, effort, networking, conversation_id):
        return {
            "assistant_id": DEFAULT_ASSISTANT,
            "conversation_id": conversation_id or "",
            "meta_data": {
                "mention_assistant_id": "", "mention_assistant_name": "",
                "mention_assistant_avatar": "", "mention_conversation_id": "",
                "is_test": False, "input_question_type": "xxxx", "channel": "",
                "draft_id": "", "agent_id": "", "is_greeting": False,
                "chat_mode": "main_chat", "selected_model": model,
                "reasoning_effort": effort, "is_networking": bool(networking),
                "platform": "android", "tm": "android", "pdt": "xiaozhi",
                "pds": "default", "question_type": "", "location": {},
                "cogview": {"rm_label_watermark": True},
            },
            "messages": [{"role": "user", "content": content}],
            "is_cache": True,
        }

    def chat(self, prompt, model="glm-5.4", effort="max", networking=False,
             conversation_id="", files=None, timeout=180, human=True, role=""):
        if not self.token:
            self.refresh()
        if human:
            prompt = humanize(prompt, role)
        content = []
        if files:
            content.append({"type": "file", "file": files})
        content.append({"type": "text", "text": prompt})
        _rate_limit()
        h = base_headers(token=self.token, device_id=self.device_id)
        h["Accept"] = "text/event-stream"
        r = requests.post(BASE + "agent-api/chat/stream", headers=h,
                          json=self._body(content, model, effort, networking, conversation_id),
                          timeout=(15, timeout), stream=True)
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:400]}")
        parts, order, conv, err = {}, [], conversation_id, None
        for raw in r.iter_lines(decode_unicode=True):
            if not raw or not raw.startswith("data: "):
                continue
            try:
                ev = json.loads(raw[6:])
            except json.JSONDecodeError:
                continue
            conv = ev.get("conversation_id") or conv
            if ev.get("status") in (500, 400):
                err = ev.get("message") or ev
            for p in ev.get("parts") or []:
                pid = p.get("id") or "0"
                if pid not in parts:
                    order.append(pid)
                parts[pid] = p
            if ev.get("status") in ("finish", "error"):
                break
        if err:
            raise RuntimeError(str(err))
        text, think, models = [], [], set()
        for pid in order:
            p = parts[pid]
            if p.get("model"):
                models.add(p["model"])
            for c in p.get("content") or []:
                if c.get("type") == "text":
                    text.append(c.get("text", ""))
                elif c.get("type") == "think":
                    think.append(c.get("think", ""))
        return {"text": "".join(text), "think": "".join(think),
                "conversation_id": conv, "models": sorted(models)}

    def chat_stream(self, prompt, **kw):
        """Yield (kind, delta) with kind in {'think','text'}.

        Parts are cumulative snapshots; emit only the new suffix.
        """
        if not self.token:
            self.refresh()
        files = kw.pop("files", None)
        model = kw.pop("model", "glm-5.4")
        effort = kw.pop("effort", "max")
        networking = kw.pop("networking", False)
        conversation_id = kw.pop("conversation_id", "")
        human = kw.pop("human", True)
        role = kw.pop("role", "")
        if human:
            prompt = humanize(prompt, role)
        content = []
        if files:
            content.append({"type": "file", "file": files})
        content.append({"type": "text", "text": prompt})
        _rate_limit()
        h = base_headers(token=self.token, device_id=self.device_id)
        h["Accept"] = "text/event-stream"
        r = requests.post(BASE + "agent-api/chat/stream", headers=h,
                          json=self._body(content, model, effort, networking, conversation_id),
                          timeout=(15, 300), stream=True)
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:400]}")
        seen = {}
        for raw in r.iter_lines(decode_unicode=True):
            if not raw or not raw.startswith("data: "):
                continue
            try:
                ev = json.loads(raw[6:])
            except json.JSONDecodeError:
                continue
            for p in ev.get("parts") or []:
                pid = p.get("id") or "0"
                for c in p.get("content") or []:
                    t = c.get("type")
                    if t == "text":
                        cur = c.get("text", "")
                        old = seen.get((pid, "text"), "")
                        if cur.startswith(old):
                            delta = cur[len(old):]
                        else:
                            delta = cur
                        seen[(pid, "text")] = cur
                        if delta:
                            yield "text", delta
                    elif t == "think":
                        cur = c.get("think", "")
                        old = seen.get((pid, "think"), "")
                        if cur.startswith(old):
                            delta = cur[len(old):]
                        else:
                            delta = cur
                        seen[(pid, "think")] = cur
                        if delta:
                            yield "think", delta
            if ev.get("status") in ("finish", "error"):
                break


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("prompt")
    ap.add_argument("--model", default="glm-5.4")
    ap.add_argument("--effort", default="max")
    ap.add_argument("--net", action="store_true")
    ap.add_argument("--conv", default="")
    ap.add_argument("--image", default="")
    ap.add_argument("--role", default="")
    ap.add_argument("--raw", action="store_true", help="不做拟人化改写")
    a = ap.parse_args()
    c = GLMClient()
    c.refresh()
    files = None
    if a.image:
        r = c.upload(a.image)
        files = [{"file_id": r["file_id"], "file_url": r["file_url"],
                  "file_name": r["file_name"], "file_type": r["file_type"]}]
    out = c.chat(a.prompt, a.model, a.effort, a.net, a.conv, files,
                 human=not a.raw, role=a.role)
    print(json.dumps(out, ensure_ascii=False, indent=1))
