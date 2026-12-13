from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
import unittest

SITE=Path(__file__).resolve().parents[1]/"site"
class Page(HTMLParser):
    def __init__(self):
        super().__init__(); self.references=[]; self.ids=set(); self.has_h1=False
    def handle_starttag(self, tag, attrs):
        attrs=dict(attrs)
        if tag=="h1": self.has_h1=True
        if attrs.get("id"): self.ids.add(attrs["id"])
        for key in ("href","src"):
            if attrs.get(key): self.references.append((tag,attrs[key]))

class NavigationTests(unittest.TestCase):
    def test_all_public_pages_and_local_assets(self):
        pages={}
        for file in SITE.rglob("*.html"):
            page=Page();page.feed(file.read_text())
            name="/"+file.relative_to(SITE).as_posix()
            pages[name]=page
            self.assertTrue(page.has_h1,name)
        self.assertEqual(len(pages),11)
        for name,page in pages.items():
            for tag,dest in page.references:
                u=urlsplit(dest)
                if u.scheme or u.netloc:continue
                path=u.path
                if not path:
                    if u.fragment and tag not in ("use",):
                        self.assertIn(u.fragment,page.ids,(name,dest))
                    continue
                if path=="/":path="/index.html"
                self.assertTrue((SITE/path.lstrip("/")).is_file(),(name,dest))
                if u.fragment and path in pages:
                    self.assertIn(u.fragment,pages[path].ids,(name,dest))

if __name__=="__main__": unittest.main()
