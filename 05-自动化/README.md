# 登录接口自动化

对「零售门店智能终端系统」登录接口的自动化测试，pytest + requests 实现。

## 目录

| 文件 | 作用 |
|---|---|
| `mock_server.py` | 被测接口服务（纯标准库，模拟后端） |
| `conftest.py` | pytest 公共配置，自动启停 Mock 服务 |
| `test_login_smoke.py` | 冒烟用例（第 1 步） |
| `requirements.txt` | 依赖清单 |

## 运行

```bash
cd 05-自动化
python -m pytest test_login_smoke.py -v
```

`conftest.py` 会自动拉起 Mock 服务、跑完自动关闭，不需要另开窗口。

## 手动查看接口返回

```bash
python mock_server.py --port 8000
```

浏览器打开 `http://127.0.0.1:8000/api/captcha` 可以看到验证码 JSON。

## 接口说明

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查 |
| GET | `/api/captcha` | 获取验证码，返回 `captchaId` 与 `captchaCode` |
| POST | `/api/login` | 登录，请求体 `{phone, password, captcha, captchaId}` |

## 业务返回码

| code | 含义 |
|---|---|
| 0 | 登录成功 |
| 1001 | 手机号或密码错误 |
| 1002 | 验证码错误 |
| 1000 | 请求体非法 |

## 进度

- [x] 第 1 步：Mock 服务 + 3 条冒烟用例跑通
- [x] 第 2 步：抽 API 层，用例与请求分离（`api/login_api.py`）
- [x] 第 3 步：18 条用例参数化（`data/login_cases.csv` + 4 条场景用例）
- [x] 第 4 步：Allure 报告

## 生成报告

```bash
# 1. 跑测试并收集报告数据
python -m pytest test_login.py --alluredir=./allure-results --clean-alluredir

# 2. 一键生成报告（自动补环境信息、执行者信息，并继承上一轮历史用于趋势图）
python report.py

# 3. 本地查看（会启动内置服务并自动打开浏览器）
python report.py --open
```

`report.py` 做了三件事，对应 Allure 默认不显示的三个面板：

| 面板 | 默认状态 | report.py 的处理 |
|---|---|---|
| Environment | "There are no environment variables" | 写入 `environment.properties`（系统、Python 版本、服务地址、被测版本） |
| Executors | "There is no information about tests executors" | 写入 `executor.json` |
| Trend | "There is nothing to show" | 把上一轮 `allure-report/history` 拷回 results，第二次生成即出现趋势线 |

> 报告必须用 `allure open`（或 `report.py --open`）打开，**不能直接双击 index.html**——
> 浏览器会拦截本地文件的数据请求，页面看起来是空的。这是 Allure 的常见坑。

报告里能看到：按 feature/story 分组的用例树、严重程度分布（blocker/critical/normal）、
每条用例的请求响应附件、失败断言的具体差异。

## 当前执行结果

```
21 items：5 passed, 16 failed，耗时 66 秒
```

**红灯不是脚本写错了，而是缺陷证据。** 用例按"需求应该是什么样"编写，系统未按需求实现的地方自然失败：

| 结果 | 数量 | 含义 |
|---|---|---|
| 通过 | 5 | 登录成功、密码错误、账号不存在、验证码错误、健康检查 —— 这些行为符合预期 |
| 失败 | 16 | 对应 6 个接口层缺陷：BUG-01、BUG-02、BUG-04、BUG-05、BUG-06、BUG-07 |

缺陷修复后这些用例会自动转绿，因此这套脚本同时是**回归基线**。

## 覆盖边界

| 缺陷 | 能否被接口自动化发现 | 原因 |
|---|---|---|
| BUG-01 手机号无格式校验 | 能 | 接口未拦截非法入参 |
| BUG-02 密码无格式校验 | 能 | 同上 |
| BUG-04 必填校验缺失 | 能 | 同上 |
| BUG-05 无锁定机制 | 能 | 接口不限失败次数 |
| BUG-06 验证码可复用 | 能 | 服务端未失效验证码 |
| BUG-07 验证码不过期 | 能 | 服务端无时效判断 |
| BUG-03 登录后姓名空白 | **不能** | 接口正确返回 nickname，是前端取错字段 |
| BUG-08 按钮防重复提交 | **不能** | 纯前端交互问题，接口层无此概念 |

这条边界本身就是结论：**接口测试覆盖后端逻辑，前端渲染与交互缺陷必须靠 UI 测试或手工测试补充。**
