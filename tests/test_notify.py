import unittest

import notify


class NotificationTests(unittest.TestCase):
    def test_new_offers_returns_only_added_ids(self):
        previous = {"offers": [{"id": "existing"}, {"id": "expired"}]}
        current = {
            "offers": [
                {"id": "existing", "title": "Existing offer"},
                {"id": "new", "title": "New offer"},
            ]
        }

        self.assertEqual([offer["id"] for offer in notify.new_offers(previous, current)], ["new"])

    def test_build_message_includes_offer_details_and_dashboard(self):
        offers = [
            {
                "id": "gift",
                "type": "free-item",
                "title": "Tea & <biscuits>",
                "officialUrl": "https://example.com/free?x=1&y=2",
                "expires": "2026-12-31",
            }
        ]

        message = notify.build_message(offers)

        self.assertIn("New Ireland freebie", message)
        self.assertIn("Tea &amp; &lt;biscuits&gt;", message)
        self.assertIn("https://example.com/free?x=1&amp;y=2", message)
        self.assertIn("Closes 31 Dec 2026", message)
        self.assertIn("fairyfox5700.github.io/ireland-freebies-tracker", message)

    def test_build_message_labels_competitions_as_prize_draws(self):
        message = notify.build_message(
            [{
                "id": "draw",
                "type": "competition",
                "title": "Win a hamper",
                "officialUrl": "https://example.com/draw",
                "expires": None,
            }]
        )

        self.assertIn("Prize draw", message)
        self.assertIn("No listed closing date", message)


if __name__ == "__main__":
    unittest.main()
