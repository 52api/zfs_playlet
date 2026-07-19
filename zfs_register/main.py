"""
zfs_register - API 入口

FastAPI 应用:
- GET  /         返回设备当前的 access_token
- GET  /health   健康检查
- GET  /status   设备详情
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from config import HOST, PORT, HEALTH_CHECK_INTERVAL
from token_manager import TokenManager, get_token_manager

# ── 日志 ────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-5s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("zfs")

# ── 后台任务持有者 ──────────────────────────────────
_background_tasks: set[asyncio.Task] = set()


async def _health_loop(mgr: TokenManager) -> None:
    """后台周期校验 token 有效性，失效自动续期"""
    while True:
        await asyncio.sleep(HEALTH_CHECK_INTERVAL)
        if mgr.token:
            if not await mgr.check_token():
                logger.warning("后台检测 token 失效，触发续期")
                await mgr.register()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期: 启动初始化 → 运行 → 关闭清理"""
    logger.info("zfs_register 启动中 ...")
    mgr = TokenManager()
    await mgr.start()

    # 注入到 app state
    app.state.token_mgr = mgr

    # 启动后台健康检查
    task = asyncio.create_task(_health_loop(mgr))
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)

    logger.info("zfs_register 就绪 | 监听 %s:%s", HOST, PORT)
    yield
    logger.info("zfs_register 关闭中 ...")
    await mgr.stop()


app = FastAPI(
    title="zfs_register",
    description="自动注册并缓存 zfs.601book.com 的 access_token，高并发低延迟代理服务",
    version="1.0.0",
    lifespan=lifespan,
)


# ── 路由 ────────────────────────────────────────────

@app.get("/")
async def root():
    """
    根路由: 返回当前设备有效的 access_token 值 (纯文本)
    """
    token = app.state.token_mgr.token
    return token


@app.get("/health")
async def health():
    """健康检查"""
    token = app.state.token_mgr.token
    return JSONResponse({
        "status": "ok" if token else "no_token",
        "has_token": bool(token),
    })


@app.get("/status")
async def status():
    """设备配置详情"""
    p = app.state.token_mgr.profile
    return JSONResponse({
        "device_id": p.device_id if p else "",
        "access_token": p.access_token if p else "",
        "member_id": p.member_id if p else 0,
        "openid": p.openid if p else "",
        "created_at": p.created_at if p else 0,
        "phone_brand": p.phone_brand if p else "",
    })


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
