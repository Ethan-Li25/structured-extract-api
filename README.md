# 大模型结构化提取服务（FastAPI）

> 个人作品 · 李晨泽｜AI 应用 / 解决方案工程师｜[GitHub @Ethan-Li25](https://github.com/Ethan-Li25)
> 把「字段配置」变成「JSON Schema + 提示词」，让非技术人员在页面上改字段，就能把非结构化文本抽成结构化 JSON。

**技术栈**：FastAPI · Uvicorn · Pydantic 2 · httpx · jsonschema · 原生 HTML/JS（无构建）· OpenAI 兼容协议

**可核对的量**：15 个 REST 接口 · 字段树支持 5 种类型 / 嵌套子字段 / enum / pattern / 数值范围 · 内置 6 家厂商预设（OpenAI / 智谱 / 通义 / Kimi / DeepSeek / 自定义）· 配置向后兼容（旧配置缺字段自动补默认值）

**业务效果**（客户侧统计）：商机录入 8 分钟 → 2 分钟，字段完整率 70% → 95%，累计处理 500+ 条

> ⚠️ `data/config.json` 含 API Key，已被 `.gitignore` 排除；首次运行会自动生成，或参考 `data/config.example.json`。

---
基于 FastAPI 的**大模型配置管理 + 文本结构化提取服务**。通过 Web 页面独立配置模型/提示词/字段/文本参数，运行时动态拼接提示词与 JSON Schema，调用 OpenAI 兼容协议的大模型，将原始商机文本提取为结构化 JSON。

> 📖 配套文档：
> - [使用说明.md](./使用说明.md) —— 零开发经验人员操作手册（启动、配置、测试、FAQ）
> - [接入指南.md](./接入指南.md) —— 如何将本模块接入其他 Web 程序（多语言调用示例、部署与安全）

## 功能特性

- **模型配置**：内置 OpenAI / 智谱 GLM / 通义千问 / Kimi / DeepSeek / 自定义厂商预设，自动关联 Base URL；支持拉取账户实际可用模型列表
- **提示词配置**：系统提示词与提取规则独立维护，运行时与字段说明自动拼接（规则 + 字段说明 + 原文）
- **字段配置（树形）**：可视化增删改字段，支持 string/number/boolean/object/array 类型、嵌套子字段、required、enum、pattern、max_length、min/max_value 约束；Schema 由字段定义**动态生成**，无需硬编码
- **AI 字段解析**（接口级能力）：粘贴 JSON Schema / 数据样本 / CSV / 字段说明文本，AI 自动识别并生成字段定义（`POST /api/extract-fields`，页面暂未提供按钮）
- **在线测试**：粘贴原文 → 调用大模型 → 返回符合 Schema 的结构化 JSON（jsonschema 校验）
- **提示词预览**（接口级能力）：不调用模型即可查看最终发送的完整 user 提示词（`GET /api/preview-prompt`）

## 技术栈与运行要求

| 项 | 要求 |
|---|---|
| Python | **3.10+**（代码使用 `str \| Path`、`list[dict]` 语法） |
| 后端 | FastAPI + Uvicorn |
| 关键依赖 | httpx、pydantic 2.x、jsonschema |
| 前端 | 纯原生 HTML/JS（`static/index.html`，无需构建） |

## 项目结构

```
AI_API_setting/
├── app/
│   ├── main.py             # FastAPI 入口：REST 接口 + 静态页挂载
│   ├── schemas.py          # Pydantic 数据模型（ModelConfig/PromptsConfig/FieldDefinition 等）
│   ├── config_manager.py   # 配置读写：JSON 持久化，旧配置缺字段自动补默认值
│   ├── default_config.py   # 默认系统提示词与提取规则、默认配置
│   ├── extractor.py        # 核心：字段→提示词/Schema 动态生成 + 提取 + 校验
│   └── llm_client.py       # OpenAI 兼容协议客户端（含推理模型 content 空回退）
├── data/
│   └── config.json         # 运行时配置（首次启动自动生成；含 API Key，注意保密）
├── static/
│   └── index.html          # 单页前端（API配置/提示词设置/处理参数/在线测试）
├── requirements.txt
├── run.bat                 # Windows 一键启动脚本
├── README.md               # 本文件
├── 使用说明.md              # 零基础操作手册
└── 接入指南.md              # 第三方系统接入指南
```

## 快速开始（迁移部署）

### 方式一：Windows 一键启动

1. 将整个项目目录拷贝到目标机器
2. 确认已安装 Python 3.10+ 并加入 PATH
3. 双击 `run.bat`，脚本会自动：
   - 创建 `.venv` 虚拟环境（不存在时）
   - 安装依赖
   - 启动服务并打开浏览器 `http://127.0.0.1:8000/`

### 方式二：手动部署（Linux / macOS / 通用）

```bash
cd AI_API_setting
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

启动后访问 `http://127.0.0.1:8000/`，健康检查：`http://127.0.0.1:8000/api/health` 返回 `{"status": "ok"}`。

### 迁移后必做配置

1. 打开页面 → **API配置** 标签页 → 选择厂商（Base URL 自动填入）
2. 填入 API Key → 点「获取模型列表」→ 选择模型
3. 打开 **启用开关**（未启用时 `/api/extract` 会返回 400）
4. 若从旧环境迁移了 `data/config.json`，其中已含 API Key 则无需重复填写

> ⚠️ **安全提示**：`data/config.json` 以明文保存 API Key，请勿提交到 Git 仓库、勿随项目外发。建议在 `.gitignore` 中加入 `data/config.json`。

## API 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查 |
| GET / PUT | `/api/config` | 读/写完整配置 |
| GET / PUT | `/api/config/model` | 模型配置（单独读写） |
| GET / PUT | `/api/config/prompts` | 提示词配置 |
| GET / PUT | `/api/config/fields` | 字段定义列表 |
| GET | `/api/config/fields/default` | 内置默认字段（不覆盖当前配置） |
| GET / PUT | `/api/config/text` | 文本处理参数 |
| GET | `/api/schema` | 当前字段生成的 JSON Schema（对接方查看） |
| GET | `/api/providers` | 内置厂商预设表 |
| GET | `/api/models` | 用当前 Key 调厂商 /models 拉取可用模型 |
| GET | `/api/preview-prompt?raw_text=` | 预览最终 user 提示词（不调用模型） |
| POST | `/api/extract` | **核心接口**：`{"raw_text": "..."}` → 结构化 JSON |
| POST | `/api/extract-fields` | AI 从样本内容中解析字段定义 |
| POST | `/api/validate` | 用当前 Schema 校验给定 JSON 数据 |

**调用示例**：

```bash
curl -X POST http://127.0.0.1:8000/api/extract \
  -H "Content-Type: application/json" \
  -d '{"raw_text": "3月5日拜访了客户张经理，确认下季度采购计划……"}'
```

返回：`{"data": {...符合 Schema 的 JSON...}, "schema_valid": true}`

## 配置说明（data/config.json）

| 配置块 | 关键项 | 说明 |
|---|---|---|
| `model` | provider / model_name / api_key / base_url / temperature / max_tokens / enabled | 大模型接入；`enabled=false` 时提取接口拒绝调用 |
| `prompts` | system_prompt / extract_rules | 提示词；运行时自动拼接为 `rules + 字段说明 + 原文` |
| `text` | allow_guess / max_input_length / retry_count / timeout 等 | 补全策略、超长文本截断、重试与超时 |
| `fields` | 树形字段定义数组 | 支持嵌套 subfields；Schema 动态生成，`additionalProperties: false` |

配置加载具备**向后兼容**：旧配置缺字段自动补默认值；解析失败回退默认配置并覆盖旧文件。

## 常见问题

- **提取报"大模型返回内容为空"**：多为推理模型（deepseek-reasoner 等）输出被 max_tokens 截断，建议将 max_tokens 调大（8000+）或改用非推理模型（如 deepseek-chat）
- **提示词页面右侧编辑器无滚动条**：属预期设计，右栏随内容自动撑开高度，左侧字段列表固定 600px 内部滚动
- **IDE 内嵌预览报 React #185 错误**：为 IDE 自身桌面模块问题，与本项目无关，请用外部浏览器（Chrome/Edge）访问 `http://127.0.0.1:8000/`
- **旧机器迁移后配置丢失/报错**：`data/config.json` 损坏时会自动回退默认配置，重新在页面填写即可
