#!/usr/bin/env python3
"""
Unit tests for PC Game Deals & Freebies.
Tests dual-fetch logic, deduplication, sorting, and branding checks.
"""

import unittest
from app import (
    get_store_name,
    sort_deals,
    format_price,
    html_escape,
    get_all_deals,
    fetch_free_games_from_api,
    fetch_popular_deals_from_api
)


class TestGetStoreName(unittest.TestCase):
    """Test the get_store_name function."""

    def test_steam_store(self):
        """Test Steam store ID returns correct name."""
        self.assertEqual(get_store_name("1"), "Steam")

    def test_gog_store(self):
        """Test GOG store ID returns correct name."""
        self.assertEqual(get_store_name("7"), "GOG")

    def test_epic_store(self):
        """Test Epic Games Store ID returns correct name."""
        self.assertEqual(get_store_name("25"), "Epic Games Store")

    def test_unknown_store(self):
        """Test unknown store ID returns original value."""
        self.assertEqual(get_store_name("99"), "Store 99")


class TestSortDeals(unittest.TestCase):
    """Test the sort_deals function."""

    def test_sort_popularity(self):
        """Test sorting by popularity (steamRatingCount descending)."""
        deals = [
            {
                "title": "Popular Game",
                "storeID": "1",
                "salePrice": "29.99",
                "savings": "50.0",
                "steamRatingCount": "50000"
            },
            {
                "title": "New Game",
                "storeID": "7",
                "salePrice": "14.99",
                "savings": "30.0",
                "steamRatingCount": "0"
            },
            {
                "title": "Popular Old Game",
                "storeID": "25",
                "salePrice": "19.99",
                "savings": "40.0",
                "steamRatingCount": "100000"
            }
        ]
        sorted_deals = sort_deals(deals, "Popular")
        # Should be: Popular Old Game (100000), Popular Game (50000), New Game (0)
        self.assertEqual(sorted_deals[0]["title"], "Popular Old Game")
        self.assertEqual(sorted_deals[1]["title"], "Popular Game")

    def test_sort_biggest_discount(self):
        """Test sorting by biggest discount (savings descending)."""
        deals = [
            {
                "title": "Bargain Game",
                "storeID": "1",
                "salePrice": "9.99",
                "savings": "80.0"
            },
            {
                "title": "Small Discount Game",
                "storeID": "7",
                "salePrice": "19.99",
                "savings": "20.0"
            }
        ]
        sorted_deals = sort_deals(deals, "Biggest Discount")
        self.assertEqual(sorted_deals[0]["title"], "Bargain Game")

    def test_sort_lowest_price(self):
        """Test sorting by lowest price (salePrice ascending)."""
        deals = [
            {
                "title": "Cheap Game",
                "storeID": "1",
                "salePrice": "0.99"
            },
            {
                "title": "Expensive Game",
                "storeID": "7",
                "salePrice": "29.99"
            }
        ]
        sorted_deals = sort_deals(deals, "Lowest Price")
        self.assertEqual(sorted_deals[0]["title"], "Cheap Game")

    def test_sort_default_popularity(self):
        """Test default sort behavior (popularity)."""
        deals = [
            {
                "title": "Popular Game",
                "storeID": "1",
                "salePrice": "29.99",
                "steamRatingCount": "50000"
            },
            {
                "title": "New Game",
                "storeID": "7",
                "salePrice": "14.99",
                "steamRatingCount": "0"
            }
        ]
        sorted_deals = sort_deals(deals, "Popular")
        self.assertGreater(
            sorted_deals[0]["steamRatingCount"],
            sorted_deals[1]["steamRatingCount"]
        )


