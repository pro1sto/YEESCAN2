import aiohttp

class HyperliquidAPI:
    def __init__(self, url="https://api.hyperliquid.xyz/info"):
        self.url = url
        self.session = None

    async def start(self):
        if self.session is None or self.session.closed:
            timeout = aiohttp.ClientTimeout(total=15)
            self.session = aiohttp.ClientSession(timeout=timeout)

    async def post(self, payload):
        await self.start()
        async with self.session.post(self.url, json=payload) as response:
            response.raise_for_status()
            return await response.json()

    async def clearinghouse_state(self, address):
        return await self.post({"type": "clearinghouseState", "user": address})

    async def close(self):
        if self.session and not self.session.closed:
            await self.session.close()
