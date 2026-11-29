import unittest
from datetime import date

import update


SAMPLE = '''
<article class="listing-detail" data-listing-id="sample-gift">
  <div class="detail-heading"><span class="tag free">FREE GIFT</span>
  <h1>Sample baby gift</h1><p class="detail-summary">A free sample bag.</p>
  <p class="detail-checked"><time datetime="2026-11-18">18 Nov</time></p></div>
  <div class="detail-content"><section><img class="listing-photo" src="/image.webp">
  <div class="facts"><div><strong>Venue:</strong> Stores in Ireland</div>
  <div><strong>When:</strong> Available until 20 December 2026.</div>
  <div><strong>Entry:</strong> Free with membership. Collect in store.</div></div></section>
  <aside class="claim-panel"><a href="https://official.example/offer">Official</a></aside></div>
</article>
'''


class TrackerTests(unittest.TestCase):
    def test_parse_listing(self):
        item = update.parse_listing(
            "https://freebie.ie/free-items/ireland/sample-gift", SAMPLE
        )
        self.assertEqual(item["id"], "sample-gift")
        self.assertEqual(item["type"], "free-item")
        self.assertEqual(item["expires"], "2026-12-20")
        self.assertEqual(item["officialUrl"], "https://official.example/offer")
        self.assertIn("Account or membership", item["requirements"])
        self.assertIn("In-store collection", item["requirements"])

    def test_expiry_parsing(self):
        self.assertEqual(update.parse_expiry("Closes Friday 4 December 2026 at 11:59"), "2026-12-04")
        self.assertEqual(update.parse_expiry("2 November–20 December 2026"), "2026-12-20")
        self.assertEqual(
            update.parse_expiry("Entries close Friday 4 December at 11:59. Travel starts Monday 14 December 2026."),
            "2026-12-04",
        )
        self.assertEqual(
            update.parse_expiry("Enter by Friday 11 December 2026. Winner announced Saturday 12 December."),
            "2026-12-11",
        )
        self.assertIsNone(update.parse_expiry("No public end date"))

    def test_url_filtering(self):
        xml = '''<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
          <url><loc>https://freebie.ie/free-items/ireland/a</loc></url>
          <url><loc>https://freebie.ie/free-competitions/cork/b</loc></url>
          <url><loc>https://freebie.ie/free-events/dublin/c</loc></url>
          <url><loc>https://freebie.ie/discount-codes/ireland/d</loc></url>
        </urlset>'''
        self.assertEqual(len(update.eligible_urls(xml)), 2)

    def test_validate_rejects_duplicates(self):
        offer = {
            "id": "x", "type": "free-item", "title": "x", "summary": "x",
            "listingUrl": "https://freebie.ie/free-items/ireland/x",
            "officialUrl": "https://example.com", "availability": "now", "howToClaim": "go"
        }
        with self.assertRaises(ValueError):
            update.validate_payload({"offers": [offer, dict(offer)]})


if __name__ == "__main__":
    unittest.main()
