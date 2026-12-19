import asyncio
import random
import time
from collections import OrderedDict
from datetime import date

import httpx


class CalendarService:
    def __init__(
        self,
        client: httpx.AsyncClient,
        attempts=3,
        cache_size=2048,
        fallback_ttl=30,
    ):
        self.client = client
        self.attempts = attempts
        self.cache_size = cache_size
        self.fallback_ttl = fallback_ttl
        self.cache = OrderedDict()
        self.lock = asyncio.Lock()

    async def is_workday(
        self, day: date
    ) -> tuple[bool, bool]:
        async with self.lock:
            cached = self.cache.get(day)

            if cached and cached[2] > time.monotonic():
                self.cache.move_to_end(day)
                return cached[0], cached[1]

            result = await self._fetch(day)

            expiry = (
                time.monotonic() + self.fallback_ttl
                if result[1]
                else float("inf")
            )

            self.cache[day] = (*result, expiry)
            self.cache.move_to_end(day)

            while len(self.cache) > self.cache_size:
                self.cache.popitem(last=False)

            return result

    async def _fetch(self, day):
        for attempt in range(self.attempts):
            retry = False

            try:
                response = await self.client.get(
                    day.strftime("%Y%m%d")
                )

                if (
                    response.status_code == 200
                    and response.text.strip() in ("0", "1")
                ):
                    return response.text.strip() == "0", False

                retry = 500 <= response.status_code < 600

            except (
                httpx.TimeoutException,
                httpx.NetworkError,
                httpx.RemoteProtocolError,
            ):
                retry = True

            except httpx.RequestError:
                break

            if not retry or attempt + 1 == self.attempts:
                break

            await asyncio.sleep(
                0.1 * 2**attempt
                + random.uniform(0, 0.05)
            )

        return day.weekday() < 5, True