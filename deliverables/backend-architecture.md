# 智愿 App — 后端架构设计文档

> **版本**: v1.0 | **日期**: 2026-06 | **架构师**: Backend Architect
>
> 本文档覆盖「智愿」AI 志愿填报助手的完整后端架构设计，包含高层架构、数据库设计、核心服务详解、高峰流量应对方案、安全设计与可观测性体系。

---

## 目录

1. [技术栈选型总览](#1-技术栈选型总览)
2. [高层架构图](#2-高层架构图)
3. [服务划分说明](#3-服务划分说明)
4. [数据库设计 — 核心表结构](#4-数据库设计--核心表结构)
5. [AI 方案生成服务](#5-ai-方案生成服务)
6. [院校搜索服务](#6-院校搜索服务)
7. [缓存架构](#7-缓存架构)
8. [6-7 月高峰流量应对方案](#8-6-7-月高峰流量应对方案)
9. [安全设计](#9-安全设计)
10. [可观测性方案](#10-可观测性方案)
11. [关键接口设计](#11-关键接口设计)
12. [技术选型对比表](#12-技术选型对比表)
13. [部署架构与资源估算](#13-部署架构与资源估算)

---

## 1. 技术栈选型总览

| 层级 | 技术选型 | 选型理由 |
|------|---------|---------|
| **后端语言** | Go (Golang) | 原生协程模型、极低内存占用、编译型语言性能稳定；峰值并发下表现优于 Node.js/Python；国内大厂（字节/腾讯/百度）均已验证 |
| **API 框架** | Gin / Hertz | Hertz 为字节跳动出品，专为高并发设计；Gin 社区更成熟，二选一均可 |
| **API Gateway** | Kong / APISIX | APISIX 国内社区活跃，原生支持 Nacos 服务发现，推荐在腾讯云/阿里云上使用 |
| **主数据库** | PostgreSQL 15+ | 主从复制成熟、JSONB 支持、全文索引、分区表支持时序数据 |
| **缓存** | Redis 7 Cluster | 高可用集群模式，支持 Stream（消息队列降级使用） |
| **搜索引擎** | Elasticsearch 8 | 1400+ 院校的全文搜索、多维度聚合筛选 |
| **消息队列** | RocketMQ 5 (阿里云) | 国内云原生，延迟低、支持延迟消息、运维成本低于 Kafka |
| **容器编排** | Kubernetes (TKE/ACK) | 腾讯云 TKE 或阿里云 ACK，托管 Control Plane，降低运维压力 |
| **服务注册** | Nacos | 国内主流，支持动态配置推送，K8s 和 VM 混合场景均适用 |
| **链路追踪** | OpenTelemetry + Jaeger | 厂商无关标准，兼容腾讯云 APM / 阿里云 ARMS |
| **监控告警** | Prometheus + Grafana + AlertManager | 黄金组合，配合 K8s HPA 实现自动扩缩容 |
| **CDN** | 腾讯云 CDN / 阿里云 CDN | 静态配置、院校基础数据 CDN 化 |
| **对象存储** | COS / OSS | 院校 Logo、用户头像、方案 PDF 导出 |

---

## 2. 高层架构图

```
┌─────────────────────────────────────────────────────────────────────┐
│                           客户端层                                    │
│              iOS App / Android App / H5 (微信小程序)                  │
└─────────────────────────┬───────────────────────────────────────────┘
                          │ HTTPS
┌─────────────────────────▼───────────────────────────────────────────┐
│                    CDN + WAF 层                                       │
│   腾讯云 CDN（静态资源缓存）+ WAF（DDoS/CC 防护）+ DDoS 高防 IP       │
└─────────────────────────┬───────────────────────────────────────────┘
                          │
┌─────────────────────────▼───────────────────────────────────────────┐
│                    API Gateway 层 (APISIX)                           │
│   路由分发 · JWT 鉴权 · 接口限流 · 熔断降级 · 请求日志 · 链路注入     │
│   两个实例跨可用区部署，前置 CLB（四层负载均衡）                        │
└──┬──────────────┬──────────────┬────────────────┬───────────────────┘
   │              │              │                │
   ▼              ▼              ▼                ▼
┌──────┐    ┌──────────┐  ┌──────────┐    ┌──────────────┐
│ 用户  │    │ 配置     │  │ AI方案   │    │  院校数据     │
│ 服务  │    │ 服务     │  │ 服务     │    │  服务         │
│(User) │    │(Config)  │  │(Plan)    │    │  (School)     │
│ x3   │    │  x2      │  │  x4      │    │   x4          │
└──┬───┘    └────┬─────┘  └────┬─────┘    └──────┬───────┘
   │             │             │                  │
   │        ┌────▼──┐    ┌─────▼──────┐          │
   │        │ Nacos  │    │ RocketMQ   │          │
   │        │ Config │    │ Topic:plan │          │
   │        └───────┘    │  _generate │          │
   │                     └─────┬──────┘          │
   │                           │                  │
   │                    ┌──────▼──────┐           │
   │                    │ Plan Worker  │           │
   │                    │ (消费者 x8)  │           │
   │                    │  LLM 调用    │           │
   │                    │  SSE 推送    │           │
   │                    └──────┬──────┘           │
   │                           │                  │
┌──▼───────────────────────────▼──────────────────▼────────────────┐
│                         数据层                                     │
│  ┌──────────────┐  ┌────────────┐  ┌────────────┐  ┌──────────┐  │
│  │ PostgreSQL   │  │  Redis 7   │  │Elasticsrch │  │  COS/OSS │  │
│  │ 1主 + 2从    │  │  Cluster   │  │  3节点     │  │ 静态资源  │  │
│  │ 跨 AZ 部署   │  │  跨AZ      │  │  跨AZ      │  │          │  │
│  └──────────────┘  └────────────┘  └────────────┘  └──────────┘  │
└───────────────────────────────────────────────────────────────────┘
```

**架构模式选型：模块化单体 → 微服务**

推荐采用**「模块化单体起步，逐步拆分」**策略：
- **起步阶段**：4 个服务（User / Config / Plan / School）按代码模块隔离，共享同一部署单元，降低初期运维复杂度
- **6-7 月高峰前**：将 Plan Service 独立部署（AI 生成是唯一的可变瓶颈），其余 3 个服务仍可合并
- **长期**：根据团队规模和业务复杂度决定是否完全拆分为独立微服务

> **不推荐一步到位的完整微服务**：对于创业阶段的志愿填报 App，过早拆分会带来大量分布式事务、跨服务调用复杂度，在没有大团队的情况下反而降低可靠性。

---

## 3. 服务划分说明

### 3.1 User Service（用户服务）
**职责**：注册/登录、JWT 签发、用户 Profile 管理、家庭共享关系
```
接口：
  POST /api/auth/register     — 手机号+验证码注册
  POST /api/auth/login        — 登录，返回 access_token + refresh_token
  POST /api/auth/refresh      — 刷新 Token
  POST /api/auth/logout       — 登出（Token 加入黑名单）
  GET  /api/user/profile      — 获取个人信息
  PUT  /api/user/profile      — 更新考生信息（省份/分数/排名）
  POST /api/user/share-invite — 创建家庭共享邀请链接
  POST /api/user/share-join   — 加入家庭共享
```
**存储**：PostgreSQL（用户主表）+ Redis（Session / Token 黑名单）

### 3.2 Config Service（省份/配置服务）
**职责**：省份列表、高考模式配置、选科规则（几乎是只读静态数据）
```
接口：
  GET /api/provinces                        — 省份列表（CDN 缓存，TTL=1天）
  GET /api/province/{id}/exam-config        — 省份高考模式（全国卷/自主命题等）
  GET /api/subjects                         — 选科列表（含各省选科规则）
  POST /admin/config/refresh                — 手动刷新配置缓存（管理员）
```
**存储**：PostgreSQL（数据源）+ Redis（永久缓存）+ CDN（边缘缓存）

**关键设计**：所有配置数据在服务启动时全量加载到 Redis，CDN 层设置 `Cache-Control: max-age=86400`，省份列表 P99 < 5ms（纯缓存命中）

### 3.3 Plan Service（AI 方案服务）— 最核心
**职责**：接收用户志愿参数、入队、异步生成方案、SSE 推送进度、方案 CRUD
```
接口：
  POST /api/plan/generate                   — 提交生成请求，返回 task_id
  GET  /api/plan/stream/{task_id}           — SSE 订阅，接收进度推送
  GET  /api/plan/{id}                       — 获取方案详情
  GET  /api/plan/list                       — 我的方案列表
  POST /api/plan/{id}/swap                  — 换一个推荐院校
  DELETE /api/plan/{planId}/school/{id}     — 删除某条志愿
  POST /api/plan/{id}/share                 — 生成分享链接
  GET  /api/plan/shared/{token}             — 通过分享链接查看（只读）
```
**存储**：PostgreSQL（方案持久化）+ Redis Stream（任务队列）+ RocketMQ（异步消费）

### 3.4 School Service（院校数据服务）
**职责**：1400+ 院校查询、全文搜索、历年录取数据
```
接口：
  GET /api/schools                          — 搜索 + 多条件筛选
  GET /api/school/{id}                      — 院校详情
  GET /api/school/{id}/admission-history    — 历年录取线（按省份/年份）
  GET /api/school/{id}/majors               — 院校专业目录
  POST /admin/schools/sync                  — 触发院校数据年度更新（管理员）
```
**存储**：Elasticsearch（搜索）+ PostgreSQL（权威数据源）+ Redis（热门院校缓存）

---

## 4. 数据库设计 — 核心表结构

### 4.1 用户相关

```sql
-- ================================================================
-- 用户主表（高考分数/排名字段加密存储）
-- ================================================================
CREATE TABLE users (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    phone         VARCHAR(20)  UNIQUE NOT NULL,            -- 手机号（脱敏显示）
    phone_hash    VARCHAR(64)  UNIQUE NOT NULL,            -- SHA-256 哈希，用于快速查询
    nickname      VARCHAR(50),
    avatar_key    VARCHAR(255),                            -- OSS Key，非完整 URL
    province_code VARCHAR(20)  REFERENCES provinces(code), -- 所在省份
    exam_year     SMALLINT,                               -- 高考年份
    total_score   SMALLINT,                               -- 高考总分（AES 加密后存 VARCHAR）
    province_rank INTEGER,                                -- 省排名（AES 加密后存 VARCHAR）
    -- 注意：total_score 和 province_rank 实际类型为 VARCHAR(32)，此处简化表示
    subjects      VARCHAR(50)[], -- 选科组合，如 ['物理','化学','生物']
    exam_mode     VARCHAR(20),   -- 'gaokao_1' | 'gaokao_3+3' | 'gaokao_3+1+2' 等
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    deleted_at    TIMESTAMPTZ
);

CREATE UNIQUE INDEX idx_users_phone_hash ON users(phone_hash) WHERE deleted_at IS NULL;
CREATE INDEX idx_users_province_year ON users(province_code, exam_year) WHERE deleted_at IS NULL;

-- ================================================================
-- 家庭共享关系表
-- ================================================================
CREATE TABLE family_shares (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id      UUID NOT NULL REFERENCES users(id),    -- 方案所有者（学生）
    member_id     UUID NOT NULL REFERENCES users(id),    -- 共享成员（家长）
    role          VARCHAR(20) DEFAULT 'viewer',           -- 'viewer' 只读
    invite_token  VARCHAR(64) UNIQUE,                    -- 邀请链接 Token
    token_expires TIMESTAMPTZ,                           -- Token 有效期（24小时）
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_family_shares_owner ON family_shares(owner_id);
CREATE INDEX idx_family_shares_member ON family_shares(member_id);
CREATE INDEX idx_family_shares_token ON family_shares(invite_token) WHERE token_expires > now();
```

### 4.2 方案相关

```sql
-- ================================================================
-- 志愿方案主表
-- ================================================================
CREATE TABLE plans (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id),
    name            VARCHAR(100) NOT NULL DEFAULT '我的方案',
    status          VARCHAR(20) NOT NULL DEFAULT 'pending',
    -- status: pending | generating | completed | failed
    province_code   VARCHAR(20) NOT NULL,
    exam_year       SMALLINT NOT NULL,
    score           SMALLINT NOT NULL,    -- 用于方案生成时的参数快照
    province_rank   INTEGER NOT NULL,
    subjects        VARCHAR(50)[] NOT NULL,
    preferences     JSONB NOT NULL,       -- 用户偏好快照（策略/地域/专业等）
    summary         JSONB,                -- { total_rate, counts: {rush,stable,safe} }
    share_token     VARCHAR(64) UNIQUE,
    share_expires   TIMESTAMPTZ,
    task_id         VARCHAR(64),          -- 对应异步任务 ID
    error_msg       TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at      TIMESTAMPTZ
);

CREATE INDEX idx_plans_user_id ON plans(user_id, created_at DESC) WHERE deleted_at IS NULL;
CREATE INDEX idx_plans_task_id ON plans(task_id) WHERE task_id IS NOT NULL;
CREATE INDEX idx_plans_share_token ON plans(share_token) WHERE share_token IS NOT NULL;

-- ================================================================
-- 方案志愿条目表（冲/稳/保每所院校）
-- ================================================================
CREATE TABLE plan_entries (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    plan_id         UUID NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
    school_id       UUID NOT NULL REFERENCES schools(id),
    major_id        UUID REFERENCES majors(id),
    category        VARCHAR(10) NOT NULL, -- 'rush' | 'stable' | 'safe'
    position        SMALLINT NOT NULL,    -- 在本分类中的排序（1-N）
    ai_reason       JSONB,               -- { score_match, major_fit, trend_analysis }
    risk_level      VARCHAR(10),         -- 'low' | 'medium' | 'high'
    est_admit_rate  DECIMAL(5,2),        -- 预估录取率（%）
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_plan_entries_plan_id ON plan_entries(plan_id, category, position);
```

### 4.3 院校相关

```sql
-- ================================================================
-- 省份表
-- ================================================================
CREATE TABLE provinces (
    code         VARCHAR(20) PRIMARY KEY,  -- 'beijing', 'guangdong' 等
    name         VARCHAR(50) NOT NULL,
    exam_mode    VARCHAR(30) NOT NULL,     -- 高考模式
    subjects_config JSONB NOT NULL,        -- 选科规则 JSON
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ================================================================
-- 院校主表（1400+ 条）
-- ================================================================
CREATE TABLE schools (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code            VARCHAR(20) UNIQUE NOT NULL,  -- 教育部院校代码
    name            VARCHAR(100) NOT NULL,
    short_name      VARCHAR(50),
    province_code   VARCHAR(20) REFERENCES provinces(code),
    city            VARCHAR(50),
    category        VARCHAR(20),   -- '综合' | '理工' | '师范' | '医科' 等
    tags            VARCHAR(20)[], -- ['985','211','双一流'] 等
    level           VARCHAR(20),   -- '本科' | '专科'
    logo_key        VARCHAR(255),
    description     TEXT,
    website         VARCHAR(255),
    is_active       BOOLEAN DEFAULT true,
    -- 全文搜索向量（中文分词）
    search_vector   tsvector GENERATED ALWAYS AS (
        to_tsvector('simple', coalesce(name,'') || ' ' || coalesce(short_name,'') || ' ' || coalesce(city,''))
    ) STORED,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 全文搜索索引（PostgreSQL 兜底）
CREATE INDEX idx_schools_search ON schools USING gin(search_vector);
-- 标签筛选（GIN 数组索引）
CREATE INDEX idx_schools_tags ON schools USING gin(tags);
-- 省份/类别筛选
CREATE INDEX idx_schools_province_category ON schools(province_code, category) WHERE is_active = true;
-- 热门查询覆盖索引
CREATE INDEX idx_schools_name ON schools(name varchar_pattern_ops) WHERE is_active = true;

-- ================================================================
-- 历年录取数据表（时序特征，按省份+年份分区）
-- ================================================================
CREATE TABLE admission_history (
    id              UUID DEFAULT gen_random_uuid(),
    school_id       UUID NOT NULL REFERENCES schools(id),
    province_code   VARCHAR(20) NOT NULL,
    year            SMALLINT NOT NULL,
    batch           VARCHAR(30),        -- '本科提前批'|'本科一批'|'本科二批'等
    major_group     VARCHAR(100),       -- 专业组名称（新高考模式）
    subject_require VARCHAR(20)[],      -- 该组要求的选科
    min_score       SMALLINT NOT NULL,  -- 最低录取分
    avg_score       SMALLINT,          -- 平均分
    min_rank        INTEGER,           -- 最低位次
    plan_count      SMALLINT,          -- 招生计划人数
    actual_count    SMALLINT,          -- 实际录取人数
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (id, year)             -- 分区键包含在主键中
) PARTITION BY RANGE (year);

-- 按年份分区（每年一个分区，查询指定年份极快）
CREATE TABLE admission_history_2024 PARTITION OF admission_history
    FOR VALUES FROM (2024) TO (2025);
CREATE TABLE admission_history_2023 PARTITION OF admission_history
    FOR VALUES FROM (2023) TO (2024);
CREATE TABLE admission_history_2022 PARTITION OF admission_history
    FOR VALUES FROM (2022) TO (2023);
-- 以此类推...

-- 核心查询索引：根据院校 + 省份 + 年份查询（最高频）
CREATE INDEX idx_adm_school_prov_year ON admission_history(school_id, province_code, year DESC);
-- 分数段范围查询（高频：找某分数段能上的学校）
CREATE INDEX idx_adm_score_range ON admission_history(province_code, year, min_score, min_rank);

-- ================================================================
-- 专业目录表
-- ================================================================
CREATE TABLE majors (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    school_id       UUID NOT NULL REFERENCES schools(id),
    name            VARCHAR(100) NOT NULL,
    category        VARCHAR(50),   -- 一级学科
    sub_category    VARCHAR(50),   -- 二级学科
    degree_type     VARCHAR(20),   -- '学术型' | '专业型'
    duration        SMALLINT,      -- 学制（年）
    subject_require VARCHAR(20)[], -- 选科要求
    is_active       BOOLEAN DEFAULT true,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_majors_school ON majors(school_id) WHERE is_active = true;
CREATE INDEX idx_majors_category ON majors(category, sub_category);
```

### 4.4 读写分离方案

```
写操作（INSERT/UPDATE）→ PostgreSQL Primary
读操作（SELECT）       → PostgreSQL Replica × 2

连接池配置（PgBouncer）：
  平时：Primary pool_size=50, Replica pool_size=200
  高峰：Primary pool_size=100, Replica pool_size=500

路由规则：
  - /api/plan/generate 写入      → Primary
  - /api/plan/{id} 读取          → Replica（允许 < 500ms 复制延迟）
  - /api/schools 全量查询         → Replica
  - /api/user/profile 更新       → Primary
  - /api/user/profile 查询       → Redis（缓存命中率 >99%，不走 DB）
```

---

## 5. AI 方案生成服务

### 5.1 异步生成全流程

```
前端                     Plan Service            RocketMQ              Plan Worker             LLM/规则引擎
 │                           │                      │                       │                      │
 ├─POST /api/plan/generate──►│                      │                       │                      │
 │                           ├─写入 plans(pending)  │                       │                      │
 │                           ├─发布消息────────────►│                       │                      │
 │◄──{task_id: "xxx"} ───────┤                      │                       │                      │
 │                           │                      ├─消费消息─────────────►│                      │
 ├─GET /api/plan/stream/xxx──►│                     │                       │                      │
 │◄─SSE stream open──────────┤                      │                       │                      │
 │                           │                      │                       ├─Step1:规则引擎匹配    │
 │◄─event: progress {step:1}─┤◄──────────────────────────────────────────── │ (分数线初筛)         │
 │                           │                      │                       ├─Step2:调用 LLM ─────►│
 │◄─event: progress {step:2}─┤◄──────────────────────────────────────────── │                     │
 │                           │                      │                       │◄─AI 推荐理由─────────┤
 │◄─event: progress {step:3}─┤◄──────────────────────────────────────────── │ Step3:组装方案       │
 │                           │                      │                       ├─写入 plan_entries     │
 │◄─event: completed {plan}──┤◄──────────────────────────────────────────── │ 更新 plans(done)     │
 │                           │                      │                       │                      │
```

### 5.2 Rule Engine + LLM 混合策略（降本降延迟）

```
Phase 1 — 规则引擎（纯计算，< 500ms）：
  输入：省份 + 分数 + 排名 + 选科 + 偏好
  逻辑：
    1. 从 admission_history 查近 3 年录取线
    2. 基于位次法（优于分数法）计算「冲/稳/保」分界线
    3. 初筛出符合条件的院校候选池（冲 30 所 + 稳 30 所 + 保 30 所）
    4. 按用户偏好（地域/类型/专业）过滤排序
  输出：90 所候选院校 + 基础录取概率

Phase 2 — LLM（精选 + 理由生成，< 5s）：
  输入：规则引擎输出的候选院校 + 用户偏好上下文
  Prompt 设计：
    - 从 90 所候选中精选最合适的「冲 6-8 + 稳 8-12 + 保 4-6」
    - 为每所院校生成三维推荐理由（分数匹配/专业契合/录取趋势）
    - 输出结构化 JSON（直接对应 plan_entries 字段）
  Token 优化：
    - System Prompt 固定，不含动态数据（降低费用）
    - 院校候选列表只传 code + name + score_gap（不传全量 description）
    - 使用 JSON Schema 约束输出格式，避免重试

Phase 3 — 组装（< 200ms）：
  - 合并规则引擎数据和 LLM 输出
  - 写入 DB，更新任务状态
  - 通过 Redis Pub/Sub 通知 SSE 连接推送 completed 事件
```

### 5.3 方案缓存策略（相似输入复用）

```
缓存 Key 设计：
  plan:cache:{province_code}:{score_bucket}:{subject_hash}:{pref_hash}

  score_bucket: 以 5 分为一档（如 score=623 → bucket=620）
  subject_hash: MD5(['物理','化学','生物'].sort().join(','))
  pref_hash:    MD5(JSON.stringify(preferences)) 取前8位

缓存命中策略：
  1. 生成前先查缓存（TTL=2小时，高峰期降为 30 分钟避免数据陈旧）
  2. 命中则直接返回缓存方案 + 用 LLM 仅替换推荐理由的语气（快速个性化）
  3. 未命中则走完整流程，生成后写入缓存

预期缓存命中率（6-7月高峰）：
  - 同一省份、5分段内的考生偏好高度集中
  - 预计命中率 40-60%，可减少一半的 LLM 调用
```

### 5.4 峰值降级方案

```
Level 0（正常）：完整 Rule + LLM 流程，< 8s
Level 1（队列积压 > 500）：
  - 关闭缓存旁路，强制所有命中缓存的请求直接返回
  - 限制单用户并发生成数为 1（同一用户排队）
  - 前端显示"当前用户较多，预计等待 X 分钟"

Level 2（队列积压 > 2000）：
  - LLM 调用超时从 8s 降为 4s
  - 超时则使用纯规则引擎结果 + 模板化推荐理由（非 AI 生成）
  - 推荐理由标注"规则推荐"而非"AI 分析"

Level 3（LLM 服务不可用）：
  - 完全 fallback 到规则引擎
  - 推荐理由使用预设模板（按分段/地域/类型组合）
  - 方案仍可正常生成，只是推荐理由质量下降

Level 4（极端情况，DB 只读）：
  - 关闭方案生成功能，显示"系统维护中，请稍后重试"
  - 院校查询功能保持正常（ES + Redis 不受影响）
```

---

## 6. 院校搜索服务

### 6.1 Elasticsearch 索引设计

```json
PUT /schools
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "analysis": {
      "analyzer": {
        "cn_analyzer": {
          "type": "custom",
          "tokenizer": "ik_max_word",
          "filter": ["lowercase", "cn_stop"]
        },
        "cn_search_analyzer": {
          "type": "custom",
          "tokenizer": "ik_smart",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "id":           { "type": "keyword" },
      "code":         { "type": "keyword" },
      "name": {
        "type": "text",
        "analyzer": "cn_analyzer",
        "search_analyzer": "cn_search_analyzer",
        "fields": {
          "keyword": { "type": "keyword" },
          "suggest": { "type": "completion" }
        }
      },
      "short_name":   { "type": "text", "analyzer": "cn_analyzer" },
      "province_code":{ "type": "keyword" },
      "city":         { "type": "keyword" },
      "category":     { "type": "keyword" },
      "tags":         { "type": "keyword" },
      "level":        { "type": "keyword" },
      "description":  { "type": "text", "analyzer": "cn_analyzer", "index": false },
      "logo_url":     { "type": "keyword", "index": false },
      "is_active":    { "type": "boolean" },
      "updated_at":   { "type": "date" }
    }
  }
}
```

### 6.2 搜索查询示例（Go 代码）

```go
// 多条件搜索请求构建
func BuildSchoolQuery(params SchoolSearchParams) map[string]interface{} {
    query := map[string]interface{}{
        "bool": map[string]interface{}{
            "must":   []interface{}{},
            "filter": []interface{}{
                map[string]interface{}{
                    "term": map[string]interface{}{"is_active": true},
                },
            },
        },
    }

    boolQ := query["bool"].(map[string]interface{})

    // 全文搜索（名称模糊匹配）
    if params.Q != "" {
        boolQ["must"] = append(boolQ["must"].([]interface{}),
            map[string]interface{}{
                "multi_match": map[string]interface{}{
                    "query":  params.Q,
                    "fields": []string{"name^3", "short_name^2", "city"},
                    "type":   "best_fields",
                    "fuzziness": "AUTO",
                },
            },
        )
    }

    filters := boolQ["filter"].([]interface{})

    // 标签筛选（985/211/双一流）
    if len(params.Tags) > 0 {
        filters = append(filters, map[string]interface{}{
            "terms": map[string]interface{}{"tags": params.Tags},
        })
    }
    // 地域筛选
    if params.Province != "" {
        filters = append(filters, map[string]interface{}{
            "term": map[string]interface{}{"province_code": params.Province},
        })
    }
    // 类别筛选
    if params.Category != "" {
        filters = append(filters, map[string]interface{}{
            "term": map[string]interface{}{"category": params.Category},
        })
    }

    boolQ["filter"] = filters

    return map[string]interface{}{
        "query": query,
        "size":  params.Size,
        "from":  params.Page * params.Size,
        "sort":  []interface{}{
            map[string]interface{}{"_score": "desc"},
            map[string]interface{}{"name.keyword": "asc"},
        },
        "highlight": map[string]interface{}{
            "fields": map[string]interface{}{"name": map[string]interface{}{}},
        },
    }
}
```

### 6.3 年度数据更新（零停机）

```
蓝绿索引更新策略：

Step 1：创建新索引 schools_v2（时间戳后缀）
Step 2：全量导入新一年数据到 schools_v2
Step 3：完成后，Alias "schools" 原子切换（从 v1 → v2）
  curl -X POST "es:9200/_aliases" -d '{
    "actions": [
      {"remove": {"index": "schools_v1", "alias": "schools"}},
      {"add":    {"index": "schools_v2", "alias": "schools"}}
    ]
  }'
Step 4：保留 schools_v1 一周后删除（回滚窗口）

admission_history 新年数据更新：
  - 每年8月（录取结束后）批量导入，只追加不修改
  - PostgreSQL 分区表新增 admission_history_2025 分区
  - ES 中 admission_history 索引同步更新（通过 Canal 监听 PostgreSQL binlog）
```

---

## 7. 缓存架构

### 7.1 Redis Key 规范与 TTL 策略

```
┌────────────────────────────────────────────────────────────────────┐
│                    Redis Cluster 命名空间规划                         │
├──────────────────────┬────────────────────────────────────────────┤
│ Key Pattern          │ 说明 & TTL                                  │
├──────────────────────┼────────────────────────────────────────────┤
│ jwt:blacklist:{jti}  │ 已登出/撤销的 Token JTI                    │
│                      │ TTL = Token 原始有效期剩余时长              │
├──────────────────────┼────────────────────────────────────────────┤
│ session:{uid}        │ 用户 Session（包含基础 Profile 缓存）        │
│                      │ TTL = 7 天（滑动续期）                      │
├──────────────────────┼────────────────────────────────────────────┤
│ cfg:provinces        │ 省份列表 JSON（全量）                        │
│                      │ TTL = PERSIST（手动 DEL 刷新）              │
├──────────────────────┼────────────────────────────────────────────┤
│ cfg:province:{code}  │ 单省份考试配置                               │
│                      │ TTL = PERSIST                               │
├──────────────────────┼────────────────────────────────────────────┤
│ school:{id}          │ 院校基础信息                                  │
│                      │ TTL = 6h（热门院校）/ 1h（冷门院校）         │
├──────────────────────┼────────────────────────────────────────────┤
│ school:search:{hash} │ 搜索结果缓存（请求参数 hash）                 │
│                      │ TTL = 30m（平时）/ 5m（高峰期）              │
├──────────────────────┼────────────────────────────────────────────┤
│ plan:list:{uid}      │ 用户方案列表                                  │
│                      │ TTL = 1h，Write-through 策略                │
├──────────────────────┼────────────────────────────────────────────┤
│ plan:detail:{id}     │ 方案详情（含条目）                            │
│                      │ TTL = 2h，方案变更时主动失效                 │
├──────────────────────┼────────────────────────────────────────────┤
│ task:status:{task_id}│ AI 生成任务状态（pending/generating/done）   │
│                      │ TTL = 30m（完成后缩短为 5m）                 │
├──────────────────────┼────────────────────────────────────────────┤
│ task:result:{task_id}│ AI 生成结果（等待前端拉取）                   │
│                      │ TTL = 10m（前端 SSE 断线重连使用）           │
├──────────────────────┼────────────────────────────────────────────┤
│ plan:cache:{hash}    │ 相似参数方案缓存                              │
│                      │ TTL = 2h（高峰期 30m）                      │
└──────────────────────┴────────────────────────────────────────────┘
```

### 7.2 缓存三大问题防御

```
1. 缓存穿透（查询不存在的数据）
   → 对空结果也缓存（TTL=60s，空值标记 "NULL_PLACEHOLDER"）
   → 布隆过滤器（Bloom Filter）：系统启动时加载所有有效 school_id 到 BF
     Redis 命令：BF.ADD bf:schools {id}
     查询前：BF.EXISTS bf:schools {id}，不存在直接返回 404，不查 DB

2. 缓存击穿（热点 Key 过期时高并发打 DB）
   → 使用 Redis 分布式锁（SETNX）+ 缓存重建互斥
     伪代码：
       value = redis.get(key)
       if value == nil:
         if redis.setnx("lock:"+key, 1, ex=3s):
           value = db.query()
           redis.set(key, value, ex=ttl)
           redis.del("lock:"+key)
         else:
           sleep(50ms)
           return getCacheWithRetry(key)  // 重试获取
   → 对于省份列表等永不过期 Key：使用逻辑过期（不设 TTL，定时主动刷新）

3. 缓存雪崩（大批 Key 同时过期）
   → TTL 加随机抖动：TTL = base_ttl + random(0, base_ttl * 0.2)
   → Redis Cluster 模式：3 主 3 从，分散热点
   → 服务降级预案：Redis 不可用时，部分接口降级到 DB（非核心接口返回缓存的最后一次结果）
```

---

## 8. 6-7 月高峰流量应对方案

### 8.1 高考日历与预测性扩容计划

```
高考时间轴（以 2026 年为例）：

6月7-8日    高考考试（流量平稳，小高峰）
6月15-25日  各省分批出成绩（每天都有省份出分，持续流量高峰）
6月25日     多数省份成绩公布完毕（最大流量峰值来临）
6月25-7月5日 本科一批志愿填报窗口（最关键的 10 天）
7月5-15日   本科二批填报（次高峰）
7月底       专科填报（流量逐渐下降）

预测性扩容计划（K8s HPA + 手动预扩容并行）：

T-7天（6月18日）：
  - 开始数据预热：热门院校（Top 200）数据预加载到 Redis
  - CDN 预热：省份配置、院校基础数据推送到 CDN 边缘节点
  - 执行压测：模拟 10,000 QPS 场景，验证扩容链路

T-3天（6月22日）：
  - Plan Worker 从 8 个扩容到 24 个
  - School Service Pod 从 4 个扩容到 12 个
  - PostgreSQL Replica 从 2 个扩容到 4 个（提前申请 RDS 只读实例）
  - Redis 内存阈值调整到 80%（默认 75%），为峰值预留空间

T-1天（6月24日）：
  - 全面切换到高峰期配置（限流阈值、缓存 TTL、队列消费者数量）
  - 开启增强告警（5分钟告警频率 → 1分钟）
  - 运维值班 24h 待命

T+0（出分日）：
  - 监控仪表盘全屏展示，Queue Depth 和 P99 延迟实时监控
  - Plan Service 基于 Queue Depth 触发 HPA（Queue > 100 时扩容）

T+10天（7月5日）：
  - 逐步缩容，7月20日恢复到常规配置
```

### 8.2 K8s HPA 配置（Plan Service）

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: plan-service-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: plan-service
  minReplicas: 4
  maxReplicas: 40
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
    - type: External
      external:
        metric:
          name: rocketmq_consumer_lag       # 队列积压数
          selector:
            matchLabels:
              topic: plan_generate
        target:
          type: AverageValue
          averageValue: "50"                 # 每个 Pod 处理 50 条积压时扩容
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 30        # 30s 快速响应
      policies:
        - type: Pods
          value: 4                          # 每次最多新增 4 个 Pod
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300       # 5min 缩容窗口，避免抖动
```

### 8.3 限流策略（APISIX 配置）

```
全局限流（保护 Plan Service）：
  route: POST /api/plan/generate
  策略：
    - 全局 QPS ≤ 5000（超出返回 429 + 排队提示）
    - 用户级别：同一 uid 每分钟最多 3 次生成（防重复提交）
    - IP 级别：同一 IP 每分钟最多 10 次（防刷）
    - 未登录用户：禁止调用（强制登录）

搜索接口保护：
  route: GET /api/schools
  策略：
    - 全局 QPS ≤ 20000
    - IP 级别：每分钟最多 100 次（防爬虫）
    - 命中 Redis 缓存的请求不计入 DB 限流

降级响应示例（队列满时）：
  HTTP 429 Too Many Requests
  {
    "code": "QUEUE_FULL",
    "message": "当前用户较多，您的请求已排队",
    "queue_position": 1250,
    "estimated_wait_seconds": 180,
    "retry_after": 180
  }
```

### 8.4 服务隔离（院校查询不受方案生成影响）

```
部署隔离：
  - School Service 独立 Deployment + 独立 Node Pool（不与 Plan Worker 共享节点）
  - ES 集群独立，不与 Plan Service 共享资源
  - School Service 的 Redis 操作使用独立的 Redis DB（DB0 Plan, DB1 School, DB2 User）

网络隔离：
  - K8s NetworkPolicy：Plan Worker 不允许调用 School Service DB（直接 ES 查询）
  - 数据库连接池：School Service 独立连接池，不受 Plan Service 写入压力影响

降级隔离：
  - 即使 Plan Service 完全不可用，School Service 独立返回 200
  - API Gateway 级别路由隔离，/api/schools 单独熔断策略
```

---

## 9. 安全设计

### 9.1 敏感数据加密（高考分数/排名）

```go
// AES-256-GCM 对称加密（服务端加密，密钥存 KMS）
type SensitiveDataCrypto struct {
    key []byte // 32字节，从腾讯云 KMS 动态获取，不硬编码
}

func (c *SensitiveDataCrypto) Encrypt(plaintext string) (string, error) {
    block, _ := aes.NewCipher(c.key)
    gcm, _ := cipher.NewGCM(block)
    nonce := make([]byte, gcm.NonceSize())
    io.ReadFull(rand.Reader, nonce)
    ciphertext := gcm.Seal(nonce, nonce, []byte(plaintext), nil)
    return base64.StdEncoding.EncodeToString(ciphertext), nil
}

// 数据脱敏（API 响应层）
func MaskPhone(phone string) string {
    return phone[:3] + "****" + phone[7:]  // 138****8888
}
func MaskScore(score int) string {
    // 仅在非本人查看时脱敏（共享方案场景）
    return "***" // 隐藏具体分数
}
```

**密钥管理**：
- 加密密钥存储在腾讯云 KMS（Key Management Service），应用通过 API 动态获取
- 密钥定期轮转（每 90 天），旧密钥保留 180 天用于解密历史数据
- 禁止将明文密钥写入代码、环境变量、配置文件

### 9.2 JWT 安全配置

```go
// Access Token: 15分钟有效期
// Refresh Token: 7天有效期，存储在 HttpOnly Cookie
// Token 轮转：Refresh Token 每次使用后立即作废，发放新的 Refresh Token

type Claims struct {
    UserID    string   `json:"uid"`
    TokenType string   `json:"typ"` // "access" | "refresh"
    JTI       string   `json:"jti"` // 唯一 ID，用于加入黑名单
    jwt.RegisteredClaims
}

// 登出时将 JTI 加入 Redis 黑名单
func Logout(jti string, expireAt time.Time) {
    ttl := time.Until(expireAt)
    redis.SetEX("jwt:blacklist:"+jti, "1", ttl)
}

// 每次请求验证 Token 时检查黑名单
func ValidateToken(tokenString string) (*Claims, error) {
    claims, err := parseToken(tokenString)
    if err != nil { return nil, err }

    // 检查是否在黑名单
    exists, _ := redis.Exists("jwt:blacklist:" + claims.JTI)
    if exists { return nil, ErrTokenRevoked }

    return claims, nil
}
```

### 9.3 反爬虫策略

```
多层反爬机制：

Layer 1 — API Gateway（APISIX 插件）：
  - 强制要求 User-Agent 包含客户端标识
  - 缺少 Referer/Origin 的请求降级限流
  - 异常请求频率（>50次/分钟）自动加入临时黑名单（1小时）

Layer 2 — 业务层：
  - /api/school/{id}/admission-history 接口加签名验证
    （客户端请求时携带 timestamp + nonce + HMAC-SHA256 签名）
  - 院校详情翻页：Cursor 分页（不暴露总量，防止遍历）
  - 搜索结果：不返回全量数据，强制分页（max page_size=20）

Layer 3 — 数据层：
  - 院校数据添加陷阱字段（蜜罐，检测数据泄露）
  - 关键数值字段（历年分数线）添加轻微随机偏移（±1分），
    批量抓取数据后明显失真，可追踪泄露源头

Layer 4 — WAF：
  - 腾讯云 WAF：自动识别爬虫特征（行为分析）
  - IP 信誉库：云厂商维护的恶意 IP 自动封禁
```

### 9.4 家庭共享权限控制

```
分享链接设计：
  链接格式：https://app.zhiyuan.com/shared/{token}
  token：UUID v4 + HMAC 签名，不可伪造
  有效期：24小时（可配置，默认24h）

权限层级：
  - 方案所有者（学生）：完整读写权限
  - 共享成员（家长）：只读，不可修改/删除/再次分享
  - 未登录访问分享链接：仅可查看摘要（院校名称 + 分类），分数信息完全隐藏

实现方案：
  分享链接调用 POST /api/plan/{id}/share：
    - 在 plans 表写入 share_token + share_expires
    - 返回短链

  访问分享链接 GET /api/plan/shared/{token}：
    - 验证 token 有效性（未过期）
    - 返回脱敏后的方案数据（score 不显示，rank 不显示）
    - 不携带任何可写操作的按钮数据

  全局原则：后端按 role 控制数据字段，前端不可绕过
```

---

## 10. 可观测性方案

### 10.1 核心业务指标（Prometheus + Grafana）

```
业务指标（Custom Metrics）：
  zhiyuan_plan_generate_total{status="success|failed|timeout"}
  zhiyuan_plan_generate_duration_seconds{quantile="0.5|0.9|0.99"}
  zhiyuan_plan_queue_depth                    # RocketMQ 积压数
  zhiyuan_plan_queue_wait_seconds{quantile}   # 排队等待时间
  zhiyuan_school_search_latency_seconds{quantile}
  zhiyuan_llm_call_duration_seconds{quantile} # LLM API 延迟
  zhiyuan_llm_call_total{status="success|timeout|error"}
  zhiyuan_active_users                        # 实时活跃用户数
  zhiyuan_dau                                 # 日活跃用户

系统指标（K8s + 节点）：
  container_cpu_usage_seconds_total
  container_memory_usage_bytes
  nginx_http_requests_total{status_code}
  pg_stat_activity_count                      # DB 连接数
  redis_connected_clients
  elasticsearch_cluster_health_status
```

### 10.2 Grafana 仪表盘布局（高峰期专用）

```
高峰期监控大盘（4行布局）：

Row 1 — 业务健康（最重要）：
  ├── 方案生成成功率（Last 5min）  目标: >99%
  ├── 队列积压数（实时）           告警线: 500
  ├── P99 生成延迟（Last 5min）   目标: <8s
  └── 实时活跃用户数

Row 2 — 接口性能：
  ├── 院校搜索 P99 延迟           目标: <200ms
  ├── 接口错误率（4xx/5xx）        告警线: 1%
  ├── QPS 趋势（各接口）
  └── 限流触发次数（429 响应）

Row 3 — 基础设施：
  ├── Pod 数量（各服务）
  ├── CPU/内存使用率
  ├── DB 连接池使用率
  └── Redis 内存使用率

Row 4 — 数据链路：
  ├── LLM API 延迟 & 错误率
  ├── ES 查询延迟
  ├── Redis 命中率
  └── RocketMQ 消费速率
```

### 10.3 告警规则（AlertManager）

```yaml
groups:
  - name: zhiyuan_peak_alerts
    rules:
      # P0 — 立即告警（电话 + 短信）
      - alert: PlanGenerateSuccessRateDown
        expr: rate(zhiyuan_plan_generate_total{status="success"}[5m]) /
              rate(zhiyuan_plan_generate_total[5m]) < 0.95
        for: 2m
        labels:
          severity: P0
        annotations:
          summary: "方案生成成功率低于 95%"

      - alert: QueueDepthCritical
        expr: zhiyuan_plan_queue_depth > 2000
        for: 1m
        labels:
          severity: P0
        annotations:
          summary: "方案生成队列积压超过 2000，触发 Level 2 降级"

      # P1 — 5分钟内响应（短信）
      - alert: QueueDepthWarning
        expr: zhiyuan_plan_queue_depth > 500
        for: 3m
        labels:
          severity: P1
        annotations:
          summary: "方案生成队列积压超过 500，触发 Level 1 限流"

      - alert: APIErrorRateHigh
        expr: rate(http_requests_total{status=~"5.."}[5m]) /
              rate(http_requests_total[5m]) > 0.01
        for: 2m
        labels:
          severity: P1
        annotations:
          summary: "接口错误率超过 1%"

      - alert: PlanP99LatencyHigh
        expr: histogram_quantile(0.99, rate(zhiyuan_plan_generate_duration_seconds_bucket[5m])) > 10
        for: 2m
        labels:
          severity: P1
        annotations:
          summary: "方案生成 P99 延迟超过 10s"

      # P2 — 30分钟内响应（钉钉/企微）
      - alert: SearchLatencyHigh
        expr: histogram_quantile(0.99, rate(zhiyuan_school_search_latency_seconds_bucket[5m])) > 0.5
        for: 5m
        labels:
          severity: P2
        annotations:
          summary: "院校搜索 P99 延迟超过 500ms"
```

### 10.4 分布式链路追踪

```
OpenTelemetry 全链路：

前端 → API Gateway → Plan Service → RocketMQ → Plan Worker → LLM API
  每跳都注入 TraceID + SpanID，通过 HTTP Header 传递：
    traceparent: 00-{trace_id}-{span_id}-01

关键埋点节点：
  1. API Gateway 入口（生成 TraceID）
  2. Plan Service 接收请求
  3. DB 查询（SQL 语句 + 执行时间）
  4. 入 RocketMQ 队列
  5. Worker 出队开始消费
  6. 规则引擎执行时间
  7. LLM API 调用（含 prompt token 数、completion token 数、延迟）
  8. 结果写入 DB
  9. SSE 推送 completed 事件

Jaeger UI 可直接查看从用户点击到方案生成完成的完整链路，
定位任何步骤的性能瓶颈。
```

---

## 11. 关键接口设计

### 11.1 POST /api/plan/generate（核心异步接口）

**请求**：
```http
POST /api/plan/generate
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "province_code": "guangdong",
  "exam_year": 2026,
  "score": 623,
  "province_rank": 15420,
  "subjects": ["物理", "化学", "生物"],
  "preferences": {
    "school_types": ["985", "211"],
    "regions": ["广东", "北京", "上海"],
    "major_categories": ["计算机科学", "电子信息"],
    "strategy": "school_first",
    "budget_max": 15000,
    "career_direction": "互联网技术"
  }
}
```

**响应（同步返回任务 ID，< 200ms）**：
```json
{
  "code": 0,
  "data": {
    "task_id": "plan_task_a1b2c3d4",
    "plan_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "pending",
    "estimated_seconds": 6,
    "queue_position": 0,
    "stream_url": "/api/plan/stream/plan_task_a1b2c3d4"
  },
  "meta": {
    "request_id": "req_xyz",
    "timestamp": "2026-06-25T10:30:00+08:00"
  }
}
```

**队列满时的响应（HTTP 429）**：
```json
{
  "code": 4290,
  "message": "当前用户较多，您的请求已排队",
  "data": {
    "task_id": "plan_task_a1b2c3d4",
    "queue_position": 1250,
    "estimated_wait_seconds": 180
  }
}
```

### 11.2 GET /api/plan/stream/{task_id}（SSE 进度推送）

```http
GET /api/plan/stream/plan_task_a1b2c3d4
Accept: text/event-stream
Authorization: Bearer {access_token}
```

**SSE 事件流**：
```
event: progress
data: {"step": 1, "label": "检索历年录取数据", "percent": 20}

event: progress
data: {"step": 2, "label": "AI 分析最优方案", "percent": 65}

event: progress
data: {"step": 3, "label": "生成推荐理由", "percent": 90}

event: completed
data: {
  "plan_id": "550e8400-e29b-41d4-a716-446655440000",
  "summary": {
    "total_rate": 87.5,
    "counts": {"rush": 7, "stable": 10, "safe": 5}
  },
  "groups": {
    "rush": [
      {
        "school_id": "uuid-xxx",
        "school_name": "中山大学",
        "major": "计算机科学与技术",
        "province": "广东",
        "city": "广州",
        "tags": ["985", "211", "双一流"],
        "est_admit_rate": 32.5,
        "risk_level": "high",
        "ai_reason": {
          "score_match": "您的分数 623 分高于该校近 3 年最低录取线均值 615 分，高出 8 分，存在冲击可能",
          "major_fit": "计算机系全国排名 TOP10，与您偏好的互联网方向高度匹配",
          "trend_analysis": "近 3 年录取线呈平稳趋势（615/618/612），今年预测线约 616±3 分"
        }
      }
    ],
    "stable": [ /* ... */ ],
    "safe": [ /* ... */ ]
  }
}

event: error
data: {"code": "LLM_TIMEOUT", "message": "AI 分析超时，已使用规则推荐结果", "fallback": true}
```

### 11.3 GET /api/schools（院校搜索）

```http
GET /api/schools?q=北京&tags=985,211&region=北京&category=综合&page=0&size=20
Authorization: Bearer {access_token}
```

**响应**：
```json
{
  "code": 0,
  "data": {
    "total": 8,
    "page": 0,
    "size": 20,
    "items": [
      {
        "id": "uuid-xxx",
        "name": "北京大学",
        "short_name": "北大",
        "province": "北京",
        "city": "北京",
        "category": "综合",
        "tags": ["985", "211", "双一流"],
        "logo_url": "https://cdn.zhiyuan.com/logos/pku.png",
        "highlight": { "name": "<em>北京</em>大学" }
      }
    ],
    "aggregations": {
      "tags": [
        {"key": "985", "count": 8},
        {"key": "211", "count": 8}
      ],
      "categories": [
        {"key": "综合", "count": 5},
        {"key": "理工", "count": 2}
      ]
    }
  },
  "meta": {
    "cached": true,
    "cache_age_seconds": 120
  }
}
```

---

## 12. 技术选型对比表

### 12.1 消息队列选型

| 维度 | RocketMQ 5 | Kafka 3 | Redis Stream |
|------|-----------|---------|-------------|
| **延迟** | 毫秒级 | 毫秒级 | 微秒级 |
| **吞吐** | 10万+/s | 百万+/s | 10万+/s |
| **延迟消息** | ✅ 原生支持 | ❌ 需额外实现 | ❌ |
| **消费重试** | ✅ 内置死信队列 | 需自实现 | 需自实现 |
| **顺序消费** | ✅ 支持 | ✅ 分区内有序 | ✅ |
| **国内云托管** | ✅ 阿里云 ONS | ✅ 腾讯云 CKafka | ✅ Redis Cloud |
| **运维复杂度** | 中（托管后低） | 高 | 低 |
| **适合场景** | 业务消息、定时任务 | 日志、大数据 | 轻量任务 |
| **推荐理由** | **首选**：原生延迟消息（方案生成超时自动重试），内置消费重试，国内云托管成熟 | 杀鸡用牛刀，志愿填报无需 Kafka 级吞吐 | 适合降级场景（主队列故障时 fallback） |

**推荐**：RocketMQ 5（阿里云 ONS）为主，Redis Stream 为降级备选。

### 12.2 搜索引擎选型

| 维度 | Elasticsearch 8 | Meilisearch | PostgreSQL FTS |
|------|----------------|-------------|---------------|
| **中文分词** | ✅ IK 插件成熟 | ✅ 内置 | ⚠️ 需 jieba 扩展 |
| **多条件聚合** | ✅ 强大的 Aggregation | ⚠️ 有限 | ❌ 性能差 |
| **1400条数据规模** | 轻松应对 | ✅ 轻量级 | ✅ 完全够用 |
| **水平扩展** | ✅ | ⚠️ 有限 | ❌ |
| **运维复杂度** | 高 | 低 | 无额外组件 |
| **云托管** | ✅ ES Service | ❌ | ✅ RDS 内置 |
| **高峰期性能** | P99 <50ms（有缓存）| P99 <100ms | P99 <500ms |

**推荐**：ES 8（阿里云/腾讯云 ES Service），1400 条数据量其实 Meilisearch 也完全够用，但长期考虑（数据增长、聚合统计）ES 更合适。

### 12.3 后端语言选型

| 维度 | Go | Java (Spring Boot) | Node.js |
|------|----|--------------------|---------|
| **并发性能** | ✅ 协程原生，极低资源 | ✅ 虚拟线程（Java 21） | ⚠️ 单线程事件循环 |
| **内存占用** | ✅ 极低（~30MB/Pod）| ⚠️ 较高（~256MB/Pod） | ⚠️ 中等 |
| **冷启动** | ✅ 毫秒级 | ❌ 数秒 | ✅ 快 |
| **K8s 弹性扩容** | ✅ 最适合（快速启动）| ⚠️ JVM 预热慢 | ✅ |
| **开发效率** | 中 | 高（生态成熟） | 高 |
| **国内人才池** | 中 | 大 | 中 |

**推荐**：Go 是高峰期弹性扩容场景的最佳选择；如果团队以 Java 为主，选 Spring Boot + Java 21 虚拟线程也可以，但 Pod 资源消耗约为 Go 的 3-5 倍。

---

## 13. 部署架构与资源估算

### 13.1 最小生产配置（平时，~500 QPS）

```
云资源清单（腾讯云 / 阿里云）：

计算层（TKE / ACK）：
  ├── API Gateway (APISIX)   : 2 × 4C8G
  ├── User Service           : 2 × 2C4G
  ├── Config Service         : 2 × 2C4G
  ├── Plan Service           : 3 × 4C8G
  ├── Plan Worker            : 8 × 4C8G（消费者）
  └── School Service         : 3 × 4C8G
  
数据层：
  ├── PostgreSQL RDS         : 1主 + 2从，每台 8C32G，存储 500GB SSD
  ├── Redis Cluster          : 3主3从，每台 4C16G（内存型）
  ├── Elasticsearch Service  : 3节点，每节点 4C16G，存储 200GB SSD
  └── RocketMQ ONS           : 标准版，2个 Broker

其他：
  ├── CLB（负载均衡）         : 2 个（Gateway + K8s Ingress）
  ├── CDN                    : 按流量计费
  └── KMS                    : 密钥管理服务

月成本估算（腾讯云）：约 ¥15,000 - ¥20,000 / 月
```

### 13.2 高峰期扩容配置（6-7月，~50,000 QPS）

```
计算层扩容：
  ├── API Gateway            : 2 × 8C16G（升配）
  ├── Plan Service           : 4 × 4C8G → 16 × 4C8G（HPA 最大）
  ├── Plan Worker            : 8 → 32 × 4C8G（HPA 队列触发）
  └── School Service         : 3 → 12 × 4C8G（HPA CPU 触发）

数据层扩容：
  ├── PostgreSQL Replica     : 2 → 4 个只读实例（提前手动扩）
  ├── Redis Cluster          : 扩容至 6主6从（内存从 96G → 192G）
  └── Elasticsearch          : 3 → 6 节点（蓝绿切换，不停机）

CDN 预热：
  ├── 省份配置文件            : 提前 1 周全量预热
  ├── 热门院校数据（Top 500） : 提前 3 天预热
  └── 静态资源（图片/JS/CSS） : 常驻 CDN

高峰期增量月成本估算：约 ¥30,000 - ¥50,000（集中在 6-7 月约 ¥6,000-10,000/天）
```

### 13.3 容灾架构

```
同城双活（主选）：
  ├── 同一云厂商内，跨可用区（AZ-a / AZ-b）部署所有服务
  ├── PostgreSQL 主从跨 AZ：主节点在 AZ-a，从节点在 AZ-a + AZ-b
  ├── Redis Cluster 跨 AZ：3主3从均匀分布在两个 AZ
  └── AZ 故障时自动切换，RTO < 30 秒

异地备份（辅助）：
  ├── PostgreSQL 每日全量备份 + 实时 binlog 备份到异地 COS
  ├── 备份保留 30 天
  └── 恢复 RPO < 1 小时（极端灾难场景）

DNS 层面：
  ├── 使用 HTTPDNS 绕过运营商 DNS 缓存
  └── 健康检查 + 自动故障转移（检测间隔 30s，3次失败触发切换）
```

---

## 附：实施路径建议

```
Phase 1（MVP，1-2个月）：
  - 模块化单体部署，4个服务合一
  - 规则引擎 + 简单 LLM 调用（无队列，同步生成）
  - PostgreSQL + Redis + 基础限流
  - 验证业务逻辑可行性

Phase 2（生产就绪，3-4个月）：
  - Plan Service 独立部署
  - 引入 RocketMQ 异步生成 + SSE 推送
  - Elasticsearch 替代 PostgreSQL 全文搜索
  - Redis 集群化，缓存体系完善
  - K8s 部署 + HPA 配置
  - 监控告警体系建立

Phase 3（高峰就绪，需在首个 6-7 月前完成）：
  - 完成压测（目标 50,000 QPS）
  - 预测性扩容演练（提前 30 天）
  - 安全审计（KMS 密钥管理、反爬虫）
  - 全链路追踪上线
  - 高峰期应急预案演练
```

---

*文档完 — 如有疑问请联系后端架构团队*
