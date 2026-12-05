# api_test_framework — 接口自动化测试框架

基于 **Python + pytest + requests** 的接口自动化测试框架，采用 YAML 数据驱动，
内置 HTTP 请求封装、统一断言、日志输出与 HTML 报告；预留 Locust 压测与
LLM（DeepSeek）Agent 扩展目录，适合作为接口测试 / 测开方向的练习与面试项目。

## 项目定位

- 用最少依赖实现一套可读性高的接口自动化框架，方便逐行讲解原理；
- 数据驱动：用例写在 YAML，改用例不动代码；
- 分层清晰：配置 / 工具 / 引擎 / 用例 各司其职，便于扩展。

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
├── llm_agent/         # LLM 评测扩展（预留）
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
- **LLM Agent**：`core/agent/deepseek_client.py` 对接 DeepSeek（OpenAI 兼容协议），
  可扩展为 LLM 生成用例、响应语义评测（LLM-as-Judge）、Agent 调用工具探索测试。

## 设计说明（面试讲点）

- `HttpClient` 基于 `requests.Session`：复用 TCP 连接、统一 base_url 与超时、
  请求/响应全量日志落盘，便于排查失败用例；
- 断言封装在 `common/assertions.py`：失败信息带期望值、实际值和响应片段，
  报告里可直接定位问题；
- `case_engine` 用 `pytest.mark.parametrize` 把 yaml 用例参数化，
  一条用例数据 = 一个独立测试项，报告可逐条追踪；
- 日志用单例 Logger（按天滚动文件 + 控制台），配置全部集中在 settings.yaml。
