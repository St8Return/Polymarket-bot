const BASE_URL = process.env.KALSHI_BASE_URL ?? "https://demo-api.kalshi.co/trade-api/v2";
const YES_BID_MAX = Number(process.env.YES_BID_MAX ?? 3);
const MIN_QTY = Number(process.env.MIN_QTY ?? 25);
const LIMIT = Number(process.env.LIMIT ?? 1000);
const SLEEP = Number(process.env.SLEEP ?? 0.05);

function sleep(s: number) { return new Promise(res => setTimeout(res, s * 1000)); }

async function getMarkets(cursor?: string) {
  const url = new URL(`${BASE_URL}/markets`);
  url.searchParams.set("status", "open");
  url.searchParams.set("limit", String(LIMIT));
  if (cursor) url.searchParams.set("cursor", cursor);
  const r = await fetch(url);
  if (!r.ok) throw new Error(`markets ${r.status}: ${await r.text()}`);
  return r.json() as Promise<{ markets: any[]; cursor?: string; next_cursor?: string }>;
}

async function getOrderbook(ticker: string) {
  // GET /markets/{ticker}/orderbook (YES bids and NO bids; asks implied)  [oai_citation:4‡Kalshi API Documentation](https://docs.kalshi.com/api-reference/market/get-market-orderbook?utm_source=chatgpt.com)
  const r = await fetch(`${BASE_URL}/markets/${ticker}/orderbook`);
  if (!r.ok) throw new Error(`orderbook ${r.status}: ${await r.text()}`);
  const j = await r.json();
  return j.orderbook ?? {};
}

(async function main() {
  let cursor: string | undefined = undefined;
  let scanned = 0;
  const cands: any[] = [];

  while (true) {
    const data = await getMarkets(cursor);
    const markets = data.markets ?? [];
    cursor = data.cursor ?? data.next_cursor;

    if (markets.length === 0) break;

    for (const m of markets) {
      scanned++;
      const ticker = m.ticker;
      const title = m.title ?? m.question ?? "";
      if (!ticker) continue;

      const ob = await getOrderbook(ticker);
      const yesBids: [number, number][] = ob.yes ?? [];
      if (yesBids.length === 0) { await sleep(SLEEP); continue; }

      const [bestYesPrice, bestYesQty] = yesBids[yesBids.length - 1];
      if (bestYesPrice <= YES_BID_MAX && bestYesQty >= MIN_QTY) {
        const noBuy = 100 - bestYesPrice;
        cands.push({ ticker, title: String(title).slice(0, 100), yesBid: bestYesPrice, qty: bestYesQty, noBuy });
      }
      await sleep(SLEEP);
    }

    if (!cursor) break;
  }

  cands.sort((a, b) => (b.noBuy - a.noBuy) || (b.qty - a.qty));

  console.log(`\nBASE_URL: ${BASE_URL}`);
  console.log(`Markets scanned: ${scanned}`);
  console.log(`Candidates: ${cands.length}\n`);
  cands.slice(0, 25).forEach((c, i) => {
    console.log(`${String(i + 1).padStart(2, "0")}. ${c.ticker} | YES bid ${c.yesBid}¢ -> buy NO ${c.noBuy}¢ | qty ${c.qty} | ${c.title}`);
  });
})().catch(e => { console.error(e); process.exit(1); });
