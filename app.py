"""
PC Game Deals & Freebies - A white-labeled deals dashboard

This application fetches game deals from multiple sources (free weekly games,
popular discounted titles) and displays them in a unified interface.

Source: Custom implementation using CheapShark-compatible APIs
Author: Claude Code
License: MIT
"""

import json
import os
import socket
import time
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError

# Cache duration in seconds (10 minutes)
CACHE_DURATION = 600

# Exchange rates cache duration (12 hours = 43200 seconds)
EXCHANGE_RATES_CACHE_DURATION = 43200

# Safe fallback exchange rates to USD
DEFAULT_EXCHANGE_RATES = {
    "EUR": 0.92,
    "HUF": 380
}

# Global cache dictionary for rate limiting and performance
_CACHE = {
    "free": {"data": [], "expires": 0},
    "popular": {"data": [], "expires": 0},
    "stores": {"data": {}, "expires": 0},
    "timestamp": 0,
    "exchange_rates": {"data": None, "expires": 0, "currency": "USD"}
}


def get_stores():
    """Fetch all active stores from CheapShark API with caching.

    Returns:
        Dictionary mapping storeID (string) to storeName for active stores only.
    """
    try:
        # Try to get from in-memory cache first
        current_time = time.time()
        cache_data = _CACHE.get("stores", {"data": {}, "expires": 0})

        if current_time < cache_data.get("expires", 0):
            return cache_data.get("data", {})

        # Cache expired or not set, fetch fresh data
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Referer": "https://www.cheapshark.com/"
        }

        api_url = "https://www.cheapshark.com/api/1.0/stores"
        request = Request(api_url, headers=headers)
        data = urlopen(request, timeout=10)
        json_data = json.loads(data.read().decode())

        stores = {}
        for store in json_data:
            if store.get("isActive", 0) == 1:
                stores[str(store.get("storeID", ""))] = store.get("storeName", "Unknown")

        # Update cache
        _CACHE["stores"] = {
            "data": stores,
            "expires": time.time() + CACHE_DURATION
        }

        return stores

    except Exception as e:
        print(f"Error fetching stores from CheapShark API: {e}")
        return {}


def fetch_exchange_rates(currency="USD"):
    """Fetch exchange rates from er-api.com with 12-hour caching.

    Args:
        currency: The base currency (default "USD" for converting TO this currency)

    Returns:
        Dictionary mapping currency code to exchange rate relative to the base currency.
        For example, if base is USD and we fetch EUR rates: {"EUR": 0.92, "HUF": 380}
    """
    try:
        # Try to get from in-memory cache first
        current_time = time.time()
        cache_data = _CACHE.get("exchange_rates", {"data": None, "expires": 0, "currency": "USD"})

        if cache_data.get("data") and current_time < cache_data.get("expires", 0):
            return cache_data.get("data", {})

        # Cache expired or not set, fetch fresh data
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "application/json",
        }

        # Fetch exchange rates from er-api.com
        api_url = "https://er-api.com/symbols"
        request = Request(api_url, headers=headers)
        data = urlopen(request, timeout=10)
        json_data = json.loads(data.read().decode())

        if isinstance(json_data, list):
            # API returns list of rate objects like [{"currency": "EUR", "rate": 0.92}, ...]
            rates = {}
            for item in json_data:
                if isinstance(item, dict) and "currency" in item and "rate" in item:
                    rates[item["currency"]] = float(item["rate"])

            # Store with the currency we fetched for (defaults to USD)
            _CACHE["exchange_rates"] = {
                "data": rates,
                "expires": time.time() + EXCHANGE_RATES_CACHE_DURATION,
                "currency": currency
            }

            return rates

        # If no valid data from API, use default fallback rates
        print(f"Using default exchange rates for {currency}")
        _CACHE["exchange_rates"] = {
            "data": DEFAULT_EXCHANGE_RATES.copy(),
            "expires": time.time() + EXCHANGE_RATES_CACHE_DURATION,
            "currency": currency
        }

        return DEFAULT_EXCHANGE_RATES.copy()

    except Exception as e:
        print(f"Error fetching exchange rates from er-api.com: {e}")
        # Use default fallback rates on error
        _CACHE["exchange_rates"] = {
            "data": DEFAULT_EXCHANGE_RATES.copy(),
            "expires": time.time() + EXCHANGE_RATES_CACHE_DURATION,
            "currency": currency
        }

        return DEFAULT_EXCHANGE_RATES.copy()


def fetch_free_games_from_api():
    """Fetch free games from multiple sources with CheapShark fallback."""
    import re

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "application/json",
        "Referer": "https://www.cheapshark.com/"
    }

    free_games = []
    deal_ids = set()

    # Try CheapShark API first (may be rate-limited or blocked)
    try:
        api_url = "https://www.cheapshark.com/api/1.0/deals?upperPrice=0&pageSize=60"
        request = Request(api_url, headers=headers)
        data = urlopen(request, timeout=10)
        json_data = json.loads(data.read().decode())

        for deal in json_data:
            try:
                sale_price = float(deal.get("salePrice", "999.99"))
                if sale_price == 0 or str(sale_price).lower() in ["0.00", "0", "free"]:
                    deal_id = str(deal.get("dealID", ""))
                    game_id = str(deal.get("gameID", deal_id))
                    if deal_id and deal_id not in deal_ids:
                        deal_ids.add(deal_id)
                        thumb_url = deal.get("thumb") if deal.get("thumb") else ""

                        # Capture steamAppID from CheapShark thumb URL or Steam CDN thumbnail (Steam store only)
                        steam_app_id = None
                        if thumb_url:
                            try:
                                # Try first: CheapShark redirect page with appId= parameter
                                match = re.search(r'appId=(\d+)', thumb_url)
                                if match:
                                    steam_app_id = match.group(1)
                                else:
                                    # Second attempt: Steam CDN thumbnail URL format
                                    # e.g., https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/1272080/...
                                    match = re.search(r'store_item_assets/steam/apps/(\d+)/', thumb_url)
                                    if match:
                                        steam_app_id = match.group(1)
                            except (ValueError, TypeError):
                                pass

                        free_games.append({
                            "dealID": deal_id,
                            "gameID": game_id,
                            "title": deal.get("title", ""),
                            "thumb": thumb_url,
                            "steamAppID": steam_app_id,
                            "storeID": str(deal.get("storeID", "1")),
                            "savings": 0,
                            "salePrice": "0.00",
                            "originalPrice": deal.get("normalPrice", "0.00"),
                            "url": f"https://www.cheapshark.com/redirect?dealID={deal_id}",
                            "steamRatingCount": deal.get("steamRatingCount", "0"),
                            "steamRatingPercent": deal.get("steamRatingPercent", 0),
                            "metacriticScore": deal.get("metacriticScore", 0)
                        })
            except (ValueError, TypeError):
                continue
    except (URLError, HTTPError) as e:
        print(f"Error fetching free games from CheapShark API: {e}")

    # Fallback: If no free games found and API failed, return empty list
    # The server will use cached data if available
    if not free_games:
        print("No free games available (API unavailable or rate limited)")

    return free_games


