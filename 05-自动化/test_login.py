# -*- coding: utf-8 -*-
"""
登录接口自动化 —— 完整用例集
=============================
结构：
    第 1 部分  数据驱动，17 组参数一条代码跑完（data/login_cases.csv）
    第 2 部分  多步骤场景，必须写独立函数（锁定、验证码复用、验证码过期）

跑法：
    cd 05-自动化
    python -m pytest test_login.py -v
    python -m pytest test_login.py -v -k "not expires"    # 跳过 65 秒的那条

重要提醒：
    本套用例是按"需求应该是什么样"写的，不是按"系统现在是什么样"写的。
    所以跑出来有 16 条红灯，红灯就是缺陷证据，不是脚本写错了。
    缺陷修复后这些用例会自动转绿，这套脚本同时也是回归基线。
"""

import csv
import os
import time

import pytest

import config

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "login_cases.csv")
CASE_LABELS = {"right": "验证码正确", "wrong": "验证码错误"}


def load_cases():
    """读 CSV，返回字典列表"""
    cases = []
    with open(DATA_FILE, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            cases.append(row)
    return cases


CASES = load_cases()


# =============================================================
# 一、数据驱动：单次请求类用例
# =============================================================
@pytest.mark.parametrize("case", CASES, ids=[c["case_id"] for c in CASES])
def test_login_by_cases(api, case):
    override = "XXXX" if case["captcha_mode"] == "wrong" else None
    resp = api.login_with_new_captcha(case["phone"], case["password"], captcha_override=override)
    body = resp.json()

    expect = int(case["expect_code"])
    bug = case["bug"] or "-"

    assert body["code"] == expect, (
        "[%s] %s | 期望 code=%s，实际 code=%s（%s）| 关联缺陷：%s"
        % (case["case_id"], case["title"], expect, body["code"], body["message"], bug)
    )


# =============================================================
# 二、多步骤场景用例
# =============================================================
def test_health(api):
    """TC-API-000 服务健康检查（前置确认，必须绿）"""
    resp = api.health()
    assert resp.status_code == 200
    assert resp.json()["code"] == 0


def test_account_locked_after_five_failures(api):
    """TC-API-018 连续输错 5 次应锁定账号 —— 关联 BUG-05"""
    phone = "13800000102"

    for i in range(6):
        api.login_with_new_captcha(phone, "Test000%d" % i)

    resp = api.login_with_new_captcha(phone, "Test1234")
    body = resp.json()

    assert body["code"] == config.CODE_LOCKED, (
        "连续失败 6 次后仍可用正确密码登录（BUG-05 无锁定机制）：期望 code=1005，实际 code=%s"
        % body["code"]
    )


def test_captcha_can_not_be_reused(api):
    """TC-API-019 同一验证码不得二次使用 —— 关联 BUG-06"""
    phone = "13800000102"
    captcha_id, code = api.get_captcha()

    # 第一次：故意输错密码，消耗掉这个验证码
    first = api.login(phone, "Test0001", code, captcha_id).json()
    assert first["code"] == config.CODE_BAD_CREDENTIAL, "前置失败：第一次登录未返回 1001，实际 %s" % first

    # 第二次：同一个 captchaId + 同一个验证码，应失效
    second = api.login(phone, "Test1234", code, captcha_id).json()

    assert second["code"] == config.CODE_BAD_CAPTCHA, (
        "同一验证码第二次提交仍可登录（BUG-06 验证码可复用）：期望 code=1002，实际 code=%s（%s）"
        % (second["code"], second["message"])
    )


def test_captcha_expires_after_60_seconds(api):
    """TC-API-020 验证码 60 秒后应过期 —— 关联 BUG-07（本条约 65 秒，慢用例）"""
    captcha_id, code = api.get_captcha()

    time.sleep(65)

    resp = api.login("13800000101", "Test1234", code, captcha_id).json()

    assert resp["code"] == config.CODE_BAD_CAPTCHA, (
        "验证码等待 65 秒后仍可登录（BUG-07 无有效期）：期望 code=1002，实际 code=%s（%s）"
        % (resp["code"], resp["message"])
    )
