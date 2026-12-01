"""FastAPI 入口：挂载静态页面 + 提供 REST 接口。"""
from pathlib import Path
from typing import List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config_manager import ConfigManager
from .extractor import Extractor, build_root_schema, build_extract_user_prompt
from .schemas import AppConfig, FieldDefinition, ModelConfig, PromptsConfig, TextProcessingConfig

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "data" / "config.json"
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="商机信息结构化处理 · 大模型配置服务",
    version="0.2.0",
    description="大模型/提示词/字段/文本参数独立配置，运行时动态拼接提示词与 Schema",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

config_manager = ConfigManager(CONFIG_PATH)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/config")
def get_config():
    return config_manager.load().model_dump()


@app.put("/api/config")
def update_config(cfg: AppConfig):
    config_manager.save(cfg)
    return {"status": "saved"}


@app.get("/api/config/model")
def get_model():
    return config_manager.load().model.model_dump()


@app.put("/api/config/model")
def update_model(cfg: ModelConfig):
    app_cfg = config_manager.load()
    app_cfg.model = cfg
    config_manager.save(app_cfg)
    return {"status": "saved"}


@app.get("/api/config/prompts")
def get_prompts():
    return config_manager.load().prompts.model_dump()


@app.put("/api/config/prompts")
def update_prompts(cfg: PromptsConfig):
    app_cfg = config_manager.load()
    app_cfg.prompts = cfg
    config_manager.save(app_cfg)
    return {"status": "saved"}


@app.get("/api/config/fields")
def get_fields():
    return config_manager.load().fields


@app.get("/api/config/fields/default")
def get_default_fields():
    """返回系统内置的默认字段定义（不覆盖当前保存的配置）。"""
    from .default_config import build_default_fields
    return build_default_fields()


@app.put("/api/config/fields")
def update_fields(fields: List[FieldDefinition]):
    app_cfg = config_manager.load()
    app_cfg.fields = fields
    config_manager.save(app_cfg)
    return {"status": "saved"}


@app.get("/api/config/text")
def get_text():
    return config_manager.load().text.model_dump()


@app.put("/api/config/text")
def update_text(cfg: TextProcessingConfig):
    app_cfg = config_manager.load()
    app_cfg.text = cfg
    config_manager.save(app_cfg)
    return {"status": "saved"}


@app.get("/api/schema")
def get_schema():
    """返回当前字段配置生成的 JSON Schema（只读，便于对接方查看）。"""
    cfg = config_manager.load()
    if not cfg.fields:
        raise HTTPException(400, "未配置任何字段")
    return build_root_schema(cfg.fields)


@app.get("/api/providers")
def get_providers():
    """返回内置厂商预设表（前端用于自动关联 Base URL 与推荐模型）。"""
    return {
        "openai": {
            "name": "OpenAI",
            "base_url": "https://api.openai.com/v1",
            "key_prefix": "sk-",
            "key_hint": "sk-... 格式，从 https://platform.openai.com/api-keys 获取",
            "models": ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-4", "gpt-3.5-turbo"],
            "json_mode": True,
            "doc": "https://platform.openai.com/api-keys",
        },
        "zhipu": {
            "name": "智谱 GLM",
            "base_url": "https://open.bigmodel.cn/api/paas/v4",
            "key_prefix": "",
            "key_hint": "格式 {id}.{secret}，从 https://open.bigmodel.cn/ 控制台获取",
            "models": ["glm-4-plus", "glm-4", "glm-4-air", "glm-4-flash", "glm-4-long", "glm-4.5"],
            "json_mode": False,
            "doc": "https://open.bigmodel.cn/",
        },
        "qwen": {
            "name": "通义千问",
            "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "key_prefix": "sk-",
            "key_hint": "sk-... 格式，从 https://dashscope.console.aliyun.com/ 获取",
            "models": ["qwen-plus", "qwen-max", "qwen-turbo", "qwen-long", "qwen2.5-72b-instruct"],
            "json_mode": True,
            "doc": "https://help.aliyun.com/zh/dashscope/",
        },
        "kimi": {
            "name": "Moonshot Kimi",
            "base_url": "https://api.moonshot.cn/v1",
            "key_prefix": "sk-",
            "key_hint": "sk-... 格式，从 https://platform.moonshot.cn/ 控制台获取",
            "models": ["moonshot-v1-8k", "moonshot-v1-32k", "moonshot-v1-128k", "kimi-latest"],
            "json_mode": False,
            "doc": "https://platform.moonshot.cn/",
        },
        "deepseek": {
            "name": "DeepSeek",
            "base_url": "https://api.deepseek.com/v1",
            "key_prefix": "sk-",
            "key_hint": "sk-... 格式，从 https://platform.deepseek.com/ 获取",
            "models": ["deepseek-chat", "deepseek-reasoner"],
            "json_mode": True,
            "doc": "https://platform.deepseek.com/",
        },
        "custom": {
            "name": "自定义",
            "base_url": "",
            "key_prefix": "",
            "key_hint": "任意 OpenAI 兼容协议的 Key",
            "models": [],
            "json_mode": False,
            "doc": "",
        },
    }


