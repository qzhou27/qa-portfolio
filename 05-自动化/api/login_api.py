# -*- coding: utf-8 -*-
"""
登录接口封装
============
为什么要有这一层：
    用例里如果每次都写 requests.post(url, json=..., timeout=...)，一旦接口路径、
    参数名、超时时间变了，20 个文件都得改。收在 api 层，只改这里一处。

对外提供的三个方法：
    health()                健康检查
    get_captcha()           取验证码，返回 (captchaId, captchaCode)
    login(...)              调登录接口，返回响应对象
    login_with_new_captcha()  自动取验证码再登录（最常用的写法）
"""

import requests

import config


class LoginApi(object):
    def __init__(self, base_url=None, timeout=None):
        self.base_url = base_url or config.BASE_URL
        self.timeout = timeout or config.REQUEST_TIMEOUT
        self.session = requests.Session()

    # ---------------- 基础接口 ----------------
    def health(self):
        """健康检查，用例前置确认服务活着"""
        return self.session.get(self.base_url + "/api/health", timeout=self.timeout)

    def get_captcha(self):
        """获取验证码，返回 (captchaId, captchaCode)"""
        resp = self.session.get(self.base_url + "/api/captcha", timeout=self.timeout)
        resp.raise_for_status()
        data = resp.json()["data"]
        return data["captchaId"], data["captchaCode"]

    def login(self, phone, password, captcha, captcha_id):
        """登录，参数原样透传，方便测各种非法输入"""
        payload = {
            "phone": phone,
            "password": password,
            "captcha": captcha,
            "captchaId": captcha_id,
        }
        return self.session.post(self.base_url + "/api/login", json=payload, timeout=self.timeout)

    # ---------------- 组合用法 ----------------
    def login_with_new_captcha(self, phone, password, captcha_override=None):
        """
        自动取一个新验证码再登录。
        captcha_override 传值时用它替代真实验证码（用来测验证码错误）。
        """
        captcha_id, code = self.get_captcha()
        captcha = captcha_override if captcha_override is not None else code
        return self.login(phone, password, captcha, captcha_id)
