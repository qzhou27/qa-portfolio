# -*- coding: utf-8 -*-
"""
pytest 公共配置
================
作用：跑测试时自动把 Mock 服务拉起来，测完自动关掉。
这样你只需要一条命令 `pytest`，不用另开一个窗口守服务。
"""

import os
import socket
import subprocess
import sys
import time

import pytest

BASE_URL = "http://127.0.0.1:8000"
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))


def _wait_port_ready(host, port, timeout=15):
    """轮询等待端口可连接，避免服务还没起来测试就开始了"""
    start = time.time()
    while time.time() - start < timeout:
        try:
            with socket.create_connection((host, port), 0.5):
                return True
        except OSError:
            time.sleep(0.2)
    return False


@pytest.fixture(scope="session")
def base_url():
    """会话级夹具：启动 Mock 服务，返回访问地址"""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"

    proc = subprocess.Popen(
        [sys.executable, "mock_server.py", "--port", "8000"],
        cwd=CURRENT_DIR,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    if not _wait_port_ready("127.0.0.1", 8000):
        proc.terminate()
        pytest.fail("Mock 服务启动失败：8000 端口不可用，可能被占用了")

    yield BASE_URL

    proc.terminate()
    proc.wait(timeout=5)


@pytest.fixture(scope="session")
def api(base_url):
    """接口对象，用例参数里写 api 就能注入"""
    from api.login_api import LoginApi

    return LoginApi(base_url)
