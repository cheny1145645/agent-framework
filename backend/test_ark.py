import asyncio
import sys
sys.path.insert(0, "E:/agent-framework/backend")

from app.core.llm_client import ArkResponsesClient

async def test():
    c = ArkResponsesClient(
        'https://ark.cn-beijing.volces.com/api/v3',
        'ep-20260421162206-c9h92',
        'ark-4a141f24-1e95-4d7a-9145-7c40ec208dc7-e90e8'
    )
    result = await c.chat([{'role': 'user', 'content': 'hello'}])
    open('E:/test_resp2.txt', 'w', encoding='utf-8').write(result)
    print("OK:", result[:100])

asyncio.run(test())
