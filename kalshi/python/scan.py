import os, math, time
import requests
from dotenv import load_dotenv

load_dotenv()

# Default to DEMO for safety
BASE_URL = os.getenv("KALSHI_BASE_URL", "https://demo-api.kalshi.co/trade-api/v2")

YES_BID_MAX = int(os.getenv("YES_BID_MAX", "3"))   # miracle-ish if best YES bid <= 3¢  => implied NO ask >= 97¢
MIN_QTY     = int(os.getenv("MIN_QTY", "25"))      # require at least this qty at best price
LIMIT       = int(os.getenv("LIMIT", "1000"))      # markets page size
SLEEP       = float(os.getenv("SLEEP", "0.05"))    # polite pacing

def get_markets(session: requests.Session, cursor: str | None):
    params = {"status": "open", "limit": LIMIT}
    if cursor:
        params["cursor"] = cursor
    r = session.get(f"{BASE_URL}/markets", params=params, timeout=30)
    r.raise_for_status()
    return r.json()

def get_orderbook(session: requests.Session, ticker: str):
    # GET /markets/{ticker}/orderbook returns YES bids and NO bids (asks are implied)  [oai_citation:2‡Kalshi API Documentation](https://docs.kalshi.com/api-reference/market/get-market-orderbook?utm_source=chatgpt.com)
    r = session.get(f"{BASE_URL}/markets/{ticker}/orderbook", timeout=30)
    r.raise_for_status()
    return r.json().get("orderbook", {})

def main():
    s = requests.Session()
    s.headers.update({"User-Agent": "kalshi-miracle-scanner/0.1"})

    cursor = None
    scanned = 0
    cands = []

    while True:
        data = get_markets(s, cursor)
        markets = data.get("markets", [])
        cursor = data.get("cursor") or data.get("next_cursor")
        if not markets:
            break

        for m in markets:
            scanned += 1
            ticker = m.get("ticker")
            title = m.get("title") or m.get("question") or ""
            if not ticker:
                continue

            ob = get_orderbook(s, ticker)
            yes_bids = ob.get("yes", [])
            if not yes_bids:
                time.sleep(SLEEP)
                continue

            # orderbook arrays are [price_cents, quantity]
            best_yes_price, best_yes_qty = yes_bids[-1][0], yes_bids[-1][1]

            if best_yes_price <= YES_BID_MAX and best_yes_qty >= MIN_QTY:
                implied_no_buy = 100 - best_yes_price  # YES bid at X equals NO ask at 100-X  [oai_citation:3‡Kalshi API Documentation](https://docs.kalshi.com/api-reference/market/get-market-orderbook?utm_source=chatgpt.com)
                cands.append({
                    "ticker": ticker,
                    "title": title[:100],
                    "yes_bid_cents": best_yes_price,
                    "qty": best_yes_qty,
                    "no_buy_cents": implied_no_buy,
                })

            time.sleep(SLEEP)

        if not cursor:
            break

    cands.sort(key=lambda x: (x["no_buy_cents"], x["qty"]), reverse=True)

    print(f"\nBASE_URL: {BASE_URL}")
    print(f"Markets scanned: {scanned}")
    print(f"Candidates (YES bid <= {YES_BID_MAX}¢ and qty >= {MIN_QTY}): {len(cands)}\n")

    for i, c in enumerate(cands[:25], 1):
        print(f"{i:02d}. {c['ticker']} | YES bid {c['yes_bid_cents']}¢ -> buy NO {c['no_buy_cents']}¢ | qty {c['qty']} | {c['title']}")

if __name__ == "__main__":
    main()
