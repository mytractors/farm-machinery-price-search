from __future__ import annotations

import csv
import io
import json
import os
import secrets
import uuid
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote_plus

import pandas as pd
import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()


APP_TITLE = "Farm Machinery Price Search"
AUCTION_SOURCES = ["Ritchie Bros.", "TEAM Auctions", "Michener Allen", "Action Time", "ActionValues"]
LISTING_SOURCES = ["MarketBook", "AgDealer", "Kijiji"]
ALL_SOURCES = AUCTION_SOURCES + LISTING_SOURCES
SOURCE_DOMAINS = {
    "Ritchie Bros.": "rbauction.com",
    "TEAM Auctions": "teamauctions.com",
    "Michener Allen": "maauctions.com",
    "Action Time": "",
    "ActionValues": "auctionvalues.com",
    "MarketBook": "marketbook.ca",
    "AgDealer": "agdealer.com",
    "Kijiji": "kijiji.ca",
}
SOURCE_ACCESS_NOTES = {
    "Ritchie Bros.": "Sold-price results require a Ritchie Bros. account. No account automation is configured.",
    "TEAM Auctions": "Its terms prohibit robots and automated retrieval. Open results for owner review.",
    "Michener Allen": "No approved public data feed has been confirmed. Open results for owner review.",
    "Action Time": "No approved public data feed has been confirmed. Open results for owner review.",
    "ActionValues": "Its terms prohibit scraping and automated collection. Open results for owner review.",
    "MarketBook": "Sandhills terms prohibit scraping and automated collection. Open results for owner review.",
    "AgDealer": "Its terms prohibit automatic devices without written permission. Open results for owner review.",
    "Kijiji": "No approved public data feed has been confirmed. Open results for owner review.",
}
HISTORY_HEADERS = ["search_id", "query", "submitted_at_utc", "auction_sources", "listing_sources", "source_status"]
RESULT_HEADERS = [
    "search_id", "source", "listing_type", "title", "make", "model", "year", "price", "currency",
    "country", "sale_or_listing_date", "observed_at_utc", "hours", "location", "listing_url",
    "image_url", "match_note",
]


def setting(key: str, default=None):
    try:
        value = st.secrets.get(key, default)
    except Exception:
        value = default
    return os.getenv(key, value)


def require_owner_access() -> None:
    expected = setting("APP_PASSWORD")
    if not expected:
        return
    if st.session_state.get("owner_authenticated"):
        return
    st.title(APP_TITLE)
    st.caption("Owner access")
    with st.form("owner_login"):
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in")
    if submitted and secrets.compare_digest(password, str(expected)):
        st.session_state.owner_authenticated = True
        st.rerun()
    elif submitted:
        st.error("That password didn’t match.")
    st.stop()


def get_fx_rate() -> tuple[float | None, str | None]:
    """Return the newest published Bank of Canada USD/CAD daily rate and date."""
    try:
        response = requests.get(
            "https://www.bankofcanada.ca/valet/observations/FXUSDCAD/json?recent=1",
            timeout=8,
            headers={"User-Agent": "FarmMachineryPriceSearch/0.1"},
        )
        response.raise_for_status()
        observations = response.json().get("observations", [])
        if observations:
            row = observations[0]
            return float(row["FXUSDCAD"]["v"]), row["d"]
    except (requests.RequestException, ValueError, KeyError, TypeError):
        pass
    return None, None


def source_search_url(source: str, query: str) -> str:
    # This opens a human-reviewed web search. It does not fetch or copy source data.
    domain = SOURCE_DOMAINS.get(source, "")
    site_filter = f"site:{domain} " if domain else ""
    q = f'{site_filter}"{query}" farm equipment'
    return "https://www.google.com/search?q=" + quote_plus(q)


def sheet_client():
    """Build a gspread client from Streamlit secrets, if configured."""
    spreadsheet_id = setting("GOOGLE_SHEETS_SPREADSHEET_ID")
    try:
        service_account = dict(st.secrets["gcp_service_account"])
    except Exception:
        service_account = None
    if not spreadsheet_id or not service_account:
        return None, "Google Sheets is not configured. Add GOOGLE_SHEETS_SPREADSHEET_ID and [gcp_service_account] secrets."
    try:
        import gspread
        from google.oauth2.service_account import Credentials

        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        creds = Credentials.from_service_account_info(service_account, scopes=scopes)
        return gspread.authorize(creds).open_by_key(spreadsheet_id), None
    except Exception as exc:  # Keep search usable if history storage is unavailable.
        return None, f"Google Sheets connection failed: {exc}"


