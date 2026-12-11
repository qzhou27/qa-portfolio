#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
一键生成 Allure 报告
====================
解决三个问题：
    1. Overview 里 "There are no environment variables" —— 补 environment.properties
    2. "There is no information about tests executors" —— 补 executor.json
    3. "Trend: There is nothing to show" —— 把上一轮报告的历史拷回 results，趋势图才有数据

用法：
    python -m pytest test_login.py --alluredir=./allure-results --clean-alluredir
    python report.py
    python report.py --open        # 生成后直接打开浏览器
"""

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys

import config

# Windows 控制台默认 GBK，中文输出会乱码，这里强制用 UTF-8
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(BASE_DIR, "allure-results")
REPORT_DIR = os.path.join(BASE_DIR, "allure-report")

# Allure 命令行路径（更换机器时改这一行）
ALLURE_BIN = r"C:\Users\Administrator\tools\allure-2.46.1\dist\bin\allure.bat"


def write_environment():
    """写 environment.properties，报告 Overview 的 Environment 面板会显示这些"""
    items = [
        ("被测系统", "零售门店智能终端系统 · 登录模块"),
        ("被测版本", config.SYSTEM_VERSION),
        ("服务地址", config.BASE_URL),
        ("运行环境", "本地 Mock 服务"),
        ("操作系统", platform.platform()),
        ("Python 版本", platform.python_version()),
        ("浏览器", "Edge / Chrome 最新版"),
        ("测试类型", "接口自动化"),
    ]
    path = os.path.join(RESULTS_DIR, "environment.properties")
    with open(path, "w", encoding="utf-8") as f:
        for k, v in items:
            f.write("%s=%s\n" % (k, v))
    print("[report] 已写入 environment.properties")


def write_executor():
    """写 executor.json，Overview 的 Executors 面板会显示执行来源"""
    data = {
        "name": "本地执行",
        "type": "local",
        "buildName": "login-api-run",
        "reportName": "登录接口自动化报告",
    }
    path = os.path.join(RESULTS_DIR, "executor.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    print("[report] 已写入 executor.json")


def keep_history():
    """把上一轮报告的历史拷回 results，趋势图才有第二个点"""
    src = os.path.join(REPORT_DIR, "history")
    dst = os.path.join(RESULTS_DIR, "history")
    if os.path.isdir(src):
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        print("[report] 已继承上一轮历史数据，Trend 将出现趋势线")
    else:
        print("[report] 无历史数据（首次生成正常），再跑一次就会出现趋势线")


def generate(open_browser=False):
    if not os.path.isdir(RESULTS_DIR):
        sys.exit("找不到 allure-results，请先执行 pytest --alluredir=./allure-results")

    write_environment()
    write_executor()
    keep_history()

    if not os.path.exists(ALLURE_BIN):
        sys.exit("找不到 allure 命令：%s，请检查路径" % ALLURE_BIN)

    cmd = [ALLURE_BIN, "generate", RESULTS_DIR, "-o", REPORT_DIR, "--clean"]
    print("[report] 生成中…")
    subprocess.run(cmd, check=True)
    print("[report] 报告已生成：%s" % REPORT_DIR)

    if open_browser:
        subprocess.run([ALLURE_BIN, "open", REPORT_DIR], check=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--open", action="store_true", help="生成后打开浏览器")
    args = parser.parse_args()
    generate(open_browser=args.open)