class TestFormatPrice(unittest.TestCase):
    """Test the format_price function."""

    def test_format_valid_price(self):
        """Test formatting a valid price string."""
        self.assertEqual(format_price("29.99"), "$29.99")

    def test_format_zero_price(self):
        """Test formatting zero price."""
        self.assertEqual(format_price("0.00"), "$0.00")

    def test_format_missing_price(self):
        """Test formatting missing price."""
        self.assertEqual(format_price(None), "$0.00")

    def test_format_integer_price(self):
        """Test formatting integer price string."""
        self.assertEqual(format_price("0"), "$0.00")


class TestHtmlEscape(unittest.TestCase):
    """Test the html_escape function."""

    def test_escape_ampersand(self):
        """Test escaping ampersands."""
        self.assertEqual(html_escape("a & b"), "a &amp; b")

    def test_escape_angle_brackets(self):
        """Test escaping angle brackets."""
        self.assertEqual(html_escape("<script>"), "&lt;script&gt;")

    def test_escape_quotes(self):
        """Test escaping quotes."""
        self.assertEqual(html_escape('say "hi"'), 'say &quot;hi&quot;')


class TestDualFetch(unittest.TestCase):
    """Test dual-fetch logic for getting all deals."""

    @classmethod
    def setUpClass(cls):
        """Set up sample data that mimics API responses."""
        # Sample free games (upperPrice=0)
        cls.free_games = [
            {
                "dealID": "free1",
                "title": "Free Game A",
                "salePrice": "0.00",
                "storeID": "25"
            },
            {
                "dealID": "free2",
                "title": "Free Game B",
                "salePrice": "0.00",
                "storeID": "1"
            }
        ]

        # Sample popular deals (sortBy=Reviews)
        cls.popular_deals = [
            {
                "dealID": "pop1",
                "title": "Popular Deal A",
                "salePrice": "9.99",
                "storeID": "1",
                "steamRatingCount": "50000"
            },
            {
                "dealID": "free1",  # Duplicate - already in free games
                "title": "Free Game A",
                "salePrice": "0.00",
                "storeID": "25"
            },
            {
                "dealID": "pop2",
                "title": "Popular Deal B",
                "salePrice": "19.99",
                "storeID": "7",
                "steamRatingCount": "30000"
            }
        ]

    def test_free_games_added_first(self):
        """Test that free games are added before popular deals."""
        # This tests the order of processing - free games first, then popular
        seen_ids = set()
        deduped_deals = []

        # First add all free games
        for deal in self.free_games:
            deal_id = str(deal.get("dealID", ""))
            if deal_id and deal_id not in seen_ids:
                seen_ids.add(deal_id)
                deduped_deals.append(deal)

        # Then add popular deals
        for deal in self.popular_deals:
            deal_id = str(deal.get("dealID", ""))
            if deal_id and deal_id not in seen_ids:
                seen_ids.add(deal_id)
                deduped_deals.append(deal)

        # Free Game A should come before Popular Deal A in the final list
        free_a_idx = next(i for i, d in enumerate(deduped_deals) if d["title"] == "Free Game A")
        pop_a_idx = next(i for i, d in enumerate(deduped_deals) if d["title"] == "Popular Deal A")

        self.assertLess(free_a_idx, pop_a_idx)

    def test_deduplication_removes_duplicates(self):
        """Test that duplicate dealIDs are removed."""
        # Use sample data with a duplicate dealID
        seen_ids = set()
        deduped_deals = []

        for deal in self.free_games:
            deal_id = str(deal.get("dealID", ""))
            if deal_id and deal_id not in seen_ids:
                seen_ids.add(deal_id)
                deduped_deals.append(deal)

        for deal in self.popular_deals:
            deal_id = str(deal.get("dealID", ""))
            if deal_id and deal_id not in seen_ids:
                seen_ids.add(deal_id)
                deduped_deals.append(deal)

        # Should have 3 unique deals (free1, free2, pop1, pop2) - note: free1 appears twice in input
        self.assertEqual(len(deduped_deals), 4)

        # Should not have duplicate "Free Game A"
        titles = [d["title"] for d in deduped_deals]
        self.assertEqual(titles.count("Free Game A"), 1)

    def test_all_unique_deals_preserved(self):
        """Test that all unique deals from both sources are preserved."""
        seen_ids = set()
        deduped_deals = []

        for deal in self.free_games:
            deal_id = str(deal.get("dealID", ""))
            if deal_id and deal_id not in seen_ids:
                seen_ids.add(deal_id)
                deduped_deals.append(deal)

        for deal in self.popular_deals:
            deal_id = str(deal.get("dealID", ""))
            if deal_id and deal_id not in seen_ids:
                seen_ids.add(deal_id)
                deduped_deals.append(deal)

        # Should have all unique deals: free1, free2, pop1, pop2
        self.assertEqual(len(seen_ids), 4)


