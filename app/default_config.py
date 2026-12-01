"""默认配置：字段定义、提示词与 Schema 直接复用规范文档内容。

重构要点：
- 字段定义独立为 DEFAULT_FIELDS（树形结构，可增删改）
- 提示词只保留规则部分（DEFAULT_EXTRACT_RULES），运行时与字段说明自动拼接
- Schema 不再硬编码，运行时由字段定义动态生成（见 extractor.build_schema_from_fields）
"""
from .schemas import FieldDefinition

DEFAULT_SYSTEM_PROMPT = "你是一个销售项目信息提取助手，严格按照规范输出 JSON，不要输出任何解释文字。"

DEFAULT_EXTRACT_RULES = """你是一个销售项目信息提取助手。请从原文中提取商机信息，输出符合规范的 JSON 对象。

【核心原则】
1. 只提取原文中明确出现的信息，不猜测、不补全、不推断。
2. 原文未提到的字段直接省略，不写 null 或空字符串。
3. 不为提高字段覆盖率而猜测部门、阶段、等级、概率、金额或关键人身份。
4. 无法准确归类的源数据保存在 remark 中，保证可追溯。

【biz_key 生成规则】
- 原文有明确编号 → 用原编号；
- 飞书记录有序号 → 生成 FEISHU-OPP-{序号}；
- 都没有 → 按项目名+客户名生成简短英文+数字标识（如 HLW-COAL-001）。
- 长度不超过 64 字符。

【字段提取要点】
- project_name：只有原文明示项目名才填，不要把任务名/本次要做的事当项目名。
- owner：必须与业务系统员工姓名完全一致，不修改或缩写。
- department：原文未提供则省略，不得根据负责人姓名推断。
- main_stage/customer_stage/opportunity_level/win_probability：无可靠来源时省略，不得用记录状态/沟通语气推断。
- estimated_amount：只在原文明示商机金额时填，不把设备单价/回款/普通报价当商机金额；金额统一转为元（"200万"→2000000）。
- current_budget：只在原文明示客户预算时填，统一转为元。
- expected_contract_date：只有原文明示签约日期才填，计划日期/沟通日期不能映射为签约日期。
- product：识别文本中明确出现的产品名，多个用顿号连接。
- key_person_a/b/c_opinion：只有能明确对应"姓名+态度或判断"时才填，不能仅凭联系人职位认定。
- procurement_methods：只有原文明示公开招标/邀标/询比价/单一来源等才填，普通"采购"字样不足以判断。
- timeline_events：已发生事项的时间轴，格式 yyyy-MM-dd，发生事项。

【follow 生成规则（重要）】
- 只有已经发生的拜访/电话/线上沟通才生成 follow；计划但未执行的不生成。
- visit_date 优先用结果提交时间，无则用计划日期；1970/01/01 视为无效占位，不能用。
- gathered_info 完整保留沟通结果，含确认事项/客户需求/对方态度/当前节点/卡点。
- visited_persons 合并甲方联系人+经销商联系人，多人用顿号分隔。
- 无法生成有效 visit_date 时省略整个 follow 对象。

【todos 生成规则（重要）】
- 只表示未来事项，不记录已发生的历史动作。
- 待填结果记录：title 取"本次要做的事"，owner 取负责人，due_date 取计划日期，根据语义生成 category。
- 已填结果记录：只有沟通结果明确出现"后续/下一步/计划/本周内/下周/某日前/需要完成/要求提供/安排演示/拜访/部署/二次交流"等才提取；"暂无新进展""目前没有下一步"等否定表达不生成 todos。
- category 判断：了解/确认/核实/调研/收集信息 = information；输出方案/演示/部署/拜访/交付 = behavioral。
- 不存在 todos 时省略整个字段，不能传空数组（会清空已有待办）。

【日期处理】
- 所有日期统一 yyyy-MM-dd。
- 1970/01/01 视为无效占位日期，不作为真实业务日期。
- 计划日期只表示计划沟通或任务日期，不能映射为签约日期。
- 相对日期（本周内/下周）只有在基准日期明确时才换算；无法确定时省略。

【remark 源数据保全】
- 尽可能完整保存原始信息，包括无法直接映射的字段（如附件名、创建时间等）。
- 推荐格式：【源数据保全】后逐行列出原始字段，保证数据可追溯、不遗漏。

【输出格式】
- 只输出 JSON，不要有任何解释文字，不要有 markdown 代码块标记。
- 只使用 Schema 允许的字段，满足 additionalProperties: false。

【备注：main_stage 参考值（以实际系统为准）】
线索 lead，需求确认 requirement，方案交流 solution，报价 quotation，
商务谈判 negotiation，合同 contract，赢单 won，输单 lost。
未经确认的系统字典码不要写入。
"""

# 默认字段定义（树形结构，匹配规则依据《商机结构化字段与源数据匹配说明》）
DEFAULT_FIELDS: list[dict] = []  # 默认为空，由 AI 解析或手动添加


def build_default_fields() -> list[FieldDefinition]:
    """构造默认字段定义列表（深拷贝，避免修改常量）。"""
    def _parse(items: list[dict]) -> list[FieldDefinition]:
        result: list[FieldDefinition] = []
        for item in items:
            sub = item.get("subfields") or []
            result.append(FieldDefinition(
                name=item["name"],
                description=item.get("description", ""),
                prompt=item.get("prompt", ""),
                type=item.get("type", "string"),
                required=item.get("required", False),
                enum=list(item.get("enum") or []),
                pattern=item.get("pattern", ""),
                max_length=item.get("max_length", 0),
                min_value=item.get("min_value"),
                max_value=item.get("max_value"),
                subfields=_parse(sub),
            ))
        return result
    return _parse(DEFAULT_FIELDS)


def build_default_config() -> dict:
    return {
        "model": {
            "provider": "openai",
            "model_name": "gpt-4o-mini",
            "api_key": "",
            "base_url": "https://api.openai.com/v1",
            "temperature": 0.2,
            "max_tokens": 4096,
            "enabled": False,
        },
        "prompts": {
            "system_prompt": DEFAULT_SYSTEM_PROMPT,
            "extract_rules": DEFAULT_EXTRACT_RULES,
        },
        "text": {
            "date_format": "yyyy-MM-dd",
            "amount_unit": "元",
            "allow_guess": False,
            "max_input_length": 20000,
            "chunk_size": 4000,
            "retry_count": 2,
            "timeout": 60,
        },
        "fields": [f.model_dump() for f in build_default_fields()],
    }
