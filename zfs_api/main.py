"""
zfs_api - API 入口

FastAPI 应用，监听 5001 端口。
GET/POST /?type=search&keyword=xxx  或  /?type=detail&id=xxx
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

import json as _json

from fastapi import FastAPI, Request
from fastapi.responses import Response


class _UnicodeJSONResponse(Response):
    """ensure_ascii=False 的 JSON 响应，不转义 Unicode 字符"""
    media_type = "application/json"

    def render(self, content: object) -> bytes:
        return _json.dumps(
            content,
            ensure_ascii=False,
            allow_nan=False,
            indent=None,
            separators=(",", ":"),
        ).encode("utf-8")

from config import HOST, PORT, TOKEN_SOURCE_URL
from token_provider import TokenProvider
from upstream import search as do_search, detail as do_detail

# ── 日志 ────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-5s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("zfs_api")

# ── 生命周期 ────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("zfs_api 启动中 ...")
    provider = TokenProvider()
    await provider.start()
    app.state.token_provider = provider
    logger.info("zfs_api 就绪 | 监听 %s:%s | token源 %s", HOST, PORT, TOKEN_SOURCE_URL)
    yield
    logger.info("zfs_api 关闭中 ...")
    await provider.stop()


app = FastAPI(
    title="zfs_api",
    description="zfs.601book.com 短剧搜索 & 详情代理，access_token 动态获取",
    version="1.0.0",
    lifespan=lifespan,
)


# ── 参数提取工具 ────────────────────────────────────

async def _extract_params(request: Request) -> dict[str, Any]:
    """统一参数提取: GET query → POST body (json/form)"""
    # 优先从 query string (GET)
    params: dict[str, Any] = dict(request.query_params)

    if request.method == "POST":
        content_type = (request.headers.get("content-type") or "").lower()
        if "application/json" in content_type:
            try:
                body = await request.json()
                if isinstance(body, dict):
                    params.update({k: v for k, v in body.items() if v is not None})
            except Exception:
                pass
        else:
            # application/x-www-form-urlencoded or multipart
            try:
                form = await request.form()
                params.update({k: str(v) for k, v in form.items()})
            except Exception:
                pass

    return params


# ── 路由 ────────────────────────────────────────────

@app.get("/")
@app.post("/")
async def root(request: Request):
    """
    统一入口，根据 type 参数分发:
      type=search (默认) → keyword → 返回搜索列表
      type=detail          → id      → 返回短剧详情
    """
    params = await _extract_params(request)
    provider: TokenProvider = request.app.state.token_provider

    action = str(params.get("type", "search")).strip().lower()

    if action == "detail":
        drama_id = str(params.get("id", "")).strip()
        if not drama_id:
            return _UnicodeJSONResponse({"lists": []})
        result = await do_detail(provider, drama_id)
        return _UnicodeJSONResponse(result)

    # 默认 search
    keyword = str(params.get("keyword", "")).strip()
    if not keyword:
        return _UnicodeJSONResponse({"lists": []})
    result = await do_search(provider, keyword)
    return _UnicodeJSONResponse(result)


@app.get("/health")
async def health():
    return _UnicodeJSONResponse({"status": "ok"})


# ── 入口 ────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=HOST,
        port=PORT,
        log_level="info",
        access_log=True,
    )