def fetch_popular_deals_from_api():
    """Fetch popular deals from CheapShark with sortBy=Reviews sorting.

    Fetches multiple pages (0, 1, 2) to get up to 180 games, deduplicating by dealID.
    """
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "application/json",
        "Referer": "https://www.cheapshark.com/"
    }

    try:
        deals = []
        all_deal_ids = set()

        # Fetch multiple pages (0, 1, 2) with pageSize=60 for up to 180 games
        for page_num in range(3):  # pages 0, 1, 2
            url = f"https://www.cheapshark.com/api/1.0/deals?onSale=1&sortBy=Reviews&pageSize=60&pageNumber={page_num}"

            request = Request(url, headers=headers)
            try:
                data = urlopen(request, timeout=10)
                json_data = json.loads(data.read().decode())
            except (URLError, HTTPError) as e:
                print(f"Page {page_num} failed: {e}, continuing with cached or empty data")
                continue

            for deal in json_data:
                try:
                    # Only include deals that are actually discounted (not free games)
                    sale_price = float(deal.get("salePrice", "99.99"))
                    original_price = float(deal.get("normalPrice", "99.99")) if deal.get("normalPrice") else 0

                    # Only include deals that are discounted (not free games)
                    if sale_price > 0 and original_price > 0:
                        savings = int((original_price - sale_price) / original_price * 100) if original_price > 0 else 0
                        deal_id = str(deal.get("dealID", ""))
                        # Use all_deal_ids for deduplication across pages
                        if deal_id and deal_id not in all_deal_ids:
                            all_deal_ids.add(deal_id)
                            game_id = str(deal.get("gameID", deal.get("dealID", "")))
                            thumb_url = deal.get("thumb") if deal.get("thumb") else ""

                            # Capture steamAppID from CheapShark thumb URL or Steam CDN thumbnail (Steam store only)
                            steam_app_id = None
                            if thumb_url:
                                try:
                                    import re
                                    # Try first: CheapShark redirect page with appId= parameter
                                    match = re.search(r'appId=(\d+)', thumb_url)
                                    if match:
                                        steam_app_id = match.group(1)
                                    else:
                                        # Second attempt: Steam CDN thumbnail URL format
                                        # e.g., https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/1272080/...
                                        match = re.search(r'store_item_assets/steam/apps/(\d+)/', thumb_url)
                                        if match:
                                            steam_app_id = match.group(1)
                                except (ValueError, TypeError):
                                    pass

                            deals.append({
                                "dealID": deal_id,
                                "gameID": game_id,
                                "title": deal.get("title", ""),
                                "thumb": thumb_url,
                                "storeID": str(deal.get("storeID", "1")),
                                "savings": savings,
                                "salePrice": str(sale_price),
                                "originalPrice": str(original_price),
                                "url": f"https://www.cheapshark.com/redirect?dealID={deal_id}",
                                "steamRatingCount": deal.get("steamRatingCount", "0"),
                                "steamAppID": steam_app_id,
                                "steamRatingPercent": deal.get("steamRatingPercent", 0),
                                "metacriticScore": deal.get("metacriticScore", 0)
                            })
                except (ValueError, TypeError):
                    # Skip deals with invalid pricing info
                    continue

        return deals

    except (URLError, HTTPError) as e:
        print(f"Error fetching popular deals from CheapShark API: {e}")
        return []


def get_cached_free_games():
    """Get cached free games or fetch fresh ones from global cache."""
    # Try to get from in-memory cache first
    try:
        current_time = time.time()
        cache_data = _CACHE.get("free", {"data": [], "expires": 0})

        if current_time < cache_data.get("expires", 0):
            return cache_data.get("data", [])

        # Cache expired or not set, fetch fresh data and update cache
        free_games = fetch_free_games_from_api()
        # Only update cache if we actually fetched some data
        if free_games:
            _CACHE["free"] = {
                "data": free_games,
                "expires": time.time() + CACHE_DURATION
            }
        return free_games
    except Exception as e:
        print(f"Error getting cached free games: {e}")
        # Fetch fresh data on error
        free_games = fetch_free_games_from_api()
        # Only update cache if we actually fetched some data
        if free_games:
            _CACHE["free"] = {
                "data": free_games,
                "expires": time.time() + CACHE_DURATION
            }
        return free_games


def get_cached_popular_deals():
    """Get cached popular deals or fetch fresh ones from global cache."""
    # Try to get from in-memory cache first
    try:
        current_time = time.time()
        cache_data = _CACHE.get("popular", {"data": [], "expires": 0})

        if current_time < cache_data.get("expires", 0):
            return cache_data.get("data", [])

        # Cache expired or not set, fetch fresh data and update cache
        popular_deals = fetch_popular_deals_from_api()
        # Only update cache if we actually fetched some data
        if popular_deals:
            _CACHE["popular"] = {
                "data": popular_deals,
                "expires": time.time() + CACHE_DURATION
            }
        return popular_deals
    except Exception as e:
        print(f"Error getting cached popular deals: {e}")
        # Fetch fresh data on error
        popular_deals = fetch_popular_deals_from_api()
        # Only update cache if we actually fetched some data
        if popular_deals:
            _CACHE["popular"] = {
                "data": popular_deals,
                "expires": time.time() + CACHE_DURATION
            }
        return popular_deals


def _get_game_identifier(deal):
    """Get the primary game identifier from a deal, falling back to lowercase title if gameID is missing.

    Args:
        deal: A deal dictionary that may contain "gameID" or "title"

    Returns:
        A string identifier for deduplication (gameID if available, otherwise lowercase title with normalized whitespace)
    """
    game_id = deal.get("gameID", "").strip()
    if game_id:
        return game_id.lower().strip()

    # Fallback: use normalized lowercase title
    title = deal.get("title", "")
    # Normalize whitespace and convert to lowercase for deduplication
    normalized_title = " ".join(title.lower().split())
    return normalized_title