@app.get("/api/models")
def list_models():
    """用当前配置的 API Key 调用厂商 /models 接口，返回账户实际可用的模型列表。"""
    import httpx
    cfg = config_manager.load()
    if not cfg.model.api_key:
        raise HTTPException(400, "未配置 API Key")
    if not cfg.model.base_url:
        raise HTTPException(400, "未配置 Base URL")
    url = cfg.model.base_url.rstrip("/") + "/models"
    headers = {"Authorization": f"Bearer {cfg.model.api_key}"}
    try:
        with httpx.Client(timeout=15) as client:
            resp = client.get(url, headers=headers)
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPError as e:
        raise HTTPException(502, f"调用厂商 /models 失败：{e}")
    # OpenAI 兼容格式：{"data": [{"id": "...", ...}, ...]}
    items = data.get("data") if isinstance(data, dict) else data
    models = []
    if isinstance(items, list):
        for m in items:
            if isinstance(m, dict) and m.get("id"):
                models.append(m["id"])
            elif isinstance(m, str):
                models.append(m)
    return {"models": sorted(set(models))}


@app.get("/api/preview-prompt")
def preview_prompt(raw_text: str = ""):
    """预览当前配置下会发给大模型的 user 提示词（不调用大模型）。"""
    cfg = config_manager.load()
    if not cfg.fields:
        raise HTTPException(400, "未配置任何字段")
    return {
        "system_prompt": cfg.prompts.system_prompt,
        "user_prompt": build_extract_user_prompt(
            cfg.prompts.extract_rules,
            cfg.fields,
            raw_text or "[在此处粘贴原文]",
            allow_guess=cfg.text.allow_guess,
        ),
    }


class ExtractRequest(BaseModel):
    raw_text: str


@app.post("/api/extract")
def extract(req: ExtractRequest):
    """核心接入接口：原文 → 结构化 JSON（符合动态生成的 Schema）。"""
    cfg = config_manager.load()
    if not cfg.model.enabled:
        raise HTTPException(400, "大模型未启用，请先在配置页打开启用开关")
    if not cfg.model.api_key:
        raise HTTPException(400, "未配置 API Key")
    extractor = Extractor(cfg)
    try:
        result = extractor.extract(req.raw_text)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"提取失败：{e}")
    return {"data": result, "schema_valid": True}


class ExtractFieldsRequest(BaseModel):
    """AI 从用户上传的 JSON 数据样本/字段说明内容中识别并提取字段定义。"""
    content: str = Field(..., description="用户上传的内容（JSON 数据样本/CSV/Markdown 表格/字段说明文本）")


_EXTRACT_FIELDS_SYSTEM = (
    "从用户提供的内容中识别字段并提取为字段定义。不凭空生成新字段。"
    "\n\n内容可能是：JSON Schema、JSON 数据样本、带注释 JSON 模板、CSV/Markdown、文档文本。"
    "\n\n【规则】"
    "\n1. 字段名沿用原键名不改。"
    "\n2. type 按值/Schema 推断：string/number/boolean/object/array。"
    "\n3. 模板字段值是描述文字时，去掉\"填\"字直接作为 prompt，不改写不省略。"
    "\n4. Schema 的 type/description/pattern/enum/maxLength/minimum/maximum 直接映射。"
    "\n5. required 数组中的字段标 required=true。"
    "\n6. object+properties / array+items.properties → 递归提取 subfields。"
    "\n7. // 注释补充到 description。description 也基于字段名推断中文。"
    "\n8. 枚举(\"A或B或C\"/\"information或behavioral\")→enum。日期(yyyy-MM-dd)→pattern。"
    "\n  \"不超过N字符\"→max_length=N。\"0到100\"→min/max_value。"
    "\n9. 嵌套字段父 prompt 拼接子字段描述，如\"跟进记录。子字段：visit_date(日期)、...\"。"
    "\n10. 忽略 $schema/title/additionalProperties/$ref。容错注释和尾逗号。"
    "\n\n【输出】仅输出 JSON：{\"fields\":[{name,description,prompt,type,required,enum,pattern,max_length,min_value,max_value,subfields}]}"
    "\n双引号转义为\\\"，换行转义为\\n。无 markdown。"
)


