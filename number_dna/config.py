# -*- coding: utf-8 -*-
"""程式設定（config.yml）的讀取與檢查。"""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict

import yaml
from pydantic import BaseModel, Field, field_validator

from number_dna.paths import CONFIG_PATH

LOG_LEVELS = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


def checked_level(value: Any) -> str:
    """轉成大寫的 log 等級名稱；不認得的等級會丟出 ValueError。"""
    level = str(value).strip().upper()
    if level not in LOG_LEVELS:
        raise ValueError(f"不認得的 log 等級：{value}")
    return level


class LogConfig(BaseModel):
    """url：log 的資料夾；level：整個程式的等級；levels：個別部分自己的等級。"""

    url: str = "logs"
    level: str = "INFO"
    levels: Dict[str, str] = Field(default_factory=dict)

    @field_validator("level", mode="before")
    @classmethod
    def validate_level(cls, value: Any) -> str:
        return checked_level(value)

    @field_validator("levels", mode="before")
    @classmethod
    def validate_levels(cls, value: Any) -> Any:
        if value is None:
            return {}
        if isinstance(value, dict):
            return {str(name).strip(): checked_level(level) for name, level in value.items()}
        return value


class MainConfig(BaseModel):
    project_name: str
    service_name: str
    description: str = ""
    system_integrator: str = ""
    note: str = ""
    log: LogConfig = Field(default_factory=LogConfig)


@lru_cache(maxsize=None)
def get_main_config() -> MainConfig:
    """讀取設定檔（只讀一次）；內容有誤時直接丟出例外，讓程式停在啟動階段。"""
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return MainConfig.model_validate(yaml.safe_load(f))
