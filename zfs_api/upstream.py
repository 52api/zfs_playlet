"""
zfs_api - 上游 API 调用 & 数据转换
"""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

from config import BASE_URL, APP_ID, CHANNEL_NUM, VERSION, REQUEST_TIMEOUT, MAX_RETRIES
from token_provider import TokenProvider

logger = logging.getLogger("zfs_api.upstream")


# ── 上游请求 ────────────────────────────────────────

async def _call_upstream(
    token_provider: TokenProvider,
    path: str,
    extra_fields: dict[str, str],
) -> dict[str, Any]:
    """通用上游 POST 请求 (x-www-form-urlencoded)"""
    token = await token_provider.get()

    url = f"{BASE_URL}{path}"
    data = {
        "appId": APP_ID,
        "replaceShortDramaWithVideo": "0",
        "channelNum": CHANNEL_NUM,
        **extra_fields,
    }
    headers = {
        "host": "zfs.601book.com",
        "access_token": token,
        "version": VERSION,
        "content-type": "application/x-www-form-urlencoded",
        "accept-encoding": "gzip",
        "user-agent": "okhttp/4.11.0",
        "package_name": "",
    }

    last_exc: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(url, data=data, headers=headers) as resp:
                    body = await resp.json()
                    return body
        except Exception as exc:
            last_exc = exc
            logger.warning("上游 %s 第 %d 次失败: %s", path, attempt, exc)
            if attempt < MAX_RETRIES:
                import asyncio
                await asyncio.sleep(1)

    raise last_exc or RuntimeError(f"上游 {path} 请求失败")


# ── 数据转换 ────────────────────────────────────────

def _convert_seconds(seconds: int) -> str:
    """秒 → 'X小时Y分钟' 或 'Y分钟'"""
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    if hours > 0:
        return f"{hours}小时{minutes}分钟"
    return f"{minutes}分钟"


def _transform_search(raw: dict[str, Any]) -> dict[str, Any]:
    """将上游搜索响应变换为统一输出结构"""
    items = raw.get("results", {}).get("list", []) or []
    lists: list[dict[str, Any]] = []
    for item in items:
        lists.append({
            "id": item.get("id"),
            "name": item.get("dramaName"),
            "cover": item.get("dramaCover"),
            "desc": item.get("dramaIntroduce"),
            "tags": item.get("tagNameList"),
            "appRecordNumber": item.get("appRecordNumber"),
            "hotValue": item.get("hotValue"),
            "collectCount": item.get("collectCount"),
            "seriesNumAll": item.get("seriesNumAll"),
            "seriesNumUpdate": item.get("seriesNumUpdate"),
        })
    return {"lists": lists}


def _transform_detail(raw: dict[str, Any]) -> dict[str, Any]:
    """将上游详情响应变换为统一输出结构"""
    results = raw.get("results", {}) or {}
    drama = results.get("dramaObj", {}) or {}

    series_list: list[dict[str, Any]] = []
    for ep in results.get("seriesList", []) or []:
        series_list.append({
            "id": ep.get("id"),
            "index": ep.get("seriesNum"),
            "duration": _convert_seconds(ep.get("seriesTime", 0)),
            "url": ep.get("url"),
        })

    return {
        "id": drama.get("id"),
        "name": drama.get("dramaName"),
        "cover": drama.get("dramaCover"),
        "desc": drama.get("dramaIntroduce"),
        "tags": drama.get("tagNameList"),
        "releaseDate": drama.get("releaseDate"),
        "series": series_list,
    }


# ── 公开接口 ────────────────────────────────────────

async def search(token_provider: TokenProvider, keyword: str) -> dict[str, Any]:
    raw = await _call_upstream(token_provider, "/api/fastApp/drama/search", {"keyword": keyword})
    return _transform_search(raw)


async def detail(token_provider: TokenProvider, drama_id: str) -> dict[str, Any]:
    raw = await _call_upstream(token_provider, "/api/fastApp/drama/getDrama", {"id": drama_id})
    return _transform_detail(raw)
