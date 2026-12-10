from __future__ import annotations

import json
import os
import sys
import time
import uuid
from dataclasses import asdict, dataclass
from typing import Any

import requests
from openai import OpenAI


BASE_URL = "https://api.infrai.cc/v1"
API_ORIGIN = "https://api.infrai.cc"


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class ShipmentEvent:
    tracking_id: str
    status: str
    occurred_at: str


@dataclass(frozen=True)
class ProofOfDelivery:
    tracking_id: str
    url: str
    received_by: str


@dataclass(frozen=True)
class ShipmentOffer:
    carrier: str
    lane: str
    baseline_amount: float
    observed_amount: float
    event: ShipmentEvent
    proof: ProofOfDelivery | None = None


@dataclass(frozen=True)
class PriceDecision:
    action: str
    change_ratio: float
    reason: str


def decide_price(offer: ShipmentOffer, band: float = 0.10) -> PriceDecision:
    if offer.baseline_amount <= 0:
        raise ValueError("baseline_amount must be positive")
    change = (offer.observed_amount - offer.baseline_amount) / offer.baseline_amount
    if abs(change) > band:
        return PriceDecision("review", round(change, 4), "outside configured price band")
    return PriceDecision("accept", round(change, 4), "inside configured price band")


class InfraiClient:
    def __init__(self, key: str, session: requests.Session | None = None):
        self.key = key
        self.session = session or requests.Session()
        self.headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

    def _post(self, path: str, body: dict[str, Any], request_id: str) -> dict[str, Any]:
        for attempt in range(4):
            response = self.session.request(
                "POST", f"{API_ORIGIN}{path}", headers={**self.headers, "X-Request-ID": request_id},
                json=body,
            )
            envelope = response.json()
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, response.status_code)
            if response.status_code == 429 and attempt < 3:
                retry_after = response.headers.get("Retry-After")
                time.sleep(float(retry_after) if retry_after else 2**attempt)
                continue
            return envelope["data"]
        raise RuntimeError("request retry budget exhausted")

    def scrape(self, url: str) -> dict[str, Any]:
        return self._post("/v1/web/scrape", {"url": url, "format": "text"}, str(uuid.uuid4()))

    def schedule(self, task_url: str) -> dict[str, Any]:
        return self._post("/v1/cron/create", {"cron_expr": "0 6 * * *", "task": task_url}, str(uuid.uuid4()))


def embed_lane(text: str) -> list[float]:
    client = OpenAI(api_key=os.environ["INFRAI_API_KEY"], base_url="https://api.infrai.cc/v1")
    result = client.embeddings.create(input=text, model="text-embedding-3-small")
    return result.data[0].embedding


def run() -> None:
    key = os.environ["INFRAI_API_KEY"]
    catalog_url = os.environ["CATALOG_URL"]
    client = InfraiClient(key)
    scheduled = client.schedule("https://service.example.test/check")
    page = client.scrape(catalog_url)
    offer = ShipmentOffer("catalog-carrier", "origin-destination", 100.0, 118.0, ShipmentEvent("demo-1", "in_transit", "2026-10-25T06:00:00Z"))
    print(json.dumps({"job_id": scheduled["job_id"], "source": catalog_url, "page": page, "offer": asdict(offer), "decision": asdict(decide_price(offer))}))


if __name__ == "__main__":
    run()
