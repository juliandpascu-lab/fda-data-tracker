from __future__ import annotations

import gzip
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .config import ITEMS, source_key
from .schema import RAW_DIR


BACKFILL_API_TEMPLATE = "https://query2.finance.yahoo.com/v8/finance/chart/{ticker}?period1={period1}&period2={period2}&interval=1d&events=div%2Csplits"


def fetch_historical_raw(ticker: str, target_date: date, timeout: int = 30) -> bytes:
    start = datetime.combine(target_date - timedelta(days=2), datetime.min.time(), tzinfo=timezone.utc)
    end = datetime.combine(target_date + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)
    url = BACKFILL_API_TEMPLATE.format(ticker=quote(ticker, safe=""), period1=int(start.timestamp()), period2=int(end.timestamp()))
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "FDA-Data-Tracker/0.1"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=timeout) as response:
                body = response.read()
            if not body.startswith(b"{"):
                raise ValueError("historical response was not JSON")
            return body
        except HTTPError as exc:
            if exc.code != 429 or attempt == 2:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("historical source request failed")


def backfill_dates(target_dates: list[date], raw_dir: Path = RAW_DIR) -> int:
    written = 0
    for target_date in sorted(set(target_dates)):
        day_dir = raw_dir / target_date.isoformat()
        day_dir.mkdir(parents=True, exist_ok=True)
        for item in ITEMS:
            output = day_dir / f"{source_key(item)}.json.gz"
            if output.exists():
                continue
            body = fetch_historical_raw(item.ticker, target_date)
            with gzip.open(output, "wb") as handle:
                handle.write(body)
            written += 1
            time.sleep(0.2)
    return written
