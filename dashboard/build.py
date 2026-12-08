"""Build the static dashboard into _site/.

    python -m dashboard.build

Reads small committed files (summary/, trends/, stores/stores.csv) and, for the
product pages, the product history in state/ if it is there. Writes
_site/index.html plus JSON under _site/data/. No snapshot files are needed.

Charts over time use a fixed panel of stores, so that adding stores to the list
does not look like a change in prices: the panel is every store fetched
successfully in the first snapshot that covered (nearly) the full store list.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import re
import shutil
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

VANTAGE = "github-actions"  # prices can differ by vantage point; never mix them
SHOPPING = re.compile(
    r"black friday|cyber monday|deal|sale|discount|coupon|walmart|amazon|target|best buy|costco|ebay|etsy|temu|shein"
    r"|aliexpress|ps5|playstation|xbox|nintendo|switch 2|iphone|ipad|airpods|macbook|galaxy|pixel|kindle|lego|dyson"
    r"|air fryer|oled|laptop|headphones|gift",
    re.I,
)


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def num(value, cast=float):
    return cast(value) if value not in ("", None) else None


def run_time(run_id: str) -> str:
    return datetime.strptime(run_id, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_prices(summary: Path, stores_csv: Path) -> tuple[dict, dict]:
    runs = [r for r in read_csv(summary / "runs.csv") if r["vantage"] == VANTAGE]
    runs.sort(key=lambda r: r["run_id"])
    wanted = {r["run_id"] for r in runs}
    by_store: dict[str, list[dict]] = defaultdict(list)
    for path in sorted((summary / "store_runs").glob("*.csv")):
        for row in read_csv(path):
            if row["run_id"] in wanted and row["ok"] == "1":
                by_store[row["store"]].append(row)
    for rows in by_store.values():
        rows.sort(key=lambda r: r["run_id"])
    meta = {r["domain"]: r for r in read_csv(stores_csv)}
    if not runs:
        return {"latest": None, "runs": [], "stores": [], "baseline_run": None}, {}

    most = max(int(r["stores_ok"]) for r in runs)
    baseline = next(r["run_id"] for r in runs if int(r["stores_ok"]) >= 0.9 * most)
    panel = {s for s, rows in by_store.items() if any(r["run_id"] == baseline for r in rows)}

    # Per-store history, with the price index chained from each run-to-run ratio.
    details: dict[str, list] = {}
    table = []
    for store, rows in by_store.items():
        index, cuts, rises, inflated, series = 100.0, 0, 0, 0, []
        for r in rows:
            index *= num(r["price_ratio"]) or 1.0
            cuts += num(r["price_down"], int) or 0
            rises += num(r["price_up"], int) or 0
            inflated += num(r["discount_inflated"], int) or 0
            variants = num(r["variants"], int) or 0
            share = (num(r["marked_down"], int) or 0) / variants if variants else 0.0
            r["_share"], r["_index"] = share, index
            series.append(
                [r["run_id"], variants, round(share, 4), num(r["median_discount"]), num(r["price_down"], int),
                 num(r["price_up"], int), num(r["discount_inflated"], int), round(index, 2)]
            )  # fmt: skip
        details[store] = series
        first, last = rows[0], rows[-1]
        m = meta.get(store, {})
        table.append(
            {
                "d": store,
                "m": m.get("country", ""),
                "pl": m.get("platform") or "shopify",
                "c": m.get("currency", ""),
                "v": num(last["variants"], int) or 0,
                "s": round(last["_share"], 4),
                "md": num(last["median_discount"]),
                "mp": num(last["median_price"]),
                "s0": round(first["_share"], 4),
                "idx": round(index, 2),
                "cuts": cuts,
                "rises": rises,
                "infl": inflated,
                "n": len(rows),
                "first": first["run_id"],
                "last": last["run_id"],
            }
        )
    table.sort(key=lambda r: -r["v"])

    # Panel series: one point per run from the baseline on.
    at = {(s, r["run_id"]): r for s, rows in by_store.items() if s in panel for r in rows}
    series, index = [], 100.0
    for run in runs:
        rid = run["run_id"]
        if rid < baseline:
            continue
        rows = [at[(s, rid)] for s in panel if (s, rid) in at]
        variants = sum((num(r["variants"], int) or 0) for r in rows)
        weight = sum(num(r["matched"], int) or 0 for r in rows if num(r["price_ratio"]))
        if weight:
            log = sum((num(r["matched"], int) or 0) * math.log(num(r["price_ratio"])) for r in rows if num(r["price_ratio"]))
            index *= math.exp(log / weight)
        shares = sorted(r["_share"] for r in rows)
        compared = rid != baseline and weight > 0
        series.append(
            {
                "run_id": rid,
                "t": run_time(rid),
                "stores": len(rows),
                "variants": variants,
                "share": round(sum((num(r["marked_down"], int) or 0) for r in rows) / variants, 4) if variants else None,
                "median_store_share": round(shares[len(shares) // 2], 4) if shares else None,
                "cuts": sum(num(r["price_down"], int) or 0 for r in rows) if compared else None,
                "rises": sum(num(r["price_up"], int) or 0 for r in rows) if compared else None,
                "inflated": sum(num(r["discount_inflated"], int) or 0 for r in rows) if compared else None,
                "index": round(index, 3),
            }
        )

    last = runs[-1]
    latest = {k: num(v, int) if k not in ("run_id", "prev_run_id", "vantage", "median_discount") else v for k, v in last.items()}
    latest["median_discount"] = num(last["median_discount"])
    latest["t"] = run_time(last["run_id"])
    return {
        "latest": latest,
        "baseline_run": baseline,
        "baseline_t": run_time(baseline),
        "panel_stores": len(panel),
        "runs": series,
        "stores": table,
    }, details


def build_trends(trends: Path) -> dict:
    views: dict[str, list] = defaultdict(list)
    for r in read_csv(trends / "pageviews.csv"):
        views[r["article"]].append([r["date"], int(r["views"])])

    suggest_files = sorted((trends / "suggest").glob("*.csv"))
    first_seen: dict[tuple, str] = {}
    latest_rows: list[dict] = []
    for path in suggest_files:
        rows = read_csv(path)
        for r in rows:
            first_seen.setdefault((r["geo"], r["seed"], r["suggestion"]), r["fetched_at"])
        if path == suggest_files[-1] and rows:
            newest = max(r["fetched_at"] for r in rows)
            latest_rows = [r for r in rows if r["fetched_at"] == newest]
    started = min(first_seen.values(), default="")
    suggest = defaultdict(lambda: defaultdict(list))
    for r in sorted(latest_rows, key=lambda r: int(r["rank"])):
        seen = first_seen[(r["geo"], r["seed"], r["suggestion"])]
        suggest[r["geo"]][r["seed"]].append([r["suggestion"], seen[:10], seen != started])

    trending_files = sorted((trends / "trending").glob("*.csv"))
    now: dict[str, list] = {}
    shopping: dict[tuple, dict] = {}
    newest = ""
    for path in trending_files:
        rows = read_csv(path)
        for r in rows:
            if SHOPPING.search(r["query"]):
                key = (r["geo"], r["query"].lower())
                hit = shopping.setdefault(key, {"geo": r["geo"], "query": r["query"], "first": r["fetched_at"], "traffic": 0})
                hit["last"] = r["fetched_at"]
                hit["traffic"] = max(hit["traffic"], num(r["approx_traffic"], int) or 0)
        if path == trending_files[-1] and rows:
            newest = max(r["fetched_at"] for r in rows)
            for r in sorted((r for r in rows if r["fetched_at"] == newest), key=lambda r: int(r["rank"])):
                now.setdefault(r["geo"], []).append([r["query"], num(r["approx_traffic"], int), r["news_title"]])
    return {
        "pageviews": views,
        "suggest": suggest,
        "suggest_at": latest_rows[0]["fetched_at"] if latest_rows else None,
        "trending": now,
        "trending_at": newest or None,
        "shopping": sorted(shopping.values(), key=lambda h: h["last"], reverse=True)[:200],
    }


MOVERS = """
WITH ends AS (
    SELECT store, product_id,
        arg_min(price_min, run_id) FILTER (price_min IS NOT NULL) AS p0,
        arg_min(greatest(coalesce(compare_at, 0), price_max), run_id) FILTER (price_min IS NOT NULL) AS ref0,
        arg_max(price_min, run_id) AS p1, arg_max(compare_at, run_id) AS c1,
        min(run_id) AS first_run, max(run_id) AS last_run
    FROM history GROUP BY store, product_id HAVING count(*) > 1
), scored AS (
    SELECT e.*, i.title, i.handle, p1 / p0 AS ratio, c1 / ref0 AS ref_ratio
    FROM ends e LEFT JOIN info i USING (store, product_id)
    WHERE p1 IS NOT NULL AND p0 >= 5
)
SELECT kind, store, product_id, title, handle, p0, p1, ref0, c1 FROM (
    SELECT 'cuts' AS kind, *, ratio AS score FROM scored WHERE ratio BETWEEN 0.05 AND 0.97
    UNION ALL SELECT 'rises', *, -ratio FROM scored WHERE ratio BETWEEN 1.03 AND 20
    UNION ALL SELECT 'inflated', *, -ref_ratio FROM scored WHERE c1 > p1 AND p1 >= p0 - 0.005 AND ref_ratio BETWEEN 1.03 AND 20
)
QUALIFY row_number() OVER (PARTITION BY kind, store ORDER BY score, product_id) <= 3
ORDER BY kind, score, store, product_id  -- ties broken the same way every time
"""


_ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


def slug(title: str) -> str:
    """The handle Shopify usually derives from a title; index.html has the same rule.

    ASCII-only on purpose, so that Python and every browser agree exactly.
    """
    return re.sub(r"[^a-z0-9_]+", "-", title.translate(_ASCII_LOWER)).strip("-")


def _scale(values: list[float]) -> int | None:
    """The smallest power of ten that makes every price a whole number, or None."""
    for scale in (100, 1000, 10000):
        if all(round(v * scale) / scale == v for v in values):
            return scale
    return None


def encode_products(runs: list[str], products: list, keep_handles: bool) -> dict:
    """A store's products as columns, which gzip packs far tighter than one list per product.

    Format 2 (decode_products and index.html undo it exactly):
      id  product ids, each as the difference from the one before (ids ascend)
      t   titles
      h   handles, only when the store's links need them (not WooCommerce):
          "" means slug(title), 0 means none
      n   number of records per product
      r   run index of each record, as the difference from the product's last one
      p   lowest price * scale, or null where the product was removed
      x   (highest - lowest) * scale, 0 if the same
      c   "was" price * scale, or null
    Prices are stored as is (scale null) if no scale makes them whole numbers;
    x is then the highest price itself, or null if the same.
    """
    prices = [v for _, _, _, ev in products for e in ev for v in e[1:] if v is not None]
    scale = _scale(prices)
    put = (lambda v: round(v * scale)) if scale else (lambda v: v)
    ids, t, h, n, r, p, x, c = [], [], [], [], [], [], [], []
    prev = 0
    for pid, title, handle, ev in products:
        ids.append(pid - prev)
        prev = pid
        t.append(title)
        h.append("" if handle and handle == slug(title) else handle or 0)
        n.append(len(ev))
        last = 0
        for e in ev:
            r.append(e[0] - last)
            last = e[0]
            if e[1] is None:
                p.append(None), x.append(0), c.append(None)
            else:
                p.append(put(e[1]))
                if scale:
                    x.append(0 if e[2] is None else put(e[2]) - put(e[1]))
                else:  # a float difference would not add back exactly
                    x.append(e[2])
                c.append(None if e[3] is None else put(e[3]))
    out = {"v": 2, "runs": runs, "scale": scale, "id": ids, "t": t, "n": n, "r": r, "p": p, "x": x, "c": c}
    if keep_handles:
        out["h"] = h
    return out


def decode_products(d: dict) -> list:
    """Format 2 back to [id, title, handle, [[run, lowest, highest or None, "was" or None] or [run, None]]]."""
    scale = d["scale"]
    get = (lambda v: v / scale) if scale else (lambda v: v)
    products, i, pid = [], 0, 0
    for k, title in enumerate(d["t"]):
        pid += d["id"][k]
        h = d["h"][k] if "h" in d else ""
        handle = slug(title) if h == "" and "h" in d else (h or "")
        ev, run = [], 0
        for _ in range(d["n"][k]):
            run += d["r"][i]
            if d["p"][i] is None:
                ev.append([run, None])
            else:
                hi = (get(d["p"][i] + d["x"][i]) if d["x"][i] else None) if scale else d["x"][i]
                ev.append([run, get(d["p"][i]), hi, None if d["c"][i] is None else get(d["c"][i])])
            i += 1
        products.append([pid, title, handle, ev])
    return products


def build_products(state: Path, out: Path, woocommerce: set[str] = frozenset()) -> dict | None:
    """Per-store product files and the lists of biggest moves, from the newest state files.

    Product row: [id, title, handle, [[run index, lowest price, highest price or
    null if the same, compare-at or null], ...]]; a removal is [run index, null].
    Written as columns (encode_products); WooCommerce stores get no handles,
    since their links use the product id.
    """
    history = sorted(state.glob("product-history-*.parquet"))
    info = sorted(state.glob("product-info-*.parquet"))
    if not history or not info:
        return None
    from collector import workdb  # needs duckdb, which only this part uses

    # A database that spills to disk: joining and sorting 36 million history rows
    # with 31 million titles in memory made the runner stop answering (26 Nov).
    with workdb.connect(state) as db:
        return _build_products(db, history, info, out, woocommerce)


def _build_products(db, history: list[Path], info: list[Path], out: Path, woocommerce: set[str]) -> dict:
    db.execute(f"CREATE VIEW history AS SELECT * FROM read_parquet('{history[-1]}')")
    db.execute(f"CREATE VIEW info AS SELECT * FROM read_parquet('{info[-1]}')")
    runs = [r for (r,) in db.execute("SELECT DISTINCT run_id FROM history ORDER BY 1").fetchall()]
    index = {r: i for i, r in enumerate(runs)}
    directory = out / "data" / "products"
    if directory.exists():
        shutil.rmtree(directory)
    directory.mkdir(parents=True)

    cur = db.execute(
        """
        SELECT h.store, h.product_id, i.title, i.handle, h.run_id, h.price_min, h.price_max, h.compare_at
        FROM history h LEFT JOIN info i USING (store, product_id)
        ORDER BY h.store, h.product_id, h.run_id
        """
    )
    counts: dict[str, int] = {}
    store, products, product = None, [], None

    def flush() -> None:
        if store is not None:
            # Columns, then gzip: the site has a 1 GB limit (the list-per-product
            # files reached 974 MB on 8 Dec); the page unpacks them with the
            # browser's DecompressionStream. Each file is checked to decode exactly.
            keep = store not in woocommerce
            encoded = encode_products(runs, products, keep)
            expect = products if keep else [[a, b, "", e] for a, b, _, e in products]
            if decode_products(encoded) != expect:
                raise SystemExit(f"products of {store} do not decode to what was encoded")
            body = json.dumps(encoded, separators=(",", ":"), ensure_ascii=False).encode()
            (directory / f"{store}.json.gz").write_bytes(gzip.compress(body, 9, mtime=0))
            counts[store] = len(products)

    while batch := cur.fetchmany(200_000):
        for s_, pid, title, handle, run_id, lo, hi, cmp_ in batch:
            if s_ != store:
                flush()
                store, products, product = s_, [], None
            if product is None or product[0] != pid:
                product = [pid, title or handle or str(pid), handle or "", []]
                products.append(product)
            if lo is None:
                product[3].append([index[run_id], None])
            else:
                product[3].append([index[run_id], lo, None if hi is None or abs(hi - lo) < 0.005 else hi, cmp_])
    flush()

    movers: dict[str, list] = {"cuts": [], "rises": [], "inflated": []}
    for kind, s_, pid, title, handle, p0, p1, ref0, c1 in db.execute(MOVERS).fetchall():
        if len(movers[kind]) < 150:
            movers[kind].append([s_, pid, title or handle or str(pid), p0, p1, ref0, c1])
    (out / "data" / "movers.json").write_text(json.dumps(movers, separators=(",", ":")))
    size = sum(f.stat().st_size for f in directory.iterdir())
    print(f"products: {sum(counts.values())} in {len(counts)} stores, {size // 1_000_000} MB, through {runs[-1]}")
    return {"runs": len(runs), "last_run": runs[-1], "stores": counts}



STORE_FIELDS = ["d", "m", "pl", "c", "v", "s", "md", "mp", "s0", "idx", "cuts", "rises", "infl", "n", "first", "last"]


def write_store_table(path: Path, table: list[dict], products: dict[str, int]) -> int:
    """{"fields": [...], "runs": [...], "rows": [[...], ...]}; first/last are indices into runs,
    and the last field is the number of products with a price history (0: none)."""
    runs = sorted({r for row in table for r in (row["first"], row["last"])})
    at = {r: i for i, r in enumerate(runs)}
    rows = [
        [at[row[k]] if k in ("first", "last") else row.get(k) for k in STORE_FIELDS] + [products.get(row["d"], 0)]
        for row in table
    ]
    path.write_text(json.dumps({"fields": STORE_FIELDS + ["np"], "runs": runs, "rows": rows}, separators=(",", ":")))
    return path.stat().st_size


def copy_validation(src: Path, dst: Path, repo: str) -> None:
    """The validation coding page, its sample and the screenshot log, if drawn."""
    if not (src / "index.html").exists():
        return
    dst.mkdir(parents=True, exist_ok=True)
    for name in ("index.html", "sample.csv", "shots.csv", "shots-live.csv"):
        if (src / name).exists():
            shutil.copy(src / name, dst / name)
    (dst / "config.json").write_text(json.dumps({"repo": repo}))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--summary", type=Path, default=Path("summary"))
    ap.add_argument("--trends", type=Path, default=Path("trends"))
    ap.add_argument("--stores", type=Path, default=Path("stores/stores.csv"))
    ap.add_argument("--state", type=Path, default=Path("state"), help="product history files; skipped if absent")
    ap.add_argument("--out", type=Path, default=Path("_site"))
    ap.add_argument("--validation", type=Path, default=Path("research/validation"), help="coding page and sample")
    ap.add_argument("--repo", default="muaz-32/black-friday-price-audit")
    args = ap.parse_args()

    prices, details = build_prices(args.summary, args.stores)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "data").mkdir(exist_ok=True)
    with args.stores.open(newline="") as f:
        woocommerce = {r["domain"] for r in csv.DictReader(f) if r.get("platform") == "woocommerce"}
    products = build_products(args.state, args.out, woocommerce)
    # The store table goes in a file of its own, as columns rather than one
    # object per store: the page shows its charts from overview.json first and
    # fills the tables when this arrives (11 MB in one file made the first view
    # slow, more so on slow connections).
    table = prices.pop("stores")
    counts = (products or {}).pop("stores", {})
    stores_file = write_store_table(args.out / "data" / "stores.json", table, counts)
    data = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repo": args.repo,
        "prices": prices,
        "trends": build_trends(args.trends),
        "products": products,
    }
    store_dir = args.out / "data" / "store"
    if store_dir.exists():
        shutil.rmtree(store_dir)
    store_dir.mkdir(parents=True)
    (args.out / "data" / "overview.json").write_text(json.dumps(data, separators=(",", ":")))
    for store, series in details.items():
        (store_dir / f"{store}.json").write_text(json.dumps(series, separators=(",", ":")))
    shutil.copy(Path(__file__).parent / "index.html", args.out / "index.html")
    copy_validation(args.validation, args.out / "validation", args.repo)
    (args.out / ".nojekyll").write_text("")
    size = (args.out / "data" / "overview.json").stat().st_size
    print(
        f"built {args.out}: {len(prices['runs'])} runs in the series, {len(details)} stores, "
        f"overview.json {size // 1024} KB, stores.json {stores_file // 1024} KB"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
