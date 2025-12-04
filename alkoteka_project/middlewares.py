
import random

class SimpleProxyMiddleware:
    def __init__(self):
        self.proxies = [
            # пример: "http://12.34.56.78:8080"
        ]

    @classmethod
    def from_crawler(cls, crawler):
        return cls()

    def process_request(self, request, spider):
        if self.proxies:
            request.meta["proxy"] = random.choice(self.proxies)
