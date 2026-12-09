# api_test_framework — 接口自动化测试框架

基于 **Python + pytest + requests** 的接口自动化测试框架，采用 YAML 数据驱动，
内置 HTTP 请求封装、统一断言、日志输出与 HTML 报告，支持冒烟/回归分级与落库校验，
并由 GitHub Actions 在每次提交后自动执行。

## 项目定位

- 依赖尽量少、分层清楚，任何一层都能单独替换；
- 数据驱动：用例写在 YAML，改用例不动代码；
- 失败信息可读：断言失败时带期望值、实际值和响应片段，不必翻日志定位。

## 目录结构

```
api_test_framework/
├── config/            # 配置：settings.yaml（环境切换）、settings.py（加载器）
├── common/            # 公共工具：http_client、logger、assertions
├── core/              # 核心引擎：case_engine（yaml 用例驱动）
│   └── agent/         # LLM 扩展：deepseek_client（OpenAI 兼容 API）
├── data/cases/        # YAML 用例文件
├── testcases/         # pytest 用例
├── perf_locust/       # Locust 压测脚本（扩展预留）
├── reports/           # HTML 测试报告（自动生成）
├── logs/              # 运行日志（按天滚动）
├── pytest.ini         # pytest 配置
└── requirements.txt   # 依赖清单
```

## 环境安装

需要 Python 3.9+。

```bash
cd api_test_framework
pip install -r requirements.txt
```

## 快速开始（一条链路跑通）

框架依赖两个被测服务：

1. **本地 mock 服务**（注册 / 登录 / profile 用例依赖它）
2. **httpbin.org**（公网，`httpbin_cases.yaml` 用到）

```bash
# 终端 1：启动 mock（保持运行）
python mock/mock_server.py

# 终端 2：跑全部用例
pytest
```

mock 提供 `POST /api/reset` 重置内存数据，`conftest.py` 会在会话开始前自动调用，
因此固定用户名的注册用例可以反复执行，不需要手动重启 mock。

落库校验用例（`expected.db_check`）需要真实 MySQL：未配置 `DB_HOST` / `DB_USER` /
`DB_PASSWORD` / `DB_NAME` 环境变量时，框架会自动跳过该断言，不影响其余用例通过。

```bash
# Windows 配置数据库（PowerShell）
$env:DB_HOST="127.0.0.1"; $env:DB_USER="test_user"; $env:DB_PASSWORD="你的密码"; $env:DB_NAME="test_db"
```

## 运行命令

```bash
# 1. 跑全部接口自动化用例（生成 reports/report.html）
pytest

# 2. 只跑冒烟用例
pytest -m smoke

# 3. 切换环境（改 config/settings.yaml 的 default_env 或用 -k 配合自定义）

# 4. 压测（可选扩展）
locust -f perf_locust/locustfile.py --host https://httpbin.org
# 无界面模式
locust -f perf_locust/locustfile.py --host https://httpbin.org --headless -u 10 -r 2 -t 30s

# 5. LLM 扩展（可选）：先设置 key
set DEEPSEEK_API_KEY=你的key     # Windows
export DEEPSEEK_API_KEY=你的key  # Linux/Mac
```

## YAML 用例格式

写在 `data/cases/*.yaml`，一条用例一个元素：

```yaml
- name: POST json 请求回显数据
  request:
    method: POST
    path: /post
    json:
      user: tester
  expected:
    status_code: 200
    json_path: json.user      # 点号路径定位 JSON 字段
    json_value: tester
```

新增用例只需编辑 yaml；断言支持 `status_code` / `contains` / `json_path+json_value` / `regex`。

## 扩展入口

- **压测**：`perf_locust/locustfile.py`，复用同一套业务接口定义；
- **LLM Agent（设计中）**：`core/agent/deepseek_client.py` 目前只做了最简调用封装，
  已跑通 DeepSeek（OpenAI 兼容协议）的连通性；用例生成与响应语义评测（LLM-as-Judge）
  尚未落地，接口预先留在 `core/agent/`，等有真实场景再实现，不做空壳。

## 设计说明

- `HttpClient` 基于 `requests.Session`：复用 TCP 连接、统一 base_url 与超时、
  请求/响应全量日志落盘，便于排查失败用例；
- 断言封装在 `common/assertions.py`：失败信息带期望值、实际值和响应片段，
  报告里可直接定位问题；
- `case_engine` 用 `pytest.mark.parametrize` 把 yaml 用例参数化，
  一条用例数据 = 一个独立测试项，报告可逐条追踪；
- 日志用单例 Logger（按天滚动文件 + 控制台），配置全部集中在 settings.yaml。

## 项目规模

| 项 | 数量 |
|---|---|
| 核心代码（不含本地草稿目录） | 993 行 |
| YAML 用例 | 22 条 |
| 断言类型 | 6 类（状态码 / 包含 / JSON 值 / 正则 / 耗时 / 落库） |
| 自研 mock 服务 | 234 行（6 个接口，支持数据重置） |
| 测试分层 | 冒烟（3 条）+ 回归（全量） |

## 已识别的限制

以下是我自己用这套框架时撞到的问题，列出来而不是藏起来：

- **并行执行不安全**：`CONTEXT` 是模块级全局字典，`pytest-xdist` 多进程下会互相覆盖。当前的规避方式是每条用例用 `auth` 自取凭据，不依赖跨用例传值。
- **测试数据依赖内存态 mock**：真实环境需要数据工厂或独立测试库，现在靠 `/api/reset` 清空内存，不具备生产环境的隔离能力。
- **未覆盖真实业务系统**：被测对象是自研 mock 与 httpbin，缺少对真实系统的接口规范逆向与缺陷发现经验。
- **LLM 部分未实现**：只跑通了连通性，见"扩展入口"一节。

## 值得记一笔的几个坑

- **日志里漏 token**：早期直接打印请求参数，密码和 token 明文进日志。现在 `http_client` 对 12 类敏感 key 递归打码，响应体正则二次脱敏，并截断超长内容（500 字符），避免 MB 级响应整串进内存。
- **`db_check` 的注入风险**：考虑到未来 yaml 可能由 LLM 生成，落库校验只放行 `SELECT / SHOW / DESC / EXPLAIN` 前缀，`DROP`、`TRUNCATE`、`UPDATE` 一律拒绝执行。
- **诊断信息缺失**：早期用例失败只报 `AssertionError`，得翻日志才知道是哪条、期望什么。现在断言带期望值、实际值、响应片段；变量未解析时提前抛错并指出是哪个字段、依赖哪条用例的 `extract`。
- **mock 重置静默失败**：`conftest` 里早期把异常吞掉了，导致后面一连串用例莫名失败。现在改成 `warnings.warn` 明确提示，并支持 `MOCK_RESET_TOKEN` 鉴权。