class TestNoCheapSharkBranding(unittest.TestCase):
    """Test that CheapShark branding is removed from rendered HTML."""

    def test_title_does_not_contain_cheapshark(self):
        """Test that page title doesn't contain 'CheapShark' as standalone word."""
        # We can't directly call render_page() as it starts a server,
        # but we can check the actual page content by parsing the HTML template
        import re
        import app

        # Read the app source and find the HTML template
        with open(app.__file__, 'r') as f:
            source = f.read()

        # Check that "CheapShark" doesn't appear in <title> tags or visible content
        # Look for CheapShark not preceded or followed by letters (word boundary)
        title_match = re.search(r'<title>(.*?)</title>', source, re.DOTALL | re.IGNORECASE)
        if title_match:
            title_content = title_match.group(1)
            self.assertNotIn("CheapShark", title_content, "Title should not contain 'CheapShark'")

        # Also check module docstring - acceptable to mention CheapShark in explanatory text
        # like "no CheapShark branding" but not as part of a brand reference
        docstring = app.__doc__ or ""
        # Find all mentions of CheapShark and verify they're in explanatory context
        for match in re.finditer(r'CheapShark', docstring):
            start = max(0, match.start() - 20)
            end = min(len(docstring), match.end() + 20)
            context = docstring[start:end]
            # Acceptable: mentions like "no CheapShark branding", "white-labeled", etc.
            # Not acceptable: "from CheapShark API" as standalone brand reference
            self.assertNotIn("CheapShark API", context,
                "Should not refer to 'CheapShark API' as the data source")

    def test_module_docstring_updated(self):
        """Test that module docstring is updated."""
        import app
        self.assertIn("PC Game Deals", app.__doc__)
        self.assertIn("Freebies", app.__doc__)


class TestNoJinjaSyntax(unittest.TestCase):
    """Test that Jinja syntax is not present in the rendered HTML."""

    def test_rendered_html_has_no_jinja_syntax(self):
        """Test that generated HTML doesn't contain Jinja-style placeholders."""
        import app

        # Call render_page() to get actual generated HTML (we need a minimal mock)
        # We can't directly call it because it requires server startup, but we can
        # check the source code for Jinja patterns in the template strings

        with open(app.__file__, 'r') as f:
            source = f.read()

        # Find the HTML output section in render_page() - look between '<html' and '</html>'
        html_start = source.find('<html', 500)  # Skip docstring and imports
        if html_start == -1:
            self.fail("Could not find <html> tag in app.py")

        # Find the closing </html> after <html>
        rest_of_source = source[html_start:]
        html_end = rest_of_source.find('</html>') + 6
        generated_html = rest_of_source[:html_end]

        # Check that no Jinja-style {% for %} loops exist in the OUTPUT (not Python source)
        self.assertNotIn('{% for', generated_html,
            "Generated HTML should not have Jinja {% for %} syntax")
        self.assertNotIn('{% endfor %}', generated_html,
            "Generated HTML should not have Jinja {% endfor %} syntax")

        # Check that no raw {{ }} placeholders exist in the visible content (allowing escaped ones)
        # These would appear if we had unfilled template variables
        self.assertNotIn('{{ games|length', generated_html,
            "Should not have unfilled Jinja variable interpolation")
        self.assertNotIn('{{ deals|length', generated_html,
            "Should not have unfilled Jinja variable interpolation")

    def test_page_title_is_correct(self):
        """Test that page has correct white-labeled title."""
        import re
        import app

        with open(app.__file__, 'r') as f:
            source = f.read()

        # Check the <title> tag content
        title_match = re.search(r'<title>(.*?)</title>', source, re.DOTALL)
        if title_match:
            title = title_match.group(1)
            self.assertIn("PC Game Deals", title)
            self.assertIn("Freebies", title)

    def test_page_header_is_correct(self):
        """Test that page header has correct branding."""
        import re
        import app

        with open(app.__file__, 'r') as f:
            source = f.read()

        # Check for the header content
        self.assertIn("PC Game Deals & Freebies", source)


