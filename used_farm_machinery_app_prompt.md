# Used Farm Machinery Price Search App — Build Prompt

## Goal
Build a low-volume web app for researching used farm machinery prices. A user enters a make and model (for example, “John Deere 4020”) and starts a search. The app then looks for sold auction results from the previous 12 months and current asking-price listings. Searches happen only when a user submits a query; there is no scheduled refresh or background scraping.

## Preferred starter stack
- Python and Streamlit for the web app.
- Google Sheets for search history and saved result snapshots, so past searches can be reviewed there.
- Playwright only for sources where automated access is permitted and a simpler official API, feed, or page request is not sufficient.
- Keep source-specific search code separate from the Streamlit interface.
- Store credentials in Streamlit secrets or environment variables, never in the sheet, source code, or prompt files.

## Main search experience
Provide a prominent search box for make/model text, plus optional filters for:
- Country/region and distance when source data supports it. Search both Canada and the United States.
- Auction sale date window, defaulting to the previous 12 months.
- Currency (CAD/USD) and hours.
- Sold auction results versus current asking-price listings.

On submit, query every configured and enabled source, then show results as they become available. Show the search term, search timestamp, and a status for each source (results, no results, unavailable, or not configured). A failure at one source must not prevent results from other sources from appearing. Searches are occasional, so optimize for clarity and reliable results rather than high-volume crawling.

Normalize common make/model variations where practical, but preserve each original listing title. Indicate whether a result is an exact or likely match and why; do not claim a match when the evidence is weak.

## Source selection controls
At the top of each of Sections 2 and 3, show the applicable source list with an inclusion checkbox beside every source. Use these default source lists and priorities:

**Section 2 — Auction sales**
1. Ritchie Bros.
2. TEAM Auctions
3. Michener Allen
4. Action Time
5. ActionValues

**Section 3 — Current asking prices**
1. MarketBook
2. AgDealer
3. Kijiji

Every source should be checked by default. The user can uncheck a source to exclude it from that search. Always try every source that remains checked; do not stop after finding a certain number of results. Clearly distinguish unchecked sources from sources that were tried but returned no results or failed.

## Section 2 — Recent auction sales
Search completed auction results dated within the previous 12 months from every checked source. Display, when available:
- Sale date
- Confirmed sold price and currency
- Machine hours
- Location
- Make, model, year, and original listing title
- Listing photo or thumbnail, when permitted
- Link to the original listing
- Source name and date/time searched

Start the section with a compact price summary showing the lowest confirmed sold listing, average confirmed sold price, and highest confirmed sold listing. Then show the complete list of confirmed sold listings sorted from lowest to highest price. Include the currency and enough listing detail or a link to identify the listing behind each summary value. Calculate summary values from confirmed sold prices; state the number of listings included. For cross-border comparison, convert USD prices to CAD using the current exchange rate and calculate the summary from CAD-normalized values. Show each USD listing’s original USD amount first, followed by its CAD equivalent and the rate/time used.

Do not mix active auction listings, asking prices, estimates, or bids with confirmed sold prices. Label uncertain outcomes clearly. If a field is missing, show “Not listed” rather than guessing. Apply the 12-month filter based on sale date, not the date the app found the listing.

## Section 3 — Current asking prices
Search active listings from every checked source. Display, when available:
- Asking price and currency
- Listing date, or date/time observed if the listing date is unavailable
- Machine hours
- Location
- Make, model, year, and original listing title
- Photo or thumbnail, when permitted
- Link to the original listing
- Source name and date/time searched

Start the section with a compact price summary showing the lowest asking-price listing, average asking price, and highest asking-price listing. Then show the complete list of current listings sorted from lowest to highest price. Include the currency and enough listing detail or a link to identify the listing behind each summary value. Calculate summary values from listings with a numeric asking price; state the number of listings included. For cross-border comparison, convert USD prices to CAD using the current exchange rate and calculate the summary from CAD-normalized values. Show each USD listing’s original USD amount first, followed by its CAD equivalent and the rate/time used. Facebook is out of scope.

