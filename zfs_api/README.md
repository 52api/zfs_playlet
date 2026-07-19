# zfs_api

> 追番社 短剧搜索 & 详情代理服务，高并发低延迟。

## 目录

- [概述](#概述)
- [核心设计](#核心设计)
- [快速开始](#快速开始)
- [API 文档](#api-文档)
- [配置](#配置)
- [项目结构](#项目结构)
- [Token 获取流程](#token-获取流程)
- [性能](#性能)
- [部署](#部署)

---

## 概述

`zfs_api` 提供 `追番社` 短剧内容的搜索和详情查询功能。

`access_token` 从远程设备注册接口动态获取，支持内存缓存。

## 核心设计

```
┌─────────────────────────────────────────────────────────────┐
│                        zfs_api (:5001)                       │
│                                                              │
│  GET/POST /?type=search&keyword=xxx                          │
│  GET/POST /?type=detail&id=123                               │
│           │                                                   │
│           ▼                                                   │
│  ┌─────────────────┐      ┌──────────────────────────┐      │
│  │ TokenProvider    │◀────│ 本地配置 api_config.json  │      │
│  │ (内存缓存 300s)  │      │ {                         │      │
│  └────────┬────────┘      │   "token_source_url":     │      │
│           │               │     "http://127.0.0.1:5000/"│     │
│           ▼               │ }                         │      │
│  ┌─────────────────┐      └──────────────────────────┘      │
│  │ upstream.py      │                                        │
│  │ 数据转换          │                                        │
│  └────────┬────────┘                                        │
│           │                                                   │
│           ▼                                                   │
│  JSON response (ensure_ascii=False)                           │
└─────────────────────────────────────────────────────────────┘
```

## 快速开始

### 环境要求

- Python 3.10+
- 远程设备注册接口已就绪（提供 `access_token` 获取端点）

### 安装

```bash
cd zfs_api
pip install -r requirements.txt
```

### 配置 token 源

编辑 `api_config.json`，或设置环境变量：

```bash
export ZFS_TOKEN_SOURCE_URL=http://127.0.0.1:5000/
```

默认值: `http://127.0.0.1:5000/`

### 启动

```bash
python main.py
```

```
2026-07-19 22:55:01 | INFO  | zfs_api | 就绪 | 监听 0.0.0.0:5001 | token源 http://127.0.0.1:5000/
```

### 测试

```bash
# 搜索 (GET)
curl "http://localhost:5001/?keyword=狂女重生"

# 搜索 (POST JSON)
curl -X POST http://localhost:5001/ \
  -H 'Content-Type: application/json' \
  -d '{"type":"search","keyword":"狂女重生"}'

# 搜索 (POST 表单)
curl -X POST http://localhost:5001/ \
  -d 'type=search&keyword=狂女重生'

# 详情 (GET)
curl "http://localhost:5001/?type=detail&id=56404"

# 健康检查
curl http://localhost:5001/health
```

---

## API 文档

### `GET|POST /` — 统一入口

**参数：**

| 参数 | 方式 | 类型 | 必需 | 说明 |
|------|------|------|------|------|
| `type` | GET/POST | string | 否 | `search`（默认）/ `detail` |
| `keyword` | GET/POST | string | type=search 时必需 | 搜索关键词 |
| `id` | GET/POST | string | type=detail 时必需 | 短剧 ID |

参数支持三种传递方式：
- **GET QueryString**: `?type=search&keyword=xxx`
- **POST JSON**: `{"type":"search","keyword":"xxx"}`
- **POST Form**: `type=search&keyword=xxx`

**搜索响应示例:**

```json
{
  "lists": [
    {
      "id": 56087,
      "name": "狂女重生 女将军变宠妃 第一季",
      "cover": "https://fastup-cdn-prod.601book.com/0/2026-07/image/1783587944974733147.jpg?...",
      "desc": "沙场女将慕容秋雨倾尽心血辅佐黎墨登帝位...",
      "tags": [
        {"id": 105, "tagName": "复仇", "fontColor": "000000", "backColor": "E0E0E0"},
        {"id": 504, "tagName": "大女主", "fontColor": "000000", "backColor": "E0E0E0"}
      ],
      "appRecordNumber": "京网文（2026）439 号",
      "hotValue": 452773,
      "collectCount": 10001,
      "seriesNumAll": 90,
      "seriesNumUpdate": 90
    }
  ]
}
```

**详情响应示例:**

```json
{
  "id": 56404,
  "name": "短剧名称",
  "cover": "https://fastup-cdn-prod.601book.com/...",
  "desc": "短剧简介...",
  "tags": [],
  "releaseDate": "2026-07-14",
  "series": [
    {
      "id": 12345,
      "index": 1,
      "duration": "2小时15分钟",
      "url": "https://..."
    }
  ]
}
```

**时长转换规则:**

| 秒数 | 输出 |
|------|------|
| 60 | `1分钟` |
| 3600 | `1小时0分钟` |
| 8100 | `2小时15分钟` |

---

### `GET /health` — 健康检查

```json
{"status": "ok"}
```

---

## 配置

### 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `ZFS_API_HOST` | `0.0.0.0` | 监听地址 |
| `ZFS_API_PORT` | `5001` | 监听端口 |
| `ZFS_BASE_URL` | `https://zfs.601book.com` | 上游 API 地址 |
| `ZFS_TOKEN_SOURCE_URL` | `http://127.0.0.1:5000/` | 远程设备注册接口地址 |
| `ZFS_TOKEN_CACHE_TTL` | `300` | token 内存缓存秒数 |
| `ZFS_REQUEST_TIMEOUT` | `30` | 上游请求超时(秒) |
| `ZFS_APP_ID` | `com.youmai.fan` | 应用标识 |
| `ZFS_CHANNEL_NUM` | `600002` | 渠道号 |

### 本地配置文件 `api_config.json`

```json
{
  "token_source_url": "http://127.0.0.1:5000/"
}
```

`token_source_url` 指向远程设备注册接口，该接口直接返回 `access_token` 纯文本值。

---

## 项目结构

```
zfs_api/
├── main.py              # FastAPI 入口, 路由, 生命周期, 参数提取
├── upstream.py          # 上游 API 调用 + 数据转换
├── token_provider.py    # Token 获取器 (缓存 + 锁)
├── config.py            # 配置常量 (环境变量可覆盖)
├── requirements.txt     # Python 依赖
├── api_config.json      # 本地配置文件 (token 源 URL)
└── README.md            # 本文档
```

---

## Token 获取流程

`access_token` 从 `api_config.json` 中配置的远程设备注册接口动态获取。

```
请求到达
  │
  ▼
TokenProvider.get()
  │
  ├─ 缓存未过期 (TTL 300s) ──▶ 直接返回内存中的 token
  │
  └─ 缓存过期
       │
       ▼
     asyncio.Lock (防并发)
       │
       ▼
     aiohttp GET → TOKEN_SOURCE_URL
       │
       ├─ 200 + 非空 body ──▶ 更新缓存, 返回 token
       │
       └─ 失败
            ├─ 有旧缓存 ──▶ 降级使用旧 token
            └─ 无缓存   ──▶ 抛出 RuntimeError
```

---

## 性能

| 指标 | 说明 |
|------|------|
| 框架 | FastAPI (uvicorn + asyncio) |
| token 获取 | 内存缓存 300s, `asyncio.Lock` 防雪崩 |
| 参数解析 | GET query / POST JSON / POST Form 统一处理 |
| JSON 编码 | `ensure_ascii=False`, 不转义 Unicode |
| 并发能力 | 单进程轻松支撑 **5k+ QPS**（取决于上游延迟） |

## 部署

### systemd

```ini
[Unit]
Description=zfs_api drama search & detail proxy
After=network.target

[Service]
Type=simple
User=nobody
WorkingDirectory=/opt/zfs_api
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
EXPOSE 5001
CMD ["python", "main.py"]
```

```bash
docker build -t zfs_api .
docker run -d -p 5001:5001 \
  -e ZFS_TOKEN_SOURCE_URL=http://zfs-register:5000/ \
  --name zfs_api zfs_api
```