def append_to_tab(spreadsheet, tab_name: str, headers: list[str], rows: list[list]):
    try:
        worksheet = spreadsheet.worksheet(tab_name)
    except Exception:
        worksheet = spreadsheet.add_worksheet(title=tab_name, rows=1000, cols=max(8, len(headers)))
    if not worksheet.row_values(1):
        worksheet.append_row(headers, value_input_option="RAW")
    if rows:
        worksheet.append_rows(rows, value_input_option="RAW")


def persist_search(search_id: str, query: str, auction_sources: list[str], listing_sources: list[str], statuses: dict, rows: list[dict]):
    spreadsheet, error = sheet_client()
    if error:
        return error
    try:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        append_to_tab(
            spreadsheet,
            "SearchHistory",
            HISTORY_HEADERS,
            [[search_id, query, now, ", ".join(auction_sources), ", ".join(listing_sources), json.dumps(statuses, ensure_ascii=False)]],
        )
        values = [[search_id] + [row.get(col, "") for col in RESULT_HEADERS[1:]] for row in rows]
        append_to_tab(spreadsheet, "SearchResults", RESULT_HEADERS, values)
        return None
    except Exception as exc:
        return f"Could not save search history: {exc}"


def persist_results(search_id: str, rows: list[dict]):
    spreadsheet, error = sheet_client()
    if error:
        return error
    try:
        values = [[search_id] + [row.get(col, "") for col in RESULT_HEADERS[1:]] for row in rows]
        append_to_tab(spreadsheet, "SearchResults", RESULT_HEADERS, values)
        return None
    except Exception as exc:
        return f"Could not save result snapshot: {exc}"


def read_search_history() -> pd.DataFrame:
    spreadsheet, _ = sheet_client()
    if spreadsheet is None:
        return pd.DataFrame()
    try:
        ws = spreadsheet.worksheet("SearchHistory")
        records = ws.get_all_records()
        return pd.DataFrame(records)
    except Exception:
        return pd.DataFrame()


def add_manual_listing(search_id: str, source: str, listing_type: str, title: str, price: float | None,
                       currency: str, country: str, location: str, url: str, sale_date: str = "",
                       hours: str = "", make: str = "", model: str = "", year: str = "", image_url: str = "") -> dict:
    return {
        "search_id": search_id, "source": source, "listing_type": listing_type, "title": title,
        "make": make, "model": model, "year": year, "price": price if price is not None else "",
        "currency": currency, "country": country, "sale_or_listing_date": sale_date,
        "observed_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "hours": hours,
        "location": location, "listing_url": url, "image_url": image_url,
        "match_note": "Owner-entered result; verify details at source.",
    }


def normalize_and_price(rows: list[dict], fx: float | None) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["price_numeric"] = pd.to_numeric(df.get("price", pd.Series(dtype=float)), errors="coerce")
    df["price_cad"] = df.apply(
        lambda r: r["price_numeric"] if r.get("currency") == "CAD" else (r["price_numeric"] * fx if r.get("currency") == "USD" and fx else None),
        axis=1,
    )
    return df.sort_values("price_cad", na_position="last")


def price_label(row: pd.Series, fx: float | None) -> str:
    price = row.get("price_numeric")
    if pd.isna(price):
        return "Price not listed"
    currency = row.get("currency") or "Unknown currency"
    original = f"{currency} ${price:,.0f}"
    if currency == "USD" and fx:
        return f"{original} (CAD ${price * fx:,.0f})"
    return original


