# 前端 × Python 后端 联调说明

## 架构概述

```
前端（zhiyuan_app.html）
    │  fetch(API_BASE + "/api/...")
    ▼
Python FastAPI 后端（backend/main.py）
    ├── GET  /api/provinces
    ├── GET  /api/province/{id}/exam-config
    ├── POST /api/plan/generate   ← 当前返回 mock 数据
    ├── GET  /api/schools
    ├── GET  /api/school/{id}/admission-history
    └── GET  /api/user/profile
```

- 前端不再依赖 `test_data.js`（已删除 script 引用）
- 后端同时托管前端静态文件，`API_BASE = ''`（同源，无 CORS 问题）
- 前端在 `loadData()` 中并行请求三个接口，拿到数据后才调用 `renderApp()` 渲染页面

---

## 启动步骤

### 1. 启动后端（终端 A）

```bash
cd D:\Project\zhiyuan\backend
D:\Project\zhiyuan\backend\venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

看到以下日志说明启动成功：

```
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
INFO:     Application startup complete.
```

### 2. 打开前端（浏览器）

访问：`http://localhost:8000/ui/zhiyuan_app.html`

---

## 接口说明（当前阶段）

| 接口 | 方法 | 说明 | 数据来源 |
|------|------|------|----------|
| `/api/provinces` | GET | 省份列表 | `main.py` 中 `PROVINCES` 常量 |
| `/api/province/{id}/exam-config` | GET | 省份高考模式 | `PROVINCE_EXAM_CONFIG` 常量 |
| `/api/plan/generate` | POST | 志愿方案生成 | `MOCK_PLAN`（mock） |
| `/api/schools` | GET | 院校列表 | `SCHOOLS` 常量 |
| `/api/school/{id}/admission-history` | GET | 院校录取历史 | `ADMISSION_HISTORY` 常量 |
| `/api/user/profile` | GET | 用户信息 | `MOCK_PROFILE` 常量 |

> **下一步**：把这些常量换成数据库查询，即可接入真实数据。

---

## 前端改动对照

| 原实现 | 现实现 |
|--------|--------|
| `test_data.js` 设置 `window.APP_TEST_DATA` | 删除，改为 fetch 后端接口 |
| `loadData()` 同步合并 `APP_TEST_DATA` | `async loadData()` 并行 fetch 三个接口 |
| `startGenerating()` 直接用 mock 数据 | POST `/api/plan/generate`，拿到数据后渲染 S06 |
| `onProvinceChange()` 只改显示 | fetch `/api/province/{id}/exam-config` 更新配置 |

---

## 快速验证

```bash
# 后端根路径
curl http://localhost:8000/

# 省份列表
curl http://localhost:8000/api/provinces

# 志愿方案生成（mock）
curl -X POST http://localhost:8000/api/plan/generate \
  -H "Content-Type: application/json" \
  -d "{\"province\":\"41\",\"score\":548,\"rank\":5200}"
```
