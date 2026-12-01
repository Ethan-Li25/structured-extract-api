"""Pydantic 数据模型：定义各配置项的形状与默认值。"""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ModelConfig(BaseModel):
    provider: str = Field("openai", description="厂商：openai/zhipu/qwen/kimi/deepseek/custom")
    model_name: str = Field("gpt-4o-mini", description="模型名称")
    api_key: str = Field("", description="API Key")
    base_url: str = Field("https://api.openai.com/v1", description="接口 Base URL")
    temperature: float = Field(0.2, ge=0, le=2, description="采样温度")
    max_tokens: int = Field(4096, ge=1, description="最大输出 tokens")
    enabled: bool = Field(False, description="是否启用")


class PromptsConfig(BaseModel):
    """提示词配置：与字段定义解耦。

    - system_prompt: 系统角色提示词
    - extract_rules: 提取规则与输出格式说明（不含字段说明与原文占位符）
    运行时会自动拼接：extract_rules + 字段说明 + 原文。
    """
    system_prompt: str = Field("", description="系统提示词")
    extract_rules: str = Field("", description="提取规则与输出格式说明（不含字段说明）")


class FieldDefinition(BaseModel):
    """单个字段定义。支持嵌套（object/array 或 is_parent=True 通过 subfields 递归）。"""
    name: str = Field(..., description="字段名")
    description: str = Field("", description="字段说明（用于 Schema 的 description）")
    prompt: str = Field("", description="字段专属提取提示词（为空时回退到 description）")
    type: str = Field("string", description="类型：string/number/boolean/object/array")
    required: bool = Field(False, description="是否必填")
    enum: List[str] = Field(default_factory=list, description="枚举值（type=string 时可用）")
    pattern: str = Field("", description="正则约束（type=string 时可用）")
    max_length: int = Field(0, description="字符串最大长度，0=不限")
    min_value: Optional[float] = Field(None, description="数值最小值")
    max_value: Optional[float] = Field(None, description="数值最大值")
    is_parent: bool = Field(False, description="是否为父字段（可包含子字段，不限 type）")
    subfields: List["FieldDefinition"] = Field(default_factory=list, description="子字段（is_parent=True 或 type=object/array 时可用）")


class TextProcessingConfig(BaseModel):
    date_format: str = Field("yyyy-MM-dd", description="日期格式")
    amount_unit: str = Field("元", description="金额单位")
    allow_guess: bool = Field(False, description="是否允许模型猜测补全缺失字段")
    max_input_length: int = Field(20000, ge=1, description="单次输入最大字符数")
    chunk_size: int = Field(4000, ge=500, description="超长文本分段阈值")
    retry_count: int = Field(2, ge=0, description="解析失败重试次数")
    timeout: int = Field(60, ge=5, description="单次调用超时秒数")


class AppConfig(BaseModel):
    model: ModelConfig
    prompts: PromptsConfig
    text: TextProcessingConfig
    fields: List[FieldDefinition] = Field(default_factory=list, description="字段定义列表")


# 处理 subfields 自引用
FieldDefinition.model_rebuild()