def get_cached_deals():
    """Get all cached deals combined."""
    free_games = get_cached_free_games()
    popular_deals = get_cached_popular_deals()

    # Combine all deals
    all_deals = free_games + popular_deals

    # Track best deal per game (lowest price, with store info for others)
    best_deal_map = {}  # game_identifier -> (deal, other_stores_list)

    for deal in all_deals:
        game_id = _get_game_identifier(deal)
        if not game_id:
            continue

        # Get existing deal and other stores for this game
        if game_id in best_deal_map:
            other_stores, current_best_deal = best_deal_map[game_id]
        else:
            other_stores = []
            current_best_deal = None

        # Determine if this deal should replace the current best
        should_replace = False

        if current_best_deal is None:
            # First deal for this game
            should_replace = True
        else:
            # Compare prices - keep the lowest salePrice
            try:
                current_price = float(deal.get("salePrice", "999.99"))
                best_price = float(current_best_deal.get("salePrice", "999.99"))

                if current_price < best_price:
                    # Lower price, definitely replace
                    should_replace = True
                elif current_price == best_price:
                    # Same price - prefer higher savings
                    current_savings = deal.get("savings", 0)
                    best_savings = current_best_deal.get("savings", 0)
                    if current_savings > best_savings:
                        should_replace = True
                else:
                    should_replace = False
            except (ValueError, TypeError):
                # If price comparison fails, keep current best
                should_replace = False

        if should_replace:
            # Add current store to other_stores list (excluding itself)
            new_other_stores = list(other_stores)
            current_store_id = deal.get("storeID")
            # Only compare store IDs if there's an existing best deal
            current_best_store = current_best_deal.get("storeID") if current_best_deal else None
            if current_store_id and current_store_id != current_best_store:
                if get_store_name(current_store_id) not in [get_store_name(s) for s in new_other_stores]:
                    new_other_stores.append(current_store_id)

            best_deal_map[game_id] = (new_other_stores, deal)

    # Build unique deals list from the map
    unique_deals = []
    for game_id, (other_stores, deal) in best_deal_map.items():
        unique_deals.append({
            "dealID": deal.get("dealID", ""),
            "gameID": deal.get("gameID", game_id),
            "title": deal.get("title", ""),
            "thumb": deal.get("thumb"),
            "storeID": deal.get("storeID", "1"),
            "savings": deal.get("savings", 0),
            "salePrice": deal.get("salePrice", "0.00"),
            "originalPrice": deal.get("originalPrice", ""),
            "url": deal.get("url", ""),
            "steamRatingCount": deal.get("steamRatingCount", "0"),
            "steamAppID": deal.get("steamAppID", ""),
            "_other_store_ids": other_stores  # Internal use for building otherStores field
        })

    # Build store name list from IDs
    for deal in unique_deals:
        deal["_other_store_names"] = [
            get_store_name(sid) for sid in deal.pop("_other_store_ids", [])
        ]

    return unique_deals


def get_all_deals():
    """Fetch all deals from both sources and combine/unique them."""
    # Fetch free games
    free_games = get_cached_free_games()

    # Fetch popular deals
    popular_deals = get_cached_popular_deals()

    # Combine all deals
    all_deals = free_games + popular_deals

    # Track best deal per game (lowest price, with store info for others)
    best_deal_map = {}  # game_identifier -> (deal, other_stores_list)

    for deal in all_deals:
        game_id = _get_game_identifier(deal)
        if not game_id:
            continue

        # Get existing deal and other stores for this game
        if game_id in best_deal_map:
            other_stores, current_best_deal = best_deal_map[game_id]
        else:
            other_stores = []
            current_best_deal = None

        # Determine if this deal should replace the current best
        should_replace = False

        if current_best_deal is None:
            # First deal for this game
            should_replace = True
        else:
            # Compare prices - keep the lowest salePrice
            try:
                current_price = float(deal.get("salePrice", "999.99"))
                best_price = float(current_best_deal.get("salePrice", "999.99"))

                if current_price < best_price:
                    # Lower price, definitely replace
                    should_replace = True
                elif current_price == best_price:
                    # Same price - prefer higher savings
                    current_savings = deal.get("savings", 0)
                    best_savings = current_best_deal.get("savings", 0)
                    if current_savings > best_savings:
                        should_replace = True
                else:
                    should_replace = False
            except (ValueError, TypeError):
                # If price comparison fails, keep current best
                should_replace = False

        if should_replace:
            # Add current store to other_stores list (excluding itself)
            new_other_stores = list(other_stores)
            current_store_id = deal.get("storeID")
            # Only compare store IDs if there's an existing best deal
            current_best_store = current_best_deal.get("storeID") if current_best_deal else None
            if current_store_id and current_store_id != current_best_store:
                if get_store_name(current_store_id) not in [get_store_name(s) for s in new_other_stores]:
                    new_other_stores.append(current_store_id)

            best_deal_map[game_id] = (new_other_stores, deal)

    # Build unique deals list from the map
    unique_deals = []
    for game_id, (other_stores, deal) in best_deal_map.items():
        unique_deals.append({
            "dealID": deal.get("dealID", ""),
            "gameID": deal.get("gameID", game_id),
            "title": deal.get("title", ""),
            "thumb": deal.get("thumb"),
            "storeID": deal.get("storeID", "1"),
            "savings": deal.get("savings", 0),
            "salePrice": deal.get("salePrice", "0.00"),
            "originalPrice": deal.get("originalPrice", ""),
            "url": deal.get("url", ""),
            "steamRatingCount": deal.get("steamRatingCount", "0"),
            "steamAppID": deal.get("steamAppID", ""),
            "_other_store_ids": other_stores  # Internal use for building otherStores field
        })

    # Build store name list from IDs
    for deal in unique_deals:
        deal["_other_store_names"] = [
            get_store_name(sid) for sid in deal.pop("_other_store_ids", [])
        ]

    return unique_deals


def get_store_name(store_id, stores_cache=None):
    """Get human-readable store name from store ID.

    Args:
        store_id: The store ID string (e.g., "1", "7", "25")
        stores_cache: Optional cached stores dictionary from get_stores()

    Returns:
        Human-readable store name or original ID if not found.
    """
    # Use passed cache if provided, otherwise use global cache
    stores = stores_cache if stores_cache is not None else _CACHE.get("stores", {"data": {}, "expires": 0})
    stores_data = stores.get("data", {})

    # Try to get from dynamic cache first, then fall back to hardcoded mapping
    store_name = stores_data.get(str(store_id))

    # Default mappings for known stores (fallback when API unavailable or data missing)
    default_mappings = {
        "1": "Steam",
        "7": "GOG",
        "25": "Epic Games Store"
    }

    # For unknown stores, prepend "Store " prefix to the ID
    if store_name:
        return store_name
    if str(store_id) in default_mappings:
        return default_mappings[str(store_id)]
    return f"Store {store_id}"