def render_section(title: str, source_names: list[str], selected: list[str], rows: list[dict], fx: float | None, fx_date: str | None, listing_type: str):
    st.subheader(title)
    cols = st.columns(len(source_names))
    chosen = []
    for col, source in zip(cols, source_names):
        if col.checkbox(source, value=source in selected, key=f"enable_{title}_{source}"):
            chosen.append(source)
    st.caption("Every checked source gets a source-scoped search link. These links are for you to review; this app does not automatically collect listing data from the sites.")
    source_cols = st.columns(len(chosen)) if chosen else []
    for col, source in zip(source_cols, chosen):
        col.link_button(f"Search {source}", source_search_url(source, st.session_state.get("current_query", "")), use_container_width=True)

    section_rows = [r for r in rows if r.get("listing_type") == listing_type and r.get("source") in chosen]
    if listing_type == "sold" and section_rows:
        cutoff = pd.Timestamp(date.today() - timedelta(days=365))
        recent_rows = []
        for row in section_rows:
            sale_date = pd.to_datetime(row.get("sale_or_listing_date", ""), errors="coerce")
            if pd.notna(sale_date) and sale_date.tz_localize(None).normalize() >= cutoff:
                recent_rows.append(row)
        section_rows = recent_rows
    priced = normalize_and_price(section_rows, fx)
    priced = priced[priced["price_cad"].notna()] if not priced.empty else priced
    if not priced.empty:
        low, high = priced.iloc[0], priced.iloc[-1]
        avg = priced["price_cad"].mean()
        a, b, c = st.columns(3)
        a.metric("Lowest", price_label(low, fx))
        b.metric("Average (CAD)", f"CAD ${avg:,.0f}")
        c.metric("Highest", price_label(high, fx))
        st.caption(f"Summary based on {len(priced)} listing(s); sorted using CAD-normalized values.")
    else:
        st.info("No saved listings with comparable numeric prices for the checked sources yet.")

    for _, row in (priced.iterrows() if not priced.empty else []):
        is_us = str(row.get("country", "")).lower() in {"us", "usa", "united states"}
        with st.container(border=True):
            if is_us:
                st.markdown("<div style='background:#eeeeee;padding:0.25rem 0.5rem;border-radius:4px;display:inline-block'><b>US listing</b></div>", unsafe_allow_html=True)
            st.markdown(f"**{row.get('title') or 'Untitled listing'}**")
            st.write(f"{price_label(row, fx)} · {row.get('location') or 'Location not listed'} · {row.get('hours') or 'Hours not listed'} hours")
            st.caption(f"{row.get('source')} · {row.get('sale_or_listing_date') or 'Date not listed'} · {row.get('match_note') or ''}")
            if row.get("image_url"):
                st.image(row["image_url"], width=220)
            if row.get("listing_url"):
                st.markdown(f"[Open original listing]({row['listing_url']})")
    if fx and fx_date:
        st.caption(f"USD/CAD rate: 1 USD = {fx:.5f} CAD · Bank of Canada daily rate dated {fx_date} · [source](https://www.bankofcanada.ca/valet/docs)")
    return chosen


def to_csv(rows: list[dict], fx: float | None, fx_date: str | None) -> bytes:
    output = io.StringIO()
    fields = RESULT_HEADERS + ["price_cad", "fx_usd_cad", "fx_date"]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        price = pd.to_numeric(row.get("price"), errors="coerce")
        converted = float(price) * fx if row.get("currency") == "USD" and fx and pd.notna(price) else (price if row.get("currency") == "CAD" else "")
        writer.writerow({**row, "price_cad": converted, "fx_usd_cad": fx or "", "fx_date": fx_date or ""})
    return output.getvalue().encode("utf-8-sig")


st.set_page_config(page_title=APP_TITLE, page_icon="🚜", layout="wide")
require_owner_access()
st.title(APP_TITLE)
st.caption("On-demand Canadian and US farm machinery price research")

with st.form("search_form"):
    query = st.text_input("Make and model", placeholder="John Deere 4020")
    submitted = st.form_submit_button("Search sources", type="primary")

if submitted:
    if not query.strip():
        st.warning("Enter a make and model to start.")
    else:
        now = datetime.now(timezone.utc)
        search_id = str(uuid.uuid4())
        st.session_state.current_query = query.strip()
        st.session_state.search_id = search_id
        st.session_state.search_timestamp = now.isoformat(timespec="seconds")
        st.session_state.auction_sources = AUCTION_SOURCES.copy()
        st.session_state.listing_sources = LISTING_SOURCES.copy()
        st.session_state.rows = []
        st.session_state.source_status = {source: "Owner review link ready; automated collection unavailable" for source in ALL_SOURCES}
        st.session_state.history_save_message = ""
        st.session_state.fx_rate, st.session_state.fx_date = get_fx_rate()
        save_error = persist_search(search_id, query.strip(), AUCTION_SOURCES, LISTING_SOURCES,
                                    st.session_state.source_status, [])
        st.session_state.history_save_message = save_error or "Search recorded in Google Sheets."

