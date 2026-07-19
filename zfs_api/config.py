"""
zfs_api - 配置模块

所有配置支持环境变量覆盖。
"""
import os

# ── 服务 ───────────────────────────────────────────
HOST: str = os.getenv("ZFS_API_HOST", "0.0.0.0")
PORT: int = int(os.getenv("ZFS_API_PORT", "5001"))

# ── 上游 API ───────────────────────────────────────
BASE_URL: str = os.getenv("ZFS_BASE_URL", "https://zfs.601book.com")

# ── Token 源 ────────────────────────────────────────
# 指向 zfs_register 或其他 token 提供项目
TOKEN_SOURCE_URL: str = os.getenv(
    "ZFS_TOKEN_SOURCE_URL",
    "http://127.0.0.1:5000/"
)

# ── 应用标识 (从 APK 提取) ──────────────────────────
APP_ID: str = os.getenv("ZFS_APP_ID", "com.youmai.fan")
CHANNEL_NUM: str = os.getenv("ZFS_CHANNEL_NUM", "600002")
VERSION: str = os.getenv("ZFS_VERSION", "1.2.4")

# ── 本地持久化 ─────────────────────────────────────
CONFIG_FILE: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "api_config.json")

# ── 超时与缓存 ──────────────────────────────────────
REQUEST_TIMEOUT: int = int(os.getenv("ZFS_REQUEST_TIMEOUT", "30"))
TOKEN_CACHE_TTL: int = int(os.getenv("ZFS_TOKEN_CACHE_TTL", "300"))  # token 内存缓存秒数
TOKEN_FETCH_TIMEOUT: int = int(os.getenv("ZFS_TOKEN_FETCH_TIMEOUT", "5"))
MAX_RETRIES: int = int(os.getenv("ZFS_MAX_RETRIES", "2"))
