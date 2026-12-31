# Farm Machinery Price Search

A small Streamlit app for occasional used farm machinery price research in Canada and the United States.

## Current features

- Search links for Ritchie Bros., TEAM Auctions, Michener Allen, Action Time, ActionValues, MarketBook, AgDealer, and Kijiji.
- Manual entry of sold auction results and active asking-price listings.
- CAD-normalized price summaries and CSV download.
- Optional Google Sheets search history and result snapshots.
- No source-site usernames or passwords are requested.

Automated listing collection is not connected yet. The app opens web searches and lets the owner add listing details manually until permitted source connectors are configured.

## Streamlit secrets

Keep the Google Sheet private and share it with a Google service account. Add the spreadsheet ID and service-account details in Streamlit app settings, never in this public repository. Optionally set APP_PASSWORD in Streamlit secrets. Restrict the deployed app to the owner in Streamlit sharing settings. Do not make the spreadsheet public.
