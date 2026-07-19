"""
zfs_register - 配置模块

环境变量 / 常量集中管理，不硬编码。
"""

import os
import uuid

# ── 服务 ───────────────────────────────────────────
HOST: str = os.getenv("ZFS_HOST", "0.0.0.0")
PORT: int = int(os.getenv("ZFS_PORT", "5000"))

# ── 上游 API ───────────────────────────────────────
BASE_URL: str = os.getenv("ZFS_BASE_URL", "https://zfs.601book.com")

# ── 应用标识 (从 APK 提取) ──────────────────────────
APP_ID: str = os.getenv("ZFS_APP_ID", "com.youmai.fan")
CHANNEL_NUM: str = os.getenv("ZFS_CHANNEL_NUM", "600002")
VERSION: str = os.getenv("ZFS_VERSION", "1.2.4")

# ── 本地持久化 ─────────────────────────────────────
CONFIG_FILE: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "device.json")

# ── 设备信息 ────────────────────────────────────────
PHONE_OS: int = 1  # Android
PHONE_BRAND: str = "OPPO_PGAM10_ANDROID_12"  # 默认模拟器品牌
DEVICE_ID: str = os.getenv("ZFS_DEVICE_ID", str(uuid.uuid4()))

# ── 超时与重试 ──────────────────────────────────────
REQUEST_TIMEOUT: int = int(os.getenv("ZFS_REQUEST_TIMEOUT", "15"))
HEALTH_CHECK_INTERVAL: int = int(os.getenv("ZFS_HEALTH_CHECK_INTERVAL", "600"))  # 10 分钟
MAX_RETRIES: int = int(os.getenv("ZFS_MAX_RETRIES", "3"))

# ── 并发 ────────────────────────────────────────────
TOKEN_LOCK_TTL: int = 30  # 注册锁超时秒数
