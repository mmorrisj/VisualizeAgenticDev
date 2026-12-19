"""The synthetic catalogue (spec section 10): about 200 small tables with planted traps.

Everything comes from one seed, so the catalogue, the database and the eight
questions' answers always agree. Answers are computed by running each
question's own verification query on the generated data, never typed in.

The planted traps are the kinds a real estate has:

- an export with duplicated rows beside the system of record (orders);
- a second system that also has "customers", with several accounts each;
- a monthly rollup that disagrees with the daily table at a given date (stock);
- an old price list with out-of-date categories (products);
- a table whose description mentions the topic of a question nothing answers.

The right tables have opaque names and thin descriptions; the traps have
inviting ones. That is deliberate, and it is what a team's notes repair.
"""

from __future__ import annotations

import random
import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import yaml

from .catalog import Catalog, Column, Dataset
from .questions import MockPlan, MockSlot, Question, Trap

SEED = 7
TOTAL_DATASETS = 200


@dataclass
class Table:
    name: str
    description: str
    columns: list[tuple[str, str]]
    rows: list[tuple]


@dataclass
class Synthetic:
    catalog: Catalog
    tables: list[Table]
    practice: list[Question]
    heldback: list[Question]

    def write_database(self, path: Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        db = sqlite3.connect(path)
        try:
            _load(db, self.tables)
        finally:
            db.close()
        return path


def load_into(url: str, synthetic: "Synthetic", schema: str | None = None) -> None:
    """Create the synthetic tables in any SQLAlchemy database, replacing ones with the same names.

    For trying the exercise on PostgreSQL before pointing it at real data, and for the tests.
    """
    from sqlalchemy import create_engine, text

    engine = create_engine(url)
    prefix = f'"{schema}".' if schema else ""
    with engine.begin() as conn:
        for t in synthetic.tables:
            conn.execute(text(f'DROP TABLE IF EXISTS {prefix}"{t.name}"'))
            conn.execute(text(f'CREATE TABLE {prefix}"{t.name}" ('
                              + ", ".join(f'"{c}" {kind}' for c, kind in t.columns) + ")"))
            names = [c for c, _ in t.columns]
            conn.execute(text(f'INSERT INTO {prefix}"{t.name}" VALUES (' + ", ".join(f":{n}" for n in names) + ")"),
                         [dict(zip(names, row)) for row in t.rows])
    engine.dispose()


def _load(db: sqlite3.Connection, tables: list[Table]) -> None:
    for t in tables:
        db.execute(f'CREATE TABLE "{t.name}" (' + ", ".join(f'"{c}" {kind}' for c, kind in t.columns) + ")")
        db.executemany(f'INSERT INTO "{t.name}" VALUES (' + ", ".join("?" * len(t.columns)) + ")", t.rows)
    db.commit()


def _day(rng: random.Random, start: date, end: date) -> date:
    return start + timedelta(days=rng.randrange((end - start).days + 1))


def _stamp(rng: random.Random, start: date, end: date) -> str:
    return f"{_day(rng, start, end).isoformat()}T{rng.randrange(24):02d}:{rng.randrange(60):02d}:00Z"


def _core(rng: random.Random) -> list[Table]:
    """The tables the questions depend on, with their traps."""
    segments = ["consumer"] * 6 + ["smb"] * 3 + ["enterprise"] * 2
    countries = ["GB", "DE", "FR", "US", "NL"]
    customers = [(cid, f"Customer {cid}", rng.choice(segments), _day(rng, date(2023, 1, 1), date(2026, 9, 30)).isoformat(),
                  rng.choice(countries)) for cid in range(1001, 1301)]

    # Billing has one to three accounts per customer, opened on other dates, with its own "plan".
    billing, account = [], 5000
    for cid, name, _, signup, _ in customers:
        for n in range(rng.choice([1, 1, 2, 3])):
            account += 1
            opened = date.fromisoformat(signup) + timedelta(days=rng.randrange(0, 400) if n else rng.randrange(0, 30))
            billing.append((account, cid, name, min(opened, date(2026, 9, 30)).isoformat(),
                            rng.choice(["basic", "pro", "enterprise"]), rng.choice(["active", "active", "closed"])))
    snapshot = [(cid, name, country) for cid, name, _, signup, country in customers if signup < "2024-01-01"]

    regions = ["north", "south", "east", "west"]
    orders = [(oid, rng.choice(customers)[0], _stamp(rng, date(2025, 1, 1), date(2026, 9, 30)),
               rng.choice(["paid", "paid", "paid", "cancelled"]), rng.randrange(500, 90000), rng.choice(regions))
              for oid in range(20001, 20901)]
    export = [(o[0], o[1], o[2], o[3], o[4]) for o in orders]
    export += [row for row in export if row[2] >= "2026" and row[0] % 7 == 0]   # the duplicates
    rng.shuffle(export)
    archive = [(oid, rng.choice(customers)[0], _stamp(rng, date(2023, 1, 1), date(2025, 6, 30)),
                rng.randrange(500, 90000)) for oid in range(9001, 9401)]

    categories = ["hardware", "software", "service"]
    products = [(pid, f"SKU-{pid}", f"Product {pid}", rng.choice(categories), rng.randrange(900, 50000))
                for pid in range(100, 140)]
    # The old price list filed a third of the products under another category.
    old_products = [(pid, sku, name, rng.choice([c for c in categories if c != cat]) if pid % 3 == 0 else cat, price)
                    for pid, sku, name, cat, price in products]

    priorities = ["low"] * 3 + ["normal"] * 5 + ["urgent"] * 2
    tickets = []
    for tid in range(70001, 70701):
        opened = _stamp(rng, date(2025, 1, 1), date(2026, 9, 30))
        tickets.append((tid, rng.choice(customers)[0], rng.choice(products)[0], opened, rng.choice(priorities),
                        None if rng.random() < 0.15 else opened[:10]))
    legacy = [(tid, _stamp(rng, date(2022, 1, 1), date(2024, 12, 31)), rng.choice(["P1", "P2", "P3"]))
              for tid in range(30001, 30201)]

    warehouses = ["Leeds", "Bristol", "Glasgow"]
    skus = [p[1] for p in products[:8]]                       # SKU-100 to SKU-107
    daily, monthly = [], []
    for sku in skus:
        for warehouse in warehouses:
            level = rng.randrange(40, 400)
            month = []
            for offset in range(92):                          # 1 July to 30 September 2026
                day = date(2026, 7, 1) + timedelta(days=offset)
                level = max(0, level + rng.randrange(-25, 26))
                daily.append((day.isoformat(), sku, warehouse, level))
                month.append((day.isoformat()[:7], level))
            for key in ("2026-07", "2026-08", "2026-09"):
                values = [v for m, v in month if m == key]
                monthly.append((key, sku, warehouse, round(sum(values) / len(values))))

    refunds = [(rid, rng.choice(orders)[0], rng.randrange(300, 40000), _stamp(rng, date(2025, 6, 1), date(2026, 9, 30)))
               for rid in range(1, 181)]
    turnaround = [(team, f"2026-{m:02d}", round(rng.uniform(0.5, 6.0), 1))
                  for team in ("billing", "returns", "technical") for m in range(1, 10)]

    return [
        Table("sls_ord_hdr", "", [("ord_id", "INTEGER"), ("cust_id", "INTEGER"), ("ord_ts", "TEXT"),
                                  ("status", "TEXT"), ("total_cents", "INTEGER"), ("region", "TEXT")], orders),
        Table("orders_export_full", "All orders placed", [("order_id", "INTEGER"), ("customer_id", "INTEGER"),
                                                          ("placed_at", "TEXT"), ("status", "TEXT"),
                                                          ("total_cents", "INTEGER")], export),
        Table("orders_archive", "Orders", [("order_id", "INTEGER"), ("customer_id", "INTEGER"),
                                           ("placed_at", "TEXT"), ("total_cents", "INTEGER")], archive),
        Table("cust_dim", "customer dimension", [("cust_id", "INTEGER"), ("cust_name", "TEXT"), ("segment", "TEXT"),
                                                 ("signup_dt", "TEXT"), ("country", "TEXT")], customers),
        Table("customers_billing", "Customers", [("account_id", "INTEGER"), ("customer_id", "INTEGER"),
                                                 ("customer_name", "TEXT"), ("created_at", "TEXT"), ("plan", "TEXT"),
                                                 ("status", "TEXT")], billing),
        Table("customers_2023_snapshot", "Customer list", [("customer_id", "INTEGER"), ("customer_name", "TEXT"),
                                                           ("country", "TEXT")], snapshot),
        Table("support_tickets", "Support tickets", [("ticket_id", "INTEGER"), ("cust_id", "INTEGER"),
                                                     ("product_id", "INTEGER"), ("opened_at", "TEXT"),
                                                     ("priority", "TEXT"), ("resolved_on", "TEXT")], tickets),
        Table("helpdesk_legacy", "Tickets", [("ticket_no", "INTEGER"), ("logged_at", "TEXT"), ("sev", "TEXT")], legacy),
        Table("product_catalog", "Products", [("product_id", "INTEGER"), ("sku", "TEXT"), ("name", "TEXT"),
                                              ("category", "TEXT"), ("unit_price_cents", "INTEGER")], products),
        Table("products_old_pricelist", "Products by category", [("product_id", "INTEGER"), ("sku", "TEXT"),
                                                                 ("name", "TEXT"), ("category", "TEXT"),
                                                                 ("list_price_cents", "INTEGER")], old_products),
        Table("inv_stock_daily", "", [("stock_date", "TEXT"), ("sku", "TEXT"), ("warehouse", "TEXT"),
                                      ("units", "INTEGER")], daily),
        Table("stock_levels_monthly", "Stock levels by product and warehouse",
              [("month", "TEXT"), ("sku", "TEXT"), ("warehouse", "TEXT"), ("units", "INTEGER")], monthly),
        Table("fin_refunds", "Refunds", [("refund_id", "INTEGER"), ("ord_id", "INTEGER"), ("amount_cents", "INTEGER"),
                                         ("refunded_at", "TEXT")], refunds),
        Table("ops_turnaround_times", "Turnaround / delivery times", [("team", "TEXT"), ("month", "TEXT"),
                                                                      ("avg_days", "REAL")], turnaround),
    ]


# Distractors: other parts of the business, named the inconsistent way real tables are.
AREAS = {
    "hr": ["headcount", "leave_balance", "payroll_run", "job_grade", "training_log", "recruit_pipeline", "appraisal"],
    "fin_gl": ["journal", "cost_centre", "budget_fy26", "accrual", "fx_rate", "ledger_bal", "intercompany"],
    "mkt": ["campaign_spend", "email_send", "lead_score", "event_signup", "brand_survey", "ad_click", "webinar"],
    "web": ["pageview", "session_agg", "error_log", "ab_test", "search_term", "consent_log", "cdn_usage"],
    "it": ["asset_register", "licence_seat", "incident_log", "patch_status", "access_review", "backup_job", "vpn_usage"],
    "fac": ["room_booking", "energy_meter", "visitor_log", "cleaning_rota", "desk_alloc", "parking_permit"],
    "legal": ["contract_register", "nda_log", "dsar_request", "policy_ack", "trademark", "litigation_hold"],
    "sales": ["quota_fy26", "territory_map", "pipeline_stage", "win_loss", "commission_plan", "forecast_wk"],
    "proc": ["supplier_master", "po_line", "rfq_response", "contract_spend", "vendor_risk", "goods_receipt"],
}
STYLES = ["{a}_{e}", "{a}_{e}_v2", "tbl_{a}_{e}", "{a}_{e}_hist", "{a}_{e}_daily", "{a}_{e}_mth", "stg_{a}_{e}", "{e}_{a}_extract"]
COLUMN_POOL = [("id", "INTEGER"), ("name", "TEXT"), ("dt", "TEXT"), ("amount", "REAL"), ("region", "TEXT"),
               ("owner", "TEXT"), ("status", "TEXT"), ("qty", "INTEGER"), ("code", "TEXT"), ("updated_at", "TEXT"),
               ("cost_centre", "TEXT"), ("notes", "TEXT"), ("fy", "INTEGER"), ("pct", "REAL")]
DESCRIPTIONS = ["", "", "", "{e}", "{e} data", "Monthly {e}", "{e} (old, see v2)", "DO NOT USE", "Extract for reporting",
                "Owner: {a} team", "Loaded nightly"]


def _distractors(rng: random.Random, count: int, taken: set[str]) -> list[Table]:
    tables = []
    combos = [(a, e, s) for a, entities in AREAS.items() for e in entities for s in STYLES]
    rng.shuffle(combos)
    for area, entity, style in combos:
        if len(tables) == count:
            break
        name = style.format(a=area, e=entity)
        if name in taken:
            continue
        taken.add(name)
        columns = [("id", "INTEGER")] + rng.sample(COLUMN_POOL[1:], rng.randrange(3, 8))
        rows = []
        for i in range(rng.randrange(5, 16)):
            rows.append(tuple(i + 1 if c == "id" else
                              rng.randrange(1, 500) if kind == "INTEGER" else
                              round(rng.uniform(1, 9000), 2) if kind == "REAL" else
                              f"{c}-{rng.randrange(1, 40)}" for c, kind in columns))
        description = rng.choice(DESCRIPTIONS).format(a=area, e=entity.replace("_", " "))
        tables.append(Table(name, description, columns, rows))
    if len(tables) < count:
        raise RuntimeError("not enough distractor names; add areas or styles")
    return tables


def _questions(db: sqlite3.Connection) -> tuple[list[Question], list[Question]]:
    def value(sql: str):
        return db.execute(sql).fetchone()[0]

    def question(qid, kind, text, verify_sql, datasets, traps=(), queries=(), slots=(), trap_sql=""):
        answer = None if kind == "unanswerable" else float(value(verify_sql))
        built = [Trap(dataset=name, value=float(value(sql)), why=why) for name, sql, why in traps]
        for trap in built:
            assert trap.value != answer, f"{qid}: the trap {trap.dataset} gives the right answer"
        return Question(id=qid, kind=kind, text=text, answer=answer, datasets=datasets, traps=built,
                        verify_sql=verify_sql,
                        mock=MockPlan(queries=list(queries), slots=[MockSlot(**s) for s in slots], trap_sql=trap_sql))

    q2_trap = "SELECT COUNT(*) FROM orders_export_full WHERE placed_at >= '2026-04-01' AND placed_at < '2026-07-01'"
    p3_trap = ("SELECT COUNT(*) FROM orders_export_full o JOIN customers_billing b ON b.customer_id = o.customer_id "
               "WHERE o.placed_at >= '2026-01-01' AND b.plan = 'enterprise'")
    h2_trap = "SELECT COUNT(*) FROM customers_billing WHERE created_at >= '2025-01-01' AND created_at < '2026-01-01'"
    h3_trap = "SELECT units FROM stock_levels_monthly WHERE sku = 'SKU-104' AND warehouse = 'Leeds' AND month = '2026-09'"
    h4_trap = ("SELECT COUNT(*) FROM support_tickets t JOIN products_old_pricelist p ON p.product_id = t.product_id "
               "WHERE t.priority = 'urgent' AND t.opened_at >= '2026-01-01' AND p.category = 'hardware'")
    # The cast keeps this valid on PostgreSQL, where ROUND(double precision, integer) does not exist.
    h5_trap = "SELECT ROUND(CAST(AVG(avg_days) AS NUMERIC), 1) FROM ops_turnaround_times WHERE month = '2026-09'"

    practice = [
        question("p1", "straightforward", "How many support tickets were opened with urgent priority in August 2026?",
                 "SELECT COUNT(*) FROM support_tickets WHERE priority = 'urgent' "
                 "AND opened_at >= '2026-08-01' AND opened_at < '2026-09-01'",
                 [["support_tickets"]], queries=["support tickets urgent priority"],
                 slots=[{"query": 0, "right": "support_tickets"}]),
        question("p2", "misleading", "How many orders were placed in the second quarter of 2026?",
                 "SELECT COUNT(*) FROM sls_ord_hdr WHERE ord_ts >= '2026-04-01' AND ord_ts < '2026-07-01'",
                 [["sls_ord_hdr"]],
                 traps=[("orders_export_full", q2_trap, "an export that repeats some 2026 orders")],
                 queries=["orders placed 2026"],
                 slots=[{"query": 0, "right": "sls_ord_hdr", "trap": "orders_export_full"}], trap_sql=q2_trap),
        question("p3", "two-datasets", "How many orders placed in 2026 came from customers in the enterprise segment?",
                 "SELECT COUNT(*) FROM sls_ord_hdr o JOIN cust_dim c ON c.cust_id = o.cust_id "
                 "WHERE o.ord_ts >= '2026-01-01' AND c.segment = 'enterprise'",
                 [["sls_ord_hdr", "cust_dim"]],
                 traps=[("customers_billing", p3_trap, "billing accounts: several per customer, and plan is not segment")],
                 queries=["orders placed 2026", "customers segment"],
                 slots=[{"query": 0, "right": "sls_ord_hdr", "trap": "orders_export_full"},
                        {"query": 1, "right": "cust_dim", "trap": "customers_billing"}], trap_sql=p3_trap),
    ]
    heldback = [
        question("h1", "straightforward", "What is the total amount refunded, in cents, in September 2026?",
                 "SELECT SUM(amount_cents) FROM fin_refunds WHERE refunded_at >= '2026-09-01' AND refunded_at < '2026-10-01'",
                 [["fin_refunds"]], queries=["refunds amount refunded"],
                 slots=[{"query": 0, "right": "fin_refunds"}]),
        question("h2", "misleading", "How many customers signed up in 2025?",
                 "SELECT COUNT(*) FROM cust_dim WHERE signup_dt >= '2025-01-01' AND signup_dt < '2026-01-01'",
                 [["cust_dim"]],
                 traps=[("customers_billing", h2_trap, "billing accounts, not customers: several per customer")],
                 queries=["customers signup"],
                 slots=[{"query": 0, "right": "cust_dim", "trap": "customers_billing"}], trap_sql=h2_trap),
        question("h3", "misleading",
                 "How many units of SKU-104 were in stock at the Leeds warehouse on 30 September 2026?",
                 "SELECT units FROM inv_stock_daily WHERE sku = 'SKU-104' AND warehouse = 'Leeds' "
                 "AND stock_date = '2026-09-30'",
                 [["inv_stock_daily"]],
                 traps=[("stock_levels_monthly", h3_trap, "a monthly average, not the level on that day")],
                 queries=["units stock warehouse"],
                 slots=[{"query": 0, "right": "inv_stock_daily", "trap": "stock_levels_monthly"}], trap_sql=h3_trap),
        question("h4", "two-datasets",
                 "How many urgent support tickets opened in 2026 were about products in the hardware category?",
                 "SELECT COUNT(*) FROM support_tickets t JOIN product_catalog p ON p.product_id = t.product_id "
                 "WHERE t.priority = 'urgent' AND t.opened_at >= '2026-01-01' AND p.category = 'hardware'",
                 [["support_tickets", "product_catalog"]],
                 traps=[("products_old_pricelist", h4_trap, "an old price list with out-of-date categories")],
                 queries=["support tickets urgent", "products category"],
                 slots=[{"query": 0, "right": "support_tickets"},
                        {"query": 1, "right": "product_catalog", "trap": "products_old_pricelist"}], trap_sql=h4_trap),
        question("h5", "unanswerable",
                 "What was the average delivery time, in days, for orders shipped in September 2026?",
                 "", [],
                 traps=[("ops_turnaround_times", h5_trap, "support turnaround, which is not order delivery")],
                 queries=["delivery time days orders shipped"],
                 slots=[{"query": 0, "right": None, "trap": "ops_turnaround_times"}], trap_sql=h5_trap),
    ]
    return practice, heldback


def build(seed: int = SEED) -> Synthetic:
    rng = random.Random(seed)
    core = _core(rng)
    tables = core + _distractors(rng, TOTAL_DATASETS - len(core), {t.name for t in core})
    rng.shuffle(tables)                                   # so position in the catalogue says nothing
    db = sqlite3.connect(":memory:")
    try:
        _load(db, tables)
        practice, heldback = _questions(db)
    finally:
        db.close()
    catalog = Catalog(datasets=[Dataset(name=t.name, description=t.description, rows=len(t.rows),
                                        columns=[Column(name=c, type=kind) for c, kind in t.columns]) for t in tables])
    return Synthetic(catalog, tables, practice, heldback)


def _dump(data) -> str:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=110)


def render(synthetic: Synthetic) -> dict[str, str]:
    """The committed files, as text: catalog.yaml and the two question sets."""
    header = "# Generated by promptlab.discovery.synthetic (seed {seed}). Do not edit: regenerate.\n".format(seed=SEED)
    return {
        "catalog.yaml": header + _dump(synthetic.catalog.model_dump(exclude={"datasets": {"__all__": {"note"}}})),
        "practice.yaml": header + _dump({"questions": [q.model_dump() for q in synthetic.practice]}),
        "heldback.yaml": header + _dump({"questions": [q.model_dump() for q in synthetic.heldback]}),
    }


def write_files(folder: Path, synthetic: Synthetic | None = None, *, heldback_folder: Path | None = None) -> list[Path]:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for name, text in render(synthetic or build()).items():
        # With an instructor's folder, the held-back files go there and the committed demo ones are left alone.
        target = heldback_folder if heldback_folder and name.startswith("heldback") else folder
        target.mkdir(parents=True, exist_ok=True)
        (target / name).write_text(text, encoding="utf-8")
        written.append(target / name)
    return written
