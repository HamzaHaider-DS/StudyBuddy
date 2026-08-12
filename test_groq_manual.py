import asyncio
from app.services.llm_service import get_chat_completion

async def main():
    result = await get_chat_completion([
        {"role": "user", "content": "Say hello in exactly 5 words."}
    ])
    print("Content:", result["content"])
    print("Tokens used:", result["tokens_used"])
    print("Response time (ms):", result["response_time_ms"])

asyncio.run(main())