# Gold Value and Trend Model

A free, self-updating website. Every day GitHub downloads the latest data (gold prices, CPI, M2, 10-year yield, dollar index, T-bills) and republishes the page.

Educational tool. Not financial advice.

## Files

| File | What it does |
|---|---|
| `index.html` | The website |
| `data.json` | The data the website reads (updated automatically) |
| `update_data.py` | Downloads fresh data and checks it before saving |
| `.github/workflows/update.yml` | Tells GitHub to run the update every day and publish the site |

## Run the update by hand

GitHub → your repository → **Actions** → **Update data and publish** → **Run workflow**.

## If something goes wrong

- A red ❌ in the Actions tab means the update stopped. The website keeps showing the last good data. GitHub emails you when this happens. Click the failed run to read the message. Often it's a temporary FRED outage, and the next day's run fixes it.
- GitHub pauses scheduled jobs in public repositories after 60 days with no activity. The daily data commits normally keep it active. If it ever pauses, open **Actions** and click **Enable workflow**.

## Data sources

- Gold monthly averages: https://github.com/datasets/gold-prices
- FRED, Federal Reserve Bank of St. Louis: CPIAUCSL, M2SL, GS10, DGS10, TB3MS, TWEXBMTH, TWEXBGSMTH, DTWEXBGS
- Live spot price: gold-api.com