if st.session_state.get("search_id"):
    st.markdown(f"**Search:** {st.session_state.current_query}  ·  **Submitted:** {st.session_state.search_timestamp}")
    st.info("Search links are ready for every checked source. The app does not copy listing data automatically; add verified details with “Add a result” below.")
    if st.session_state.get("fx_rate"):
        st.caption(f"Current published Bank of Canada USD/CAD: 1 USD = {st.session_state.fx_rate:.5f} CAD (dated {st.session_state.fx_date}).")
    a_rows = st.session_state.get("rows", [])
    st.markdown("### Section 2 — Auction sales (previous 12 months)")
    st.caption("Only confirmed sold prices belong here. Filter dates to the 12 months before the search date when a connector is enabled.")
    auction_selected = render_section("Auction sales", AUCTION_SOURCES, AUCTION_SOURCES, a_rows, st.session_state.get("fx_rate"), st.session_state.get("fx_date"), "sold")
    st.markdown("### Section 3 — Current asking prices")
    listing_selected = render_section("Current listings", LISTING_SOURCES, LISTING_SOURCES, a_rows, st.session_state.get("fx_rate"), st.session_state.get("fx_date"), "asking")

    with st.expander("Add a result you found on a source site"):
        with st.form("manual_listing"):
            c1, c2, c3 = st.columns(3)
            source = c1.selectbox("Source", ALL_SOURCES)
            kind = c2.selectbox("Result type", ["sold", "asking"])
            title = c3.text_input("Listing title")
            c4, c5, c6 = st.columns(3)
            price_text = c4.text_input("Price (number only)")
            currency = c5.selectbox("Currency", ["CAD", "USD"])
            country = c6.selectbox("Country", ["Canada", "US"])
            c7, c8, c9 = st.columns(3)
            location = c7.text_input("Location")
            hours = c8.text_input("Hours")
            listing_date = c9.text_input("Sale/listing date", placeholder="YYYY-MM-DD")
            url = st.text_input("Original listing URL")
            make = st.text_input("Make")
            model = st.text_input("Model")
            year = st.text_input("Year")
            image_url = st.text_input("Image URL (optional)")
            add = st.form_submit_button("Add result")
        if add:
            try:
                price_value = float(price_text.replace(",", "").replace("$", "")) if price_text.strip() else None
            except ValueError:
                price_value = None
                st.warning("Price was not a number and will be saved as unavailable.")
            item = add_manual_listing(st.session_state.search_id, source, kind, title, price_value, currency, country,
                                      location, url, listing_date, hours, make, model, year, image_url)
            st.session_state.rows.append(item)
            st.session_state.rows = st.session_state.rows.copy()
            st.success("Added to this search session.")
            st.rerun()

    if st.session_state.get("rows"):
        st.download_button("Download current results as CSV", to_csv(st.session_state.rows, st.session_state.get("fx_rate"), st.session_state.get("fx_date")),
                           file_name=f"machinery_search_{st.session_state.search_id[:8]}.csv", mime="text/csv")
    else:
        st.download_button("Download current results as CSV", to_csv([], st.session_state.get("fx_rate"), st.session_state.get("fx_date")),
                           file_name=f"machinery_search_{st.session_state.search_id[:8]}.csv", mime="text/csv", disabled=True)

    if st.button("Save result snapshot to Google Sheets"):
        message = persist_results(st.session_state.search_id, st.session_state.rows)
        st.session_state.history_save_message = message or "Result snapshot saved to Google Sheets."
    if st.session_state.get("history_save_message"):
        st.info(st.session_state.history_save_message)

st.divider()
st.subheader("Previous searches")
history = read_search_history()
if history.empty:
    st.caption("Search history appears here after Google Sheets is configured and a search is saved.")
else:
    st.dataframe(history, use_container_width=True, hide_index=True)

with st.expander("Source access status"):
    st.caption("The app opens source-scoped searches for owner review. It only labels a source as automated when an approved feed or API is configured.")
    st.dataframe(
        pd.DataFrame([{"Source": source, "Current access": SOURCE_ACCESS_NOTES[source]} for source in ALL_SOURCES]),
        use_container_width=True,
        hide_index=True,
    )
    st.markdown("Terms checked: [AuctionValues](https://www.auctionvalues.com/info/terms-of-use), [TEAM Auctions](https://internet-bidding.teamauctions.com/terms-of-use), [AgDealer](https://www.agdealer.com/terms), [MarketBook](https://www.marketbook.com/info/terms-of-use).")
    st.write("No source login credentials are collected or required. To enable automated collection from a restricted source, the next step is an official API/feed or written permission from that source.")