def sort_deals(deals, sort_by="Popular"):
    """Sort deals by the specified criteria.

    Args:
        deals: List of deal dictionaries
        sort_by: One of "Popular", "Biggest Discount", or "Lowest Price"

    Returns:
        Sorted list of deals
    """
    if not deals:
        return deals

    if sort_by == "Popular":
        # Sort by number of user reviews (steamRatingCount) descending
        return sorted(deals, key=lambda d: float(d.get("steamRatingCount", 0)), reverse=True)
    elif sort_by == "Biggest Discount":
        # Sort by savings percentage descending
        return sorted(deals, key=lambda d: float(d.get("savings", 0)), reverse=True)
    elif sort_by == "Lowest Price":
        # Sort by sale price ascending
        return sorted(deals, key=lambda d: float(d.get("salePrice", 999)))
    else:
        # Default to popularity (by review count)
        return sorted(deals, key=lambda d: float(d.get("steamRatingCount", 0)), reverse=True)


def is_free_game(deal):
    """Check if a deal is a free game."""
    price = float(deal.get("salePrice", 999))
    return price == 0


def filter_by_store(deals, store_id):
    """Filter deals by store ID."""
    if not store_id:
        return deals

    try:
        store_id = int(store_id)
    except (ValueError, TypeError):
        return deals

    valid_stores = [1, 7, 25]  # Steam, GOG, Epic
    if store_id not in valid_stores:
        return deals

    filtered = []
    for deal in deals:
        if deal.get("storeID") == str(store_id):
            filtered.append(deal)

    return filtered


def format_price(price_str):
    """Format price string to USD."""
    try:
        price = float(price_str or 0)
        return f"${price:.2f}"
    except (ValueError, TypeError):
        return "$0.00"


