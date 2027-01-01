---
name: favorites-wishlist-feature
description: Client-side favorites/wishlist implementation with localStorage
metadata:
  type: feature
---

**Implementation:** Added a client-side Favorites/Wishlist feature to build_html() in app.py using localStorage.

**Features:**
- Heart toggle buttons on each deal card (positioned absolutely at top-right within relative-positioned container)
- Wishlist filter pill button group with dynamic counter showing saved games count
- localStorage persistence under "saved_game_deals" key storing array of game IDs
- Event delegation pattern: single event listener on #dealsGrid handles both wishlist filter buttons (.wishlist-filter-btn) and heart toggles (.heart-toggle/.wishlist-btn)
- .favorited CSS class toggle instead of inline fill/stroke manipulation for cleaner state management
- SVG icon approach with fill="#ff4757" (filled/red) and stroke="#667eea" (outline blue) - easy color switching via DOM attributes
- Visual feedback: shadow effect on heart buttons using both CSS :active state and inline box-shadow
- Proper accessibility: aria-label="Add to wishlist" on heart buttons, type="button" to prevent form submission
- Integration with existing filtering: wishlist logic runs after search/store/quick-filters/sort in the filtering chain
- HTML escaping via html_escape() for safe attribute values (data-id, data-fav-id)

**HTML Structure:**
Each deal card has nested divs:
1. `<div class="deal-card">` - main card container with position: relative
2. `<div class="deal-card-heart-wrapper" style="position: relative;">` - wrapper for heart button
3. `<button type="button" class="heart-toggle wishlist-btn" data-id="{deal_id}" ...>`
4. `<svg class="heart-icon">` with path element

**Toggle Logic:**
- toggleFavorite(gameId): toggles game in saved_game_deals array in localStorage, updates .favorited class, re-runs updateCards() if wishlist filter is active
- updateWishlistCount(): reads localStorage, updates Wishlist (N) counter in HTML
- handleWishlistFilter(filterType): shows/hides deals based on wishlist state
- Event delegation: click on .heart-toggle calls toggleFavorite(this.dataset.favId)

**CSS Styles Added:**
- .wishlist-filters container for pill group
- .wishlist-filter-btn with .active state styling
- .heart-toggle button styling with absolute positioning (top: 10px, right: 10px, z-index: 20)
- .favorited class for styled active state (pink/red color, filled heart)
- .wishlist-count counter element styling

**Tests Added:** TestWishlistFeature tests in test_app.py verify HTML structure, JavaScript functions, and event handlers. All 32 tests pass.

**Verification Complete:**
- No duplicate event listeners on store-filter-btn or quick-filter-pill (only event delegation on #dealsGrid)
- JavaScript syntax validated - all braces, parentheses, brackets balanced
- Event delegation correctly targets .heart-toggle and .wishlist-filter-btn classes
- localStorage persistence working with saved_game_deals key
- All 8 wishlist feature tests pass