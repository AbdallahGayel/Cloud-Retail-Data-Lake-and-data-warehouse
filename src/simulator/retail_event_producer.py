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


class OltpWriter:
    """Writes simulated SIM orders into SQL Server and optional delivered reviews into MongoDB."""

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

    def write_order(self, order: SimulatedOrder, rng: random.Random) -> dict[str, int]:
        """Insert simulated customer, order, items, payment (and optional MongoDB review)."""
        cur = self._sql_conn.cursor()
        ev_by_type = {e["event_type"]: datetime.fromisoformat(e["event_timestamp"].replace("Z", "+00:00")).replace(tzinfo=None) for e in order.events}
        t_purchase = ev_by_type["order_created"]
        t_approved = ev_by_type.get("payment_authorized")
        t_carrier = ev_by_type.get("order_shipped")
        t_delivered = ev_by_type.get("order_delivered")
        t_estimated = t_purchase + timedelta(days=7)

        try:
            cur.execute(
                """
                INSERT INTO dbo.customers
                    (customer_id, customer_unique_id, customer_zip_code_prefix, customer_city, customer_state)
                VALUES (?, ?, ?, ?, ?)
                """,
                order.customer_id,
                order.customer_unique_id,
                order.customer_zip_prefix,
                order.customer_city,
                order.customer_state,
            )
            cur.execute(
                """
                INSERT INTO dbo.orders
                    (order_id, customer_id, order_status, order_purchase_timestamp,
                     order_approved_at, order_delivered_carrier_date,
                     order_delivered_customer_date, order_estimated_delivery_date)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                order.order_id,
                order.customer_id,
                order.final_status,
                t_purchase,
                t_approved,
                t_carrier,
                t_delivered,
                t_estimated,
            )
            for item_idx in range(1, order.item_qty + 1):
                cur.execute(
                    """
                    INSERT INTO dbo.order_items
                        (order_id, order_item_id, product_id, seller_id,
                         shipping_limit_date, price, freight_value)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    order.order_id,
                    item_idx,
                    order.product_id,
                    order.seller_id,
                    t_purchase + timedelta(days=3),
                    order.unit_price,
                    order.freight_value,
                )
            total_pay = _q2((order.unit_price + order.freight_value) * order.item_qty)
            cur.execute(
                """
                INSERT INTO dbo.order_payments
                    (order_id, payment_sequential, payment_type, payment_installments, payment_value)
                VALUES (?, ?, ?, ?, ?)
                """,
                order.order_id,
                1,
                order.payment_type,
                order.payment_installments,
                total_pay,
            )
            self._sql_conn.commit()
        except Exception:
            self._sql_conn.rollback()
            raise

        reviews_written = 0
        if self._with_reviews and self._mongo_col is not None and order.final_status == "delivered":
            review_id = make_sim_hex32(rng)
            now_utc = datetime.now(timezone.utc)
            review_score = rng.choices([5, 4, 3, 2, 1], weights=[0.58, 0.20, 0.08, 0.04, 0.10], k=1)[0]
            doc = {
                "_id": f"{review_id}::{order.order_id}",
                "review_id": review_id,
                "order_id": order.order_id,
                "review_score": review_score,
                "comment": {
                    "title": "Simulated Delivery Review" if review_score >= 4 else "Delayed / Issue Review",
                    "message": f"Synthetic review for {order.sim_tag} ({order.customer_state})",
                },
                "timestamps": {
                    "review_creation_date_raw": (t_delivered or t_purchase).strftime("%Y-%m-%d %H:%M:%S"),
                    "review_answer_timestamp_raw": ((t_delivered or t_purchase) + timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S"),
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
            self._mongo_col.insert_one(doc)
            reviews_written = 1

        return {"sql_orders": 1, "sql_items": order.item_qty, "mongo_reviews": reviews_written}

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
        help="When --target includes oltp, also insert MongoDB review docs for delivered orders.",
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
        "catalog_source": catalog.source,
        "catalog_items_loaded": len(catalog.items),
        "orders_generated": 0,
        "events_generated": 0,
        "events_published_eventstream": 0,
        "oltp_orders_written": 0,
        "oltp_reviews_written": 0,
        "canceled_orders": 0,
        "chaos_orders": 0,
        "sample_event": None,
    }

    try:
        seq = 0
        while True:
            if args.orders > 0 and seq >= args.orders:
                break
            seq += 1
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
            if order.is_chaos_injected:
                summary["chaos_orders"] += 1
            if summary["sample_event"] is None and order.events:
                summary["sample_event"] = order.events[0]

            if out_fh is not None:
                for ev in order.events:
                    out_fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
                out_fh.flush()

            if es_publisher is not None:
                summary["events_published_eventstream"] += es_publisher.publish_events(order.events)

            if oltp_writer is not None:
                res = oltp_writer.write_order(order, rng=rng)
                summary["oltp_orders_written"] += res["sql_orders"]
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
