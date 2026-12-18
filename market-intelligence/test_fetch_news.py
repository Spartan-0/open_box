import unittest
from datetime import datetime, timezone
from fetch_news import normalize, TICKER
class TestNews(unittest.TestCase):
    def test_normalize(self):
        t=datetime(2026,12,18,tzinfo=timezone.utc)
        n={"content":{"title":"Example headline","pubDate":"2026-12-17T21:00:00Z","canonicalUrl":{"url":"https://example.com/a"},"provider":{"displayName":"Example"}}}
        future={"content":{**n["content"],"pubDate":"2026-12-19T00:00:00Z"}}
        self.assertEqual(len(normalize([n,n,future],t)),1)
    def test_invalid(self):
        t=datetime(2026,12,18,tzinfo=timezone.utc)
        self.assertEqual(normalize([None,{"title":"test","link":"javascript:test","providerPublishTime":0}],t),[])
        self.assertIsNone(TICKER.fullmatch("https://example.com"))
if __name__=="__main__": unittest.main()

class TestEventContext(unittest.TestCase):
    def test_event_tags_not_raw_headline(self):
        from fetch_news import event_context
        s={"status":"available","collected_at":"2026-12-18T00:00:00Z","provider":"example",
           "articles":[{"headline":"Company signs a new contract","published_at":"2026-12-17T00:00:00Z","url":"https://example.com","publisher":"Example"}]}
        e=event_context(s)["events"][0]
        self.assertIn("contract or partnership",e["tags"])
        self.assertNotIn("headline",e)
