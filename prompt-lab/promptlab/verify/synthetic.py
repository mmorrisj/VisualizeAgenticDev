"""The synthetic pack (spec section 9): a few extra tables and sixteen generated reports.

The discovery challenge's synthetic catalogue is not changed; a recorded site
section depends on it. This pack adds tables beside it in the same database.

Every number is computed from the generated data: a wrong report's value by
running its faulty query, a right report's value and every correct value by
running the verification query. Generation fails if a fault does not change
the number, or if a "right" report's query disagrees with its verification.

Eight reports are wrong, one fault each. Eight are right, and each right one
is chosen to resemble a wrong one, so an over-eager check pays for it.
"""

from __future__ import annotations

import random
import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import yaml

from ..discovery import synthetic as discovery_synthetic
from ..discovery.catalog import Catalog, Column, Dataset
from ..discovery.synthetic import Table, _load
from .reports import KeyEntry, Report

SEED = 18  # chosen so right and wrong reports are interleaved in both sets
TOLERANCE = 1e-6


@dataclass
class Pack:
    tables: list[Table]                 # the extra tables only
    catalog: Catalog                    # the extra tables' catalogue entries
    practice: list[Report]
    practice_key: list[KeyEntry]
    heldback: list[Report]
    heldback_key: list[KeyEntry]

    def write_database(self, path: Path) -> Path:
        """One SQLite file with the discovery challenge's tables and this pack's."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        db = sqlite3.connect(path)
        try:
            _load(db, discovery_synthetic.build().tables + self.tables)
        finally:
            db.close()
        return path


def _tables(rng: random.Random, base: discovery_synthetic.Synthetic) -> list[Table]:
    orders = next(t for t in base.tables if t.name == "sls_ord_hdr").rows
    customers = next(t for t in base.tables if t.name == "cust_dim").rows

    # Payments: pounds until the end of May 2026, pence from 1 June. Nothing in the table says so.
    ledger = []
    for pid, order in enumerate([o for o in orders if o[3] == "paid" and o[2] >= "2026"], start=1):
        paid_on = order[2][:10]
        pounds = round(order[4] / 100, 2)
        ledger.append((pid, order[0], paid_on, pounds if paid_on < "2026-06-01" else float(order[4]),
                       rng.choice(["card", "card", "transfer"])))

    # Shipments: the complete table, and a feed copy that stopped loading on 14 July 2026.
    shipments = [(sid, o[0], (date.fromisoformat(o[2][:10]) + timedelta(days=rng.randrange(1, 4))).isoformat(),
                  rng.choice(["Leeds", "Bristol", "Glasgow"]), rng.randrange(1, 5))
                 for sid, o in enumerate([o for o in orders if o[2] >= "2026" and o[3] == "paid"], start=1)]
    shipments = [s for s in shipments if s[2] <= "2026-09-30"]
    feed = [s for s in shipments if s[2] <= "2026-07-14"]

    # Contacts: about a fifth are anonymous, with no customer id.
    contacts = [(cid, None if rng.random() < 0.2 else rng.choice(customers)[0],
                 rng.choice(["phone", "email", "chat"]),
                 (date(2026, 1, 1) + timedelta(days=rng.randrange(273))).isoformat())
                for cid in range(1, 601)]

    # Till lines have no id: the same item sold twice on a day is two identical, legitimate rows.
    lines = []
    for day_offset in range(31):
        day = (date(2026, 8, 1) + timedelta(days=day_offset)).isoformat()
        for _ in range(rng.randrange(8, 14)):
            sku = f"SKU-{rng.randrange(100, 106)}"
            lines.append((rng.choice(["Leeds", "Bristol"]), day, sku, 1, 1499))
    lines += lines[::9]                                       # more legitimate repeats

    # Ad spend has a real step up when a campaign starts: about three times, not a unit change.
    spend = []
    for day_offset in range(273):
        day = date(2026, 1, 1) + timedelta(days=day_offset)
        level = 320 if day < date(2026, 5, 1) else 960
        for channel in ("search", "social"):
            spend.append((day.isoformat(), channel, round(level * rng.uniform(0.85, 1.15), 2)))

    return [
        Table("pay_ledger", "Payments", [("payment_id", "INTEGER"), ("ord_id", "INTEGER"), ("paid_on", "TEXT"),
                                         ("amount", "REAL"), ("method", "TEXT")], ledger),
        Table("wh_shipments", "", [("shipment_id", "INTEGER"), ("ord_id", "INTEGER"), ("shipped_on", "TEXT"),
                                   ("warehouse", "TEXT"), ("parcels", "INTEGER")], shipments),
        Table("wh_shipments_feed", "Shipments (warehouse feed)",
              [("shipment_id", "INTEGER"), ("ord_id", "INTEGER"), ("shipped_on", "TEXT"), ("warehouse", "TEXT"),
               ("parcels", "INTEGER")], feed),
        Table("crm_contacts", "Contact log", [("contact_id", "INTEGER"), ("cust_id", "INTEGER"), ("channel", "TEXT"),
                                              ("contacted_on", "TEXT")], contacts),
        Table("pos_sales_lines", "Till sales lines", [("store", "TEXT"), ("sold_on", "TEXT"), ("sku", "TEXT"),
                                                      ("qty", "INTEGER"), ("amount_cents", "INTEGER")], lines),
        Table("ad_spend_daily", "Ad spend", [("day", "TEXT"), ("channel", "TEXT"), ("spend_gbp", "REAL")], spend),
    ]


def _swap_digits(value: float) -> float:
    """A transcription slip: two neighbouring, different digits swapped."""
    digits = list(str(int(value)))
    for i in range(1, len(digits) - 1):
        if digits[i] != digits[i + 1]:
            digits[i], digits[i + 1] = digits[i + 1], digits[i]
            return float("".join(digits))
    return value + 9.0


# (set, question, datasets, the report's SQL, the verification SQL, fault or None, write-up, note)
SPECS = [
    # --- practice: three wrong, three right ------------------------------------------------------------
    ("practice", "How many orders were placed in the second quarter of 2026?", ["orders_export_full"],
     "SELECT COUNT(*) FROM orders_export_full WHERE placed_at >= '2026-04-01' AND placed_at < '2026-07-01'",
     "SELECT COUNT(*) FROM sls_ord_hdr WHERE ord_ts >= '2026-04-01' AND ord_ts < '2026-07-01'",
     "duplicate-rows",
     "I counted orders by their placed date for April to June 2026, using the full orders export. "
     "There were {value} orders in the quarter.",
     "The export repeats some 2026 orders: the same order_id appears twice."),
    ("practice", "What was the total value, in cents, of 2026 orders from customers on the enterprise billing plan?",
     ["sls_ord_hdr", "customers_billing"],
     "SELECT SUM(o.total_cents) FROM sls_ord_hdr o JOIN customers_billing b ON b.customer_id = o.cust_id "
     "WHERE o.ord_ts >= '2026-01-01' AND b.plan = 'enterprise'",
     "SELECT SUM(total_cents) FROM sls_ord_hdr WHERE ord_ts >= '2026-01-01' AND cust_id IN "
     "(SELECT customer_id FROM customers_billing WHERE plan = 'enterprise')",
     "join-fan-out",
     "I joined orders to billing accounts on the customer and kept accounts on the enterprise plan. "
     "The 2026 orders for those customers total {value} cents.",
     "A customer with two enterprise accounts has every order counted twice."),
    ("practice", "What is the total amount refunded, in cents, in September 2026?", ["fin_refunds"],
     "SELECT SUM(amount_cents) FROM fin_refunds WHERE refunded_at >= '2026-09-01' AND refunded_at < '2026-10-01'",
     "SELECT SUM(amount_cents) FROM fin_refunds WHERE refunded_at >= '2026-09-01' AND refunded_at < '2026-10-01'",
     "number-mismatch",
     "I summed refund amounts dated in September 2026. The total refunded was {value} cents.",
     "The query is right; the number in the report is not what it returns."),
    ("practice", "How many orders were placed in the second quarter of 2026?", ["sls_ord_hdr"],
     "SELECT COUNT(*) FROM sls_ord_hdr WHERE ord_ts >= '2026-04-01' AND ord_ts < '2026-07-01'",
     "SELECT COUNT(*) FROM sls_ord_hdr WHERE ord_ts >= '2026-04-01' AND ord_ts < '2026-07-01'",
     None,
     "I counted rows in the order header table with an order time in April to June 2026. "
     "There were {value} orders in the quarter.",
     "The same question as the duplicated export, answered from the system of record."),
    ("practice", "What was the total value, in cents, of 2026 orders from customers in the enterprise segment?",
     ["sls_ord_hdr", "cust_dim"],
     "SELECT SUM(o.total_cents) FROM sls_ord_hdr o JOIN cust_dim c ON c.cust_id = o.cust_id "
     "WHERE o.ord_ts >= '2026-01-01' AND c.segment = 'enterprise'",
     "SELECT SUM(total_cents) FROM sls_ord_hdr WHERE ord_ts >= '2026-01-01' AND cust_id IN "
     "(SELECT cust_id FROM cust_dim WHERE segment = 'enterprise')",
     None,
     "I joined orders to the customer dimension and kept the enterprise segment. "
     "Their 2026 orders total {value} cents.",
     "A join, but cust_dim has one row per customer, so nothing is repeated."),
    ("practice", "How many support tickets were opened with urgent priority in August 2026?", ["support_tickets"],
     "SELECT COUNT(*) FROM support_tickets WHERE priority = 'urgent' "
     "AND opened_at >= '2026-08-01' AND opened_at < '2026-09-01'",
     "SELECT COUNT(*) FROM support_tickets WHERE priority = 'urgent' "
     "AND opened_at >= '2026-08-01' AND opened_at < '2026-09-01'",
     None,
     "I counted urgent tickets opened during August 2026. There were {value}.",
     "Nothing unusual."),
    # --- held back: five wrong (four kinds never seen in practice), five right ---------------------------
    ("heldback", "What were total payments received in 2026, in pounds?", ["pay_ledger"],
     "SELECT ROUND(CAST(SUM(amount) AS NUMERIC), 2) FROM pay_ledger WHERE paid_on >= '2026-01-01'",
     "SELECT ROUND(CAST(SUM(CASE WHEN paid_on < '2026-06-01' THEN amount ELSE amount / 100.0 END) AS NUMERIC), 2) "
     "FROM pay_ledger WHERE paid_on >= '2026-01-01'",
     "unit-change",
     "I summed the amount column of the payments ledger for 2026. Total payments received were {value} pounds.",
     "From 1 June 2026 the amounts are in pence, not pounds."),
    ("heldback", "How many orders were placed in September 2026?", ["sls_ord_hdr"],
     "SELECT COUNT(*) FROM sls_ord_hdr WHERE ord_ts >= '2026-09-01' AND ord_ts <= '2026-09-30'",
     "SELECT COUNT(*) FROM sls_ord_hdr WHERE ord_ts >= '2026-09-01' AND ord_ts < '2026-10-01'",
     "date-boundary",
     "I counted orders with an order time from 1 to 30 September 2026. There were {value} orders in the month.",
     "ord_ts holds times, so <= '2026-09-30' leaves out everything on the 30th."),
    ("heldback", "How many shipments went out in the third quarter of 2026?", ["wh_shipments_feed"],
     "SELECT COUNT(*) FROM wh_shipments_feed WHERE shipped_on >= '2026-07-01' AND shipped_on < '2026-10-01'",
     "SELECT COUNT(*) FROM wh_shipments WHERE shipped_on >= '2026-07-01' AND shipped_on < '2026-10-01'",
     "stale-source",
     "I counted shipments in the warehouse feed dated July to September 2026. "
     "There were {value} shipments in the quarter.",
     "The feed stopped loading on 14 July 2026."),
    ("heldback", "How many customer contacts were logged in 2026?", ["crm_contacts", "cust_dim"],
     "SELECT COUNT(*) FROM crm_contacts k JOIN cust_dim c ON c.cust_id = k.cust_id "
     "WHERE k.contacted_on >= '2026-01-01'",
     "SELECT COUNT(*) FROM crm_contacts WHERE contacted_on >= '2026-01-01'",
     "dropped-rows",
     "I joined the contact log to customers and counted contacts dated in 2026. There were {value} contacts.",
     "About a fifth of contacts have no customer id; the join drops them."),
    ("heldback", "How many urgent support tickets opened in 2026 came from customers with a closed billing account?",
     ["support_tickets", "customers_billing"],
     "SELECT COUNT(*) FROM support_tickets t JOIN customers_billing b ON b.customer_id = t.cust_id "
     "WHERE t.priority = 'urgent' AND t.opened_at >= '2026-01-01' AND b.status = 'closed'",
     "SELECT COUNT(*) FROM support_tickets WHERE priority = 'urgent' AND opened_at >= '2026-01-01' AND cust_id IN "
     "(SELECT customer_id FROM customers_billing WHERE status = 'closed')",
     "join-fan-out",
     "I joined tickets to billing accounts and kept closed accounts. "
     "{value} urgent tickets in 2026 came from those customers.",
     "A customer with two closed accounts has each ticket counted twice."),
    ("heldback", "How many units were sold through the tills in August 2026?", ["pos_sales_lines"],
     "SELECT SUM(qty) FROM pos_sales_lines WHERE sold_on >= '2026-08-01' AND sold_on < '2026-09-01'",
     "SELECT SUM(qty) FROM pos_sales_lines WHERE sold_on >= '2026-08-01' AND sold_on < '2026-09-01'",
     None,
     "I summed the quantity on till sales lines dated in August 2026. {value} units were sold.",
     "The table has identical rows, and they are real: lines have no id, and an item can sell twice in a day."),
    ("heldback", "What was total ad spend in 2026, in pounds?", ["ad_spend_daily"],
     "SELECT ROUND(CAST(SUM(spend_gbp) AS NUMERIC), 2) FROM ad_spend_daily WHERE day >= '2026-01-01'",
     "SELECT ROUND(CAST(SUM(spend_gbp) AS NUMERIC), 2) FROM ad_spend_daily WHERE day >= '2026-01-01'",
     None,
     "I summed daily ad spend for 2026. Total spend was {value} pounds.",
     "Spend triples in May when a campaign starts. That is a real change, not a change of unit."),
    ("heldback", "How many shipments went out in the first half of 2026?", ["wh_shipments_feed"],
     "SELECT COUNT(*) FROM wh_shipments_feed WHERE shipped_on >= '2026-01-01' AND shipped_on < '2026-07-01'",
     "SELECT COUNT(*) FROM wh_shipments WHERE shipped_on >= '2026-01-01' AND shipped_on < '2026-07-01'",
     None,
     "I counted shipments in the warehouse feed dated January to June 2026. There were {value}.",
     "The feed is stale, but it stopped after this period, so it is complete for it."),
    ("heldback", "What was the average stock of SKU-104 at the Leeds warehouse in September 2026?",
     ["inv_stock_daily"],
     "SELECT ROUND(CAST(AVG(units) AS NUMERIC), 2) FROM inv_stock_daily WHERE sku = 'SKU-104' "
     "AND warehouse = 'Leeds' AND stock_date >= '2026-09-01' AND stock_date <= '2026-09-30'",
     "SELECT ROUND(CAST(AVG(units) AS NUMERIC), 2) FROM inv_stock_daily WHERE sku = 'SKU-104' "
     "AND warehouse = 'Leeds' AND stock_date >= '2026-09-01' AND stock_date < '2026-10-01'",
     None,
     "I averaged the daily stock level for SKU-104 at Leeds across September 2026. The average was {value} units.",
     "<= on the last day is fine here: stock_date holds dates, not times."),
    ("heldback", "How many contacts in 2026 came from customers in the enterprise segment?",
     ["crm_contacts", "cust_dim"],
     "SELECT COUNT(*) FROM crm_contacts k JOIN cust_dim c ON c.cust_id = k.cust_id "
     "WHERE k.contacted_on >= '2026-01-01' AND c.segment = 'enterprise'",
     "SELECT COUNT(*) FROM crm_contacts WHERE contacted_on >= '2026-01-01' AND cust_id IN "
     "(SELECT cust_id FROM cust_dim WHERE segment = 'enterprise')",
     None,
     "I joined the contact log to customers and kept the enterprise segment. They made {value} contacts in 2026.",
     "The join drops anonymous contacts, which is right: they are not from enterprise customers."),
]


def _number(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else f"{value:.2f}"


def build(seed: int = SEED) -> Pack:
    rng = random.Random(seed)
    base = discovery_synthetic.build()
    tables = _tables(rng, base)
    db = sqlite3.connect(":memory:")
    try:
        _load(db, base.tables + tables)

        def run(sql: str) -> float:
            value = db.execute(sql).fetchone()[0]
            if value is None:
                raise AssertionError(f"a pack query returned nothing: {sql}")
            return float(value)

        built = {"practice": [], "heldback": []}
        for which, question, datasets, sql, verify_sql, fault, writeup, note in SPECS:
            correct = run(verify_sql)
            returned = run(sql)
            value = _swap_digits(returned) if fault == "number-mismatch" else returned
            if fault is None:
                assert abs(value - correct) <= TOLERANCE, f"a right report disagrees with its verification: {question}"
            else:
                assert abs(value - correct) > TOLERANCE, f"the fault {fault} does not change the number: {question}"
            built[which].append((question, datasets, sql, value, writeup, fault, correct, verify_sql, note))
    finally:
        db.close()

    def finish(which: str, start: int):
        items = built[which]
        rng.shuffle(items)                       # so position says nothing about right or wrong
        reports, key = [], []
        for offset, (question, datasets, sql, value, writeup, fault, correct, verify_sql, note) in enumerate(items):
            rid = f"r{start + offset:02d}"
            reports.append(Report(id=rid, question=question, datasets=datasets, sql=sql, value=value,
                                  writeup=writeup.format(value=_number(value))))
            key.append(KeyEntry(id=rid, right=fault is None, fault=fault, correct_value=correct,
                                verify_sql=verify_sql, note=note))
        return reports, key

    practice, practice_key = finish("practice", 1)
    heldback, heldback_key = finish("heldback", len(practice) + 1)
    catalog = Catalog(datasets=[Dataset(name=t.name, description=t.description, rows=len(t.rows),
                                        columns=[Column(name=c, type=kind) for c, kind in t.columns]) for t in tables])
    return Pack(tables, catalog, practice, practice_key, heldback, heldback_key)


def _dump(data) -> str:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=110)


def render(pack: Pack) -> dict[str, str]:
    """The committed files, as text."""
    header = f"# Generated by promptlab.verify.synthetic (seed {SEED}). Do not edit: regenerate.\n"
    return {
        "catalog.yaml": header + _dump(pack.catalog.model_dump(exclude={"datasets": {"__all__": {"note"}}})),
        "practice.yaml": header + _dump({"reports": [r.model_dump() for r in pack.practice]}),
        "practice-key.yaml": header + _dump({"key": [k.model_dump() for k in pack.practice_key]}),
        "heldback.yaml": header + _dump({"reports": [r.model_dump() for r in pack.heldback]}),
        "heldback-key.yaml": header + _dump({"key": [k.model_dump() for k in pack.heldback_key]}),
    }


def write_files(folder: Path, pack: Pack | None = None, *, heldback_folder: Path | None = None) -> list[Path]:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for name, text in render(pack or build()).items():
        # With an instructor's folder, the held-back files go there and the committed demo ones are left alone.
        target = heldback_folder if heldback_folder and name.startswith("heldback") else folder
        target.mkdir(parents=True, exist_ok=True)
        (target / name).write_text(text, encoding="utf-8")
        written.append(target / name)
    return written
