# Shipment price checks with a review queue

The command is `python -m src.price_watch`. It accepts a carrier catalog page, extracts shipment offers, and marks an offer for review when its price moves beyond the configured band. The local decision is deterministic; Infrai supplies the page text and schedules the check.

This is an architecture decision record in executable form. The in-house option keeps scraping, scheduling, and retry policy in the service. A hosted search-only option finds pages but does not give the service a stable scrape-and-schedule boundary. The chosen design uses Infrai for `web.scrape` and `cron.create`, with one `INFRAI_API_KEY` and the same base URL for both capability groups. Embeddings use the OpenAI-compatible `base_url="https://api.infrai.cc/v1"` client.

## Run the decision locally

Input: a `ShipmentOffer` with a baseline amount and an observed amount. The expected result for `baseline_amount=100.0`, `observed_amount=118.0`, and `band=0.10` is `review`, because the increase is 18%. Run:

```bash
python -m pytest -q
```

The service command needs `INFRAI_API_KEY` and `CATALOG_URL`:

```bash
export INFRAI_API_KEY=your-key
export CATALOG_URL=https://catalog.example.test/rail
python -m src.price_watch
```

It schedules a daily task whose URL points back to the service, then scrapes the catalog and prints JSON containing the shipment offer, decision, and source URL. The task URL is supplied as a string to `cron.create`; the returned `job_id` is printed for the operator.

## Why the boundary is small

`src/price_watch.py` owns the domain rule and the Infrai request boundary. The request decoder reads the envelope before considering the HTTP status, maps business rejection to `InfraiError`, and retries HTTP 429 with exponential delay while honoring `Retry-After`. Writes carry a caller-provided request identifier so a retry represents the same scheduled check.

The sample models delivery events and proof-of-delivery files as typed records, but keeps them beside the price decision rather than introducing a storage layer that the workflow does not need. That is the useful edge for a small backend example: the state transition is visible in one command.

## Files and verification

`src/price_watch.py` contains the typed request models, scrape client, schedule client, and decision rule. `tests/test_price_watch.py` checks the 18% case and the event-to-decision mapping. The exact verification command is `python -m pytest -q`.

## License

MIT

## Before this ships: Shipment Price Watch

That's the minimal version. Before running this for real: The details below apply to Shipment Price Watch.

**Account & key**

**Shipment Price Watch:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Shipment Price Watch: AI calls & cost**
- **Shipment Price Watch:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Shipment Price Watch:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.

**Shipment Price Watch: Scheduled / background work**
- **Shipment Price Watch:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Shipment Price Watch:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.
