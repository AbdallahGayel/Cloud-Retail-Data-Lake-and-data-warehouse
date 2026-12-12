"""Dual-Path Python Retail Order Lifecycle Event Producer (Event Contract v1.0).

Simulates realistic Brazilian e-commerce order lifecycles using real Olist catalog
reference keys (`product_id`, `seller_id`, prices, freight, states) and emits:
  1. Speed / Streaming Layer (--target eventstream | both):
     JSON lifecycle events (`order_created`, `payment_authorized`, `order_shipped`,
     `order_delivered`, `order_canceled`) to Microsoft Fabric Eventstream via the
     verified Event Hubs protocol (`azure-eventhub`).
  2. Batch / OLTP Layer (--target oltp | both):
     Parameterized INSERT/UPDATE into local SQL Server (`Cloud_Retail_Data_Lakehouse_v2`)
     and optional nested BSON reviews into MongoDB (`retail_reviews.order_reviews`)
     to exercise the Incremental Watermark pipeline end-to-end.

All simulated IDs use a valid 32-char lowercase hexadecimal prefix (`51a00000...`)
so they satisfy Silver's `^[0-9a-f]{32}$` contract while remaining cleanly
identifiable and filterable (`WHERE order_id LIKE '51a00000%'`).
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import json
import os
from pathlib import Path
import random
import re
import sys
import time
from typing import Any, Iterable
import uuid

EVENT_VERSION = "1.0"
SIM_HEX_PREFIX = "51a00000"  # 8 hex chars + 24 random hex chars = 32-char hex32 ID
HEX32_RE = re.compile(r"^[0-9a-f]{32}$")

EVENT_TYPES = (
    "order_created",
    "payment_authorized",
    "order_shipped",
    "order_delivered",
    "order_canceled",
)

PAYMENT_WEIGHTS: list[tuple[str, float]] = [
    ("credit_card", 0.7834),
    ("boleto", 0.1792),
    ("voucher", 0.0237),
    ("debit_card", 0.0137),
]

CANCEL_REASONS = (
    "customer_changed_mind",
    "payment_authorization_timeout",
    "seller_out_of_stock",
    "shipping_address_unreachable",
)

YEAR_GROWTH_WEIGHTS: dict[int, float] = {
    2019: 0.72,
    2020: 0.95,
    2021: 1.10,
    2022: 1.00,
    2023: 1.08,
    2024: 1.18,
    2025: 1.30,
    2026: 1.42,
}

MONTH_SEASONALITY_WEIGHTS: dict[int, float] = {
    1: 0.85,
    2: 0.82,
    3: 0.95,
    4: 0.92,
    5: 1.12,
    6: 0.96,
    7: 0.94,
    8: 1.02,
    9: 0.95,
    10: 1.04,
    11: 1.55,
    12: 1.32,
}

SE_S_STATES = {"SP", "RJ", "MG", "ES", "PR", "SC", "RS"}

# Fallback catalog used in CI / tests if datasets/Olist-Store CSVs are absent
FALLBACK_ITEMS: list[dict[str, Any]] = [
    {
        "product_id": "4244733e06e7ecb4970a6e2683c13e61",
        "seller_id": "48436dade18ac8b2bce089ec2a041202",
        "price": Decimal("58.90"),
        "freight_value": Decimal("13.29"),
    },
    {
        "product_id": "e5f2d52b802189ee658865ca93d83a8f",
        "seller_id": "dd7ddc04e1b6c2c614352b383efe2d36",
        "price": Decimal("239.90"),
        "freight_value": Decimal("19.93"),
    },
    {
        "product_id": "c777355d18b72b67abbeef9df44fd0fd",
        "seller_id": "5b51032eddd242adc84c38acab88f23d",
        "price": Decimal("199.00"),
        "freight_value": Decimal("17.87"),
    },
]

FALLBACK_CUSTOMERS: list[dict[str, str]] = [
    {"zip_prefix": "01310", "city": "sao paulo", "state": "SP"},
    {"zip_prefix": "20040", "city": "rio de janeiro", "state": "RJ"},
    {"zip_prefix": "30130", "city": "belo horizonte", "state": "MG"},
    {"zip_prefix": "80010", "city": "curitiba", "state": "PR"},
    {"zip_prefix": "90010", "city": "porto alegre", "state": "RS"},
]


def redact_secret(value: str | None) -> str:
    """Redact credentials in Event Hubs, ODBC, or MongoDB connection strings."""
    if not value:
        return "<unset>"
    redacted = re.sub(
        r"(SharedAccessKey|Pwd|Password)=([^;]+)",
        r"\1=***REDACTED***",
        value,
        flags=re.IGNORECASE,
    )
    redacted = re.sub(r"(mongodb(?:\+srv)?://[^:/@\s]+:)([^@\s]+)(@)", r"\1***REDACTED***\3", redacted)
    return redacted


def load_dotenv_file(env_path: Path) -> None:
    """Load KEY=VALUE pairs from a local .env file without overriding existing env vars."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def make_sim_hex32(rng: random.Random, prefix: str = SIM_HEX_PREFIX) -> str:
    """Generate a deterministic 32-char lowercase hex ID starting with SIM_HEX_PREFIX."""
    rem = 32 - len(prefix)
    tail = "".join(rng.choices("0123456789abcdef", k=rem))
    return f"{prefix}{tail}"


