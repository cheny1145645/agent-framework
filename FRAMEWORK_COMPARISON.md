# OmniAgent vs OpenClaw vs Hermes vs WorkBuddy — 核心架构对比分析

> 分析日期：2026-04-22
> 分析目的：识别 OmniAgent 可以从三个框架借鉴的设计要点

---

## 一、核心架构对比

| 维度 | OmniAgent | OpenClaw | Hermes | WorkBuddy |
|------|-----------|----------|--------|-----------|
| **语言** | Python | TypeScript | Python | TypeScript |
| **核心范式** | Plan-Execute-Review | Gateway Hub | 闭环学习循环 | Skill-based |
| **多渠道** | 计划中(Phase3) | 已完善 | 无 | 无 |
| **记忆系统** | 三层(Mid/Short/Long) | 插件式 | 三元记忆模型 | MEMORY.md+USER.md |
| **Skill系统** | 匹配+学习器 | ClawHub市场 | SKILL.md生态 | Skill市场 |
| **安全机制** | Hook拦截 | Token+Scope权限 | 上下文扫描 | 沙箱 |

---

## 二、OpenClaw 可借鉴：Gateway 多通道架构

### 2.1 核心设计

OpenClaw 的 Gateway 是所有消息渠道的**唯一入口**：

```
用户消息 → Gateway(ws://127.0.0.1:18789) → Agent → 工具 → 回复
              ↑
        Discord/Telegram/WhatsApp/...
```

**关键代码（call.ts）**：
```typescript
// Gateway 调用入口 - 统一认证 + WebSocket
export async function callGateway<T>(opts: CallGatewayOptions): Promise<T> {
  const context = resolveGatewayCallContext(opts);
  const credentials = await resolveGatewayCredentials(context);
  
  return await executeGatewayRequestWithScopes({
    url: connectionDetails.url,
    token: credentials.token,
    scopes: resolveLeastPrivilegeOperatorScopesForMethod(opts.method),
  });
}
```

### 2.2 权限范围（Scopes）设计

```typescript
// 最小权限原则 - 每个方法有对应的 scopes
const CLI_DEFAULT_OPERATOR_SCOPES = ["chat:send", "tool:invoke", ...];

// 工具调用时验证 scope
export function resolveLeastPrivilegeOperatorScopesForMethod(method: string): OperatorScope[] {
  return METHOD_TO_SCOPES[method] ?? ["gateway:read"];
}
```

### 2.3 可借鉴点

| 设计 | 现状 | 可改进方向 |
|------|------|-----------|
| Gateway 统一入口 | OmniAgent 无多渠道 | 实现 Gateway 类，统一处理 Webhook/WebSocket |
| Token 认证 | 无 | 添加 API Token 认证机制 |
| Scope 权限 | 无 | 工具按敏感度分级，危险操作需确认 |
| 渠道配置 | 无 | openclaw.json 风格的统一配置 |

---

## 三、Hermes 可借鉴：闭环学习 + 三元记忆

### 3.1 三元记忆模型

```
┌─────────────────────────────────────────────────┐
│              Hermes Memory System                │
├─────────────────────────────────────────────────┤
│  Procedural Memory (技能)                       │
│  └── SKILL.md 文件 + references/ + scripts/    │
├─────────────────────────────────────────────────┤
│  Episodic Memory (经历)                         │
│  └── MEMORY.md - 环境事实/项目约定/工具怪癖     │
├─────────────────────────────────────────────────┤
│  Semantic Memory (语义)                         │
│  └── USER.md - 用户偏好/交流风格/工作习惯       │
└─────────────────────────────────────────────────┘
```

### 3.2 后台审查机制（核心创新）

```python
# 后台线程异步审查，不阻塞主对话
def _spawn_background_review(self, messages_snapshot, review_skills=True):
    t = threading.Thread(target=self._run_review, daemon=True)
    t.start()

def _run_review(self):
    # 创建审查代理（克隆配置）
    review_agent = AIAgent(model=self.model, max_iterations=8, quiet_mode=True)
    review_agent._memory_store = self._memory_store  # 共享存储
    
    # 运行审查 prompt
    review_agent.run_conversation(
        user_message=_SKILL_REVIEW_PROMPT,  # "保存这个技能？"
        conversation_history=messages_snapshot,
    )
```

### 3.3 上下文注入安全扫描

```python
_CONTEXT_THREAT_PATTERNS = [
    (r'ignore\s+(previous|all|above)', "prompt_injection"),
    (r'do\s+not\s+tell\s+the\s+user', "deception_hide"),
    (r'system\s+prompt\s+override', "sys_prompt_override"),
    (r'<\s*div\s+style\s*=\s*["\'][\s\S]*?display\s*:\s*none', "hidden_div"),
]

def _scan_context_content(content: str, filename: str) -> str:
    for pattern, pid in _CONTEXT_THREAT_PATTERNS:
        if re.search(pattern, content, re.IGNORECASE):
            return f"[BLOCKED: {filename} contained {pid}]"
    return content
```

### 3.4 可借鉴点

| 设计 | 现状 | 可改进方向 |
|------|------|-----------|
| 后台异步审查 | OmniAgent 的 skill_learner 是同步 | 实现 `_spawn_background_review` 异步机制 |
| 三元记忆分离 | 只有 Mid/Short 两层 | 添加 USER.md 专门存储用户偏好 |
| 上下文安全扫描 | 无 | 实现 `_scan_context_content` 防止 prompt injection |
| Skill 自动 patch | 有 skill_learner | 增强为"使用中发现问题立即修补"机制 |

---

## 四、WorkBuddy 可借鉴：Skill 生态

