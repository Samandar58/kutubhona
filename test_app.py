import os, tempfile, unittest
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
import app as A

class LibraryTests(unittest.TestCase):
    def setUp(self):
        A.init_db()
        self.c = A.app.test_client()

    def test_health(self):
        self.assertEqual(self.c.get("/health").get_json()["status"], "ok")

    def test_books_search(self):
        self.assertIn("Python asoslari", self.c.get("/books?q=Python").get_data(as_text=True))

    def test_add_book(self):
        self.c.post("/books/add", data={"title": "Test kitob", "author": "Muallif", "copies": 2})
        self.assertIn("Test kitob", self.c.get("/books").get_data(as_text=True))

if __name__ == "__main__":
    unittest.main()
