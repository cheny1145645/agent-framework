"""
后端 API 测试
运行: cd backend && pytest tests/ -v
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ── Chat API ─────────────────────────────────────────────────

@pytest.mark.anyio
async def test_chat_sync(client: AsyncClient):
    """POST /chat 同步对话"""
    resp = await client.post("/chat", json={"message": "你好"})
    assert resp.status_code == 200
    data = resp.json()
    assert "conversation_id" in data
    assert "content" in data
    assert "tool_calls" in data
    assert "model" in data
    assert "latency_ms" in data
    assert isinstance(data["tool_calls"], list)
    assert isinstance(data["latency_ms"], (int, float))


@pytest.mark.anyio
async def test_chat_stream(client: AsyncClient):
    """POST /chat/stream SSE 流式对话"""
    async with client.stream("POST", "/chat/stream", json={"message": "1+1等于几"}) as resp:
        assert resp.status_code == 200
        # 应该至少收到一些 SSE 事件
        events = []
        async for line in resp.aiter_lines():
            if line.startswith("data: "):
                events.append(line)
        # 至少要有 content 或 done 事件
        assert len(events) > 0


@pytest.mark.anyio
async def test_chat_stream_conversation(client: AsyncClient):
    """POST /chat/stream 带 conversation_id 继续对话"""
    # 创建会话
    resp = await client.post("/chat", json={"message": "你好"})
    conv_id = resp.json()["conversation_id"]

    # 继续对话
    async with client.stream("POST", "/chat/stream", json={
        "message": "刚才说了什么",
        "conversation_id": conv_id,
    }) as resp:
        assert resp.status_code == 200


@pytest.mark.anyio
async def test_chat_abort_nonexistent(client: AsyncClient):
    """POST /chat/abort 不存在的会话"""
    resp = await client.post("/chat/abort", json={"sessionKey": "nonexistent-99999"})
    assert resp.status_code == 404


@pytest.mark.anyio
async def test_chat_no_message(client: AsyncClient):
    """空消息应仍能处理"""
    resp = await client.post("/chat", json={"message": ""})
    assert resp.status_code == 200


# ── Conversations API ────────────────────────────────────────

@pytest.mark.anyio
async def test_list_conversations(client: AsyncClient):
    """GET /conversations"""
    resp = await client.get("/conversations")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)


@pytest.mark.anyio
async def test_create_conversation(client: AsyncClient):
    """POST /conversations"""
    resp = await client.post("/conversations", json={"title": "test conv"})
    assert resp.status_code == 200
    data = resp.json()
    assert "id" in data
    assert data["title"] == "test conv"
    assert "sessionKey" in data


@pytest.mark.anyio
async def test_get_conversation(client: AsyncClient):
    """GET /conversations/{id}"""
    # 创建
    resp = await client.post("/conversations", json={"title": "get-test"})
    conv_id = resp.json()["id"]

    # 获取
    resp = await client.get(f"/conversations/{conv_id}")
    assert resp.status_code == 200
    assert resp.json()["title"] == "get-test"


@pytest.mark.anyio
async def test_get_conversation_not_found(client: AsyncClient):
    """GET /conversations/{id} 404"""
    resp = await client.get("/conversations/99999")
    assert resp.status_code == 404


@pytest.mark.anyio
async def test_delete_conversation(client: AsyncClient):
    """DELETE /conversations/{id}"""
    resp = await client.post("/conversations", json={"title": "to-delete"})
    conv_id = resp.json()["id"]

    resp = await client.delete(f"/conversations/{conv_id}")
    assert resp.status_code == 200


# ── Tools API ────────────────────────────────────────────────

@pytest.mark.anyio
async def test_list_tools(client: AsyncClient):
    """GET /tools"""
    resp = await client.get("/tools")
    assert resp.status_code == 200
    data = resp.json()
    assert "tools" in data
    assert isinstance(data["tools"], list)
    # 至少有内置工具
    tool_names = [t["name"] for t in data["tools"]]
    assert "file_read" in tool_names
    assert "web_search" in tool_names


@pytest.mark.anyio
async def test_tool_categories(client: AsyncClient):
    """GET /tools/categories"""
    resp = await client.get("/tools/categories")
    assert resp.status_code == 200
    data = resp.json()
    assert "categories" in data


@pytest.mark.anyio
async def test_invoke_tool_unknown(client: AsyncClient):
    """POST /tools/invoke 未知工具"""
    resp = await client.post("/tools/invoke", json={"name": "nonexistent_tool", "arguments": {}})
    assert resp.status_code == 404


# ── Skills API ───────────────────────────────────────────────

@pytest.mark.anyio
async def test_list_skills(client: AsyncClient):
    """GET /skills"""
    resp = await client.get("/skills")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)


@pytest.mark.anyio
async def test_create_and_delete_skill(client: AsyncClient):
    """POST /skills + DELETE /skills/{id}"""
    resp = await client.post("/skills", json={
        "name": "test_skill",
        "title": "Test Skill",
        "triggers": ["test"],
        "content": "# Test\nThis is a test skill.",
    })
    assert resp.status_code == 200
    skill_id = resp.json()["id"]

    # 删除
    resp = await client.delete(f"/skills/{skill_id}")
    assert resp.status_code == 200


# ── Config API ───────────────────────────────────────────────

@pytest.mark.anyio
async def test_get_config(client: AsyncClient):
    """GET /config"""
    resp = await client.get("/config")
    assert resp.status_code == 200
    data = resp.json()
    assert "provider" in data
    assert "base_url" in data
    assert "model" in data
    assert "timeout" in data
    # api_key 应脱敏
    assert data["api_key"] == "***" or data["api_key"] == ""


@pytest.mark.anyio
async def test_test_connection(client: AsyncClient):
    """GET /config/test"""
    resp = await client.get("/config/test")
    assert resp.status_code == 200
    data = resp.json()
    assert "ok" in data
    assert "message" in data


# ── Memory API ───────────────────────────────────────────────

@pytest.mark.anyio
async def test_memory_stats(client: AsyncClient):
    """GET /memory/stats"""
    resp = await client.get("/memory/stats")
    assert resp.status_code == 200


@pytest.mark.anyio
async def test_long_memory_list(client: AsyncClient):
    """GET /memory/long/"""
    resp = await client.get("/memory/long/")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)


@pytest.mark.anyio
async def test_long_memory_add_search_delete(client: AsyncClient):
    """POST /memory/long/ + search + delete"""
    # 添加
    resp = await client.post("/memory/long/", json={
        "content": "测试记忆内容",
        "category": "test",
        "importance": 0.5,
        "tags": ["test"],
    })
    assert resp.status_code == 200
    mem_id = resp.json()["id"]

    # 搜索
    resp = await client.post("/memory/long/search", json={
        "query": "测试",
        "top_k": 5,
    })
    assert resp.status_code == 200

    # 删除
    resp = await client.delete(f"/memory/long/{mem_id}")
    assert resp.status_code == 200


# ── MCP API ──────────────────────────────────────────────────

@pytest.mark.anyio
async def test_list_mcp_servers(client: AsyncClient):
    """GET /mcp/servers"""
    resp = await client.get("/mcp/servers")
    assert resp.status_code == 200
    data = resp.json()
    assert "servers" in data
    assert isinstance(data["servers"], list)


@pytest.mark.anyio
async def test_list_mcp_presets(client: AsyncClient):
    """GET /mcp/presets"""
    resp = await client.get("/mcp/presets")
    assert resp.status_code == 200
    data = resp.json()
    assert "presets" in data
    assert isinstance(data["presets"], list)


# ── Agent Templates API ──────────────────────────────────────

@pytest.mark.anyio
async def test_list_agent_templates(client: AsyncClient):
    """GET /agents/"""
    resp = await client.get("/agents/")
    assert resp.status_code == 200
    data = resp.json()
    assert "agents" in data
    assert isinstance(data["agents"], list)
    # 应该有内置模板
    names = [a["name"] for a in data["agents"]]
    assert "explorer" in names


# ── RAG API ──────────────────────────────────────────────────

@pytest.mark.anyio
async def test_rag_query(client: AsyncClient):
    """POST /rag/query"""
    resp = await client.post("/rag/query", json={"query": "test"})
    assert resp.status_code == 200
    data = resp.json()
    assert "results" in data
    assert "query" in data
    assert "total" in data
    assert "method" in data
    assert data["method"] in ("hybrid", "hybrid_rerank")


@pytest.mark.anyio
async def test_rag_stats(client: AsyncClient):
    """GET /rag/stats"""
    resp = await client.get("/rag/stats")
    assert resp.status_code == 200


# ── Multimodal API ───────────────────────────────────────────

@pytest.mark.anyio
async def test_multimodal_capabilities(client: AsyncClient):
    """GET /multimodal/capabilities"""
    resp = await client.get("/multimodal/capabilities")
    assert resp.status_code == 200
    data = resp.json()
    assert "capabilities" in data


# ── Search Config API ────────────────────────────────────────

@pytest.mark.anyio
async def test_search_status(client: AsyncClient):
    """GET /search-config/status"""
    resp = await client.get("/search-config/status")
    assert resp.status_code == 200
    data = resp.json()
    assert "layers" in data
    assert len(data["layers"]) == 5


@pytest.mark.anyio
async def test_search_test(client: AsyncClient):
    """POST /search-config/test"""
    resp = await client.post("/search-config/test")
    assert resp.status_code == 200


# ── 字段完整性检查 ──────────────────────────────────────────

@pytest.mark.anyio
async def test_chat_response_has_all_fields(client: AsyncClient):
    """ChatResponse 必须包含 conversation_id, content, tool_calls, model, latency_ms"""
    resp = await client.post("/chat", json={"message": "你好"})
    assert resp.status_code == 200
    data = resp.json()

    required_fields = ["conversation_id", "content", "tool_calls", "model", "latency_ms"]
    for field in required_fields:
        assert field in data, f"缺少字段: {field}"

    # tool_calls 必须是列表，每项必须有 name, arguments, output, success
    for tc in data["tool_calls"]:
        for f in ["name", "arguments", "output", "success"]:
            assert f in tc, f"tool_call 缺少字段: {f}"


@pytest.mark.anyio
async def test_conversation_response_has_session_key(client: AsyncClient):
    """ConversationResponse 必须包含 sessionKey"""
    resp = await client.post("/conversations", json={"title": "field-test"})
    assert resp.status_code == 200
    data = resp.json()
    assert "sessionKey" in data, "ConversationResponse 缺少 sessionKey"
    assert "id" in data
    assert "title" in data


@pytest.mark.anyio
async def test_skill_response_has_efficiency_field(client: AsyncClient):
    """SkillResponse 必须包含 efficiency（由 success_count/run_count 计算）"""
    resp = await client.get("/skills")
    assert resp.status_code == 200
    data = resp.json()
    for skill in data:
        if skill.get("run_count", 0) > 0:
            expected = round(skill.get("success_count", 0) / skill.get("run_count", 1), 2)
            assert skill.get("efficiency") == expected, \
                f"Skill {skill['name']} efficiency 计算不对: {skill.get('efficiency')} != {expected}"
