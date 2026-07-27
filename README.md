# moneditapp

Tracks savings and investments together, month by month, and answers the question a
balance alone cannot: **how much of this did I earn, and how much did I just deposit?**

`FastAPI` · `React` · `TypeScript` · `Docker` · `SQLite` · `Decimal` · 105 tests

![Portfolio for a month](docs/portfolio.png)

---

## The idea

Enter what you hold at the end of each month. moneditapp fetches the prices, values
everything in one currency, and compares it to last month — with the money you paid in
taken out of the comparison.

That last part is the whole point. If you deposit US$500 and your balance rises by
US$500, a tracker that only reads balances calls it a gain. It wasn't. Contributions
are recorded separately so a green number always means the portfolio worked, not that
you saved.

Two consequences worth knowing about:

- **Each month keeps the prices it was saved at.** Otherwise every month would be
  valued at today's prices and a price movement could never appear as a gain.
- **The default view is US dollars.** Under Argentine inflation a peso-denominated
  portfolio is green every single month, which makes the colour meaningless. The peso
  view is one click away and says so.

## What it prices

| Kind | Source | Needs a key |
|---|---|---|
| Argentine pesos | [dolarapi.com](https://dolarapi.com) — oficial, blue, MEP, CCL, cripto, tarjeta | no |
| US dollars | the base unit | — |
| Bitcoin | [CoinGecko](https://www.coingecko.com/) | no |
| S&P 500 | Yahoo Finance | no |
| Anything else | a price you set — a flat, a car, a term deposit | — |

No API keys and no accounts. A provider that stops answering leaves that holding marked
unpriced and the rest of the page intact.

## Running it

### Docker

```bash
docker compose up --build
```

Then open <http://localhost:8080>. The database lives in a named volume, so it survives
a rebuild.

### Locally

Backend:

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

Frontend, in a second shell:

```bash
cd frontend
npm install
npm run dev
```

The dev server proxies `/api` to the backend, so open <http://localhost:5173>. To serve
everything from the backend alone, run `npm run build` first — the API then serves
`frontend/dist` at the root.

## Using it

1. **Assets** — add what you hold. Pick how each is priced.
2. **Portfolio** — choose a month and record it. The previous month is carried forward,
   so an unchanged position doesn't have to be typed again; contributions always start
   at zero, because they belong to the month they were made in.
3. **History** — once two months exist, the charts start being worth looking at.

![Net worth and gains over time](docs/history.png)

The screenshot above is the honest version of a good year: net worth climbed from
US$25,425 to US$44,336, but only **US$1,690 of that was growth** — the other US$17,221
was money paid in. Two of the six months lost money. A balance-only tracker would have
shown six green months.

## How a month is measured

```
gain  = value now − value last month − paid in this month
return = gain ÷ (value last month + paid in this month)
```

The first month recorded is a baseline: it has no gain, because there is nothing before
it to have grown from.

Money is `Decimal` from end to end — parsed, stored as text in SQLite, and serialised to
JSON as a string. It never passes through a float, so a satoshi survives the round trip
and three lots of US$0.10 total US$0.30 rather than US$0.30000000000000004.

## API

Interactive docs at `/docs`.

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Version and whether each price source is answering |
| `GET /api/rates` | What one unit of each kind is worth in dollars |
| `GET/POST /api/assets` | List and add assets |
| `PUT/DELETE /api/assets/{id}` | Edit and remove an asset |
| `GET /api/months` | Months that have entries |
| `GET/PUT/DELETE /api/entries/{month}` | Read, replace and discard a month |
| `GET /api/portfolio/{month}?currency=` | A month valued, against the month before |
| `GET /api/history?currency=` | Net worth month by month |

## Configuration

Copy `backend/.env.example` to `backend/.env`.

| Setting | Default | Meaning |
|---|---|---|
| `DATABASE_PATH` | `moneditapp.db` | Where SQLite writes. |
| `PRICE_CACHE_SECONDS` | `900` | How long fetched prices are reused. |
| `DOLAR_KIND` | `bolsa` | Which quoted peso rate values peso holdings. `bolsa` (MEP) is the rate savings can actually be moved at. |

## Tests

```bash
cd backend && pytest
```

105 tests. Providers are mocked with `respx`, so the suite runs offline. Most of them
are about the money: that a contribution is never counted as a gain, that a price
movement is, that the first month is a baseline, and that a peso — worth about
US$0.00067 — is not rounded to zero.

## Layout

```
backend/
  app/
    money.py       Decimal helpers and the serialised money type
    models.py      the shapes the API accepts and returns
    storage.py     SQLite, including the rates each month was valued at
    prices.py      dolarapi, CoinGecko and Yahoo, each failing soft
    portfolio.py   valuation and contribution-adjusted returns
    main.py        HTTP surface
  tests/
frontend/
  src/components/  portfolio, history, snapshot editor, assets
```