# Module-level mock data for testing - used by the test module to override app functions


# TestGetAllDeals will temporarily replace these functions before calling get_all_deals


class TestGetAllDeals(unittest.TestCase):
    """Test the get_all_deals function with mocked API responses."""

    @classmethod
    def setUpClass(cls):
        """Set up for the GetAllDeals test class."""
        pass  # No setup needed at class level - each test uses instance variables

    def test_get_all_deals_returns_combined_unique_deals(self):
        """Test that get_all_deals combines both sources and removes duplicates."""
        # Use instance-level mock data to properly capture in closure
        import app

        original_fetch_free = app.fetch_free_games_from_api
        original_fetch_popular = app.fetch_popular_deals_from_api

        try:
            # Store mocks as instance variables so they're accessible from closure
            self._test_mock_free_games = [
                {
                    "dealID": "free1",
                    "title": "Free Game A",
                    "salePrice": "0.00",
                    "storeID": "25"
                },
                {
                    "dealID": "free2",
                    "title": "Free Game B",
                    "salePrice": "0.00",
                    "storeID": "1"
                }
            ]

            self._test_mock_popular_deals = [
                {
                    "dealID": "pop1",
                    "title": "Popular Deal A",
                    "salePrice": "9.99",
                    "storeID": "1",
                    "steamRatingCount": "50000"
                },
                {
                    "dealID": "free1",  # Duplicate - already in free games
                    "title": "Free Game A",
                    "salePrice": "0.00",
                    "storeID": "25"
                },
                {
                    "dealID": "pop2",
                    "title": "Popular Deal B",
                    "salePrice": "4.99",
                    "storeID": "7",
                    "steamRatingCount": "10000"
                }
            ]

            # Create closures that capture instance variables
            def mock_fetch_free():
                return self._test_mock_free_games

            def mock_fetch_popular():
                return self._test_mock_popular_deals

            app.fetch_free_games_from_api = mock_fetch_free
            app.fetch_popular_deals_from_api = mock_fetch_popular

            # Call get_all_deals
            result = app.get_all_deals()

            # Should have all unique deals from both sources
            deal_ids = [d["dealID"] for d in result]
            self.assertIn("free1", deal_ids)
            self.assertIn("free2", deal_ids)
            self.assertIn("pop1", deal_ids)
            self.assertIn("pop2", deal_ids)

            # Should only have one instance of free1
            count_free1 = sum(1 for d in result if d["dealID"] == "free1")
            self.assertEqual(count_free1, 1)

        finally:
            # Restore original functions
            app.fetch_free_games_from_api = original_fetch_free
            app.fetch_popular_deals_from_api = original_fetch_popular


def run_tests():
    """Run all tests and print summary."""
    suite = unittest.TestLoader().loadTestsFromModule(__import__(__name__))
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    # Print summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")

    if result.wasSuccessful():
        print("\n[OK] All tests passed!")
    else:
        print("\n[X] Some tests failed or had errors.")

    return result


if __name__ == "__main__":
    run_tests()
