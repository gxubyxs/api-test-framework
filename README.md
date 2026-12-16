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
├── .github/workflows/  # CI：push 后自动跑全量用例并归档 HTML 报告
├── config/            # 配置：settings.yaml（环境切换）、settings.py（加载器）
├── common/            # 公共工具：http_client、logger、assertions、db
├── core/              # 核心引擎：case_engine（yaml 用例驱动）
│   └── agent/         # LLM 扩展：deepseek_client（OpenAI 兼容 API）
├── data/cases/        # YAML 用例文件（mock 18 + httpbin 4 + Open-Meteo 15）
├── mock/              # 自研 mock 服务（标准库 http.server，6 个接口）
├── sql/               # 建库建表脚本与 SQL 练习库
├── testcases/         # pytest 用例
├── docs/              # 缺陷报告、审读训练、SQL 与网络最小集
├── tools/             # 用例静态体检（audit_cases.py）
├── perf_locust/       # Locust 压测脚本
├── reports/           # 测试报告（pytest-html + Allure，自动生成）
├── logs/              # 运行日志（按天滚动）
├── AGENTS.md          # AI 工具协作约定：运行方式、YAML 契约、禁止项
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

落库校验用例（`expected.db_check`）需要真实 MySQL。建库建表脚本在 `sql/`：

```bash
# 1) 一次性：建库、建账号（只授 test_db / sql_practice 两个库）
mysql -u root -p --default-character-set=utf8mb4 < sql/00_create_user.sql

# 2) 可反复：建表并灌数据
mysql -u root -p --default-character-set=utf8mb4 < sql/01_init_framework_db.sql

# 3) 可反复：练习库（SQL 练习用，见 docs/SQL-测试岗速成.md）
mysql -u root -p --default-character-set=utf8mb4 < sql/02_practice_seed.sql
```

账号密码与 `common/db.py` 的默认值一致（`test_user` / `change_me` / `test_db`），
所以**不需要配任何环境变量**就能连上，`db_check` 会从 skipped 变成真正执行。
需要指向别的库时再用环境变量覆盖：

```bash
# Windows 配置数据库（PowerShell）
$env:DB_HOST="127.0.0.1"; $env:DB_USER="test_user"; $env:DB_PASSWORD="你的密码"; $env:DB_NAME="test_db"
```

## 运行命令