def html_escape(text):
    """Escape HTML special characters."""
    if text is None:
        return ""
    return (text
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#x27;"))


def build_html(deals, local_ip):
    """Build HTML string for deals page. Returns HTML content as string."""

    # Count free games for the banner
    free_games_count = len([d for d in deals if float(d.get('salePrice', 999)) == 0])

    # Get dynamic store names mapping from cache
    stores_cache = get_stores()
    store_names = {store_id: store_name for store_id, store_name in stores_cache.items()}

    # Count deals per store for filter buttons
    store_counts = {}
    for deal in deals:
        store_id = str(deal.get("storeID", ""))
        store_name = store_names.get(store_id, "Unknown Store")
        store_counts[store_name] = store_counts.get(store_name, 0) + 1

    # Build store filter buttons HTML (sorted alphabetically)
    store_filter_buttons_html = ""
    for store_name in sorted(store_counts.keys()):
        count = store_counts[store_name]
        store_filter_buttons_html += f'            <button class="store-filter-btn" data-store="{html_escape(store_name)}" onclick="filterByStore(\'{html_escape(store_name)}\')">\n                {html_escape(store_name)} ({count})\n            </button>\n'

    # Build deal cards HTML directly (no Jinja)
    deal_cards_html = ""

    if not deals:
        deal_cards_html = '<p class="no-deals">No deals available right now. Check back later!</p>'
    else:
        for deal in deals:
            deal_id = str(deal.get("dealID", ""))
            title = html_escape(deal.get("title", ""))
            store_id = str(deal.get("storeID", "1"))
            savings_val = deal.get("savings", 0) or 0
            price_str = format_price(str(deal.get("salePrice", "99.99")))

            # Fetch exchange rates for currency conversion (cached, returns USD as base)
            rates_cache = _CACHE.get("exchange_rates", {"data": None, "expires": 0, "currency": "USD"})
            if rates_cache.get("data"):
                rates = rates_cache["data"]
            else:
                # Use default fallback rates if API unavailable
                rates = DEFAULT_EXCHANGE_RATES.copy()

            # Base currency is USD, so we need to convert FROM USD TO target currency
            # If user selects EUR (rate 0.92), multiply USD price by 0.92 to get EUR price
            eur_rate = rates.get("EUR", DEFAULT_EXCHANGE_RATES["EUR"])
            huf_rate = rates.get("HUF", DEFAULT_EXCHANGE_RATES["HUF"])

            # Initialize thumb_url - use CheapShark's thumb field or empty string
            thumb_url = deal.get("thumb", "")

            # Capture steamAppID for HD thumbnail
            # First check if steamAppID was already captured during API fetch (preferred)
            steam_app_id = deal.get("steamAppID", "")

            # If no steamAppID in deal object, try extracting from thumb_url as fallback
            if not steam_app_id and store_id == "1" and thumb_url:  # Steam store with valid thumb URL
                import re
                try:
                    price_float = float(deal.get("salePrice", 0))

                    # Try first: CheapShark redirect page with appId= parameter
                    match = re.search(r'appId=(\d+)', thumb_url)
                    if match:
                        steam_app_id = match.group(1)
                    else:
                        # Second attempt: Steam CDN thumbnail URL format
                        match = re.search(r'store_item_assets/steam/apps/(\d+)/', thumb_url)
                        if match:
                            steam_app_id = match.group(1)

                except (ValueError, TypeError):
                    pass

            # Build HD Steam header URL for thumbnails when steamAppID is available
            # This provides high-quality header images from Steam's CDN - use correct path structure
            if steam_app_id:
                steam_header_src = "https://" + "https://steamstatic.com" + "/store_item_assets/steam/apps/" + str(steam_app_id) + "/header.jpg"
            else:
                steam_header_src = ""

            # Format original price with $ prefix for USD display
            original_price_html = ""
            if deal.get("originalPrice"):
                try:
                    orig_price = float(deal["originalPrice"])
                    if orig_price > 0:
                        original_price_html = f'<span class="original-price">${orig_price:.2f}</span>'
                except (ValueError, TypeError):
                    pass

            store_name = store_names.get(store_id, "Unknown Store")
            deal_url = html_escape(str(deal.get("url", "#")))
            savings_pct = int(savings_val) if savings_val else 0

            # Calculate proper savings value - 100% for free games, actual savings % for discounted items
            if float(price_str.replace('$', '')) == 0:
                savings_val_js = "100"  # Free games get 100% discount
            else:
                savings_val_js = int(savings_pct)

            savings_tag = f'<span class="deal-savings">{savings_pct}% OFF</span>' if (savings_pct and savings_pct > 0) else ""

            # Determine action button text
            if float(price_str.replace('$', '')) == 0:
                action_button_text = "Claim Free"
            else:
                action_button_text = "View in Store"

            # Determine which thumbnail source to use
            # Priority: Steam HD header -> CheapShark thumb -> fallback
            if steam_header_src:
                img_src = steam_header_src
            elif thumb_url:
                img_src = thumb_url
            else:
                img_src = ""

            # Set up img src with proper fallback - use the captured thumb_url for fallback
            # If thumb_url contains a Steam CDN URL, we might want to use that as backup too

            # Extract rating values for badges - only show if > 0
            steam_rating_percent = deal.get("steamRatingPercent", 0)
            metacritic_score = deal.get("metacriticScore", 0)

            # Build rating badges HTML (only show if value > 0)
            rating_badges_html = ""
            if steam_rating_percent and int(steam_rating_percent) > 0:
                # Escape for HTML attribute
                steam_rating_escaped = html_escape(str(int(steam_rating_percent)))
                rating_badges_html += f'''
                        <div class="rating-badge steam" title="Steam Rating: {int(steam_rating_percent)}%">
                            <span class="badge-icon">★</span>
                            <span class="badge-value">{steam_rating_escaped}%</span>
                        </div>
                '''
            if metacritic_score and int(metacritic_score) > 0:
                # Escape for HTML attribute
                metacritic_escaped = html_escape(str(int(metacritic_score)))
                rating_badges_html += f'''
                        <div class="rating-badge metacritic" title="Metacritic Score: {int(metacritic_score)}">
                            <span class="badge-icon">◎</span>
                            <span class="badge-value">{metacritic_escaped}</span>
                        </div>
                '''

            card_html = f'''
                <div class="deal-card" data-id="{deal_id}" data-title="{title}" data-thumb="{thumb_url or 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7'}" data-store="{store_name}" data-savings="{savings_val_js}" data-price="{price_str}" data-reviews="{deal.get('steamRatingCount', '0')}" data-usd-sale="{deal.get('salePrice', '0')}" data-usd-orig="{deal.get('originalPrice', '0')}"" data-rating="{steam_rating_percent or ''}">
                    <div class="deal-thumb-wrapper" style="--bg-img: url('{html_escape(img_src)}')">
                        <img src="{img_src}" alt="" class="deal-thumb" onerror="this.onerror=null;this.src='{html_escape(thumb_url)}';this.parentElement.style.setProperty('--bg-img', 'url(' + this.src + ')')">
                    </div>
                    <div class="deal-header-row">
                        <div class="deal-title"><a href="{deal_url}" target="_blank" rel="noopener noreferrer">{title}</a></div>
                        <button type="button" class="heart-toggle wishlist-btn" data-id="{deal_id}" aria-label="Add to wishlist">
                            <svg class="heart-icon" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#667eea" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                                <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"></path>
                            </svg>
                        </button>
                    </div>
                    <div class="deal-store">{store_name}</div>
                    {rating_badges_html}
                    <div class="deal-prices">
                        {original_price_html}
                        <span class="sale-price">{price_str}</span>
                        {savings_tag}
                    </div>
                    <button class="action-button" data-action="{action_button_text}" onclick="handleAction('{html_escape(deal_url)}', '{html_escape(action_button_text)}')" style="margin-top: auto;">
                        {action_button_text}
                    </button>
                </div>
            '''
            deal_cards_html += card_html

    # Handle free games banner (only show if there are free games)
    if free_games_count > 0:
        free_games_banner = f'''
        <div class="free-banner">
            <h2>Free Games Available!</h2>
            <p>Enjoy {free_games_count} free games this week. Claim them before they're gone!</p>
        </div>
        '''
    else:
        free_games_banner = ''

    # Build final HTML with f-string (no Jinja) - note: {{ }} for literal braces in JS
    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>PC Game Deals &amp; Freebies - Live Deals Dashboard</title>
    <style>
        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            background: #1a1a2e;
            color: #eee;
            line-height: 1.6;
            min-height: 100vh;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }}
        header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 30px 20px;
            border-radius: 12px;
            margin-bottom: 24px;
            text-align: center;
        }}
        header h1 {{
            font-size: 2.5rem;
            margin-bottom: 8px;
        }}
        header p {{
            opacity: 0.9;
            font-size: 1.1rem;
        }}
        .free-banner {{
            background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
            padding: 24px;
            border-radius: 12px;
            margin-bottom: 24px;
            text-align: center;
        }}
        .free-banner h2 {{
            font-size: 2rem;
            margin-bottom: 8px;
            color: #fff;
        }}
        .free-banner p {{
            opacity: 0.9;
            font-size: 1rem;
        }}
        .controls {{
            display: flex;
            gap: 12px;
            margin-bottom: 24px;
            flex-wrap: wrap;
        }}
        .search-box {{
            flex: 1;
            min-width: 200px;
            padding: 12px 16px;
            border: none;
            border-radius: 8px;
            background: #2d2d44;
            color: #fff;
            font-size: 1rem;
        }}
        .sort-select {{
            padding: 12px 16px;
            border: none;
            border-radius: 8px;
            background: #2d2d44;
            color: #fff;
            font-size: 1rem;
            cursor: pointer;
        }}
        .deals-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
            gap: 20px;
            align-items: stretch;
        }}
        .deal-card {{
            background: #2d2d44;
            border-radius: 12px;
            padding: 16px;
            transition: transform 0.2s ease, box-shadow 0.2s ease;
            cursor: pointer;
            display: flex;
            flex-direction: column;
            height: 100%;
            overflow: hidden;
        }}
        .deal-card:hover {{
            transform: translateY(-4px);
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.3);
        }}
        .deal-thumb-wrapper {{
            position: relative;
            width: 100%;
            height: 155px;
            border-radius: 8px;
            overflow: hidden;
            margin-bottom: 12px;
            background: #141424;
            display: flex;
            align-items: center;
            justify-content: center;
        }}

        .deal-thumb-wrapper::before {{
            background-image: var(--bg-img);
            background-size: cover;
            background-position: center;
            filter: blur(14px) brightness(0.45);
            transform: scale(1.15);
            position: absolute;
            inset: 0;
            content: '';
            z-index: 0;
        }}

        .deal-thumb {{
            position: relative;
            z-index: 1;
            max-width: 100%;
            max-height: 100%;
            width: auto;
            height: auto;
            object-fit: contain;
            border-radius: 4px;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.4);
        }}
        .deal-title {{
            font-size: 1.1rem;
            margin-bottom: 8px;
            color: #fff;
            line-height: 1.4;
        }}
        .deal-title a {{
            color: inherit;
            text-decoration: none;
        }}
        .deal-title a:hover {{
            text-decoration: underline;
        }}
        .deal-store {{
            font-size: 0.85rem;
            opacity: 0.7;
            margin-bottom: 12px;
            text-transform: capitalize;
        }}
        .rating-badge {{
            display: inline-flex;
            align-items: center;
            gap: 4px;
            padding: 4px 8px;
            border-radius: 6px;
            font-size: 0.8rem;
            font-weight: 600;
            margin-bottom: 8px;
            opacity: 0.9;
        }}
        .rating-badge.steam {{
            background: linear-gradient(135deg, #1b2838 0%, #171a21 100%);
            border: 1px solid #2d4a6e;
            color: #fff;
        }}
        .rating-badge.metacritic {{
            background: linear-gradient(135deg, #7f294f 0%, #921c4b 100%);
            border: 1px solid #a81d5e;
            color: #fff;
        }}
        .rating-badge .badge-icon {{
            font-size: 1rem;
        }}
        .deal-prices {{
            display: flex;
            align-items: baseline;
            gap: 8px;
            margin-bottom: 12px;
        }}
        .sale-price {{
            font-size: 1.6rem;
            font-weight: bold;
            color: #00d4aa;
        }}
        .original-price {{
            font-size: 1rem;
            opacity: 0.5;
            text-decoration: line-through;
        }}
        .deal-savings {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 6px 12px;
            border-radius: 6px;
            font-weight: bold;
            font-size: 0.9rem;
        }}
        footer {{
            text-align: center;
            padding: 40px 20px;
            opacity: 0.6;
            font-size: 0.9rem;
            border-top: 1px solid #3d3d5c;
            margin-top: 48px;
        }}
        .no-deals {{
            text-align: center;
            padding: 60px 20px;
            color: #888;
        }}
        .action-button {{
            width: 100%;
            padding: 10px;
            margin-top: auto;
            border: none;
            border-radius: 6px;
            cursor: pointer;
            font-size: 0.95rem;
            font-weight: 600;
            transition: background-color 0.2s ease, transform 0.1s ease;
        }}
        .action-button:hover {{
            transform: scale(1.02);
        }}
        .currency-switcher {{
            margin-top: 12px;
            display: inline-flex;
            align-items: center;
        }}
        .currency-switcher select {{
            padding: 6px 12px;
            border-radius: 6px;
            border: 1px solid #4a4a7a;
            background: #1e1e3f;
            color: #fff;
            font-size: 0.9rem;
            cursor: pointer;
        }}
        .currency-switcher select option {{
            background: #1e1e3f;
            color: #fff;
        }}
        .quick-filters {{
            display: flex;
            gap: 8px;
            margin-bottom: 24px;
            align-items: center;
            flex-wrap: wrap;
        }}
        .filter-label {{
            font-size: 0.9rem;
            opacity: 0.7;
            white-space: nowrap;
        }}
        .quick-filter-pill {{
            padding: 6px 12px;
            border-radius: 16px;
            border: none;
            background: #2d2d44;
            color: #aaa;
            font-size: 0.85rem;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.2s ease;
            white-space: nowrap;
        }}
        .quick-filter-pill:hover {{
            background: #3d3d5c;
            color: #fff;
        }}
        .quick-filter-pill.active {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: #fff;
        }}

        .wishlist-filters {{
            display: flex;
            gap: 8px;
            margin-bottom: 16px;
            align-items: center;
            flex-wrap: wrap;
        }}

        .wishlist-filter-btn {{
            padding: 6px 12px;
            border-radius: 16px;
            border: none;
            background: #1a1a2e;
            color: #aaa;
            font-size: 0.85rem;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.2s ease;
            white-space: nowrap;
        }}

        .wishlist-filter-btn:hover {{
            background: #2a2a4e;
            color: #fff;
        }}

        .wishlist-filter-btn.active {{
            background: linear-gradient(135deg, #ff4757 0%, #ff6b8a 100%);
            color: #fff;
        }}

        .heart-toggle {{
            width: 36px;
            height: 36px;
            border-radius: 50%;
            background: transparent;
            border: none;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 0;
            transition: all 0.3s ease;
            flex-shrink: 0;
        }}

        .heart-toggle:focus-visible {{
            outline: none;
        }}

        .heart-toggle:hover {{
            transform: scale(1.1);
        }}

        .heart-toggle.favorited .heart-icon {{
            fill: #ff4757;
            stroke: #ff4757;
        }}

        .heart-toggle.favorited:hover {{
            transform: scale(1.1);
        }}

        .wishlist-count {{
            color: #ff4757;
            font-weight: 600;
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>PC Game Deals &amp; Freebies</h1>
            <p>Your daily source for the best PC game deals across Steam, GOG, and Epic Games Store</p>
            <div class="currency-switcher">
                <select id="currencySwitch">
                    <option value="USD" selected>$ USD</option>
                    <option value="EUR">€ EUR</option>
                    <option value="HUF">Ft HUF</option>
                </select>
            </div>
        </header>

        {free_games_banner}

        <div class="controls">
            <input type="text" class="search-box" id="searchInput" placeholder="Search games by name...">
            <select class="sort-select" id="sortSelect">
                <option value="Popular">Sort: Most Popular</option>
                <option value="Biggest Discount">Sort: Biggest Discount</option>
                <option value="Lowest Price">Sort: Lowest Price</option>
            </select>
        </div>

        <!-- Store Filter Buttons -->
        <div class="store-filters" id="storeFilters">
            <span class="filter-label">Store:</span>
            <button class="store-filter-btn active" data-store="All" onclick="filterByStore('All')">
                All Stores
            </button>
            {store_filter_buttons_html}
        </div>

        <!-- Quick Filter Pill Buttons -->
        <div class="quick-filters" id="quickFilters">
            <span class="filter-label">Quick:</span>
            <button class="quick-filter-pill active" data-filter="all" onclick="setQuickFilter('all')">
                Show All
            </button>
            <button class="quick-filter-pill" data-filter="free" onclick="setQuickFilter('free')">
                Only Free
            </button>
            <button class="quick-filter-pill" data-filter="under5" onclick="setQuickFilter('under5')">
                Under $5
            </button>
            <button class="quick-filter-pill" data-filter="rated90" onclick="setQuickFilter('rated90')">
                90%+ Rated
            </button>
        </div>

        <!-- Wishlist Filter Pill -->
        <div class="wishlist-filters" id="wishlistFilters">
            <button type="button" class="quick-filter-pill wishlist-filter-btn active wishlist-btn" data-filter-wishlist="all" style="position: relative;">
                Show All
            </button>
            <button type="button" class="quick-filter-pill wishlist-filter-btn wishlist-btn" data-filter-wishlist="saved" style="position: relative;">
                Saved (<span class="wishlist-count">0</span>)
            </button>
        </div>

        <div id="dealsGrid" class="deals-grid">
            {deal_cards_html}
        </div>

        <footer>
            <p>Data sourced from Steam API and CheapShark-compatible APIs | <a href="https://www.cheapshark.com/browse" target="_blank" rel="noopener">Browse Deal Database</a></p>
        </footer>
    </div>

    <script>
        // Get all deal cards
        const cards = Array.from(document.querySelectorAll('.deal-card'));

        // Track current filter state
        let currentStoreFilter = 'All';
        let quickFilter = 'all'; // 'all', 'free', 'under5', 'rated90'
        let currentWishlistFilter = 'all'; // 'all' or 'saved'

        // Wishlist functionality - declare savedGameIds at top before updateCards()
        let savedGameIds = new Set(JSON.parse(localStorage.getItem('saved_game_deals') || '[]'));

        // Quick filter handler function
        function setQuickFilter(filterType) {{
            const quickFilterPills = document.querySelectorAll('.quick-filter-pill');

            // Update active pill state
            quickFilterPills.forEach(pill => {{
                pill.classList.remove('active');
                if (pill.getAttribute('data-filter') === filterType) {{
                    pill.classList.add('active');
                }}
            }});

            quickFilter = filterType;
            updateCards();
        }}

        // Update and render filtered/sorted cards
        function updateCards() {{
            const searchQuery = document.getElementById('searchInput').value.toLowerCase();
            const sortValue = document.getElementById('sortSelect').value;
            const storeFilterBtns = document.querySelectorAll('.store-filter-btn');

            // Get current store filter from active button
            currentStoreFilter = 'All';
            storeFilterBtns.forEach(btn => {{
                if (btn.classList.contains('active')) {{
                    currentStoreFilter = btn.getAttribute('data-store');
                }}
            }});

            const grid = document.getElementById('dealsGrid');

            // First, show all cards by resetting display styles
            cards.forEach(card => card.style.display = '');

            // Filter cards by search query AND store filter AND quick filter AND wishlist
            const filteredCards = cards.filter(card => {{
                const title = card.getAttribute('data-title') || '';
                const store = card.getAttribute('data-store');

                // Basic filters: search and store
                const matchesSearch = title.toLowerCase().includes(searchQuery);
                const matchesStore = currentStoreFilter === 'All' || store === currentStoreFilter;

                // Quick filter logic (applied after basic filters)
                let matchesQuickFilter = true;
                if (quickFilter !== 'all') {{
                    const salePriceUSD = parseFloat(card.dataset.usdSale.replace('$', '')) || 0;
                    const steamRatingPercent = parseInt(card.getAttribute('data-rating') || '0');

                    switch (quickFilter) {{
                        case 'free':
                            matchesQuickFilter = salePriceUSD === 0;
                            break;
                        case 'under5':
                            matchesQuickFilter = salePriceUSD <= 5.00;
                            break;
                        case 'rated90':
                            matchesQuickFilter = steamRatingPercent >= 90;
                            break;
                    }}
                }}

                // Wishlist filter logic (applied last) - dealId is string, not number!
                let matchesWishlist = true;
                const cardDealId = card.getAttribute('data-id');  // already a string
                if (savedGameIds.size > 0 && savedGameIds.has(cardDealId)) {{
                    // If wishlist filter is set to 'all', show everything.
                    // If set to 'saved', only show saved items.
                    if (currentWishlistFilter === 'saved') {{
                        matchesWishlist = true;
                    }} else {{  // currentWishlistFilter === 'all'
                        matchesWishlist = false;
                    }}
                }}

                return matchesSearch && matchesStore && matchesQuickFilter && matchesWishlist;
            }});

            // Clear grid to ensure DOM order updates correctly
            grid.innerHTML = '';

            // Sort filtered cards based on sort value
            // Reverse 'Popular' so most popular games appear first (descending order)
            if (sortValue === 'Popular') {{
                filteredCards.sort((a, b) => {{
                    const av = parseFloat(a.getAttribute('data-reviews'));
                    const bv = parseFloat(b.getAttribute('data-reviews'));
                    return (isNaN(av) ? 0 : av) - (isNaN(bv) ? 0 : bv) * -1;  // descending: most popular first
                }});
            }} else if (sortValue === 'Biggest Discount') {{
                filteredCards.sort((a, b) => {{
                    const av = parseFloat(a.getAttribute('data-savings'));
                    const bv = parseFloat(b.getAttribute('data-savings'));
                    return (isNaN(bv) ? 0 : bv) - (isNaN(av) ? 0 : av);
                }});
            }} else if (sortValue === 'Lowest Price') {{
                // data-price has $ prefix, strip it safely and check for NaN (0 is valid!)
                filteredCards.sort((a, b) => {{
                    const aVal = parseFloat(a.getAttribute('data-price').replace('$', ''));
                    const bVal = parseFloat(b.getAttribute('data-price').replace('$', ''));
                    return (isNaN(aVal) ? 999 : aVal) - (isNaN(bVal) ? 999 : bVal);
                }});
            }}

            // Append sorted, filtered cards to grid (only matching ones will be in filteredCards)
            filteredCards.forEach(card => grid.appendChild(card));
        }}

        // Handle store filter button clicks
        function filterByStore(storeName) {{
            const storeFilterBtns = document.querySelectorAll('.store-filter-btn');

            // Update active button state
            storeFilterBtns.forEach(btn => {{
                btn.classList.remove('active');
                if (btn.getAttribute('data-store') === storeName) {{
                    btn.classList.add('active');
                }}
            }});

            // Update current filter and re-render
            updateCards();
        }}

        // Initial render on page load
        updateCards();

        // Apply sorting when dropdown changes
        document.getElementById('sortSelect').addEventListener('change', updateCards);

        // Add input listener for immediate filtering as user types
        document.getElementById('searchInput').addEventListener('input', updateCards);

        // Currency switcher elements
        const currencySwitch = document.getElementById('currencySwitch');
        let selectedCurrency = 'USD';

        // Initialize currency from localStorage
        const savedCurrency = localStorage.getItem('selectedCurrency') || 'USD';
        if (savedCurrency) {{
            selectedCurrency = savedCurrency;
            updateAllPrices(savedCurrency);
        }}

        function handleAction(url, actionText) {{
            window.open(url, '_blank');
        }}

        // Currency switch functionality
        currencySwitch.addEventListener('change', (e) => {{
            selectedCurrency = e.target.value;
            localStorage.setItem('selectedCurrency', selectedCurrency);
            updateAllPrices(selectedCurrency);
        }});

        function updateAllPrices(currency) {{
            cards.forEach(card => {{
                // Get the sale price USD value from data attribute
                const usdSaleMatch = card.dataset.usdSale.match(/\\$?([\\d.,]+)/);
                const usdOrigMatch = card.dataset.usdOrig.match(/\\$?([\\d.,]+)/);

                if (usdSaleMatch) {{
                    let usdPrice = parseFloat(usdSaleMatch[1].replace(',', ''));
                    const eurRate = 0.92;
                    const hufRate = 385; // Updated HUF rate for more accuracy

                    // Update sale price element
                    if (currency === 'USD') {{
                        card.querySelector('.sale-price').textContent = "\\$" + Math.round(usdPrice * 100) / 100;
                    }} else if (currency === 'EUR') {{
                        const eurPrice = Math.round((usdPrice * eurRate) * 100) / 100;
                        card.querySelector('.sale-price').textContent = "€" + eurPrice;
                    }} else if (currency === 'HUF') {{
                        const hufPrice = Math.round(usdPrice * hufRate);
                        card.querySelector('.sale-price').textContent = hufPrice.toLocaleString('en-US') + " Ft";
                    }}

                    // Update original price element if it exists and has USD value
                    const originalPriceEl = card.querySelector('.original-price');
                    if (originalPriceEl && usdOrigMatch) {{
                        let usdOrigPrice = parseFloat(usdOrigMatch[1].replace(',', ''));
                        if (currency === 'USD') {{
                            originalPriceEl.textContent = "\\$" + Math.round(usdOrigPrice * 100) / 100;
                        }} else if (currency === 'EUR') {{
                            const eurOrigPrice = Math.round((usdOrigPrice * eurRate) * 100) / 100;
                            originalPriceEl.textContent = "€" + eurOrigPrice;
                        }} else if (currency === 'HUF') {{
                            const hufOrigPrice = Math.round(usdOrigPrice * hufRate);
                            originalPriceEl.textContent = hufOrigPrice.toLocaleString('en-US') + " Ft";
                        }}
                    }}
                }}
            }});
        }}

        // Function to toggle favorite status - btn is passed directly (not from event.currentTarget!)
        function toggleFavorite(btn) {{
            const dealId = btn.getAttribute('data-id');  // already string, no parseInt needed

            if (savedGameIds.has(dealId)) {{
                // Remove from favorites
                savedGameIds.delete(dealId);
                btn.classList.remove('favorited');
                btn.querySelector('.heart-icon').setAttribute('fill', 'none');
                btn.querySelector('.heart-icon').setAttribute('stroke', '#667eea');
            }} else {{
                // Add to favorites
                savedGameIds.add(dealId);
                btn.classList.add('favorited');
                btn.querySelector('.heart-icon').setAttribute('fill', '#ff4757');
                btn.querySelector('.heart-icon').setAttribute('stroke', '#ff4757');
            }}

            localStorage.setItem('saved_game_deals', JSON.stringify(Array.from(savedGameIds)));
            updateWishlistCount();
        }}

        // Function to update wishlist count
        function updateWishlistCount() {{
            const wishlistFilterBtns = document.querySelectorAll('.wishlist-filter-btn');
            const savedCountEl = document.querySelector('.wishlist-count');

            if (savedCountEl) {{
                savedCountEl.textContent = savedGameIds.size.toLocaleString();
            }}

            // Highlight cards that are saved (already handled by event delegation on #dealsGrid) - dealId is string!
            const allCards = Array.from(document.querySelectorAll('.deal-card'));
            allCards.forEach(card => {{
                const cardDealId = card.getAttribute('data-id');  // already string, no parseInt needed
                const heartBtn = card.querySelector('.heart-toggle');
                if (heartBtn && savedGameIds.has(cardDealId)) {{
                    heartBtn.classList.add('favorited');
                }} else {{
                    heartBtn.classList.remove('favorited');
                }}
            }});
        }}

        // Function to handle wishlist filter clicks - clickedBtn is passed directly (not from event.currentTarget)
        function handleWishlistFilter(clickedBtn) {{
            const wishlistFilterBtns = document.querySelectorAll('.wishlist-filter-btn');

            wishlistFilterBtns.forEach(btn => btn.classList.remove('active'));
            clickedBtn.classList.add('active');

            // Update current wishlist filter state from the clicked button's data attribute
            currentWishlistFilter = clickedBtn.getAttribute('data-filter-wishlist') || 'all';

            updateCards();
        }}

        // Event delegation on #dealsGrid for wishlist filter buttons (outside grid) and heart toggles
        const dealsGrid = document.getElementById('dealsGrid');
        if (dealsGrid) {{
            dealsGrid.addEventListener('click', (e) => {{
                const wishBtn = e.target.closest('.wishlist-filter-btn');
                const heartBtn = e.target.closest('.heart-toggle');

                if (wishBtn) {{
                    handleWishlistFilter(wishBtn);
                }} else if (heartBtn) {{
                    toggleFavorite(heartBtn);
                }}
            }});
        }}

        // Dedicated click listener for wishlist filters (these are outside #dealsGrid)
        const wishlistFilters = document.getElementById('wishlistFilters');
        if (wishlistFilters) {{
            wishlistFilters.addEventListener('click', (e) => {{
                const wishBtn = e.target.closest('.wishlist-filter-btn');
                if (wishBtn && wishBtn.classList.contains('wishlist-filter-btn')) {{
                    handleWishlistFilter(wishBtn);
                }}
            }});
        }}

        // Initialize wishlist state on page load - already initialized at top of script!
        updateWishlistCount();
    </script>
</body>
</html>'''
    return html


def print_startup_info(deals, local_ip):
    """Print startup info to console."""
    print("=" * 60)
    print("PC Game Deals & Freebies")
    print("=" * 60)

    print(f"\nFetched {len(deals)} deals")
    free_games_count = len([d for d in deals if float(d.get('salePrice', 999)) == 0])
    print(f"Free games count: {free_games_count}")
    print(f"Cache duration: {CACHE_DURATION}s ({CACHE_DURATION//60} minutes)")

    port = int(os.environ.get("PORT", 8080))
    print(f"\nServing on http://localhost:{port}")
    print(f"Also accessible at http://{local_ip}:{port}")
    print("\nPress Ctrl+C to stop the server")


def create_http_server():
    """Create and return HTTP server handler."""
    from http.server import HTTPServer, SimpleHTTPRequestHandler

    class CustomHandler(SimpleHTTPRequestHandler):
        def do_GET(self):
            if self.path == '/' or self.path == '/index.html':
                deals = get_cached_deals()
                local_ip = None  # Will be set in run_server(), use 'localhost' for render_page()
                if local_ip is None:
                    try:
                        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                        s.connect(("8.8.8.8", 80))
                        local_ip = s.getsockname()[0]
                        s.close()
                    except Exception:
                        local_ip = "localhost"
                html_content = build_html(deals, local_ip).encode('utf-8')
                self.send_response(200)
                self.send_header('Content-type', 'text/html')
                self.send_header('Content-Length', len(html_content))
                self.end_headers()
                self.wfile.write(html_content)
            else:
                self.send_response(404)
                self.end_headers()

    return CustomHandler


def run_server():
    """Run the HTTP server."""
    # Get local IP address for LAN access
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
    except Exception:
        local_ip = "localhost"

    # Fetch deals (uses cached version if available)
    deals = get_cached_deals()

    # Create HTTP server with custom handler
    handler_class = create_http_server()
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(('0.0.0.0', port), handler_class)

    print_startup_info(deals, local_ip)
    print("\nPress Ctrl+C to stop the server")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass

    server.server_close()


def render_page():
    """Main entry point (legacy function for backward compatibility)."""
    # Fetch deals (uses cached version if available)
    deals = get_cached_deals()

    # Get local IP address for LAN access
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
    except Exception:
        local_ip = "localhost"

    # Build HTML
    html = build_html(deals, local_ip)

    return html


if __name__ == "__main__":
    run_server()
