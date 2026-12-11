# -*- coding: utf-8 -*-
"""
登录接口自动化 —— 冒烟用例（第 1 步）
=====================================
目标：先跑通 3 条最基本的用例，理解「取验证码 → 调登录 → 断言」这个套路。
后面再抽分层、做参数化、加 Allure 报告。

运行：
    cd 05-自动化
    python -m pytest test_login_smoke.py -v
"""

import requests


# ---------------- 接口封装（暂时直接写在用例文件里） ----------------
def get_captcha(base_url):
    """获取验证码，返回 (captchaId, captchaCode)"""
    resp = requests.get(base_url + "/api/captcha", timeout=5)
    assert resp.status_code == 200, "获取验证码接口返回状态码异常：%s" % resp.status_code
    data = resp.json()["data"]
    return data["captchaId"], data["captchaCode"]


def login(base_url, phone, password, captcha, captcha_id):
    """调用登录接口，返回完整响应对象"""
    payload = {
        "phone": phone,
        "password": password,
        "captcha": captcha,
        "captchaId": captcha_id,
    }
    return requests.post(base_url + "/api/login", json=payload, timeout=5)


# ---------------- 测试用例 ----------------
def test_login_success(base_url):
    """TC-API-001 正确账号密码验证码，登录成功"""
    captcha_id, code = get_captcha(base_url)
    resp = login(base_url, "13800000101", "Test1234", code, captcha_id)

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0, "业务码应为 0，实际：%s" % body
    assert body["data"]["nickname"] == "张伟"
    assert body["data"]["shop"] == "深圳南山旗舰店"
    assert body["data"]["token"], "登录成功但未返回 token"


def test_login_wrong_password(base_url):
    """TC-API-002 密码错误，应返回 1001"""
    captcha_id, code = get_captcha(base_url)
    resp = login(base_url, "13800000102", "Test0001", code, captcha_id)

    body = resp.json()
    assert body["code"] == 1001
    assert body["message"] == "手机号或密码错误"


def test_login_wrong_captcha(base_url):
    """TC-API-003 验证码错误，应返回 1002"""
    captcha_id, _code = get_captcha(base_url)
    resp = login(base_url, "13800000103", "Test1234", "XXXX", captcha_id)

    body = resp.json()
    assert body["code"] == 1002
    assert body["message"] == "验证码错误，请重新输入"
