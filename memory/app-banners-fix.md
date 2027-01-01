name: app-banners-variable-assignment-order-fix
description: Fixed UnboundLocalError by moving banner variable definition before HTML f-string
metadata:
  type: project

## Problem

The `free_games_banner` variable was being defined at lines 578-587, which happened AFTER the HTML f-string closed at line 576 (`</html>'''`). This meant when `render_page()` returned the HTML, the banner variable had never been assigned.

When the app tried to serve the page with free games available, Python raised:
```
NameError: name 'free_games_banner' is not defined
```

## Solution

Moved the banner variable assignment code to BEFORE the f-string starts (after line 339, before line 341). This ensures `free_games_banner` is defined before it's interpolated into the HTML template at line 510.

Code changes:
- Lines 341-342: Inserted banner variable definition block before `html = f'''<!DOCTYPE html>`
- Removed duplicate banner code that was after the f-string (lines 578-587)

## Testing

All 24 unit tests pass, including:
- Tests for dual-fetch logic and deduplication
- Branding checks (no CheapShark references)  
- Jinja syntax verification
- Sorting functionality tests