## Canada and United States display
Search both Canada and the United States across the configured sources and show the results together in the same lists. Visually shade US listings light gray and label them “US” so users can identify their location without relying on color alone. Canadian listings should show their province/location and “Canada.”

Keep every listing’s original currency visible. For a USD listing, show the USD amount first, followed by its CAD equivalent in parentheses. Use a current exchange rate from a documented rate source, and display the rate and retrieval timestamp. Keep CAD listings in CAD. Use CAD-normalized values for each section’s lowest, average, and highest price summary and ascending sort so Canadian and US listings can be compared together. If the current rate cannot be retrieved, show the USD price without a CAD equivalent and make clear the summary/sort treatment of that listing.

## Search and source behavior
- The app makes source requests only after a user submits a search. Do not run scheduled jobs or scrape in the background.
- Use the query to search source sites directly when permitted; do not require a pre-populated listing database for the core search flow.
- Always try all configured sources checked by the user. Return source results progressively when practical so a slow source does not hold up completed results from others.
- Prefer official APIs, feeds, exports, or other documented access. Check each source’s terms and robots guidance before collection.
- Respect rate limits and access controls. Stop when access is denied or challenged. Do not use CAPTCHA solving, stealth plugins, proxy rotation to evade blocks, or login automation.
- If a source cannot be searched automatically, show it as unavailable/not configured and provide its direct search link where possible. Do not fabricate results.
- Make source parsing tolerant of missing fields and layout changes. Show a useful source-level error without exposing secrets or crashing the entire app.

## Google Sheets search history
Use Google Sheets so the owner can review previous searches. Create tabs such as:
- `SearchHistory`: one row per submitted search, with search ID, query, filters, submitted timestamp, selected sources, and per-source status.
- `SearchResults`: one row per returned listing, linked to its search ID, preserving the result snapshot as it appeared at search time.

Store the listing source, URL, result type, title, make, model, year, price, currency, country, sale/listing date, observed timestamp, hours, location, image URL if permitted, and match note/confidence. Batch sheet writes. Do not put credentials or copied page contents in Sheets. Keep image references as URLs rather than embedding image files. If Google Sheets is temporarily unavailable, still display current search results and report that history could not be saved.

## Privacy and access
Make the app owner-only by default. Do not make search history or results public. If considering public access, first explain the concrete benefits (for example, a credible free hosting tier or other cost savings) and the tradeoffs, including privacy and access control. Do not publish owner search data as a condition of using a free host; keep the app and data private wherever the platform supports it.

## Deliverables
1. A working Streamlit prototype with the search screen and the two result sections.
2. A CSV export button for current search results, including source, URL, original amount and currency, CAD equivalent for USD prices when available, and exchange-rate source/time.
3. Source selection checkboxes, source priority configuration, and clear unavailable/error states.
4. Google Sheets setup instructions, sample tab schemas, and search history persistence.
5. A `.env.example` or Streamlit secrets example containing placeholder names only.
6. A README with local run and deployment instructions, supported sources, and source access limitations.

## Success criteria
- A user can enter a make/model and initiate an on-demand search.
- Both Canada and US listings can be searched and identified; US listings are shaded light gray and labeled as US, with USD shown when applicable.
- Each section shows checkboxes for its configured sources, checked by default, and every checked source is attempted.
- Section 2 shows auction results in the previous 12 months and clearly distinguishes confirmed sold prices.
- Section 3 clearly separates current asking prices from auction sale prices.
- Each section starts with lowest, average, and highest prices, followed by the complete list sorted lowest to highest using CAD-normalized values. USD listings retain their original USD amounts and show CAD equivalents when the rate is available.
- Every displayed listing includes its source and original link when available.
- The app records submitted searches and returned result snapshots in Google Sheets for later owner review.
- Partial source failures do not hide results from other sources.
- The app does not promise complete coverage or treat sparse comparables as an exact valuation.

## Decisions to confirm during implementation
- Which documented exchange-rate source should be used for the current USD-to-CAD conversion?
- Provide a CSV export of current search results.
