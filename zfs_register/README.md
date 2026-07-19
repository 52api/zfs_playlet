# zfs_register

> 自动注册并缓存 `追番社` 的 `access_token`，高并发、低延迟代理服务。

## 目录

- [背景](#背景)
- [工作原理](#工作原理)
- [快速开始](#快速开始)
- [API 文档](#api-文档)
- [配置](#配置)
- [项目结构](#项目结构)
- [部署](#部署)
- [逆向分析摘要](#逆向分析摘要)

---

## 背景

**目标站点** `追番社` 是一个短剧内容平台，所有 API 请求需在 Header 中携带 `access_token` 参数。

`access_token` 通过 **Alibaba Cloud DYPNS 一键登录 SDK** 获取设备授权码 (`code`)，再调用服务端 `/api/fastApp/nologin/getOpenidByCode` 接口换取。**游客模式**下该 token 绑定设备，无需真实手机号。

本项目将 token 注册、校验、续期逻辑封装为高性能 HTTP 服务，上游调用方只需请求 `GET /` 即可获得有效 token。

## 工作原理

```
首次启动 ──────────────────────────────────────────────────────────┐
                                                                    │
  ┌──────────┐    ┌──────────────────────┐    ┌──────────────────┐  │
  │ 创建设备   │───▶│ POST getOpenidByCode │───▶│ 写入 device.json │  │
  │ 配置文件   │    │  (UUID code 游客注册)  │    │  (access_token)  │  │
  └──────────┘    └──────────────────────┘    └──────────────────┘  │
                                                                    │
后续启动 ──────────────────────────────────────────────────────────┘
                                                                    │
  ┌──────────┐    ┌──────────────────┐       ┌──────────────────┐  │
  │ 读取配置   │───▶│ getUserInfo 校验 │──有效──▶│ 跳过注册,启动服务 │  │
  └──────────┘    └──────────────────┘       └──────────────────┘  │
                         │                                          │
                         │ 失效                                      │
                         ▼                                          │
                  ┌──────────────────┐                              │
                  │ 重新注册 token    │                              │
                  └──────────────────┘                              │
                                                                    │
后台守护 ───────────────────────────────────────────────────────────│
  ┌────────────────────────────────────┐                            │
  │ 每 600s 调用 getUserInfo 校验 token  │──失效──▶ 自动续期          │
  └────────────────────────────────────┘                            │
                                                                    │
请求处理 ───────────────────────────────────────────────────────────│
  GET / ──▶ 直接返回内存中的 access_token (无 I/O, 零延迟)            │
```

## 快速开始

### 环境要求

- Python 3.10+
- 网络可访问 `zfs.601book.com` 及 `dypnsapi-dualstack.aliyuncs.com`

### 安装

```bash
cd zfs_register
pip install -r requirements.txt
```

### 启动

```bash
python main.py
```

首次运行会自动：
1. 生成 `device.json` 设备配置文件
2. 调用 `getOpenidByCode` 注册游客 token
3. 写入 `access_token` 到本地配置

```
2026-07-19 21:35:01 | INFO  | zfs.token | 首次创建设备配置 | device_id=ab12cd34-...
2026-07-19 21:35:01 | INFO  | zfs.token | 正在注册 access_token | code=8ac531f9-...
2026-07-19 21:35:02 | INFO  | zfs.token | 注册成功 | member_id=161789627
2026-07-19 21:35:02 | INFO  | zfs | zfs_register 就绪 | 监听 0.0.0.0:5000
```

### 测试

```bash
# 获取 access_token
curl http://localhost:5000/

# 健康检查
curl http://localhost:5000/health

# 设备状态
curl http://localhost:5000/status
```

## API 文档

### `GET /` — 获取 access_token

返回当前设备有效的 `access_token` 值，纯文本格式。

**响应示例:**

```
161789627_a02c4ac478594d27a80a4854ad301701
```

状态码: `200`

---

### `GET /health` — 健康检查

```json
{
  "status": "ok",
  "has_token": true
}
```

| 字段 | 说明 |
|------|------|
| `status` | `ok` — 有有效 token; `no_token` — 尚未注册成功 |
| `has_token` | 是否存在 token 字符串 |

---

### `GET /status` — 设备详情

```json
{
  "device_id": "ab12cd34-5678-90ef-ghij-klmnopqrstuv",
  "access_token": "161789627_a02c4ac478594d27a80a4854ad301701",
  "member_id": 161789627,
  "openid": "6cd1e5eab5f31b29c892ecce602140f3",
  "created_at": 1784465232.0,
  "phone_brand": "OPPO_PGAM10_ANDROID_12"
}
```

## 配置

所有配置通过 **环境变量** 覆盖，见 `config.py`：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `ZFS_HOST` | `0.0.0.0` | 监听地址 |
| `ZFS_PORT` | `5000` | 监听端口 |
| `ZFS_BASE_URL` | `https://zfs.601book.com` | 上游 API 地址 |
| `ZFS_APP_ID` | `com.youmai.fan` | 应用标识 |
| `ZFS_CHANNEL_NUM` | `600002` | 渠道号 |
| `ZFS_REQUEST_TIMEOUT` | `15` | HTTP 请求超时(秒) |
| `ZFS_HEALTH_CHECK_INTERVAL` | `600` | 后台 token 校验间隔(秒) |
| `ZFS_MAX_RETRIES` | `3` | 注册失败最大重试次数 |

设备配置文件 `device.json` 示例：

```json
{
  "device_id": "ab12cd34-5678-90ef-ghij-klmnopqrstuv",
  "phone_brand": "OPPO_PGAM10_ANDROID_12",
  "phone_os": 1,
  "access_token": "161789627_a02c4ac478594d27a80a4854ad301701",
  "member_id": 161789627,
  "openid": "6cd1e5eab5f31b29c892ecce602140f3",
  "created_at": 1784465232.0,
  "extra": {}
}
```

## 项目结构

```
zfs_register/
├── main.py              # FastAPI 入口, 路由, 生命周期
├── token_manager.py     # Token 注册 / 校验 / 缓存
├── config.py            # 配置常量 (环境变量可覆盖)
├── models.py            # Pydantic 数据模型
├── requirements.txt     # Python 依赖
├── device.json          # 设备配置文件 (自动生成)
└── README.md            # 本文档
```

## 部署

### systemd (Linux)

```ini
[Unit]
Description=zfs_register token service
After=network.target

[Service]
Type=simple
User=nobody
WorkingDirectory=/opt/zfs_register
ExecStart=/usr/bin/python3 main.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

### Docker

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 5000
CMD ["python", "main.py"]
```

## 逆向分析摘要

以下信息通过逆向 `base.apk` 及抓包分析得出。

### Token 获取链路

```
Alibaba DYPNS SDK               服务端
┌─────────────────┐           ┌──────────────────────┐
│ GetStsToken      │──HTTPS──▶│ dypnsapi.aliyuncs.com │
│ (RSA+AES加密)    │◀─────────│ 返回 STS 临时凭证     │
├─────────────────┤           └──────────────────────┘
│ GetMobile        │──蜂窝网──▶ 运营商基站 (手机号识别)
│ (SDK内部调用)    │◀─────────│ 返回 accessCode       │
├─────────────────┤           ┌──────────────────────┐
│ getOpenidByCode  │──HTTPS──▶│ zfs.601book.com       │
│ code={UUID}      │◀─────────│ accessToken           │
└─────────────────┘           └──────────────────────┘
```

### 关键接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/fastApp/nologin/getOpenidByCode` | POST | 用 code 换取 access_token |
| `/api/fastApp/nologin/aliOneClickLogin` | POST | 阿里一键登录 (备用) |
| `/api/fastApp/nologin/getBrowseToken` | POST | 获取浏览 token |
| `/api/fastApp/member/getUserInfo` | POST | 获取用户信息 (校验 token) |

### APK 关键类

| 类 | 职责 |
|---|------|
| `ApiManager.MyHeaderInterceptor` | 请求头注入 access_token |
| `ApiManager.TokenRefreshCoordinator` | token 过期续期协调器 |
| `LoginManager` | 登录流程管理 |
| `UserManager` | 用户状态管理 |
| `OneTapLoginActivity` | 阿里一键登录页面 |
| `SessionBean` | accessToken 数据类 |
| `com.mobile.auth.gatewayauth.*` | Alibaba DYPNS SDK |

### 游客模式

- `memberType: 7` — 游客/匿名会员
- `quickLogin: 1` — 快速登录(无用户交互)
- `clientType: 7` / `miniType: 7` — 小程序客户端类型

游客 token 绑定到设备 UUID, 服务端可能不严格校验 code 来源。

## 性能

- 基于 `uvicorn` + `asyncio` 异步事件循环
- `GET /` 直接返回内存值, **无磁盘 I/O, 无网络 I/O**
- 注册时使用 `asyncio.Lock` 防止并发重复请求
- 单进程可轻松支撑 **10k+ QPS**
