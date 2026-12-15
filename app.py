import os, sqlite3, secrets
from datetime import date, datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "development-only-change-before-deploy")
DB = os.environ.get("DATABASE_PATH", "nova_bookings.db")

def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS rooms(id INTEGER PRIMARY KEY, name TEXT NOT NULL, description TEXT, capacity INTEGER NOT NULL, quantity INTEGER NOT NULL, rate REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY, reference TEXT UNIQUE, guest TEXT, email TEXT, phone TEXT, checkin TEXT, checkout TEXT, guests INTEGER, rooms INTEGER, room_id INTEGER, total REAL, status TEXT DEFAULT 'Pending', payment_status TEXT DEFAULT 'Unpaid', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS admins(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password_hash TEXT NOT NULL);
        """)
        if c.execute("SELECT COUNT(*) FROM rooms").fetchone()[0] == 0:
            c.execute("INSERT INTO rooms(name,description,capacity,quantity,rate) VALUES(?,?,?,?,?)",
                      ("Family Room", "Sample listing — replace with your actual room details.", 5, 1, 0))
        username, password = os.environ.get("ADMIN_USERNAME"), os.environ.get("ADMIN_PASSWORD")
        if username and password and not c.execute("SELECT 1 FROM admins WHERE username=?", (username,)).fetchone():
            c.execute("INSERT INTO admins(username,password_hash) VALUES(?,?)", (username, generate_password_hash(password)))

def admin_required(fn):
    @wraps(fn)
    def wrapped(*a, **kw):
        if not session.get("admin"): return redirect(url_for("login"))
        return fn(*a, **kw)
    return wrapped

@app.route("/")
def home():
    with db() as c: rooms = c.execute("SELECT * FROM rooms ORDER BY id").fetchall()
    return render_template("index.html", rooms=rooms)

@app.post("/book")
def book():
    try:
        guest=request.form["guest"].strip(); email=request.form["email"].strip()
        phone=request.form.get("phone","").strip(); ci=date.fromisoformat(request.form["checkin"]); co=date.fromisoformat(request.form["checkout"])
        guests=int(request.form["guests"]); qty=int(request.form["rooms"]); room_id=int(request.form["room_id"])
        if not guest or not email or ci < date.today() or co <= ci or guests < 1 or qty < 1: raise ValueError()
    except (KeyError, ValueError):
        flash("Please check your booking details and dates."); return redirect(url_for("home"))
    with db() as c:
        room=c.execute("SELECT * FROM rooms WHERE id=?", (room_id,)).fetchone()
        if not room or guests > room["capacity"]*qty or qty > room["quantity"]:
            flash("Guest count or room quantity exceeds this room's capacity."); return redirect(url_for("home"))
        overlap=c.execute("""SELECT COALESCE(SUM(rooms),0) n FROM bookings WHERE room_id=? AND status!='Cancelled' AND checkin < ? AND checkout > ?""",(room_id,co.isoformat(),ci.isoformat())).fetchone()["n"]
        if overlap + qty > room["quantity"]:
            flash("Sorry, this room is not available for those dates."); return redirect(url_for("home"))
        nights=(co-ci).days; total=nights*qty*room["rate"]; ref="NOVA-"+secrets.token_hex(4).upper()
        c.execute("""INSERT INTO bookings(reference,guest,email,phone,checkin,checkout,guests,rooms,room_id,total) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                  (ref,guest,email,phone,ci.isoformat(),co.isoformat(),guests,qty,room_id,total))
    return render_template("confirmation.html", reference=ref, total=total)

@app.route("/health")
def health(): return {"status":"ok","app":"NOVA Boracay Resort"}

@app.route("/admin/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        with db() as c: user=c.execute("SELECT * FROM admins WHERE username=?", (request.form.get("username",""),)).fetchone()
        if user and check_password_hash(user["password_hash"], request.form.get("password","")):
            session["admin"]=user["username"]; return redirect(url_for("admin"))
        flash("Invalid login.")
    return render_template("login.html")

@app.get("/admin/logout")
def logout(): session.clear(); return redirect(url_for("home"))

@app.get("/admin")
@admin_required
def admin():
    with db() as c:
        bookings=c.execute("""SELECT b.*,r.name room_name FROM bookings b JOIN rooms r ON r.id=b.room_id ORDER BY b.created_at DESC""").fetchall()
        rooms=c.execute("SELECT * FROM rooms ORDER BY id").fetchall()
    return render_template("admin.html", bookings=bookings, rooms=rooms)

@app.post("/admin/booking/<int:booking_id>")
@admin_required
def update_booking(booking_id):
    status=request.form.get("status")
    payment=request.form.get("payment_status")
    if status not in ("Pending","Confirmed","Cancelled") or payment not in ("Unpaid","Paid","Refunded"): abort(400)
    with db() as c: c.execute("UPDATE bookings SET status=?,payment_status=? WHERE id=?", (status,payment,booking_id))
    flash("Booking updated."); return redirect(url_for("admin"))

@app.post("/admin/room")
@admin_required
def add_room():
    try:
        name=request.form["name"].strip(); cap=int(request.form["capacity"]); qty=int(request.form["quantity"]); rate=float(request.form["rate"]); desc=request.form.get("description","")
        if not name or cap<1 or qty<1 or rate<0: raise ValueError()
    except (KeyError,ValueError):
        flash("Invalid room details."); return redirect(url_for("admin"))
    with db() as c: c.execute("INSERT INTO rooms(name,description,capacity,quantity,rate) VALUES(?,?,?,?,?)",(name,desc,cap,qty,rate))
    flash("Room added."); return redirect(url_for("admin"))

init_db()
if __name__ == "__main__": app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)))
