"""
zfs_register - 数据模型
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class DeviceProfile(BaseModel):
    """设备配置文件"""
    device_id: str = Field(default="", description="设备唯一标识 (UUID)")
    phone_brand: str = Field(default="OPPO_PGAM10_ANDROID_12")
    phone_os: int = Field(default=1, description="1=Android, 2=iOS")
    access_token: str = Field(default="", description="当前 access_token")
    member_id: int = Field(default=0)
    openid: str = Field(default="")
    created_at: float = Field(default=0.0, description="token 创建时间")
    extra: dict[str, Any] = Field(default_factory=dict)


class TokenResponse(BaseModel):
    """getOpenidByCode 接口返回"""
    code: int = 0
    message: str = ""
    success: bool = False
    access_token: str = ""
    member_id: int = 0
    openid: str = ""


class TokenStatus(BaseModel):
    """access_token 状态"""
    token: str
    valid: bool
    member_id: int = 0
    openid: str = ""
    detail: str = "ok"
