"""
zfs_register - Token 管理器

职责:
1. 首次启动自动创建设备配置文件, 注册 access_token
2. 后续启动检测 token 有效性, 失效则自动续期
3. 提供线程安全的 token 读写
4. 注册锁防止并发重复注册
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
import uuid
from pathlib import Path

import aiohttp

from config import (
    BASE_URL,
    APP_ID,
    CHANNEL_NUM,
    VERSION,
    CONFIG_FILE,
    PHONE_OS,
    PHONE_BRAND,
    REQUEST_TIMEOUT,
    MAX_RETRIES,
)
from models import DeviceProfile, TokenResponse, TokenStatus

logger = logging.getLogger("zfs.token")

# ── 全局单例 ────────────────────────────────────────
_manager: "TokenManager | None" = None


class TokenManager:
    """access_token 全生命周期管理"""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._profile: DeviceProfile | None = None
        self._session: aiohttp.ClientSession | None = None

    # ── 公开入口 ────────────────────────────────────

    async def start(self) -> None:
        """服务启动时调用: 加载配置 → 校验 token → 必要时注册"""
        self._session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
            headers={
                "user-agent": "okhttp/4.11.0",
                "accept-encoding": "gzip",
            },
        )
        await self._load_or_create_profile()
        valid = await self.check_token()
        if not valid:
            await self.register()
        logger.info(
            "token 就绪 | member_id=%s | valid=%s",
            self._profile.member_id if self._profile else "-",
            valid,
        )

    async def stop(self) -> None:
        """服务关闭时调用"""
        if self._session:
            await self._session.close()
            self._session = None

    @property
    def token(self) -> str:
        """线程安全读取 token"""
        return self._profile.access_token if self._profile else ""

    @property
    def profile(self) -> DeviceProfile | None:
        return self._profile

    # ── 注册 ────────────────────────────────────────

    async def register(self) -> bool:
        """注册/续期 access_token (带锁防并发)"""
        async with self._lock:
            return await self._register_impl()

    async def _register_impl(self) -> bool:
        code = str(uuid.uuid4())
        logger.info("正在注册 access_token | code=%s", code)

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                resp = await self._call_get_openid_by_code(code)
                if resp.success:
                    self._profile.access_token = resp.access_token
                    self._profile.member_id = resp.member_id
                    self._profile.openid = resp.openid
                    self._profile.created_at = time.time()
                    self._save_profile()
                    logger.info("注册成功 | member_id=%s | attempt=%d", resp.member_id, attempt)
                    return True
                logger.warning("注册失败 | message=%s | attempt=%d", resp.message, attempt)
            except Exception as exc:
                logger.error("注册异常 | attempt=%d | %s", attempt, exc)

            if attempt < MAX_RETRIES:
                await asyncio.sleep(2 ** attempt)

        logger.error("注册失败, 已达最大重试次数")
        return False

    # ── 校验 ────────────────────────────────────────

    async def check_token(self) -> bool:
        """校验当前 access_token 是否有效"""
        if not self._profile or not self._profile.access_token:
            return False

        try:
            result = await self._call_get_user_info()
            if result.get("code") == 0:
                return True
            logger.warning("token 验证失败 | code=%s | message=%s",
                           result.get("code"), result.get("message"))
        except Exception as exc:
            logger.warning("token 验证请求异常 | %s", exc)

        return False

    # ── API 调用 ─────────────────────────────────────

    async def _call_get_openid_by_code(self, code: str) -> TokenResponse:
        """POST /api/fastApp/nologin/getOpenidByCode"""
        url = f"{BASE_URL}/api/fastApp/nologin/getOpenidByCode"
        data = {
            "code": code,
            "phoneOs": str(PHONE_OS),
            "phoneBrand": PHONE_BRAND,
            "appId": APP_ID,
            "channelNum": CHANNEL_NUM,
        }
        headers = {
            "host": "zfs.601book.com",
            "version": VERSION,
            "content-type": "application/x-www-form-urlencoded",
        }
        async with self._session.post(url, data=data, headers=headers) as resp:
            body = await resp.json()
            results = body.get("results", {})
            session_vo = results.get("sessionVO") or results.get("sessionVo") or {}
            return TokenResponse(
                code=body.get("code", -1),
                message=body.get("message", ""),
                success=body.get("success", False),
                access_token=session_vo.get("accessToken", ""),
                member_id=session_vo.get("memberId", 0),
                openid=session_vo.get("openid", ""),
            )

    async def _call_get_user_info(self) -> dict:
        """POST /api/fastApp/member/getUserInfo (用于校验token)"""
        url = f"{BASE_URL}/api/fastApp/member/getUserInfo"
        data = {
            "appId": APP_ID,
            "replaceShortDramaWithVideo": "0",
            "channelNum": CHANNEL_NUM,
        }
        headers = {
            "host": "zfs.601book.com",
            "access_token": self._profile.access_token,
            "version": VERSION,
            "content-type": "application/x-www-form-urlencoded",
        }
        async with self._session.post(url, data=data, headers=headers) as resp:
            return await resp.json()

    # ── 持久化 ──────────────────────────────────────

    async def _load_or_create_profile(self) -> None:
        """加载或首次创建设备配置文件"""
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                raw = json.load(f)
            self._profile = DeviceProfile(**raw)
            logger.info("加载设备配置 | device_id=%s", self._profile.device_id)
            return

        self._profile = DeviceProfile(
            device_id=str(uuid.uuid4()),
            phone_brand=PHONE_BRAND,
            phone_os=PHONE_OS,
        )
        self._save_profile()
        logger.info("首次创建设备配置 | device_id=%s", self._profile.device_id)

    def _save_profile(self) -> None:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(self._profile.model_dump(), f, ensure_ascii=False, indent=2)


# ── 单例工厂 ────────────────────────────────────────

async def get_token_manager() -> TokenManager:
    global _manager
    if _manager is None:
        _manager = TokenManager()
        await _manager.start()
    return _manager
