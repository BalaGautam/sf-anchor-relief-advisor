#!/usr/bin/env python3
"""Load real historical SF closed-business counts (PDDL license) for ALL 10 SF corridors
into isolated dataset `a4i_anchor_v1`, separating real underlying closures from San Francisco
Treasurer & Tax Collector (TTX) administrative batch-purge dates (June 30 FY renewal purge &
December 31 calendar closeout).

Data source: SF Registered Business Locations (data.sf.gov/resource/g8m3-pdis.json)
License: Open Data Commons Public Domain Dedication and License (PDDL).
"""

from __future__ import annotations

import csv
import json
import subprocess
import tempfile
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

PROJECT_ID = "qwiklabs-gcp-00-73b233a8c272"
DATASET = "a4i_anchor_v1"
ENDPOINT = "https://data.sf.gov/resource/g8m3-pdis.json"

CORRIDORS = [
    "Central Market",
    "Mission Street",
    "Chinatown",
    "Market/Castro",
    "Union Street",
    "North Beach",
    "Parkside Taraval",
    "24th St",
    "Geary Boulevard",
    "West Portal",
]


def fetch_closures(corridor: str) -> tuple[str, list[dict]]:
    where = (
        f"business_corridor='{corridor}' "
        "AND location_end_date IS NOT NULL "
        "AND location_end_date >= '2018-01-01T00:00:00.000' "
        "AND location_end_date < '2026-08-01T00:00:00.000'"
    )
    params = urllib.parse.urlencode(
        {
            "$select": "location_end_date, self_reported_naics_code, dba_name",
            "$where": where,
            "$limit": 50000,
        }
    )
    url = f"{ENDPOINT}?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "a4i-2026-c3-loader/2.0"})
    with urllib.request.urlopen(req, timeout=45) as resp:
        return corridor, json.loads(resp.read().decode("utf-8"))


def month_range(start_ym: tuple[int, int], end_ym: tuple[int, int]) -> list[str]:
    y, m = start_ym
    ey, em = end_ym
    months = []
    while (y, m) <= (ey, em):
        months.append(f"{y:04d}-{m:02d}-01")
        m += 1
        if m > 12:
            m = 1
            y += 1
    return months


def main() -> None:
    monthly_raw: dict[tuple[str, str], int] = defaultdict(int)
    monthly_depurged: dict[tuple[str, str], int] = defaultdict(int)
    monthly_purge_days: dict[tuple[str, str], int] = defaultdict(int)

    naics_recent: dict[tuple[str, str, str], dict[str, int]] = defaultdict(
        lambda: {"recent_12m": 0, "prior_12m": 0, "total_2018_2026": 0}
    )

    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(fetch_closures, CORRIDORS))

    for corridor, rows in results:
        purge_cnt = 0
        for r in rows:
            dt = str(r.get("location_end_date", ""))[:10]
            if len(dt) < 10:
                continue
            ym = dt[:7] + "-01"
            mmdd = dt[5:10]
            # SF TTX administrative batch-purge dates: June 30 (FY renewal) & Dec 31 (calendar closeout)
            is_ttx_purge_day = mmdd in ("06-30", "12-31")
            monthly_raw[(corridor, ym)] += 1
            if is_ttx_purge_day:
                monthly_purge_days[(corridor, ym)] += 1
                purge_cnt += 1
            else:
                monthly_depurged[(corridor, ym)] += 1

            naics_raw = str(r.get("self_reported_naics_code") or "UNKNOWN").strip()
            digits = "".join(ch for ch in naics_raw if ch.isdigit())
            naics4 = digits[:4] if len(digits) >= 4 else (digits or "UNKN")
            bucket = naics_recent[(corridor, naics4, naics_raw)]
            bucket["total_2018_2026"] += 1
            if not is_ttx_purge_day:
                if "2025-08-01" <= dt < "2026-08-01":
                    bucket["recent_12m"] += 1
                elif "2024-08-01" <= dt < "2025-08-01":
                    bucket["prior_12m"] += 1
        print(f"  {corridor:<18}: {len(rows):>5} total closures ({purge_cnt:>4} on June 30/Dec 31 TTX purge days)")

    all_months = month_range((2018, 1), (2026, 7))

    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="") as mf:
        writer = csv.writer(mf)
        writer.writerow(["corridor", "closure_month", "closures_count", "closures_raw", "ttx_purge_day_closures"])
        for corridor in CORRIDORS:
            for m in all_months:
                writer.writerow(
                    [
                        corridor,
                        m,
                        monthly_depurged.get((corridor, m), 0),
                        monthly_raw.get((corridor, m), 0),
                        monthly_purge_days.get((corridor, m), 0),
                    ]
                )
        monthly_path = mf.name

    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="") as nf:
        writer = csv.writer(nf)
        writer.writerow(
            [
                "corridor",
                "naics4",
                "naics_description",
                "recent_12m_closures",
                "prior_12m_closures",
                "total_closures_2018_2026",
            ]
        )
        for (corridor, naics4, desc), stats in sorted(naics_recent.items()):
            writer.writerow(
                [
                    corridor,
                    naics4,
                    desc,
                    stats["recent_12m"],
                    stats["prior_12m"],
                    stats["total_2018_2026"],
                ]
            )
        naics_path = nf.name

    subprocess.run(
        [
            "bq",
            f"--project_id={PROJECT_ID}",
            "--location=US",
            "load",
            "--source_format=CSV",
            "--skip_leading_rows=1",
            "--replace",
            "--label",
            "datacloud:antigravity",
            f"{DATASET}.sf_corridor_closures_monthly",
            monthly_path,
            "corridor:STRING,closure_month:DATE,closures_count:INT64,closures_raw:INT64,ttx_purge_day_closures:INT64",
        ],
        check=True,
    )

    subprocess.run(
        [
            "bq",
            f"--project_id={PROJECT_ID}",
            "--location=US",
            "load",
            "--source_format=CSV",
            "--skip_leading_rows=1",
            "--replace",
            "--label",
            "datacloud:antigravity",
            f"{DATASET}.sf_naics_closure_velocity",
            naics_path,
            "corridor:STRING,naics4:STRING,naics_description:STRING,recent_12m_closures:INT64,prior_12m_closures:INT64,total_closures_2018_2026:INT64",
        ],
        check=True,
    )
    print("Loaded 10-corridor de-purged sf_corridor_closures_monthly and sf_naics_closure_velocity.")


if __name__ == "__main__":
    main()
