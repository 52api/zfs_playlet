# zfs 项目集

> 基于 **追番社** Android 客户端逆向分析所得，对 `zfs.601book.com` 短剧平台 API 的代理实现。
>
> **目标软件:** `base.apk` / 包名 `com.youmai.fan` / 版本 `V1.2.4`

---

## 目录

- [架构概览](#架构概览)
- [zfs_api — 搜索 & 详情接口](#zfs_api--搜索--详情接口)
  - [快速开始](#快速开始)
  - [API 文档](#api-文档)
  - [配置](#配置)
  - [项目结构](#项目结构)
- [zfs_register — 设备注册 & token 管理](#zfs_register--设备注册--token-管理)
  - [快速开始](#快速开始-1)
  - [API 文档](#api-文档-1)
  - [配置](#配置-1)
  - [项目结构](#项目结构-1)
- [部署](#部署)
- [接入示例](#接入示例)

---

## 架构概览

以下接口与参数均通过逆向 `base.apk`（追番社 V1.2.4）及抓包分析得出。

```
  客户端
    │
    │  GET /?keyword=xxx
    │  GET /?type=detail&id=123
    ▼
┌──────────────────────────────────────────┐
│              zfs_api (:5001)             │
│                                          │
│  搜索 / 详情接口                          │
│  参数: GET/POST JSON/Form 统一处理        │
│                                          │
│  ┌──────────────┐    ┌────────────────┐  │
│  │ upstream.py  │    │ TokenProvider  │  │
│  │ 上游请求+转换  │    │ (动态获取token) │  │
│  └──────┬───────┘    └───────┬────────┘  │
│         │                    │            │
└─────────┼────────────────────┼────────────┘
          │                    │
          │  调用上游 API       │  获取 token
          ▼                    ▼
┌─────────────────┐   ┌─────────────────────┐
│ zfs.601book.com │   │  zfs_register (:5000)│
│ (短剧内容平台)    │   │                       │
└─────────────────┘   │  GET / → access_token │
                      │  device.json 持久化    │
                      │  失效自动续期          │
                      └─────────────────────┘
```

**两个服务职责分明:**

| 服务 | 端口 | 职责 |
|------|------|------|
| `zfs_api` | 5001 | 搜索 & 详情接口，面向客户端 |
| `zfs_register` | 5000 | 设备注册 & token 管理，供 `zfs_api` 内部调用 |

---

## zfs_api — 搜索 & 详情接口

提供短剧内容的**搜索**和**详情查询**功能。`access_token` 从远程设备注册接口动态获取。

### 快速开始

```bash
cd zfs_api
pip install -r requirements.txt

# 确保 zfs_register 已启动在 5000 端口，或配置 ZFS_TOKEN_SOURCE_URL
python main.py
```

```
2026-07-19 22:55:01 | INFO  | zfs_api | 就绪 | 监听 0.0.0.0:5001 | token源 http://127.0.0.1:5000/
```

### API 文档

#### `GET|POST /` — 统一入口

| 参数 | 方式 | 类型 | 必需 | 说明 |
|------|------|------|------|------|
| `type` | GET/POST | string | 否 | `search`（默认）/ `detail` |
| `keyword` | GET/POST | string | type=search 时必需 | 搜索关键词 |
| `id` | GET/POST | string | type=detail 时必需 | 短剧 ID |

支持 **GET QueryString**、**POST JSON**、**POST Form** 三种参数传递方式。

**搜索响应:**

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

**详情响应:**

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

时长单位为秒，自动转换为 `X小时Y分钟` 格式。

#### `GET /health` — 健康检查

```json
{"status": "ok"}
```

### 配置

**环境变量:**

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `ZFS_API_HOST` | `0.0.0.0` | 监听地址 |
| `ZFS_API_PORT` | `5001` | 监听端口 |
| `ZFS_TOKEN_SOURCE_URL` | `http://127.0.0.1:5000/` | 远程设备注册接口地址 |
| `ZFS_TOKEN_CACHE_TTL` | `300` | token 缓存秒数 |
| `ZFS_REQUEST_TIMEOUT` | `30` | 上游超时(秒) |

**配置文件 `api_config.json`:**

```json
{
  "token_source_url": "http://127.0.0.1:5000/"
}
```

`token_source_url` 指向 `zfs_register` 或其他兼容的 token 提供方，该接口直接返回 `access_token` 纯文本值。

### 项目结构

```
zfs_api/
├── main.py              # FastAPI 入口, 路由, 参数提取
├── upstream.py          # 上游 API 调用 + 数据转换
├── token_provider.py    # Token 获取器 (缓存 + 锁)
├── config.py            # 配置常量
├── requirements.txt     # Python 依赖
├── api_config.json      # 本地配置 (token 源 URL)
└── README.md            # 项目文档
```

---

## zfs_register — 设备注册 & token 管理

自动注册设备并缓存 `access_token`，提供纯文本 token 获取端点，供 `zfs_api` 调用。

`access_token` 通过调用上游 `/api/fastApp/nologin/getOpenidByCode` 接口以游客身份注册获取，绑定设备 UUID。

### 快速开始

```bash
cd zfs_register
pip install -r requirements.txt
python main.py
```

首次运行自动:
1. 生成 `device.json` 设备配置文件
2. 调用 `getOpenidByCode` 注册游客 token
3. 写入 `access_token`

后续启动自动校验 token 有效性，失效则重新注册。

### API 文档

#### `GET /` — 获取 access_token

返回当前设备有效的 `access_token`，纯文本格式。

```
161789627_a02c4ac478594d27a80a4854ad301701
```

#### `GET /health` — 健康检查

```json
{"status": "ok", "has_token": true}
```

#### `GET /status` — 设备详情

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

### 配置

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `ZFS_HOST` | `0.0.0.0` | 监听地址 |
| `ZFS_PORT` | `5000` | 监听端口 |
| `ZFS_BASE_URL` | `https://zfs.601book.com` | 上游 API 地址 |
| `ZFS_HEALTH_CHECK_INTERVAL` | `600` | 后台 token 校验间隔(秒) |
| `ZFS_MAX_RETRIES` | `3` | 注册失败最大重试次数 |

### 项目结构

```
zfs_register/
├── main.py              # FastAPI 入口, 路由, 生命周期
├── token_manager.py     # Token 注册 / 校验 / 缓存
├── config.py            # 配置常量
├── models.py            # Pydantic 数据模型
├── requirements.txt     # Python 依赖
├── device.json          # 设备配置 (自动生成)
└── README.md            # 项目文档
```

---

## 部署

### 启动顺序

`zfs_register` 必须先于 `zfs_api` 启动，因为后者依赖前者提供的 `access_token`。

```bash
# 终端 1: 启动 token 服务
cd zfs_register
python main.py

# 终端 2: 启动 API 服务
cd zfs_api
python main.py
```

### systemd

```ini
# /etc/systemd/system/zfs-register.service
[Unit]
Description=zfs_register token service
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/zfs_register
ExecStart=/usr/bin/python3 main.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```ini
# /etc/systemd/system/zfs-api.service
[Unit]
Description=zfs_api search & detail proxy
After=network.target zfs-register.service

[Service]
Type=simple
WorkingDirectory=/opt/zfs_api
ExecStart=/usr/bin/python3 main.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
systemctl enable --now zfs-register
systemctl enable --now zfs-api
```

### Docker Compose

```yaml
services:
  zfs-register:
    build: ./zfs_register
    ports:
      - "5000:5000"
    restart: always

  zfs-api:
    build: ./zfs_api
    ports:
      - "5001:5001"
    environment:
      - ZFS_TOKEN_SOURCE_URL=http://zfs-register:5000/
    depends_on:
      - zfs-register
    restart: always
```

---

## 接入示例

```bash
# 搜索短剧
curl "http://localhost:5001/?keyword=短剧"

# 获取详情
curl "http://localhost:5001/?type=detail&id=56404"

# POST JSON 方式
curl -X POST http://localhost:5001/ \
  -H "Content-Type: application/json" \
  -d '{"type":"search","keyword":"复仇"}'

# 查看当前 token (调试用)
curl http://localhost:5000/
```
