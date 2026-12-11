#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
登录接口 Mock 服务（v1.1 修复版）
=================================
纯标准库实现（无需安装 Flask），模拟「零售门店智能终端系统」的登录后端。

启动：
    python mock_server.py --port 8000

接口：
    GET  /api/health          健康检查
    GET  /api/captcha         获取图形验证码
    POST /api/login           登录

v1.1 相对 v1.0 的变更（对应缺陷修复）：
    BUG-01  增加手机号格式校验（11 位、1 开头、第二位 3-9）      → code 1003
    BUG-02  增加密码格式校验（8-20 位，含字母和数字）             → code 1003
    BUG-04  空值走格式校验分支，返回明确的格式错误提示            → code 1003
    BUG-05  增加失败次数限制，连续 5 次锁定 30 分钟               → code 1005
    BUG-06  验证码一次性有效，用后即失效                         → code 1002
    BUG-07  验证码 60 秒过期                                   → code 1002
"""

import argparse
import json
import random
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# ---------------- 测试数据 ----------------
USERS = {
    "13800000101": {"password": "Test1234", "nickname": "张伟", "shop": "深圳南山旗舰店"},
    "13800000102": {"password": "Test1234", "nickname": "李娜", "shop": "广州天河店"},
    "13800000103": {"password": "Test1234", "nickname": "王强", "shop": "深圳福田店"},
}

# ---------------- 校验规则 ----------------
PHONE_PATTERN = re.compile(r"^1[3-9]\d{9}$")
PASSWORD_PATTERN = re.compile(r"^(?=.*[A-Za-z])(?=.*\d)[A-Za-z\d!@#$%^&*._-]{8,20}$")

CAPTCHA_TTL = 60          # 验证码有效期（秒）
MAX_FAIL_TIMES = 5        # 连续失败次数上限
LOCK_SECONDS = 30 * 60    # 锁定时长（秒）

# captchaId -> {"code": str, "created_at": float}
CAPTCHAS = {}

# phone -> {"count": int, "lock_until": float}
FAILED = {}

CODE_POOL = "ABCDEFGHJKLMNPQRSTUVWXY3456789"


def new_captcha():
    """生成一个验证码，返回 (captchaId, captchaCode)"""
    captcha_id = "cap%d" % (len(CAPTCHAS) + 1)
    code = "".join(random.choice(CODE_POOL) for _ in range(4))
    CAPTCHAS[captcha_id] = {"code": code, "created_at": time.time()}
    return captcha_id, code


def is_locked(phone):
    """判断账号是否处于锁定状态"""
    record = FAILED.get(phone)
    if not record:
        return False
    return record.get("lock_until", 0) > time.time()


def mark_failed(phone):
    """记录一次失败，达到上限则锁定"""
    record = FAILED.setdefault(phone, {"count": 0, "lock_until": 0})
    record["count"] += 1
    if record["count"] >= MAX_FAIL_TIMES:
        record["lock_until"] = time.time() + LOCK_SECONDS


def clear_failed(phone):
    """登录成功后清零"""
    FAILED[phone] = {"count": 0, "lock_until": 0}


class Handler(BaseHTTPRequestHandler):
    server_version = "MockLogin/1.1"

    # ---------- 工具方法 ----------
    def _send(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("[mock] %s" % (fmt % args), flush=True)

    # ---------- GET ----------
    def do_GET(self):
        if self.path.startswith("/api/health"):
            self._send({"code": 0, "message": "ok"})
            return
        if self.path.startswith("/api/captcha"):
            captcha_id, code = new_captcha()
            self._send({
                "code": 0,
                "message": "ok",
                "data": {"captchaId": captcha_id, "captchaCode": code},
            })
            return
        self._send({"code": 404, "message": "接口不存在"}, 404)

    # ---------- POST ----------
    def do_POST(self):
        if not self.path.startswith("/api/login"):
            self._send({"code": 404, "message": "接口不存在"}, 404)
            return

        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            req = json.loads(raw.decode("utf-8"))
        except Exception:
            self._send({"code": 1000, "message": "请求体不是合法 JSON"}, 400)
            return

        phone = req.get("phone", "")
        password = req.get("password", "")
        captcha = req.get("captcha", "")
        captcha_id = req.get("captchaId", "")

        # 1. 手机号格式校验（同时覆盖空值）
        if not PHONE_PATTERN.match(phone):
            self._send({"code": 1003, "message": "请输入正确的手机号"})
            return

        # 2. 密码格式校验（同时覆盖空值）
        if not PASSWORD_PATTERN.match(password):
            self._send({"code": 1003, "message": "密码长度应为 8-20 位，且须包含字母和数字"})
            return

        # 3. 账号锁定校验
        if is_locked(phone):
            self._send({"code": 1005, "message": "密码错误次数过多，账号已锁定 30 分钟"})
            return

        # 4. 验证码校验：先判存在与过期，再比对，无论成败都一次性失效
        record = CAPTCHAS.pop(captcha_id, None)
        if record is None:
            self._send({"code": 1002, "message": "验证码已失效，请重新获取"})
            return
        if time.time() - record["created_at"] > CAPTCHA_TTL:
            self._send({"code": 1002, "message": "验证码已过期，请重新获取"})
            return
        if captcha.upper() != record["code"].upper():
            self._send({"code": 1002, "message": "验证码错误，请重新输入"})
            return

        # 5. 账号密码校验
        user = USERS.get(phone)
        if not user or user["password"] != password:
            mark_failed(phone)
            self._send({"code": 1001, "message": "手机号或密码错误"})
            return

        # 6. 登录成功
        clear_failed(phone)
        self._send({
            "code": 0,
            "message": "登录成功",
            "data": {
                "nickname": user["nickname"],
                "shop": user["shop"],
                "token": "mock-token-" + phone,
            },
        })


def main():
    parser = argparse.ArgumentParser(description="登录接口 Mock 服务")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print("[mock] 服务已启动：http://127.0.0.1:%d" % args.port, flush=True)
    print("[mock] 测试接口：GET /api/captcha  |  POST /api/login", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("[mock] 收到中断，正在关闭", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
