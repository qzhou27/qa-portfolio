# -*- coding: utf-8 -*-
"""
登录接口自动化 —— 完整用例集（含 Allure 注解）
==============================================
结构：
    第 1 部分  数据驱动，17 组参数一条代码跑完（data/login_cases.csv）
    第 2 部分  多步骤场景，必须写独立函数（锁定、验证码复用、验证码过期）

跑法：
    cd 05-自动化
    python -m pytest test_login.py -v                                  # 只看命令行结果
    python -m pytest test_login.py --alluredir=./allure-results        # 生成报告数据
    python -m pytest test_login.py -v -k "not expires"                 # 跳过 65 秒慢用例

重要提醒：
    本套用例是按"需求应该是什么样"写的，不是按"系统现在是什么样"写的。
    所以跑出来有 16 条红灯，红灯就是缺陷证据，不是脚本写错了。
    缺陷修复后这些用例会自动转绿，这套脚本同时也是回归基线。
"""

import csv
import os
import time

import allure
import pytest

import config

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "login_cases.csv")


def load_cases():
    """读 CSV，返回字典列表"""
    cases = []
    with open(DATA_FILE, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            cases.append(row)
    return cases


CASES = load_cases()


def _severity_of(case):
    """按缺陷等级映射用例严重程度，报告里能直观看出哪些是高危点"""
    bug = case.get("bug") or ""
    if bug in ("BUG-01", "BUG-05", "BUG-06"):
        return allure.severity_level.CRITICAL
    if bug:
        return allure.severity_level.NORMAL
    if case["expect_code"] == "0":
        return allure.severity_level.BLOCKER
    return allure.severity_level.NORMAL


# =============================================================
# 一、数据驱动：单次请求类用例
# =============================================================
@allure.feature("登录模块")
@allure.story("输入校验与认证")
@pytest.mark.parametrize("case", CASES, ids=[c["case_id"] for c in CASES])
def test_login_by_cases(api, case):
    allure.dynamic.title("%s %s" % (case["case_id"], case["title"]))
    allure.dynamic.severity(_severity_of(case))
    # 把 pytest 自动记录的一整坨 dict 参数标记为隐藏，报告里只看用例编号，干净
    allure.dynamic.parameter("case", case["case_id"], mode=allure.parameter_mode.HIDDEN)
    if case.get("bug"):
        allure.dynamic.tag(case["bug"])

    override = "XXXX" if case["captcha_mode"] == "wrong" else None
    resp = api.login_with_new_captcha(case["phone"], case["password"], captcha_override=override)
    body = resp.json()

    allure.attach(
        "请求参数：phone=%r, password=%r, captcha_mode=%s\n响应内容：%s"
        % (case["phone"], case["password"], case["captcha_mode"], body),
        name="请求与响应",
        attachment_type=allure.attachment_type.TEXT,
    )

    expect = int(case["expect_code"])
    bug = case["bug"] or "-"

    assert body["code"] == expect, (
        "[%s] %s | 期望 code=%s，实际 code=%s（%s）| 关联缺陷：%s"
        % (case["case_id"], case["title"], expect, body["code"], body["message"], bug)
    )


# =============================================================
# 二、多步骤场景用例
# =============================================================
@allure.feature("登录模块")
@allure.story("服务可用性")
@allure.severity(allure.severity_level.BLOCKER)
def test_health(api):
    """TC-API-000 服务健康检查（前置确认，必须绿）"""
    resp = api.health()
    assert resp.status_code == 200
    assert resp.json()["code"] == 0


@allure.feature("登录模块")
@allure.story("账号安全策略")
@allure.severity(allure.severity_level.CRITICAL)
@allure.tag("BUG-05")
def test_account_locked_after_five_failures(api):
    """TC-API-018 连续输错 5 次应锁定账号 —— 关联 BUG-05"""
    # 用 103 这个账号做锁定测试，避免把 102 锁住影响后面的验证码用例
    phone = "13800000103"

    with allure.step("连续 6 次输入错误密码"):
        for i in range(6):
            api.login_with_new_captcha(phone, "Test000%d" % i)

    with allure.step("第 7 次使用正确密码登录，应被锁定拦截"):
        resp = api.login_with_new_captcha(phone, "Test1234")
        body = resp.json()
        allure.attach(str(body), name="响应内容", attachment_type=allure.attachment_type.TEXT)

    assert body["code"] == config.CODE_LOCKED, (
        "连续失败 6 次后仍可用正确密码登录（BUG-05 无锁定机制）：期望 code=1005，实际 code=%s"
        % body["code"]
    )


@allure.feature("登录模块")
@allure.story("账号安全策略")
@allure.severity(allure.severity_level.CRITICAL)
@allure.tag("BUG-06")
def test_captcha_can_not_be_reused(api):
    """TC-API-019 同一验证码不得二次使用 —— 关联 BUG-06"""
    phone = "13800000102"

    with allure.step("获取验证码，并用错误密码消耗一次"):
        captcha_id, code = api.get_captcha()
        allure.attach("captchaId=%s, captchaCode=%s" % (captcha_id, code), name="第一次使用的验证码")
        first = api.login(phone, "Test0001", code, captcha_id).json()
        assert first["code"] == config.CODE_BAD_CREDENTIAL, "前置失败：第一次登录未返回 1001，实际 %s" % first

    with allure.step("不刷新页面，用同一验证码再次提交"):
        second = api.login(phone, "Test1234", code, captcha_id).json()
        allure.attach(str(second), name="第二次响应", attachment_type=allure.attachment_type.TEXT)

    assert second["code"] == config.CODE_BAD_CAPTCHA, (
        "同一验证码第二次提交仍可登录（BUG-06 验证码可复用）：期望 code=1002，实际 code=%s（%s）"
        % (second["code"], second["message"])
    )


@allure.feature("登录模块")
@allure.story("账号安全策略")
@allure.severity(allure.severity_level.NORMAL)
@allure.tag("BUG-07")
def test_captcha_expires_after_60_seconds(api):
    """TC-API-020 验证码 60 秒后应过期 —— 关联 BUG-07（本条约 65 秒，慢用例）"""
    with allure.step("获取验证码并记录"):
        captcha_id, code = api.get_captcha()
        allure.attach("captchaId=%s, captchaCode=%s" % (captcha_id, code), name="验证码")

    with allure.step("等待 65 秒，超过 60 秒有效期"):
        time.sleep(65)

    with allure.step("使用过期验证码提交登录"):
        resp = api.login("13800000101", "Test1234", code, captcha_id).json()
        allure.attach(str(resp), name="响应内容", attachment_type=allure.attachment_type.TEXT)

    assert resp["code"] == config.CODE_BAD_CAPTCHA, (
        "验证码等待 65 秒后仍可登录（BUG-07 无有效期）：期望 code=1002，实际 code=%s（%s）"
        % (resp["code"], resp["message"])
    )