@app.post("/api/extract-fields")
def extract_fields(req: ExtractFieldsRequest):
    """AI 从用户提供的字段内容中识别并提取字段定义。"""
    cfg = config_manager.load()
    if not cfg.model.api_key:
        raise HTTPException(400, "未配置 API Key")
    if not cfg.model.base_url:
        raise HTTPException(400, "未配置 Base URL")
    if not req.content.strip():
        raise HTTPException(400, "字段内容为空")
    from .llm_client import LLMClient
    client = LLMClient(cfg.model)

    import json, re
    last_err = None
    for attempt in range(cfg.text.retry_count + 1):
        try:
            content = client.chat(_EXTRACT_FIELDS_SYSTEM, req.content, timeout=cfg.text.timeout)
            fields = _parse_fields_response(content)
            if fields:
                return {"fields": fields}
        except Exception as e:
            last_err = e
            continue
    raise HTTPException(500, f"AI 字段解析失败（重试 {cfg.text.retry_count} 次后仍失败）：{last_err}")


def _parse_fields_response(content: str) -> list:
    """从模型返回内容中解析字段定义列表，兼容 {fields:[...]} 和 [...] 两种格式。"""
    import json, re
    text = content.strip()
    # 去掉 markdown 代码块标记
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    # 尝试直接解析
    try:
        data = json.loads(text)
        if isinstance(data, dict) and "fields" in data:
            return data["fields"]
        if isinstance(data, list):
            return data
    except json.JSONDecodeError:
        pass
    # 尝试提取 {...} 或 [...] 片段后解析
    for opener, closer in [("{", "}"), ("[", "]")]:
        start = text.find(opener)
        end = text.rfind(closer)
        if start != -1 and end != -1 and end > start:
            fragment = text[start : end + 1]
            try:
                data = json.loads(fragment)
                if isinstance(data, dict) and "fields" in data:
                    return data["fields"]
                if isinstance(data, list):
                    return data
            except json.JSONDecodeError:
                # 尝试修复常见问题：尾部截断时补全括号
                fixed = _try_fix_truncated_json(fragment, opener, closer)
                if fixed:
                    try:
                        data = json.loads(fixed)
                        if isinstance(data, dict) and "fields" in data:
                            return data["fields"]
                        if isinstance(data, list):
                            return data
                    except json.JSONDecodeError:
                        pass
    raise ValueError(f"JSON 解析失败，无法从模型返回中提取字段定义。原文前 500 字符：{content[:500]}")


def _try_fix_truncated_json(text: str, opener: str, closer: str) -> str:
    """尝试修复被截断的 JSON：补全缺少的闭合括号和引号。"""
    # 统计未闭合的引号
    in_string = False
    escape = False
    open_brackets = 0
    open_braces = 0
    for ch in text:
        if escape:
            escape = False
            continue
        if ch == "\\":
            escape = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == "[":
            open_brackets += 1
        elif ch == "]":
            open_brackets -= 1
        elif ch == "{":
            open_braces += 1
        elif ch == "}":
            open_braces -= 1
    result = text
    # 如果字符串未闭合，补一个引号
    if in_string:
        result += '"'
    # 去掉最后一个不完整的键值对（如 "min_val 这种）
    # 补全闭合括号
    result += "]" * max(open_brackets, 0)
    result += "}" * max(open_braces, 0)
    return result


class ValidateRequest(BaseModel):
    data: dict


@app.post("/api/validate")
def validate_data(req: ValidateRequest):
    cfg = config_manager.load()
    if not cfg.fields:
        raise HTTPException(400, "未配置任何字段")
    from jsonschema import validate, ValidationError
    schema = build_root_schema(cfg.fields)
    try:
        validate(instance=req.data, schema=schema)
    except ValidationError as e:
        return {"valid": False, "error": str(e)}
    return {"valid": True}


app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
