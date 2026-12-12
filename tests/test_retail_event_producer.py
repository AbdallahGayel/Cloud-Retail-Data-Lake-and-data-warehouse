from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import random
import tempfile
import unittest

from src.simulator.retail_event_producer import (
    EVENT_TYPES,
    EVENT_VERSION,
    HEX32_RE,
    SIM_HEX_PREFIX,
    EventStreamPublisher,
    OlistReferenceCatalog,
    build_mongo_review_doc,
    generate_historical_order,
    generate_order_lifecycle,
    parse_args,
    redact_secret,
    run_producer,
    sample_historical_timestamp,
)


class _FakeBatch:
    def __init__(self, max_items: int = 3) -> None:
        self.items = []
        self.max_items = max_items

    def add(self, item) -> None:
        if len(self.items) >= self.max_items:
            raise ValueError("Batch full")
        self.items.append(item)


class _FakeEventHubClient:
    def __init__(self, max_per_batch: int = 3) -> None:
        self.max_per_batch = max_per_batch
        self.sent_batches: list[_FakeBatch] = []
        self.closed = False

    def create_batch(self) -> _FakeBatch:
        return _FakeBatch(self.max_per_batch)

    def send_batch(self, batch: _FakeBatch) -> None:
        self.sent_batches.append(batch)

    def close(self) -> None:
        self.closed = True


