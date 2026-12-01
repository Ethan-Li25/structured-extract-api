"""配置读写：JSON 文件持久化，加载失败自动回退默认（避免旧配置结构不兼容）。"""
import json
import logging
from pathlib import Path

from .default_config import build_default_config
from .schemas import AppConfig

logger = logging.getLogger(__name__)


class ConfigManager:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> AppConfig:
        if not self.path.exists():
            cfg = AppConfig(**build_default_config())
            self.save(cfg)
            return cfg
        try:
            with self.path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            # 以默认配置为 base 做嵌套合并：旧配置缺字段时自动补默认值
            base = build_default_config()
            for key, val in data.items():
                if isinstance(val, dict) and isinstance(base.get(key), dict):
                    # 嵌套合并：默认子键 + 旧配置子键（旧配置覆盖默认）
                    base[key] = {**base[key], **val}
                else:
                    base[key] = val
            # fields 用加载值；若旧配置无 fields 或为空，则用默认
            if not data.get("fields"):
                base["fields"] = build_default_config()["fields"]
            cfg = AppConfig(**base)
            # 旧结构与新结构不一致时，覆盖一次保证后续可读
            self.save(cfg)
            return cfg
        except Exception as e:
            # 旧配置结构不兼容时，回退默认并覆盖旧文件
            logger.warning("配置文件解析失败，回退默认配置：%s", e)
            cfg = AppConfig(**build_default_config())
            self.save(cfg)
            return cfg

    def save(self, cfg: AppConfig) -> None:
        with self.path.open("w", encoding="utf-8") as f:
            json.dump(cfg.model_dump(), f, ensure_ascii=False, indent=2)
