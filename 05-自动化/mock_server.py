#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
登录接口 Mock 服务
==================
纯标准库实现（无需安装 Flask），模拟「零售门店智能终端系统」的登录后端。

启动：
    python mock_server.py --port 8000

接口：
    GET  /api/health          健康检查
    GET  /api/captcha         获取图形验证码
    POST /api/login           登录

说明：
    这个 Mock 服务刻意保留了与前端 Demo 一致的问题（无锁定、验证码可复用、
    验证码不过期、手机号/密码无格式校验），用于接口自动化练习。
    真实项目中，服务端不应把验证码明文返回，这里为了方便自动化测试才这么做。
"""

import argparse
import json
import random
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# ---------------- 测试数据 ----------------
USERS = {
    "13800000101": {"password": "Test1234", "nickname": "张伟", "shop": "深圳南山旗舰店"},
    "13800000102": {"password": "Test1234", "nickname": "李娜", "shop": "广州天河店"},
    "13800000103": {"password": "Test1234", "nickname": "王强", "shop": "深圳福田店"},
}

# captchaId -> captchaCode
CAPTCHAS = {}
CODE_POOL = "ABCDEFGHJKLMNPQRSTUVWXY3456789"


def new_captcha():
    """生成一个验证码，返回 (captchaId, captchaCode)"""
    captcha_id = "cap%d" % (len(CAPTCHAS) + 1)
    code = "".join(random.choice(CODE_POOL) for _ in range(4))
    CAPTCHAS[captcha_id] = code
    return captcha_id, code


class Handler(BaseHTTPRequestHandler):
    server_version = "MockLogin/1.0"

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

        # 1. 验证码校验（不判过期、用完不失效）
        expect = CAPTCHAS.get(captcha_id)
        if expect is None:
            self._send({"code": 1002, "message": "验证码错误，请重新输入"})
            return
        if captcha.upper() != expect.upper():
            self._send({"code": 1002, "message": "验证码错误，请重新输入"})
            return

        # 2. 账号密码校验（未做格式校验、未做失败次数限制）
        user = USERS.get(phone)
        if not user or user["password"] != password:
            self._send({"code": 1001, "message": "手机号或密码错误"})
            return

        # 3. 登录成功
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