def _q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass
class OlistReferenceCatalog:
    """Lightweight in-memory sample of real Olist products, sellers, and geographies."""

    items: list[dict[str, Any]]
    customers: list[dict[str, str]]
    source: str

    @classmethod
    def load(
        cls,
        dataset_dir: Path,
        max_rows: int = 5000,
    ) -> "OlistReferenceCatalog":
        items_csv = dataset_dir / "olist_order_items_dataset.csv"
        cust_csv = dataset_dir / "olist_customers_dataset.csv"

        items: list[dict[str, Any]] = []
        customers: list[dict[str, str]] = []

        if items_csv.exists():
            with items_csv.open("r", encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                for idx, row in enumerate(reader):
                    if idx >= max_rows:
                        break
                    pid = (row.get("product_id") or "").strip()
                    sid = (row.get("seller_id") or "").strip()
                    if not (HEX32_RE.match(pid) and HEX32_RE.match(sid)):
                        continue
                    try:
                        price = _q2(Decimal(row["price"]))
                        freight = _q2(Decimal(row["freight_value"]))
                    except Exception:
                        continue
                    if price > 0 and freight >= 0:
                        items.append(
                            {
                                "product_id": pid,
                                "seller_id": sid,
                                "price": price,
                                "freight_value": freight,
                            }
                        )

        if cust_csv.exists():
            with cust_csv.open("r", encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                for idx, row in enumerate(reader):
                    if idx >= max_rows:
                        break
                    z = (row.get("customer_zip_code_prefix") or "").strip().zfill(5)
                    city = (row.get("customer_city") or "").strip().lower()
                    state = (row.get("customer_state") or "").strip().upper()
                    if len(z) == 5 and z.isdigit() and len(state) == 2 and city:
                        customers.append({"zip_prefix": z, "city": city, "state": state})

        if items and customers:
            return cls(items=items, customers=customers, source=str(dataset_dir))
        return cls(
            items=list(FALLBACK_ITEMS),
            customers=list(FALLBACK_CUSTOMERS),
            source="fallback_embedded",
        )


def _weighted_choice(rng: random.Random, weighted: list[tuple[str, float]]) -> str:
    r = rng.random()
    acc = 0.0
    for val, w in weighted:
        acc += w
        if r <= acc:
            return val
    return weighted[-1][0]


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_cli_date(date_str: str, is_end: bool = False) -> datetime:
    """Parse YYYY-MM-DD into a UTC datetime (end of day 23:59:59 when is_end=True)."""
    parsed = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    if is_end:
        return parsed.replace(hour=23, minute=59, second=59)
    return parsed


def sample_historical_timestamp(
    rng: random.Random,
    start_dt: datetime,
    end_dt: datetime,
) -> datetime:
    """Sample a UTC timestamp within [start_dt, end_dt] weighted by yearly growth and seasonality."""
    s_utc = _ensure_utc(start_dt)
    e_utc = _ensure_utc(end_dt)
    if s_utc > e_utc:
        raise ValueError(f"start_dt ({s_utc}) must be <= end_dt ({e_utc})")

    month_windows: list[tuple[datetime, datetime, float]] = []
    cur_y, cur_m = s_utc.year, s_utc.month
    while (cur_y, cur_m) <= (e_utc.year, e_utc.month):
        m_start = datetime(cur_y, cur_m, 1, 0, 0, 0, tzinfo=timezone.utc)
        next_y, next_m = (cur_y + 1, 1) if cur_m == 12 else (cur_y, cur_m + 1)
        m_end = datetime(next_y, next_m, 1, 0, 0, 0, tzinfo=timezone.utc) - timedelta(seconds=1)
        win_start = max(s_utc, m_start)
        win_end = min(e_utc, m_end)
        if win_start <= win_end:
            weight = YEAR_GROWTH_WEIGHTS.get(cur_y, 1.0) * MONTH_SEASONALITY_WEIGHTS[cur_m]
            month_windows.append((win_start, win_end, weight))
        cur_y, cur_m = next_y, next_m

    weights = [w[2] for w in month_windows]
    win_start, win_end, _ = rng.choices(month_windows, weights=weights, k=1)[0]
    span_secs = int((win_end - win_start).total_seconds())
    offset = rng.randint(0, span_secs) if span_secs > 0 else 0
    return win_start + timedelta(seconds=offset)


@dataclass
class SimulatedOrder:
    """Full order bundle containing both its Eventstream lifecycle events and OLTP rows."""

    order_id: str
    sim_tag: str
    customer_id: str
    customer_unique_id: str
    customer_zip_prefix: str
    customer_city: str
    customer_state: str
    product_id: str
    seller_id: str
    item_qty: int
    unit_price: Decimal
    freight_value: Decimal
    payment_type: str
    payment_installments: int
    final_status: str
    events: list[dict[str, Any]]
    is_chaos_injected: bool
    order_items: list[dict[str, Any]] | None = None
    payments: list[dict[str, Any]] | None = None
    oltp_timestamps: dict[str, datetime | None] | None = None
    is_late_delivery: bool = False


def generate_historical_order(
    catalog: OlistReferenceCatalog,
    rng: random.Random,
    seq_num: int,
    start_dt: datetime,
    end_dt: datetime,
    cancel_rate: float = 0.03,
    late_delivery_rate: float = 0.09,
    repeat_customer_pool: list[str] | None = None,
    repeat_customer_rate: float = 0.14,
) -> SimulatedOrder:
    """Generate a historical multi-year retail order with realistic SLA & repeat-customer patterns."""
    e_utc = _ensure_utc(end_dt)
    t_purchase = sample_historical_timestamp(rng, start_dt, end_dt)
    t_approved = min(e_utc, t_purchase + timedelta(minutes=rng.randint(15, 1440)))

    geo = rng.choice(catalog.customers)
    order_id = make_sim_hex32(rng)
    customer_id = make_sim_hex32(rng)

    if repeat_customer_pool and rng.random() < repeat_customer_rate:
        customer_unique_id = rng.choice(repeat_customer_pool)
        # 30% chance a returning customer moved/ordered to a newly sampled city/state (exercises SCD2)
        if rng.random() < 0.30:
            geo = rng.choice(catalog.customers)
    else:
        customer_unique_id = make_sim_hex32(rng)
        if repeat_customer_pool is not None and len(repeat_customer_pool) < 2500:
            repeat_customer_pool.append(customer_unique_id)

    sim_tag = f"SIM-{t_purchase.strftime('%Y%m%d')}-{seq_num:05d}"

    basket_size = rng.choices([1, 2, 3], weights=[0.85, 0.11, 0.04], k=1)[0]
    sampled_items = [rng.choice(catalog.items) for _ in range(basket_size)]
    ship_limit_dt = (t_purchase + timedelta(days=rng.randint(4, 7))).replace(tzinfo=None)
    order_items: list[dict[str, Any]] = []
    order_total = Decimal("0.00")
    for idx, it in enumerate(sampled_items, start=1):
        price = _q2(Decimal(it["price"]))
        freight = _q2(Decimal(it["freight_value"]))
        order_total += price + freight
        order_items.append(
            {
                "order_item_id": idx,
                "product_id": it["product_id"],
                "seller_id": it["seller_id"],
                "shipping_limit_date": ship_limit_dt,
                "price": price,
                "freight_value": freight,
            }
        )
    order_total = _q2(order_total)

    primary_pay_type = _weighted_choice(rng, PAYMENT_WEIGHTS)
    installments = (
        rng.choices([1, 2, 3, 4, 6, 8, 10], weights=[0.30, 0.16, 0.16, 0.12, 0.10, 0.08, 0.08], k=1)[0]
        if primary_pay_type == "credit_card"
        else 1
    )

    payments: list[dict[str, Any]] = []
    if rng.random() < 0.05 and order_total >= Decimal("20.00"):
        voucher_pct = Decimal(str(rng.uniform(0.15, 0.40)))
        voucher_val = _q2(order_total * voucher_pct)
        remainder_val = _q2(order_total - voucher_val)
        if voucher_val > Decimal("0.00") and remainder_val > Decimal("0.00"):
            payments.append(
                {
                    "payment_sequential": 1,
                    "payment_type": "voucher",
                    "payment_installments": 1,
                    "payment_value": voucher_val,
                }
            )
            payments.append(
                {
                    "payment_sequential": 2,
                    "payment_type": "credit_card",
                    "payment_installments": installments if primary_pay_type == "credit_card" else rng.choice([1, 2, 3]),
                    "payment_value": remainder_val,
                }
            )
    if not payments:
        payments.append(
            {
                "payment_sequential": 1,
                "payment_type": primary_pay_type,
                "payment_installments": installments,
                "payment_value": order_total,
            }
        )

    est_days = rng.randint(10, 15) if geo["state"] in SE_S_STATES else rng.randint(15, 23)
    t_estimated = t_purchase + timedelta(days=est_days)

    canceled = rng.random() < cancel_rate
    cancel_reason = rng.choice(CANCEL_REASONS) if canceled else None
    t_carrier: datetime | None = None
    t_delivered: datetime | None = None
    is_late = False

    if canceled:
        final_status = "canceled"
        steps: list[tuple[str, datetime, str | None]] = [
            ("order_created", t_purchase, None),
            ("order_canceled", min(e_utc, t_purchase + timedelta(hours=rng.randint(1, 24))), cancel_reason),
        ]
    else:
        t_carrier_cand = t_approved + timedelta(days=rng.randint(1, 4), hours=rng.randint(1, 12))
        if t_carrier_cand > e_utc:
            final_status = "processing"
            steps = [
                ("order_created", t_purchase, None),
                ("payment_authorized", t_approved, None),
            ]
        else:
            t_carrier = t_carrier_cand
            is_late_cand = rng.random() < late_delivery_rate
            if is_late_cand:
                t_deliv_cand = t_estimated + timedelta(days=rng.randint(1, 11), hours=rng.randint(1, 18))
            else:
                deliv_days = max(2, min(est_days - 1, rng.randint(3, 12)))
                t_deliv_cand = max(t_carrier + timedelta(hours=12), t_purchase + timedelta(days=deliv_days))
                if t_deliv_cand > t_estimated:
                    t_deliv_cand = max(t_carrier + timedelta(minutes=30), t_estimated - timedelta(hours=1))

            if t_deliv_cand > e_utc:
                final_status = "shipped"
                steps = [
                    ("order_created", t_purchase, None),
                    ("payment_authorized", t_approved, None),
                    ("order_shipped", t_carrier, None),
                ]
            else:
                t_delivered = t_deliv_cand
                is_late = t_delivered > t_estimated
                final_status = "delivered"
                steps = [
                    ("order_created", t_purchase, None),
                    ("payment_authorized", t_approved, None),
                    ("order_shipped", t_carrier, None),
                    ("order_delivered", t_delivered, None),
                ]

    first_item = order_items[0]
    events: list[dict[str, Any]] = []
    for ev_type, ev_ts, ev_cancel_reason in steps:
        event_id = str(uuid.UUID(int=rng.getrandbits(128), version=4))
        events.append(
            {
                "event_id": event_id,
                "event_version": EVENT_VERSION,
                "event_type": ev_type,
                "event_timestamp": ev_ts.isoformat().replace("+00:00", "Z"),
                "order_id": order_id,
                "sim_tag": sim_tag,
                "customer_id": customer_id,
                "customer_state": geo["state"],
                "customer_city": geo["city"],
                "product_id": first_item["product_id"],
                "seller_id": first_item["seller_id"],
                "item_qty": len(order_items),
                "unit_price": float(first_item["price"]),
                "freight_value": float(first_item["freight_value"]),
                "total_amount": float(order_total),
                "payment_type": payments[0]["payment_type"],
                "payment_installments": payments[0]["payment_installments"],
                "cancel_reason": ev_cancel_reason,
                "is_synthetic": True,
                "is_chaos_injected": False,
            }
        )

    oltp_timestamps: dict[str, datetime | None] = {
        "purchase": t_purchase.replace(tzinfo=None),
        "approved": t_approved.replace(tzinfo=None) if t_approved else None,
        "carrier": t_carrier.replace(tzinfo=None) if t_carrier else None,
        "delivered": t_delivered.replace(tzinfo=None) if t_delivered else None,
        "estimated": t_estimated.replace(tzinfo=None),
    }

    return SimulatedOrder(
        order_id=order_id,
        sim_tag=sim_tag,
        customer_id=customer_id,
        customer_unique_id=customer_unique_id,
        customer_zip_prefix=geo["zip_prefix"],
        customer_city=geo["city"],
        customer_state=geo["state"],
        product_id=first_item["product_id"],
        seller_id=first_item["seller_id"],
        item_qty=len(order_items),
        unit_price=first_item["price"],
        freight_value=first_item["freight_value"],
        payment_type=payments[0]["payment_type"],
        payment_installments=payments[0]["payment_installments"],
        final_status=final_status,
        events=events,
        is_chaos_injected=False,
        order_items=order_items,
        payments=payments,
        oltp_timestamps=oltp_timestamps,
        is_late_delivery=is_late,
    )


def generate_order_lifecycle(
    catalog: OlistReferenceCatalog,
    rng: random.Random,
    seq_num: int,
    base_time: datetime | None = None,
    cancel_rate: float = 0.10,
    chaos_rate: float = 0.0,
) -> SimulatedOrder:
    """Generate one realistic order and its ordered lifecycle events (Contract v1.0)."""
    t0 = base_time or datetime.now(timezone.utc)
    if t0.tzinfo is None:
        t0 = t0.replace(tzinfo=timezone.utc)

    item = rng.choice(catalog.items)
    geo = rng.choice(catalog.customers)

    order_id = make_sim_hex32(rng)
    customer_id = make_sim_hex32(rng)
    customer_unique_id = make_sim_hex32(rng)
    sim_tag = f"SIM-{t0.strftime('%Y%m%d')}-{seq_num:05d}"

    item_qty = rng.choices([1, 2, 3], weights=[0.88, 0.09, 0.03], k=1)[0]
    unit_price: Decimal = item["price"]
    freight_value: Decimal = item["freight_value"]
    payment_type = _weighted_choice(rng, PAYMENT_WEIGHTS)
    installments = (
        rng.choices([1, 2, 3, 4, 6, 8, 10], weights=[0.30, 0.16, 0.16, 0.12, 0.10, 0.08, 0.08], k=1)[0]
        if payment_type == "credit_card"
        else 1
    )

    is_chaos = chaos_rate > 0.0 and rng.random() < chaos_rate
    if is_chaos:
        # Deliberate anomaly for quarantine testing (negative price)
        unit_price = _q2(-abs(unit_price))

    total_amount = _q2((unit_price + freight_value) * item_qty)

    canceled = rng.random() < cancel_rate
    cancel_reason = rng.choice(CANCEL_REASONS) if canceled else None
    cancel_after_auth = canceled and rng.random() < 0.5

    # Build ordered lifecycle steps with monotonically increasing UTC timestamps
    steps: list[tuple[str, datetime, str | None]] = [
        ("order_created", t0, None),
    ]
    if canceled and not cancel_after_auth:
        steps.append(("order_canceled", t0 + timedelta(seconds=rng.randint(5, 45)), cancel_reason))
        final_status = "canceled"
    elif canceled and cancel_after_auth:
        t_auth = t0 + timedelta(seconds=rng.randint(3, 20))
        steps.append(("payment_authorized", t_auth, None))
        steps.append(("order_canceled", t_auth + timedelta(seconds=rng.randint(10, 60)), cancel_reason))
        final_status = "canceled"
    else:
        t_auth = t0 + timedelta(seconds=rng.randint(3, 20))
        t_ship = t_auth + timedelta(seconds=rng.randint(15, 90))
        t_deliv = t_ship + timedelta(seconds=rng.randint(20, 120))
        steps.append(("payment_authorized", t_auth, None))
        steps.append(("order_shipped", t_ship, None))
        steps.append(("order_delivered", t_deliv, None))
        final_status = "delivered"

    events: list[dict[str, Any]] = []
    for ev_type, ev_ts, ev_cancel_reason in steps:
        event_id = str(uuid.UUID(int=rng.getrandbits(128), version=4))
        events.append(
            {
                "event_id": event_id,
                "event_version": EVENT_VERSION,
                "event_type": ev_type,
                "event_timestamp": ev_ts.isoformat().replace("+00:00", "Z"),
                "order_id": order_id,
                "sim_tag": sim_tag,
                "customer_id": customer_id,
                "customer_state": geo["state"],
                "customer_city": geo["city"],
                "product_id": item["product_id"],
                "seller_id": item["seller_id"],
                "item_qty": item_qty,
                "unit_price": float(unit_price),
                "freight_value": float(freight_value),
                "total_amount": float(total_amount),
                "payment_type": payment_type,
                "payment_installments": installments,
                "cancel_reason": ev_cancel_reason,
                "is_synthetic": True,
                "is_chaos_injected": is_chaos,
            }
        )

    return SimulatedOrder(
        order_id=order_id,
        sim_tag=sim_tag,
        customer_id=customer_id,
        customer_unique_id=customer_unique_id,
        customer_zip_prefix=geo["zip_prefix"],
        customer_city=geo["city"],
        customer_state=geo["state"],
        product_id=item["product_id"],
        seller_id=item["seller_id"],
        item_qty=item_qty,
        unit_price=unit_price,
        freight_value=freight_value,
        payment_type=payment_type,
        payment_installments=installments,
        final_status=final_status,
        events=events,
        is_chaos_injected=is_chaos,
    )


class EventStreamPublisher:
    """Publishes JSON events to Microsoft Fabric Eventstream via Event Hubs protocol."""

    def __init__(self, conn_str: str, eventhub_name: str | None = None, client: Any = None) -> None:
        self.conn_str = conn_str
        self.eventhub_name = eventhub_name or None
        self._client = client

    def _get_client(self) -> Any:
        if self._client is None:
            from azure.eventhub import EventHubProducerClient

            kwargs: dict[str, Any] = {"conn_str": self.conn_str}
            if self.eventhub_name:
                kwargs["eventhub_name"] = self.eventhub_name
            self._client = EventHubProducerClient.from_connection_string(**kwargs)
        return self._client

    def publish_events(self, events: Iterable[dict[str, Any]]) -> int:
        from azure.eventhub import EventData

        client = self._get_client()
        sent = 0
        batch = client.create_batch()
        batch_count = 0
        for ev in events:
            payload = EventData(json.dumps(ev, ensure_ascii=False))
            try:
                batch.add(payload)
                batch_count += 1
            except ValueError:
                if batch_count > 0:
                    client.send_batch(batch)
                    sent += batch_count
                batch = client.create_batch()
                batch.add(payload)
                batch_count = 1
        if batch_count > 0:
            client.send_batch(batch)
            sent += batch_count
        return sent

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None


def build_mongo_review_doc(order: SimulatedOrder, rng: random.Random) -> dict[str, Any] | None:
    """Build a schema-validated MongoDB review doc correlated with delivery SLA/outcome."""
    if order.final_status == "delivered":
        if rng.random() >= 0.96:
            return None
        if order.is_late_delivery:
            weights = [0.08, 0.10, 0.17, 0.25, 0.40]
            title_good, title_bad = "Late Delivery - Fair Product", "Delayed Delivery Issue"
        else:
            weights = [0.62, 0.22, 0.08, 0.04, 0.04]
            title_good, title_bad = "Fast Simulated Delivery", "Quality / Expectation Issue"
    elif order.final_status == "canceled":
        if rng.random() >= 0.40:
            return None
        weights = [0.02, 0.03, 0.10, 0.20, 0.65]
        title_good, title_bad = "Canceled Order Feedback", "Order Canceled Before Delivery"
    else:
        return None

    review_score = int(rng.choices([5, 4, 3, 2, 1], weights=weights, k=1)[0])
    review_id = make_sim_hex32(rng)
    now_utc = datetime.now(timezone.utc)

    ts_map = order.oltp_timestamps or {}
    t_ref = ts_map.get("delivered") or ts_map.get("purchase")
    if t_ref is None and order.events:
        t_ref = datetime.fromisoformat(order.events[-1]["event_timestamp"].replace("Z", "+00:00")).replace(tzinfo=None)
    if t_ref is None:
        t_ref = datetime.now(timezone.utc).replace(tzinfo=None)

    t_create = t_ref + timedelta(days=rng.randint(0, 2), hours=rng.randint(0, 12))
    t_answer = t_create + timedelta(hours=rng.randint(1, 48))

    return {
        "_id": f"{review_id}::{order.order_id}",
        "review_id": review_id,
        "order_id": order.order_id,
        "review_score": review_score,
        "comment": {
            "title": title_good if review_score >= 4 else title_bad,
            "message": f"Synthetic review for {order.sim_tag} ({order.customer_state}, late={order.is_late_delivery})",
        },
        "timestamps": {
            "review_creation_date_raw": t_create.strftime("%Y-%m-%d %H:%M:%S"),
            "review_answer_timestamp_raw": t_answer.strftime("%Y-%m-%d %H:%M:%S"),
            "loaded_at": now_utc,
            "source_timezone_note": "utc_simulated_event",
        },
        "source_lineage": {
            "source_system": "python_retail_simulator",
            "source_file": f"simulator://{order.sim_tag}",
            "source_file_sha256": "0" * 64,
            "source_row_number": 1,
            "ingestion_run_id": order.sim_tag,
            "sim_tag": order.sim_tag,
            "ingested_at_utc": now_utc,
            "schema_version": EVENT_VERSION,
        },
    }


class OltpWriter:
    """Writes simulated SIM orders into SQL Server and optional delivered/canceled reviews into MongoDB."""

    _SQL_INSERT_CUSTOMER = """
        INSERT INTO dbo.customers
            (customer_id, customer_unique_id, customer_zip_code_prefix, customer_city, customer_state)
        VALUES (?, ?, ?, ?, ?)
    """
    _SQL_INSERT_ORDER = """
        INSERT INTO dbo.orders
            (order_id, customer_id, order_status, order_purchase_timestamp,
             order_approved_at, order_delivered_carrier_date,
             order_delivered_customer_date, order_estimated_delivery_date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """
    _SQL_INSERT_ITEM = """
        INSERT INTO dbo.order_items
            (order_id, order_item_id, product_id, seller_id,
             shipping_limit_date, price, freight_value)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """
    _SQL_INSERT_PAYMENT = """
        INSERT INTO dbo.order_payments
            (order_id, payment_sequential, payment_type, payment_installments, payment_value)
        VALUES (?, ?, ?, ?, ?)
    """

    def __init__(
        self,
        sql_odbc_conn_str: str,
        mongo_uri: str | None = None,
        mongo_db: str = "retail_reviews",
        mongo_collection: str = "order_reviews",
        with_reviews: bool = True,
    ) -> None:
        import pyodbc

        self._sql_conn = pyodbc.connect(sql_odbc_conn_str, autocommit=False)
        self._with_reviews = with_reviews and bool(mongo_uri)
        self._mongo_client = None
        self._mongo_col = None
        if self._with_reviews and mongo_uri:
            from pymongo import MongoClient

            self._mongo_client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
            self._mongo_col = self._mongo_client[mongo_db][mongo_collection]

    @staticmethod
    def _extract_sql_rows(
        order: SimulatedOrder,
    ) -> tuple[tuple[Any, ...], tuple[Any, ...], list[tuple[Any, ...]], list[tuple[Any, ...]]]:
        if order.oltp_timestamps is not None:
            t_purchase = order.oltp_timestamps["purchase"]
            t_approved = order.oltp_timestamps.get("approved")
            t_carrier = order.oltp_timestamps.get("carrier")
            t_delivered = order.oltp_timestamps.get("delivered")
            t_estimated = order.oltp_timestamps.get("estimated") or (t_purchase + timedelta(days=7))
        else:
            ev_by_type = {
                e["event_type"]: datetime.fromisoformat(e["event_timestamp"].replace("Z", "+00:00")).replace(tzinfo=None)
                for e in order.events
            }
            t_purchase = ev_by_type["order_created"]
            t_approved = ev_by_type.get("payment_authorized")
            t_carrier = ev_by_type.get("order_shipped")
            t_delivered = ev_by_type.get("order_delivered")
            t_estimated = t_purchase + timedelta(days=7)

        customer_row = (
            order.customer_id,
            order.customer_unique_id,
            order.customer_zip_prefix,
            order.customer_city,
            order.customer_state,
        )
        order_row = (
            order.order_id,
            order.customer_id,
            order.final_status,
            t_purchase,
            t_approved,
            t_carrier,
            t_delivered,
            t_estimated,
        )

        if order.order_items is not None:
            item_rows = [
                (
                    order.order_id,
                    it["order_item_id"],
                    it["product_id"],
                    it["seller_id"],
                    it["shipping_limit_date"],
                    it["price"],
                    it["freight_value"],
                )
                for it in order.order_items
            ]
        else:
            item_rows = [
                (
                    order.order_id,
                    item_idx,
                    order.product_id,
                    order.seller_id,
                    t_purchase + timedelta(days=3),
                    order.unit_price,
                    order.freight_value,
                )
                for item_idx in range(1, order.item_qty + 1)
            ]

        if order.payments is not None:
            payment_rows = [
                (
                    order.order_id,
                    pay["payment_sequential"],
                    pay["payment_type"],
                    pay["payment_installments"],
                    pay["payment_value"],
                )
                for pay in order.payments
            ]
        else:
            total_pay = _q2((order.unit_price + order.freight_value) * order.item_qty)
            payment_rows = [
                (
                    order.order_id,
                    1,
                    order.payment_type,
                    order.payment_installments,
                    total_pay,
                )
            ]

        return customer_row, order_row, item_rows, payment_rows

    def write_orders_batch(self, orders: list[SimulatedOrder], rng: random.Random) -> dict[str, int]:
        """Insert a batch of simulated orders into SQL Server (executemany) and MongoDB (insert_many)."""
        if not orders:
            return {"sql_orders": 0, "sql_items": 0, "sql_payments": 0, "mongo_reviews": 0}

        customer_rows: list[tuple[Any, ...]] = []
        order_rows: list[tuple[Any, ...]] = []
        item_rows: list[tuple[Any, ...]] = []
        payment_rows: list[tuple[Any, ...]] = []

        for order in orders:
            c_row, o_row, i_rows, p_rows = self._extract_sql_rows(order)
            customer_rows.append(c_row)
            order_rows.append(o_row)
            item_rows.extend(i_rows)
            payment_rows.extend(p_rows)

        cur = self._sql_conn.cursor()
        if hasattr(cur, "fast_executemany"):
            cur.fast_executemany = True

        try:
            cur.executemany(self._SQL_INSERT_CUSTOMER, customer_rows)
            cur.executemany(self._SQL_INSERT_ORDER, order_rows)
            if item_rows:
                cur.executemany(self._SQL_INSERT_ITEM, item_rows)
            if payment_rows:
                cur.executemany(self._SQL_INSERT_PAYMENT, payment_rows)
            self._sql_conn.commit()
        except Exception:
            self._sql_conn.rollback()
            raise
        finally:
            if hasattr(cur, "close"):
                cur.close()

        reviews_written = 0
        if self._with_reviews and self._mongo_col is not None:
            docs: list[dict[str, Any]] = []
            for order in orders:
                doc = build_mongo_review_doc(order, rng)
                if doc is not None:
                    docs.append(doc)
            if docs:
                self._mongo_col.insert_many(docs, ordered=True)
                reviews_written = len(docs)

        return {
            "sql_orders": len(order_rows),
            "sql_items": len(item_rows),
            "sql_payments": len(payment_rows),
            "mongo_reviews": reviews_written,
        }

    def write_order(self, order: SimulatedOrder, rng: random.Random) -> dict[str, int]:
        """Insert a single simulated customer, order, items, payment (and optional MongoDB review)."""
        c_row, o_row, i_rows, p_rows = self._extract_sql_rows(order)
        cur = self._sql_conn.cursor()
        try:
            cur.execute(self._SQL_INSERT_CUSTOMER, *c_row)
            cur.execute(self._SQL_INSERT_ORDER, *o_row)
            for i_row in i_rows:
                cur.execute(self._SQL_INSERT_ITEM, *i_row)
            for p_row in p_rows:
                cur.execute(self._SQL_INSERT_PAYMENT, *p_row)
            self._sql_conn.commit()
        except Exception:
            self._sql_conn.rollback()
            raise

        reviews_written = 0
        if self._with_reviews and self._mongo_col is not None:
            # Keep backward compatibility: single-order live events always produce a review if delivered
            if order.oltp_timestamps is None and order.final_status == "delivered":
                rng_score = random.Random(rng.getrandbits(32))
                doc = build_mongo_review_doc(order, rng_score)
                if doc is None:
                    # Force review creation on live delivered order if sampled out by 96% gate
                    saved = order.oltp_timestamps
                    order.oltp_timestamps = {"delivered": o_row[6], "purchase": o_row[3]}
                    while doc is None:
                        doc = build_mongo_review_doc(order, rng_score)
                    order.oltp_timestamps = saved
            else:
                doc = build_mongo_review_doc(order, rng)
            if doc is not None:
                self._mongo_col.insert_one(doc)
                reviews_written = 1

        return {
            "sql_orders": 1,
            "sql_items": len(i_rows),
            "sql_payments": len(p_rows),
            "mongo_reviews": reviews_written,
        }

    def close(self) -> None:
        if self._sql_conn is not None:
            self._sql_conn.close()
        if self._mongo_client is not None:
            self._mongo_client.close()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Dual-Path Retail Order Lifecycle Event Producer (Fabric Eventstream + Optional OLTP)."
    )
    parser.add_argument(
        "--target",
        choices=("eventstream", "oltp", "both"),
        default="eventstream",
        help="Destination path: Fabric Eventstream, local OLTP (SQL Server + MongoDB), or both.",
    )
    parser.add_argument(
        "--mode",
        choices=("burst", "live"),
        default="burst",
        help="'burst' emits all orders immediately; 'live' paces emissions by --interval-sec.",
    )
    parser.add_argument(
        "--orders",
        type=int,
        default=10,
        help="Number of simulated orders to generate (0 = run continuously in live mode until Ctrl+C).",
    )
    parser.add_argument(
        "--interval-sec",
        type=float,
        default=2.0,
        help="Delay in seconds between orders in 'live' mode (default: 2.0).",
    )
    parser.add_argument(
        "--cancel-rate",
        type=float,
        default=0.10,
        help="Probability (0.0–1.0) that a simulated order ends in 'order_canceled' (default: 0.10).",
    )
    parser.add_argument(
        "--chaos-rate",
        type=float,
        default=0.0,
        help="Probability (0.0–1.0) of injecting an intentional anomaly for quarantine testing (default: 0.0).",
    )
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=Path("datasets/Olist-Store"),
        help="Directory containing Olist CSVs for sampling real product_id/seller_id/geo values.",
    )
    parser.add_argument(
        "--out-jsonl",
        type=Path,
        default=None,
        help="Optional local JSONL file path to mirror emitted events for inspection.",
    )
    parser.add_argument(
        "--with-reviews",
        action="store_true",
        help="When --target includes oltp, also insert MongoDB review docs for delivered/canceled orders.",
    )
    parser.add_argument(
        "--start-date",
        type=str,
        default=None,
        help="Optional historical backfill start date (YYYY-MM-DD, inclusive).",
    )
    parser.add_argument(
        "--end-date",
        type=str,
        default=None,
        help="Optional historical backfill end date (YYYY-MM-DD, inclusive).",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=500,
        help="OLTP batch flush size for burst historical writes (default: 500).",
    )
    parser.add_argument(
        "--late-delivery-rate",
        type=float,
        default=0.09,
        help="Probability (0.0–1.0) of late delivery in historical backfill mode (default: 0.09).",
    )
    parser.add_argument(
        "--repeat-customer-rate",
        type=float,
        default=0.14,
        help="Probability (0.0–1.0) of reusing an existing customer_unique_id in backfill mode (default: 0.14).",
    )
    parser.add_argument("--seed", type=int, default=None, help="Optional RNG seed for reproducibility.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate and validate events locally without connecting to Fabric, SQL Server, or MongoDB.",
    )
    return parser.parse_args(argv)