```bash
# 1. 跑全部接口自动化用例（同时产出 pytest-html 与 Allure 原始数据）
pytest

# 1.1 生成并查看 Allure 报告（需要 allure 命令行工具，依赖 Java 8+）
allure generate reports/allure-results -o reports/allure-report --clean
allure open reports/allure-report

# 2. 只跑冒烟用例
pytest -m smoke

# 3. 跑外部接口回归（Open-Meteo，默认被排除，需显式指定）
pytest -m external

# 4. 只跑已知缺陷复现用例，并打印每条的原因
pytest -m external testcases/test_openmeteo_defects.py -rx

# 5. 切换环境（改 config/settings.yaml 的 default_env 或用 -k 配合自定义）

# 6. 压测（可选扩展）
locust -f perf_locust/locustfile.py --host https://httpbin.org
# 无界面模式
locust -f perf_locust/locustfile.py --host https://httpbin.org --headless -u 10 -r 2 -t 30s

# 7. LLM 扩展（可选）：先设置 key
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

## 外部接口回归与缺陷发现

除了自研 mock 与 httpbin，框架也用真实第三方接口跑过一轮完整回归：
被测对象是 **Open-Meteo Forecast API**（免费、无需鉴权、文档公开）。

| 产出 | 位置 |
|---|---|
| 功能回归用例（15 条，全通过） | `data/cases/openmeteo_cases.yaml` |
| 缺陷复现用例（14 条，`xfail` 固化） | `testcases/test_openmeteo_defects.py` |
| 缺陷报告（12 条，含复现与期望行为） | `docs/Open-Meteo-接口缺陷报告.md` |

发现的 12 条问题里有 1 条是**输出错误**（HEAD 的 `Content-Length` 恒为 8，与响应实际长度无关），
其余集中在错误信息与响应头契约上。共性根因是"正常路径打磨得很好、异常路径没有统一收口"——
这个判断比逐条列 bug 更有价值，因为它指向一次能修掉多条的重构方向。

三个设计上的取舍值得说明：

1. **外部依赖默认不进主流水线**（`pytest.ini` 里 `-m "not external"`）。第三方抖动不该让构建变红，
   否则团队很快就会开始忽略红灯。
2. **缺陷用例断言的是"正确行为"，不是 `assert False`**。缺陷单写在文档里会过期，写成会跑的用例不会；
   上游修好之后用例变成 `XPASS`，等于自动提醒关单。
3. **外部调用带连接重试**（`HttpClient(retries=2)`），但只重试"连不上"，不重试"读超时"——
   读超时时请求可能已被服务端处理，POST 重发会造成重复写入。

## 扩展入口

- **压测**：`perf_locust/locustfile.py`，复用同一套业务接口定义；
- **LLM Agent（设计中）**：`core/agent/deepseek_client.py` 目前只做了最简调用封装，
  已跑通 DeepSeek（OpenAI 兼容协议）的连通性；用例生成与响应语义评测（LLM-as-Judge）
  尚未落地，接口预先留在 `core/agent/`，等有真实场景再实现，不做空壳。

## AI 协作约定

若用 AI 工具（Codex / Claude / Cursor / Copilot 等）参与本项目，开工前让它先读 `AGENTS.md`：
里面写了运行方式、YAML 用例契约（缩进层级、成对字段、`${uniq}`）、断言边界，
以及七个会「静默失败」的坑。

口头交代一遍要两千字，写进文件一次就够。多工具协作时这也是唯一可靠的保持一致的方式——
工具之间不共享记忆，仓库里的文件共享。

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
| 核心代码（不含本地草稿目录） | 1258 行 |
| YAML 用例 | 37 条（mock 18 + httpbin 4 + Open-Meteo 15） |
| 断言类型 | 6 类（状态码 / 包含 / JSON 值 / 正则 / 耗时 / 落库） |
| 自研 mock 服务 | 234 行（6 个接口，支持数据重置） |
| 测试分层 | 冒烟（3 条）+ 回归（全量）+ 外部（`-m external`） |
| 已发现真实缺陷 | 12 条（1 输出错误 / 5 中危 / 4 低危 / 2 建议） |

## 已识别的限制

以下是我自己用这套框架时撞到的问题，列出来而不是藏起来：

- **并行执行不安全**：`CONTEXT` 是模块级全局字典，`pytest-xdist` 多进程下会互相覆盖。当前的规避方式是每条用例用 `auth` 自取凭据，不依赖跨用例传值。
- **业务数据仍依赖内存态 mock**：落库校验已经接到真实 MySQL（`test_db`），但被测业务本身还是
  mock 服务的进程内字典，靠 `/api/reset` 清空。真实环境需要数据工厂或独立测试库，并且要处理
  「测试写入的数据如何回收」——这部分还没做。
- **真实系统覆盖仍有限**：已经用 Open-Meteo 跑过一轮真实接口回归并出了缺陷报告，但它是公开 GET 接口，
  缺少**带鉴权、有状态、有写操作**的业务系统经验（注册登录是自建 mock 模拟的）。
- **未覆盖限流与并发**：`429` 与 `Retry-After` 的行为没测到，需要打到 600 次/分钟才触发，单条 pytest 不适合做这件事。
- **LLM 部分未实现**：只跑通了连通性，见"扩展入口"一节。

## 值得记一笔的几个坑

- **日志里漏 token**：早期直接打印请求参数，密码和 token 明文进日志。现在 `http_client` 对 12 类敏感 key 递归打码，响应体正则二次脱敏，并截断超长内容（500 字符），避免 MB 级响应整串进内存。
- **`db_check` 的注入风险**：考虑到未来 yaml 可能由 LLM 生成，落库校验只放行 `SELECT / SHOW / DESC / EXPLAIN` 前缀，`DROP`、`TRUNCATE`、`UPDATE` 一律拒绝执行。
- **诊断信息缺失**：早期用例失败只报 `AssertionError`，得翻日志才知道是哪条、期望什么。现在断言带期望值、实际值、响应片段；变量未解析时提前抛错并指出是哪个字段、依赖哪条用例的 `extract`。
- **mock 重置静默失败**：`conftest` 里早期把异常吞掉了，导致后面一连串用例莫名失败。现在改成 `warnings.warn` 明确提示，并支持 `MOCK_RESET_TOKEN` 鉴权。
