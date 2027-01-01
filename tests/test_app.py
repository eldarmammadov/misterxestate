import re
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlsplit
from unittest.mock import patch

from app import create_app

class CabinetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.mail = []
        self.app = create_app(dict(TESTING=True, PRODUCTION=False, SECRET_KEY="test-only",
            PUBLIC_BASE_URL="https://example.test", SEND_RESET=lambda *args:self.mail.append(args),
            ADMIN_EMAIL="owner@example.test", ADMIN_PASSWORD="example-test-password",
            DATABASE_URL="sqlite:///" + str(Path(self.temp.name)/"test.db")))
        self.addCleanup(self.app.extensions["callback_engine"].dispose)
        self.client = self.app.test_client()

    def post(self, client, path, fields):
        with client.session_transaction() as state:
            token = state["csrf"]
        return client.post(path,data=dict(fields,csrf=token))

    def register(self, client, email):
        client.get("/account.html?service=apartment")
        response = self.post(client,"/account.html",dict(mode="register",name="Test User",email=email,password="Example-pass-123"))
        self.assertEqual(response.location,"/cabinet")
        page = client.get(response.location)
        self.assertIn(b'value="apartment" selected', page.data)

    def test_account_from_home_after_clean_start(self):
        home = self.client.get("/")
        self.addCleanup(home.close)
        self.assertIn('href="/account.html"', home.text)
        for path in ["/account", "/account/", "/account.html"]:
            page = self.client.get(path)
            self.assertEqual(page.status_code, 200)
            self.assertIn("Qeydiyyat", page.text)
        def submit(path, page, fields):
            csrf = re.search(r'name="csrf" value="([^"]+)"', page.text).group(1)
            return self.client.post(path, data=dict(fields, csrf=csrf), follow_redirects=True)
        email = "member@example.test"
        password = "Pass-for-testing"
        cabinet = submit("/account.html", page, dict(mode="register", name="Test Member", email=email, password=password))
        self.assertEqual(cabinet.request.path, "/cabinet")
        self.assertIn("Yeni sifariş", cabinet.text)
        login = submit("/account/logout", cabinet, {})
        self.assertEqual(login.request.path, "/account.html")
        self.assertEqual(self.client.get("/cabinet").location, "/account.html")
        invalid = submit("/account.html", login, dict(email=email, password="incorrect"))
        self.assertIn("E-poçt ünvanını və parolu yoxlayın.", invalid.text)
        cabinet = submit("/account.html", invalid, dict(email=email.upper(), password=password))
        self.assertEqual(cabinet.request.path, "/cabinet")
        self.assertIn("Test Member", cabinet.text)
        login = submit("/account/logout", cabinet, {})
        self.assertIn("Daxil ol", login.text)

    def test_order_history_and_permissions(self):
        self.register(self.client,"one@example.test")
        form = dict(service="apartment",phone="0501234567",email="contact@example.test",name="Leyla Test",
                    address="Test küçəsi 31",area="81.50",rooms="3")
        self.assertEqual(self.post(self.client,"/cabinet",dict(form, rooms="0")).status_code,422)
        res = self.post(self.client,"/cabinet",form)
        self.assertEqual(res.status_code,302)
        self.assertIn("/cabinet?created=", res.location)
        cabinet = self.client.get(res.location.split("#")[0])
        self.assertIn("Sifariş uğurla qeydə alındı.", cabinet.text)
        url = "/cabinet/orders/" + res.location.split("created=")[1].split("#")[0]
        for text in ("Test küçəsi 31","Leyla Test","contact@example.test","+994501234567","81.50","Otaq sayı","Qiymət razılaşdırılır"):
            self.assertIn(text,self.client.get(url).text)
        other = self.app.test_client()
        self.register(other,"two@example.test")
        self.assertEqual(other.get(url).status_code,404)
        self.assertNotIn("Leyla Test",other.get("/cabinet").text)
        self.assertEqual(self.post(other,"/staff/orders/1",dict(status="Tamamlanıb",note="X")).status_code,403)
        self.assertEqual(self.app.test_client().get(url).status_code,302)
        admin = self.app.test_client()
        admin.get("/callback-requests/login")
        self.post(admin,"/callback-requests/login",dict(email="owner@example.test",password="example-test-password"))
        self.assertIn("Leyla Test",admin.get("/staff/orders").text)
        for status,note,amount in [("İcra olunur","Təmizlik təşkil edildi.","180.50"),("Tamamlanıb","Açar təhvil verildi.","")]:
            self.assertEqual(self.post(admin,"/staff/orders/1",dict(status=status,note=note,amount=amount)).status_code,302)
        page = self.client.get(url).text
        for text in ("180.50 AZN","Tamamlanıb","Təmizlik təşkil edildi.","Açar təhvil verildi."):
            self.assertIn(text,page)
        self.assertIn("180.50 AZN",self.client.get("/cabinet").text)
        self.assertEqual(self.client.post("/cabinet",data=form).status_code,403)

    def test_password_and_subscription(self):
        self.register(self.client,"one@example.test")
        self.post(self.client,"/account/subscription",dict(subscribed="on"))
        self.assertRegex(self.client.get("/cabinet").text,r'name="subscribed" type="checkbox" checked')
        browser = self.app.test_client()
        browser.get("/account/recover")
        self.post(browser,"/account/recover",dict(email="one@example.test"))
        path = urlsplit(self.mail[0][1]).path
        self.assertEqual(browser.get(path).status_code,200)
        self.assertEqual(self.post(browser,path,dict(password="New-Example-123")).status_code,302)
        self.assertEqual(self.client.get("/cabinet").status_code,302)
        self.assertEqual(browser.get(path).status_code,400)
        browser.get("/account.html")
        self.assertEqual(self.post(browser,"/account.html",dict(email="one@example.test",password="New-Example-123")).location,"/cabinet")

    def test_public_pages_and_callback(self):
        root = Path(__file__).resolve().parents[1]/"site"
        self.assertEqual(len(list((root/"services").glob("*.html"))),9)
        for file in root.rglob("*"):
            if file.is_file():
                with self.client.get("/"+file.relative_to(root).as_posix()) as response:
                    self.assertEqual(response.status_code,200,str(file))
        data=dict(phone="0501234567",service="apartment",area=71,work="Pəncərələr")
        with patch("app.notify_telegram") as notify:
            for _ in range(2):
                self.assertEqual(self.client.post("/api/callback-requests",json=data).status_code,201)
            notify.assert_called_once()
        self.assertEqual(self.client.post("/api/callback-requests",json=dict(data,area=-1)).status_code,422)
        self.client.get("/callback-requests/login")
        self.post(self.client,"/callback-requests/login",dict(email="owner@example.test",password="example-test-password"))
        inbox=self.client.get("/callback-requests").text
        self.assertIn("71 m² · Pəncərələr",inbox)
        self.assertEqual(inbox.count("Pəncərələr"),1)

if __name__ == "__main__":
    unittest.main()
