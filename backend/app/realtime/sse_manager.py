import asyncio
from typing import Dict

class SSEManager:
    def __init__(self):
        self.queues: Dict[str, asyncio.Queue] = {}

    def start_stream(self, conversation_id: str) -> asyncio.Queue:
        q = asyncio.Queue()
        self.queues[conversation_id] = q
        return q

    async def emit(self, conversation_id: str, event: str, data: dict):
        if conversation_id in self.queues:
            await self.queues[conversation_id].put({"event": event, "data": data})
            
    def end_stream(self, conversation_id: str):
        if conversation_id in self.queues:
            self.queues[conversation_id].put_nowait(None)
            
    def remove_stream(self, conversation_id: str):
        if conversation_id in self.queues:
            del self.queues[conversation_id]

sse_manager = SSEManager()