def run_producer(args: argparse.Namespace) -> dict[str, Any]:
    load_dotenv_file(Path(".env"))
    rng = random.Random(args.seed)
    catalog = OlistReferenceCatalog.load(args.dataset_dir)

    start_date_str = getattr(args, "start_date", None)
    end_date_str = getattr(args, "end_date", None)
    if bool(start_date_str) != bool(end_date_str):
        raise ValueError("Both --start-date and --end-date must be provided together.")

    historical_mode = bool(start_date_str and end_date_str)
    start_dt: datetime | None = None
    end_dt: datetime | None = None
    if historical_mode:
        start_dt = parse_cli_date(start_date_str, is_end=False)
        end_dt = parse_cli_date(end_date_str, is_end=True)
        if start_dt > end_dt:
            raise ValueError(f"--start-date ({start_date_str}) must be <= --end-date ({end_date_str}).")
        if args.orders <= 0:
            raise ValueError("--orders must be > 0 when using --start-date / --end-date.")

    batch_size = max(1, int(getattr(args, "batch_size", 500)))
    late_delivery_rate = float(getattr(args, "late_delivery_rate", 0.09))
    repeat_customer_rate = float(getattr(args, "repeat_customer_rate", 0.14))
    repeat_customer_pool: list[str] = []

    es_publisher: EventStreamPublisher | None = None
    oltp_writer: OltpWriter | None = None

    if not args.dry_run:
        if args.target in ("eventstream", "both"):
            es_conn = os.environ.get("FABRIC_EVENTSTREAM_CONNECTION_STRING", "").strip()
            es_hub = os.environ.get("FABRIC_EVENTSTREAM_EVENTHUB_NAME", "").strip() or None
            if not es_conn:
                raise RuntimeError(
                    "FABRIC_EVENTSTREAM_CONNECTION_STRING is not set. Set it in .env or environment, or run with --dry-run."
                )
            es_publisher = EventStreamPublisher(es_conn, eventhub_name=es_hub)

        if args.target in ("oltp", "both"):
            sql_conn = os.environ.get("SQLSERVER_ODBC_CONNECTION_STRING", "").strip()
            if not sql_conn:
                raise RuntimeError(
                    "SQLSERVER_ODBC_CONNECTION_STRING is not set. Set it in .env or environment, or run with --dry-run."
                )
            mongo_uri = os.environ.get("MONGODB_URI", "").strip() or None
            mongo_db = os.environ.get("MONGODB_DATABASE", "retail_reviews")
            mongo_col = os.environ.get("MONGODB_COLLECTION", "order_reviews")
            oltp_writer = OltpWriter(
                sql_odbc_conn_str=sql_conn,
                mongo_uri=mongo_uri,
                mongo_db=mongo_db,
                mongo_collection=mongo_col,
                with_reviews=args.with_reviews,
            )

    out_fh = None
    if args.out_jsonl:
        args.out_jsonl.parent.mkdir(parents=True, exist_ok=True)
        out_fh = args.out_jsonl.open("a", encoding="utf-8")

    summary: dict[str, Any] = {
        "mode": args.mode,
        "target": args.target,
        "dry_run": args.dry_run,
        "historical_backfill": historical_mode,
        "catalog_source": catalog.source,
        "catalog_items_loaded": len(catalog.items),
        "orders_generated": 0,
        "events_generated": 0,
        "events_published_eventstream": 0,
        "oltp_orders_written": 0,
        "oltp_items_written": 0,
        "oltp_payments_written": 0,
        "oltp_reviews_written": 0,
        "canceled_orders": 0,
        "late_deliveries": 0,
        "chaos_orders": 0,
        "year_counts": {},
        "sample_event": None,
    }

    oltp_buffer: list[SimulatedOrder] = []
    use_batch_oltp = (args.target == "oltp" and args.mode == "burst")

    def _flush_oltp_buffer() -> None:
        if not oltp_buffer or oltp_writer is None:
            return
        res = oltp_writer.write_orders_batch(oltp_buffer, rng=rng)
        summary["oltp_orders_written"] += res["sql_orders"]
        summary["oltp_items_written"] += res["sql_items"]
        summary["oltp_payments_written"] += res["sql_payments"]
        summary["oltp_reviews_written"] += res["mongo_reviews"]
        oltp_buffer.clear()

    try:
        seq = 0
        while True:
            if args.orders > 0 and seq >= args.orders:
                break
            seq += 1
            if historical_mode:
                assert start_dt is not None and end_dt is not None
                order = generate_historical_order(
                    catalog=catalog,
                    rng=rng,
                    seq_num=seq,
                    start_dt=start_dt,
                    end_dt=end_dt,
                    cancel_rate=args.cancel_rate,
                    late_delivery_rate=late_delivery_rate,
                    repeat_customer_pool=repeat_customer_pool,
                    repeat_customer_rate=repeat_customer_rate,
                )
            else:
                order = generate_order_lifecycle(
                    catalog=catalog,
                    rng=rng,
                    seq_num=seq,
                    cancel_rate=args.cancel_rate,
                    chaos_rate=args.chaos_rate,
                )
            summary["orders_generated"] += 1
            summary["events_generated"] += len(order.events)
            if order.final_status == "canceled":
                summary["canceled_orders"] += 1
            if order.is_late_delivery:
                summary["late_deliveries"] += 1
            if order.is_chaos_injected:
                summary["chaos_orders"] += 1
            if order.oltp_timestamps and order.oltp_timestamps.get("purchase"):
                yr_key = str(order.oltp_timestamps["purchase"].year)
            elif order.events:
                yr_key = order.events[0]["event_timestamp"][:4]
            else:
                yr_key = "unknown"
            summary["year_counts"][yr_key] = summary["year_counts"].get(yr_key, 0) + 1
            if summary["sample_event"] is None and order.events:
                summary["sample_event"] = order.events[0]

            if out_fh is not None:
                for ev in order.events:
                    out_fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
                out_fh.flush()

            if es_publisher is not None:
                summary["events_published_eventstream"] += es_publisher.publish_events(order.events)

            if oltp_writer is not None:
                if use_batch_oltp:
                    oltp_buffer.append(order)
                    if len(oltp_buffer) >= batch_size:
                        _flush_oltp_buffer()
                else:
                    res = oltp_writer.write_order(order, rng=rng)
                    summary["oltp_orders_written"] += res["sql_orders"]
                    summary["oltp_items_written"] += res["sql_items"]
                    summary["oltp_payments_written"] += res["sql_payments"]
                    summary["oltp_reviews_written"] += res["mongo_reviews"]

            if args.mode == "live":
                print(
                    f"[{order.sim_tag}] order_id={order.order_id} status={order.final_status} "
                    f"events={len(order.events)} state={order.customer_state} "
                    f"total=R$ {float(_q2((order.unit_price + order.freight_value) * order.item_qty)):.2f}",
                    flush=True,
                )
                if args.orders == 0 or seq < args.orders:
                    time.sleep(max(0.0, args.interval_sec))

        _flush_oltp_buffer()
        summary["year_counts"] = dict(sorted(summary["year_counts"].items()))
    except KeyboardInterrupt:
        print("\nStopped cleanly by user (Ctrl+C).", file=sys.stderr)
    finally:
        if out_fh is not None:
            out_fh.close()
        if es_publisher is not None:
            es_publisher.close()
        if oltp_writer is not None:
            oltp_writer.close()

    return summary


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    summary = run_producer(args)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