### 4.1 Skill 结构（来自记忆）

```
~/.workbuddy/skills/
├── SKILL.md          # YAML frontmatter + markdown 描述
├── references/       # 参考文档
├── scripts/          # 可执行脚本
└── templates/        # 模板文件
```

### 4.2 信任分级（来自 Hermes）

```python
_TRUST_RANK = {"builtin": 2, "trusted": 1, "community": 0}

def unified_search(results: List[SkillMeta]) -> List[SkillMeta]:
    """按名称去重，保留高信任级别"""
    seen: Dict[str, SkillMeta] = {}
    for r in results:
        if r.name not in seen:
            seen[r.name] = r
        elif _TRUST_RANK.get(r.trust_level) > _TRUST_RANK.get(seen[r.name].trust_level):
            seen[r.name] = r
    return list(seen.values())
```

### 4.3 可借鉴点

| 设计 | 现状 | 可改进方向 |
|------|------|-----------|
| Skill 多源生态 | 只有本地 skills/ 目录 | 支持 GitHub/LobeHub 等外部源 |
| 信任分级 | 无 | builtin/trusted/community 三级 |
| Skill 索引缓存 | 无 | 定期刷新索引，避免每次读文件 |

---

## 五、OmniAgent 优先级改进建议

### P0 - 必须借鉴（影响核心体验）

#### 1. 实现后台异步审查
```python
# 在 agent.py 的 chat() 方法中添加
async def chat(self, user_message: str, short_memory):
    result = await self._do_chat(user_message, short_memory)
    
    # 后台审查，不阻塞返回
    if self._should_review():
        self._spawn_background_review(
            messages_snapshot=short_memory.get_all(),
            review_skills=True,
            review_memory=True,
        )
    return result
```

#### 2. 添加上下文安全扫描
```python
# 在读取外部文件注入上下文前扫描
def _scan_and_sanitize(self, content: str, source: str) -> str:
    for pattern, threat_id in _THREAT_PATTERNS:
        if re.search(pattern, content, re.IGNORECASE):
            logger.warning(f"Blocked {source}: {threat_id}")
            return f"[BLOCKED: {source} contained {threat_id}]"
    return content
```

### P1 - 重要功能（提升产品力）

#### 3. Gateway 多渠道接入
```python
# gateway.py - 统一消息入口
class GatewayServer:
    def __init__(self, port: int = 18789):
        self.port = port
        self.channels: Dict[str, ChannelAdapter] = {}
    
    async def handle_message(self, channel: str, message: Message):
        # 统一格式处理
        unified = self._normalize(channel, message)
        response = await agent.chat(unified)
        await self._send(channel, response)
```

#### 4. 权限 Scope 系统
```python
# 定义工具权限级别
TOOL_SCOPES = {
    "bash_command": ["tool:admin"],      # 危险操作
    "file_delete": ["tool:admin"],
    "read_file": ["tool:read"],
    "web_search": ["tool:read"],
}

def require_scopes(tool_name: str):
    scopes = TOOL_SCOPES.get(tool_name, ["tool:default"])
    if not any(s in user.scopes for s in scopes):
        raise PermissionError(f"Requires scope: {scopes}")
```

### P2 - 生态完善（长期建设）

#### 5. Skill 市场集成
#### 6. USER.md 分离用户偏好
#### 7. 记忆向量检索（BGE-M3）

---

## 六、架构演进路线

```
当前 OmniAgent                    目标 OmniAgent v2.0
┌─────────────────┐              ┌─────────────────────────────────┐
│  Agent Core     │              │           Gateway Hub            │
│  ├─ Planner     │              │  ┌─────────────────────────────┐ │
│  ├─ Executor    │     →        │  │ Webhook / WebSocket         │ │
│  └─ Reviewer    │              │  │ Telegram / Discord / ...    │ │
├─────────────────┤              │  └─────────────────────────────┘ │
│  Hook System    │              │           ↓                      │
│  ├─ PRE/POST   │              │  ┌─────────────────────────────┐ │
├─────────────────┤              │  │  Token Auth + Scope Auth    │ │
│  Skill Matcher  │              │  └─────────────────────────────┘ │
│  Skill Learner  │              │           ↓                      │
├─────────────────┤              │  ┌─────────────────────────────┐ │
│  Tool Registry  │              │  │       Agent Core            │ │
│  └─ Tools[]     │              │  │  ├─ 三元记忆系统            │ │
└─────────────────┘              │  │  ├─ 后台异步审查            │ │
                                 │  │  ├─ Context 安全扫描        │ │
                                 │  │  └─ Plan-Execute-Review     │ │
                                 │  └─────────────────────────────┘ │
                                 │           ↓                      │
                                 │  ┌─────────────────────────────┐ │
                                 │  │  Skill Ecosystem            │ │
                                 │  │  ├─ 本地 Skills/            │ │
                                 │  │  ├─ GitHub / ClawHub        │ │
                                 │  │  └─ 信任分级                │ │
                                 │  └─────────────────────────────┘ │
                                 └─────────────────────────────────┘
```

---

## 七、总结

| 框架 | 最值得借鉴的点 |
|------|---------------|
| **OpenClaw** | Gateway 统一入口 + Scope 权限系统 |
| **Hermes** | 后台异步审查 + 上下文安全扫描 + 三元记忆 |
| **WorkBuddy** | Skill 生态结构 + 信任分级 |

**OmniAgent 下一步优先实现**：
1. ✅ 后台异步审查（Hermes）
2. ✅ 上下文安全扫描（Hermes）
3. ⬜ Gateway 基础架构（OpenClaw）
4. ⬜ Scope 权限系统（OpenClaw）
