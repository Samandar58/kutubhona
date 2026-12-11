import os, sqlite3, requests
from datetime import date, timedelta
from flask import Flask, g, render_template, request, redirect, url_for, flash, jsonify

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-key")
DB_PATH = os.environ.get("DB_PATH", "library.db")
REMINDER_URL = os.environ.get("REMINDER_URL", "")  # bo'sh bo'lsa - monolit ichki hisoblash

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d: d.close()

SCHEMA = """
CREATE TABLE IF NOT EXISTS books(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, author TEXT NOT NULL, isbn TEXT, copies INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS readers(id INTEGER PRIMARY KEY AUTOINCREMENT, full_name TEXT NOT NULL, phone TEXT, email TEXT);
CREATE TABLE IF NOT EXISTS loans(id INTEGER PRIMARY KEY AUTOINCREMENT, book_id INTEGER REFERENCES books(id), reader_id INTEGER REFERENCES readers(id), issued DATE, due DATE, returned DATE);
"""

def init_db():
    c = sqlite3.connect(DB_PATH); c.executescript(SCHEMA)
    if c.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 0:
        c.executemany("INSERT INTO books(title,author,isbn,copies) VALUES(?,?,?,?)", [
            ("O'tkan kunlar","Abdulla Qodiriy","978-9943-01",3),
            ("Mehrobdan chayon","Abdulla Qodiriy","978-9943-02",2),
            ("Sariq devni minib","Xudoyberdi To'xtaboyev","978-9943-03",4),
            ("Python asoslari","Mark Lutz","978-1-4493",2)])
        c.executemany("INSERT INTO readers(full_name,phone,email) VALUES(?,?,?)", [
            ("Aliyev Jasur","+998901112233","jasur@mail.uz"),
            ("Karimova Dilnoza","+998935556677","dilnoza@mail.uz"),
            ("Rahimov Bekzod","+998977778899","bekzod@mail.uz")])
        t = date.today()
        c.executemany("INSERT INTO loans(book_id,reader_id,issued,due,returned) VALUES(?,?,?,?,?)", [
            (1,1,(t-timedelta(days=20)).isoformat(),(t-timedelta(days=6)).isoformat(),None),
            (3,2,(t-timedelta(days=10)).isoformat(),(t+timedelta(days=4)).isoformat(),None),
            (4,3,(t-timedelta(days=12)).isoformat(),(t+timedelta(days=2)).isoformat(),None),
            (2,1,(t-timedelta(days=30)).isoformat(),(t-timedelta(days=16)).isoformat(),(t-timedelta(days=15)).isoformat())])
        c.commit()
    c.close()

@app.route("/")
def index():
    s = {"books": db().execute("SELECT COUNT(*) FROM books").fetchone()[0],
         "readers": db().execute("SELECT COUNT(*) FROM readers").fetchone()[0],
         "active": db().execute("SELECT COUNT(*) FROM loans WHERE returned IS NULL").fetchone()[0]}
    return render_template("index.html", s=s)

@app.route("/books")
def books():
    q = request.args.get("q", "")
    rows = db().execute("SELECT * FROM books WHERE title LIKE ? OR author LIKE ? ORDER BY id", (f"%{q}%", f"%{q}%")).fetchall()
    return render_template("books.html", rows=rows, q=q)

@app.route("/books/add", methods=["POST"])
def book_add():
    f = request.form
    if not f.get("title") or not f.get("author"):
        flash("Nomi va muallif majburiy!"); return redirect(url_for("books"))
    db().execute("INSERT INTO books(title,author,isbn,copies) VALUES(?,?,?,?)", (f["title"], f["author"], f.get("isbn"), int(f.get("copies") or 1)))
    db().commit(); flash("Kitob qo'shildi"); return redirect(url_for("books"))

@app.route("/books/<int:i>/delete", methods=["POST"])
def book_delete(i):
    db().execute("DELETE FROM books WHERE id=?", (i,)); db().commit(); return redirect(url_for("books"))

@app.route("/readers")
def readers():
    return render_template("readers.html", rows=db().execute("SELECT * FROM readers").fetchall())

@app.route("/readers/add", methods=["POST"])
def reader_add():
    f = request.form
    db().execute("INSERT INTO readers(full_name,phone,email) VALUES(?,?,?)", (f["full_name"], f.get("phone"), f.get("email")))
    db().commit(); return redirect(url_for("readers"))

@app.route("/loans")
def loans():
    rows = db().execute("""SELECT l.*, b.title, r.full_name FROM loans l
        JOIN books b ON b.id=l.book_id JOIN readers r ON r.id=l.reader_id ORDER BY l.id""").fetchall()
    return render_template("loans.html", rows=rows, books=db().execute("SELECT * FROM books").fetchall(),
                           readers=db().execute("SELECT * FROM readers").fetchall(), today=date.today().isoformat())

@app.route("/loans/issue", methods=["POST"])
def loan_issue():
    f = request.form; t = date.today()
    db().execute("INSERT INTO loans(book_id,reader_id,issued,due) VALUES(?,?,?,?)", (f["book_id"], f["reader_id"], t.isoformat(), (t + timedelta(days=14)).isoformat()))
    db().commit(); return redirect(url_for("loans"))

@app.route("/loans/<int:i>/return", methods=["POST"])
def loan_return(i):
    db().execute("UPDATE loans SET returned=? WHERE id=?", (date.today().isoformat(), i)); db().commit(); return redirect(url_for("loans"))

def local_reminders():
    t = date.today()
    out = []
    for r in db().execute("""SELECT l.id, b.title, rd.full_name, rd.email, l.due FROM loans l
        JOIN books b ON b.id=l.book_id JOIN readers rd ON rd.id=l.reader_id WHERE l.returned IS NULL""").fetchall():
        days = (date.fromisoformat(r["due"]) - t).days
        out.append({"loan_id": r["id"], "reader": r["full_name"], "email": r["email"], "book": r["title"], "due": r["due"], "days_left": days})
    return out

@app.route("/reminders")
def reminders():
    items = local_reminders()
    source = "monolit (ichki)"
    if REMINDER_URL:   # 3-topshiriq: mikroservisga REST murojaat
        try:
            items = requests.post(REMINDER_URL + "/api/remind", json={"loans": items}, timeout=3).json()["reminders"]
            source = "mikroservis (REST API)"
        except Exception:
            source = "xato: mikroservis topilmadi"
    return render_template("reminders.html", rows=items, source=source)

@app.route("/health")
def health():
    return jsonify(status="ok")

if __name__ == "__main__":
    init_db(); app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
