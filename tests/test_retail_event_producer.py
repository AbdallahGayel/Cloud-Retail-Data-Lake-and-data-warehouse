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
    generate_order_lifecycle,
    parse_args,
    redact_secret,
    run_producer,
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


if __name__ == "__main__":
    unittest.main()
