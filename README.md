# Farm Machinery Price Search

An owner-oriented Streamlit prototype for occasional farm machinery price research across Canada and the United States.

## Current prototype behavior

- Accepts a make/model search and shows the prioritized source list with inclusion checkboxes.
- Creates source search links for Ritchie Bros., TEAM Auctions, Michener Allen, Action Time, ActionValues, MarketBook, AgDealer, and Kijiji.
- Lets the owner record a result found on a source page, including sold/asking type, date, price, currency, country, hours, location, and original listing URL.
- Shows saved results in lowest-to-highest order, with a lowest/average/highest summary in CAD-normalized values.
- Shades US listing cards light gray and labels them US.
- Shows original USD amounts followed by CAD equivalents using the newest available Bank of Canada daily USD/CAD rate.
- Exports the current search results to CSV.
- Saves searches and result snapshots in Google Sheets when configured.
- Does not require site usernames or passwords.

**Automated listing collection is not implemented yet.** Each source has its own access rules and page/API behavior. The app does not claim that a source was searched just because it generated a link. Until a permitted connector is added, the owner opens the source link and can enter the result manually. This keeps the prototype honest and useful without bypassing site controls.

## Run locally

1. Install Python 3.12 or newer.
2. Create and activate a virtual environment.
3. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Optional: configure Google Sheets and owner password as described below. `.env` is loaded automatically for local development.
5. Start the app:

   ```powershell
   streamlit run app.py
   ```

## Google Sheets setup

Create a Google Cloud service account with Google Sheets API access, create or choose a spreadsheet, and share that spreadsheet with the service account email as an editor. Keep its private key private.

For local work, create `.streamlit/secrets.toml` (already ignored by Git) with:

```toml
GOOGLE_SHEETS_SPREADSHEET_ID = "your-spreadsheet-id"
APP_PASSWORD = "choose-a-private-password"

[gcp_service_account]
type = "service_account"
project_id = "your-project-id"
private_key_id = "your-private-key-id"
private_key = "-----BEGIN PRIVATE KEY-----\nreplace-with-real-private-key\n-----END PRIVATE KEY-----\n"
client_email = "your-service-account@your-project.iam.gserviceaccount.com"
client_id = "your-client-id"
token_uri = "https://oauth2.googleapis.com/token"
```

The app creates these tabs on first save:

- `SearchHistory`: one row per submitted query, selected source lists, time, and source statuses.
- `SearchResults`: result snapshots linked to a search ID.

The spreadsheet should remain private to the owner. The service account only needs access to the spreadsheet shared with it.

## Owner access and deployment

Local use is owner-only by default because the app is only reachable on the owner’s machine. If deployed to a shared host, configure `APP_PASSWORD` in the host’s secrets before sharing the app. Do not put the password, service-account key, or any other secret in GitHub. Streamlit Community Cloud may expose an app URL; use its access controls and the app password, and do not make the history spreadsheet public.

## Source connectors

The search-source list is in `app.py`. Each connector should be added only after confirming a source-approved API, feed, export, or permitted page access. A connector should:

1. Accept the user query and source-specific filters.
2. Return normalized listing records with source, original URL, listing type, price/currency, date, hours, location, and match information.
3. Restrict sold results to the prior 12 months and exclude unconfirmed sale outcomes.
4. Return an explicit status when blocked, unavailable, or empty.
5. Avoid login automation, CAPTCHA solving, stealth plugins, or access-control evasion.

The default exchange-rate source is the Bank of Canada Valet API (`FXUSDCAD`), which publishes the daily average USD price in CAD. The response date is shown with conversions; the rate can be the latest published business-day observation rather than an intraday quote.

## Configuration template

`.env.example` contains placeholder names only. The current Google Sheets implementation reads service-account fields from Streamlit secrets. For local use, the spreadsheet ID and owner password can be kept in ignored `.env`, and the service-account key stays in ignored `.streamlit/secrets.toml`. Do not commit real credentials.
