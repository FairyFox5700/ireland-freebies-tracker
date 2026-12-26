# Free Finds Ireland

A public, daily-updated dashboard for legitimate free items, samples, gifts, and no-purchase prize draws available in the Republic of Ireland.

## Live dashboard

https://fairyfox5700.github.io/ireland-freebies-tracker/

## What it tracks

- **Free items:** actual gifts or samples, with stock and eligibility warnings.
- **Prize draws:** free-entry competitions, clearly labelled as a chance to win.
- Provider link, claim requirements, source check date, location, and closing date.
- Personal saved list stored only in the browser (`localStorage`).

## Data and safety

The updater reads only `https://freebie.ie/sitemap.xml` and public listing pages allowed by that site's `robots.txt`. It does not use or bypass `/api`, submit forms, enter competitions, or collect personal data. Each card links to both the official provider and the source listing.

A refresh is rejected if it yields fewer than two offers, duplicate IDs, incomplete records, or a suspiciously sharp count drop. Failed fetches do not replace the last-known-good `data.json`.

Always verify the provider's current terms. Never pay or provide card details to release a supposedly free item or prize.

## Run locally

```bash
python update.py
python -m http.server 4177
```

Open <http://localhost:4177>.

## Test

```bash
python -m unittest discover -s tests -v
python update.py --check
node --check app.js
```

## Automation

- `.github/workflows/refresh.yml` refreshes the snapshot daily at 06:17 UTC, commits data changes, and sends a Telegram alert when new offer IDs appear.
- `.github/workflows/pages.yml` tests and deploys the static dashboard to GitHub Pages.

## License

MIT. Offer copy and images remain the property of their respective sources and providers.