class TestRetailEventProducer(unittest.TestCase):
    def setUp(self) -> None:
        self.catalog = OlistReferenceCatalog.load(Path("nonexistent_dir_for_unit_test"))

    def test_delivered_order_contract_and_hex32_compliance(self) -> None:
        rng = random.Random(42)
        order = generate_order_lifecycle(self.catalog, rng, seq_num=1, cancel_rate=0.0, chaos_rate=0.0)

        self.assertTrue(HEX32_RE.match(order.order_id))
        self.assertTrue(order.order_id.startswith(SIM_HEX_PREFIX))
        self.assertTrue(HEX32_RE.match(order.customer_id))
        self.assertTrue(HEX32_RE.match(order.product_id))
        self.assertTrue(HEX32_RE.match(order.seller_id))
        self.assertEqual(order.final_status, "delivered")

        types = [e["event_type"] for e in order.events]
        self.assertEqual(
            types,
            ["order_created", "payment_authorized", "order_shipped", "order_delivered"],
        )
        timestamps = [e["event_timestamp"] for e in order.events]
        self.assertEqual(timestamps, sorted(timestamps))
        for ev in order.events:
            self.assertEqual(ev["event_version"], EVENT_VERSION)
            self.assertTrue(ev["is_synthetic"])
            self.assertFalse(ev["is_chaos_injected"])
            self.assertIn(ev["event_type"], EVENT_TYPES)
            self.assertIsNone(ev["cancel_reason"])

    def test_canceled_order_emits_cancel_reason(self) -> None:
        rng = random.Random(7)
        order = generate_order_lifecycle(self.catalog, rng, seq_num=2, cancel_rate=1.0, chaos_rate=0.0)
        self.assertEqual(order.final_status, "canceled")
        self.assertEqual(order.events[-1]["event_type"], "order_canceled")
        self.assertIsNotNone(order.events[-1]["cancel_reason"])

    def test_chaos_injection_flags_negative_price(self) -> None:
        rng = random.Random(99)
        order = generate_order_lifecycle(self.catalog, rng, seq_num=3, cancel_rate=0.0, chaos_rate=1.0)
        self.assertTrue(order.is_chaos_injected)
        self.assertLess(order.unit_price, 0)
        self.assertTrue(all(e["is_chaos_injected"] for e in order.events))

    def test_redact_secret_masks_all_credential_formats(self) -> None:
        eh = "Endpoint=sb://demo.servicebus.windows.net/;SharedAccessKeyName=key;SharedAccessKey=SUPERSECRET123==;EntityPath=es_demo"
        sql = "Driver={ODBC Driver 18 for SQL Server};Server=localhost;Database=db;Uid=sa;Pwd=MySqlPass!;"
        mongo = "mongodb://mongo_admin:SuperPass@localhost:27017/retail_reviews?authSource=admin"
        self.assertNotIn("SUPERSECRET123", redact_secret(eh))
        self.assertNotIn("MySqlPass!", redact_secret(sql))
        self.assertNotIn("SuperPass", redact_secret(mongo))

    def test_eventstream_publisher_batches_cleanly(self) -> None:
        rng = random.Random(123)
        events = []
        for i in range(1, 4):
            events.extend(generate_order_lifecycle(self.catalog, rng, seq_num=i, cancel_rate=0.0).events)
        fake_client = _FakeEventHubClient(max_per_batch=5)
        pub = EventStreamPublisher("Endpoint=sb://fake", client=fake_client)
        sent = pub.publish_events(events)
        pub.close()
        self.assertEqual(sent, len(events))
        self.assertGreaterEqual(len(fake_client.sent_batches), 2)
        self.assertTrue(fake_client.closed)

    def test_dry_run_and_jsonl_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "events.jsonl"
            args = parse_args(
                [
                    "--target",
                    "both",
                    "--mode",
                    "burst",
                    "--orders",
                    "5",
                    "--seed",
                    "11",
                    "--dry-run",
                    "--out-jsonl",
                    str(out_path),
                ]
            )
            summary = run_producer(args)
            self.assertEqual(summary["orders_generated"], 5)
            self.assertEqual(summary["events_published_eventstream"], 0)
            self.assertEqual(summary["oltp_orders_written"], 0)
            lines = out_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), summary["events_generated"])
            first = json.loads(lines[0])
            self.assertEqual(first["event_version"], EVENT_VERSION)
            self.assertTrue(first["order_id"].startswith(SIM_HEX_PREFIX))

    def test_mongo_review_lineage_matches_json_schema(self) -> None:
        from src.simulator.retail_event_producer import OltpWriter

        class _FakeCursor:
            def execute(self, *_args, **_kwargs):
                return self

        class _FakeSqlConn:
            def cursor(self):
                return _FakeCursor()

            def commit(self):
                pass

        class _FakeMongoCol:
            def __init__(self):
                self.docs = []

            def insert_one(self, doc):
                self.docs.append(doc)

        rng = random.Random(7)
        order = generate_order_lifecycle(self.catalog, rng, seq_num=1, cancel_rate=0.0)
        writer = OltpWriter.__new__(OltpWriter)
        writer._sql_conn = _FakeSqlConn()
        writer._with_reviews = True
        writer._mongo_client = None
        writer._mongo_col = _FakeMongoCol()

        res = writer.write_order(order, rng)
        self.assertEqual(res["mongo_reviews"], 1)
        doc = writer._mongo_col.docs[0]
        required_lineage = {
            "source_system",
            "source_file",
            "source_file_sha256",
            "source_row_number",
            "ingestion_run_id",
            "ingested_at_utc",
            "schema_version",
        }
        self.assertTrue(required_lineage.issubset(doc["source_lineage"].keys()))
        self.assertIsInstance(doc["source_lineage"]["source_row_number"], int)

    def test_sample_historical_timestamp_bounds_and_year_coverage(self) -> None:
        rng = random.Random(2026)
        start_dt = datetime(2019, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        end_dt = datetime(2026, 12, 12, 23, 59, 59, tzinfo=timezone.utc)
        years_seen = set()
        for _ in range(400):
            ts = sample_historical_timestamp(rng, start_dt, end_dt)
            self.assertGreaterEqual(ts, start_dt)
            self.assertLessEqual(ts, end_dt)
            years_seen.add(ts.year)
        self.assertEqual(years_seen, {2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026})

    def test_historical_order_invariants_financial_parity_and_repeat_customers(self) -> None:
        rng = random.Random(77)
        start_dt = datetime(2019, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        end_dt = datetime(2026, 12, 12, 23, 59, 59, tzinfo=timezone.utc)
        pool: list[str] = []
        late_count = 0
        reused_count = 0

        for seq in range(1, 201):
            order = generate_historical_order(
                self.catalog,
                rng,
                seq_num=seq,
                start_dt=start_dt,
                end_dt=end_dt,
                cancel_rate=0.05,
                late_delivery_rate=0.15,
                repeat_customer_pool=pool,
                repeat_customer_rate=0.25,
            )
            self.assertTrue(order.order_id.startswith(SIM_HEX_PREFIX))
            self.assertTrue(HEX32_RE.match(order.order_id))
            self.assertIsNotNone(order.order_items)
            self.assertIsNotNone(order.payments)
            self.assertIsNotNone(order.oltp_timestamps)

            item_sum = sum((it["price"] + it["freight_value"] for it in order.order_items), Decimal("0.00"))
            pay_sum = sum((p["payment_value"] for p in order.payments), Decimal("0.00"))
            self.assertEqual(item_sum, pay_sum)

            ts = order.oltp_timestamps
            self.assertLessEqual(ts["purchase"], ts["approved"])
            if ts["carrier"] is not None:
                self.assertLessEqual(ts["approved"], ts["carrier"])
            if ts["delivered"] is not None:
                self.assertLessEqual(ts["carrier"], ts["delivered"])
                if order.is_late_delivery:
                    late_count += 1
                    self.assertGreater(ts["delivered"], ts["estimated"])
                else:
                    self.assertLessEqual(ts["delivered"], ts["estimated"])

            if order.customer_unique_id in pool and seq > len(pool):
                reused_count += 1

        self.assertGreater(late_count, 0)
        self.assertGreater(len(pool), 100)
        self.assertGreater(reused_count, 0)

    def test_build_mongo_review_doc_schema_and_late_score_correlation(self) -> None:
        rng = random.Random(314)
        start_dt = datetime(2020, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        end_dt = datetime(2025, 12, 31, 23, 59, 59, tzinfo=timezone.utc)

        ontime_scores: list[int] = []
        late_scores: list[int] = []
        for seq in range(1, 250):
            order_ok = generate_historical_order(
                self.catalog, rng, seq, start_dt, end_dt, cancel_rate=0.0, late_delivery_rate=0.0
            )
            doc_ok = build_mongo_review_doc(order_ok, rng)
            if doc_ok is not None:
                self.assertEqual(doc_ok["_id"], f"{doc_ok['review_id']}::{order_ok.order_id}")
                self.assertIn(doc_ok["review_score"], (1, 2, 3, 4, 5))
                self.assertIn("timestamps", doc_ok)
                self.assertIn("source_lineage", doc_ok)
                ontime_scores.append(doc_ok["review_score"])

            order_late = generate_historical_order(
                self.catalog, rng, seq + 1000, start_dt, end_dt, cancel_rate=0.0, late_delivery_rate=1.0
            )
            if order_late.is_late_delivery:
                doc_late = build_mongo_review_doc(order_late, rng)
                if doc_late is not None:
                    late_scores.append(doc_late["review_score"])

        self.assertGreater(sum(ontime_scores) / len(ontime_scores), sum(late_scores) / len(late_scores))

    def test_oltp_writer_batch_and_historical_dry_run_cli(self) -> None:
        from src.simulator.retail_event_producer import OltpWriter

        class _FakeBatchCursor:
            def __init__(self) -> None:
                self.fast_executemany = False
                self.calls = []

            def executemany(self, sql, rows):
                self.calls.append((sql.strip().splitlines()[0], len(rows)))

            def close(self):
                pass

        class _FakeBatchSqlConn:
            def __init__(self) -> None:
                self.cursor_obj = _FakeBatchCursor()
                self.committed = False

            def cursor(self):
                return self.cursor_obj

            def commit(self):
                self.committed = True

        class _FakeBatchMongoCol:
            def __init__(self) -> None:
                self.batches = []

            def insert_many(self, docs, ordered=True):
                self.batches.append((len(docs), ordered))

        rng = random.Random(55)
        start_dt = datetime(2019, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        end_dt = datetime(2026, 12, 12, 23, 59, 59, tzinfo=timezone.utc)
        orders = [
            generate_historical_order(self.catalog, rng, i, start_dt, end_dt, cancel_rate=0.0)
            for i in range(1, 11)
        ]

        writer = OltpWriter.__new__(OltpWriter)
        writer._sql_conn = _FakeBatchSqlConn()
        writer._with_reviews = True
        writer._mongo_client = None
        writer._mongo_col = _FakeBatchMongoCol()

        res = writer.write_orders_batch(orders, rng=rng)
        self.assertEqual(res["sql_orders"], 10)
        self.assertGreaterEqual(res["sql_items"], 10)
        self.assertGreaterEqual(res["sql_payments"], 10)
        self.assertTrue(writer._sql_conn.committed)
        self.assertTrue(writer._sql_conn.cursor_obj.fast_executemany)
        self.assertEqual(len(writer._sql_conn.cursor_obj.calls), 4)
        self.assertEqual(len(writer._mongo_col.batches), 1)

        args = parse_args(
            [
                "--target",
                "oltp",
                "--mode",
                "burst",
                "--orders",
                "60",
                "--start-date",
                "2019-01-01",
                "--end-date",
                "2026-12-12",
                "--with-reviews",
                "--seed",
                "9",
                "--dry-run",
            ]
        )
        summary = run_producer(args)
        self.assertTrue(summary["historical_backfill"])
        self.assertEqual(summary["orders_generated"], 60)
        self.assertGreaterEqual(len(summary["year_counts"]), 6)


if __name__ == "__main__":
    unittest.main()
