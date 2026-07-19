"""
zfs_api - Token 动态获取

从配置的 TOKEN_SOURCE_URL 获取 access_token，带内存缓存。
"""

from __future__ import annotations

import asyncio
import logging
import time

import aiohttp

from config import TOKEN_SOURCE_URL, TOKEN_CACHE_TTL, TOKEN_FETCH_TIMEOUT

logger = logging.getLogger("zfs_api.token")


class TokenProvider:
    """动态 token 获取器 (带缓存 + 锁)"""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._token: str = ""
        self._fetched_at: float = 0.0
        self._session: aiohttp.ClientSession | None = None

    async def start(self) -> None:
        self._session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=TOKEN_FETCH_TIMEOUT)
        )

    async def stop(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None

    async def get(self) -> str:
        """获取 access_token (缓存命中直接返回，否则走锁获取)"""
        now = time.time()
        if self._token and (now - self._fetched_at) < TOKEN_CACHE_TTL:
            return self._token

        async with self._lock:
            now = time.time()
            if self._token and (now - self._fetched_at) < TOKEN_CACHE_TTL:
                return self._token
            return await self._fetch()

    async def _fetch(self) -> str:
        logger.info("从 %s 获取 access_token ...", TOKEN_SOURCE_URL)
        try:
            async with self._session.get(TOKEN_SOURCE_URL) as resp:
                text = (await resp.text()).strip()
            if text:
                self._token = text
                self._fetched_at = time.time()
                logger.info("token 获取成功 | len=%d", len(text))
                return text
        except Exception as exc:
            logger.error("token 获取失败: %s", exc)
            if self._token:
                logger.warning("使用过期缓存 token")
                return self._token
            raise RuntimeError(f"无法获取 access_token: {exc}") from exc

        if self._token:
            return self._token
        raise RuntimeError("token 源返回空内容")
