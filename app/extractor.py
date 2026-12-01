"""提取器：根据字段定义动态生成提示词与 Schema，调用大模型提取结构化 JSON。"""
import json
import re
from typing import Any

from jsonschema import validate, ValidationError

from .schemas import AppConfig, FieldDefinition
from .llm_client import LLMClient


# =============== 提示词生成 ===============

def build_field_prompt(fields: list[FieldDefinition], indent: int = 0) -> list[str]:
    """递归生成字段说明文本（优先使用 field.prompt，回退到 description）。"""
    lines: list[str] = []
    pad = "    " * indent
    for f in fields:
        desc = f.prompt or f.description
        head = f"{pad}- {f.name}: {desc}"
        if f.type == "object":
            lines.append(f"{head}（对象，包含：")
            lines.extend(build_field_prompt(f.subfields, indent + 1))
            lines.append(f"{pad}）")
        elif f.type == "array":
            lines.append(f"{head}（数组，每项包含：")
            lines.extend(build_field_prompt(f.subfields, indent + 1))
            lines.append(f"{pad}）")
        elif f.enum:
            lines.append(f"{head}（可选值：{', '.join(f.enum)}）")
        else:
            lines.append(head)
    return lines


def build_extract_user_prompt(rules: str, fields: list[FieldDefinition], raw_text: str,
                              allow_guess: bool = False) -> str:
    """组装最终 user 提示词：规则 + 字段说明 + 原文。"""
    field_lines = build_field_prompt(fields)
    guess_hint = (
        "\n注意：信息缺失时可以基于上下文合理推测补全。"
        if allow_guess else
        "\n注意：只提取原文中明确出现的信息，不要猜测或补全。"
    )
    return (
        f"{rules.rstrip()}\n\n"
        f"【字段说明】\n" + "\n".join(field_lines) + "\n"
        f"【补全策略】{guess_hint}\n\n"
        f"【原文】\n{raw_text}"
    )


# =============== Schema 生成 ===============

def build_property_schema(f: FieldDefinition) -> dict:
    """单个字段的 JSON Schema 片段。"""
    desc = f.description
    if f.type == "object":
        sub = build_schema_from_fields(f.subfields)
        sub["type"] = "object"
        if desc:
            sub["description"] = desc
        return sub
    if f.type == "array":
        if f.subfields:
            sub = build_schema_from_fields(f.subfields)
            sub["type"] = "object"
            return {"type": "array", "items": sub, "description": desc}
        return {"type": "array", "description": desc}
    if f.enum:
        return {"type": "string", "enum": list(f.enum), "description": desc}
    if f.type == "number":
        s: dict[str, Any] = {"type": "number", "description": desc}
        if f.min_value is not None:
            s["minimum"] = f.min_value
        if f.max_value is not None:
            s["maximum"] = f.max_value
        return s
    if f.type == "boolean":
        return {"type": "boolean", "description": desc}
    # 默认 string
    s = {"type": "string", "description": desc}
    if f.pattern:
        s["pattern"] = f.pattern
    if f.max_length > 0:
        s["maxLength"] = f.max_length
    return s


def build_schema_from_fields(fields: list[FieldDefinition]) -> dict:
    """从字段列表生成 JSON Schema（object 类型，含 properties/required）。"""
    properties: dict[str, Any] = {}
    required: list[str] = []
    for f in fields:
        properties[f.name] = build_property_schema(f)
        if f.required:
            required.append(f.name)
    schema: dict[str, Any] = {
        "type": "object",
        "properties": properties,
        "additionalProperties": False,
    }
    if required:
        schema["required"] = required
    return schema


def build_root_schema(fields: list[FieldDefinition]) -> dict:
    """根 Schema：补上 $schema 与 title。"""
    schema = build_schema_from_fields(fields)
    schema["$schema"] = "http://json-schema.org/draft-07/schema#"
    schema["title"] = "ExternalOppUpsertRequest"
    schema["description"] = "商机写入接口请求体 Schema（由字段配置动态生成）"
    return schema


# =============== 提取器 ===============

class Extractor:
    def __init__(self, config: AppConfig):
        self.config = config

    def extract(self, raw_text: str) -> dict:
        raw_text = (raw_text or "").strip()
        if not raw_text:
            raise ValueError("原文内容为空")
        if len(raw_text) > self.config.text.max_input_length:
            raise ValueError(
                f"原文过长：{len(raw_text)} > {self.config.text.max_input_length}"
            )
        if not self.config.fields:
            raise ValueError("未配置任何字段，无法提取")

        user_prompt = build_extract_user_prompt(
            self.config.prompts.extract_rules,
            self.config.fields,
            raw_text,
            allow_guess=self.config.text.allow_guess,
        )
        schema = build_root_schema(self.config.fields)

        client = LLMClient(self.config.model)
        last_err: Exception | None = None
        for _ in range(self.config.text.retry_count + 1):
            try:
                content = client.chat(
                    self.config.prompts.system_prompt,
                    user_prompt,
                    timeout=self.config.text.timeout,
                )
                return self._parse_and_validate(content, schema)
            except ValidationError as e:
                last_err = e
                continue
            except Exception as e:
                last_err = e
                continue
        raise RuntimeError(f"提取失败（重试 {self.config.text.retry_count} 次后仍失败）：{last_err}")

    @staticmethod
    def _parse_and_validate(content: str, schema: dict) -> dict:
        data = Extractor._parse_json(content)
        validate(instance=data, schema=schema)
        return data

    @staticmethod
    def _parse_json(text: str) -> dict:
        text = text.strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text)
            text = re.sub(r"\s*```$", "", text).strip()
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
        return json.loads(text)
