import os
import re
import secrets
import time
import csv
import io
import zipfile
from datetime import date, datetime
from zoneinfo import ZoneInfo
from functools import wraps

import psycopg
from psycopg.rows import dict_row
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort, Response
from werkzeug.security import generate_password_hash, check_password_hash

DATABASE_URL = os.environ.get("DATABASE_URL")
SECRET_KEY = os.environ.get("SECRET_KEY")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL must be configured for persistent PostgreSQL storage.")
if not SECRET_KEY or SECRET_KEY == "development-only-change-before-deploy":
    raise RuntimeError("A strong SECRET_KEY must be configured.")

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=3600,
    MAX_CONTENT_LENGTH=64 * 1024,
)

def db():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=10)

def init_db():
    with db() as c:
        c.execute("""
        CREATE TABLE IF NOT EXISTS rooms(
            id BIGSERIAL PRIMARY KEY, name TEXT NOT NULL, description TEXT,
            capacity INTEGER NOT NULL CHECK(capacity > 0),
            quantity INTEGER NOT NULL CHECK(quantity > 0),
            rate NUMERIC(12,2) NOT NULL CHECK(rate >= 0)
        );
        CREATE TABLE IF NOT EXISTS bookings(
            id BIGSERIAL PRIMARY KEY, reference TEXT UNIQUE NOT NULL,
            guest TEXT NOT NULL, email TEXT NOT NULL, phone TEXT,
            checkin DATE NOT NULL, checkout DATE NOT NULL CHECK(checkout > checkin),
            guests INTEGER NOT NULL CHECK(guests > 0), rooms INTEGER NOT NULL CHECK(rooms > 0),
            room_id BIGINT NOT NULL REFERENCES rooms(id), total NUMERIC(12,2) NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            payment_status TEXT NOT NULL DEFAULT 'Unpaid',
            created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS bookings_room_dates_idx ON bookings(room_id, checkin, checkout);
        ALTER TABLE bookings ADD COLUMN IF NOT EXISTS reservation_fee NUMERIC(12,2) NOT NULL DEFAULT 0;
        ALTER TABLE bookings ADD COLUMN IF NOT EXISTS payment_method TEXT NOT NULL DEFAULT 'GCash';
        ALTER TABLE rooms ADD COLUMN IF NOT EXISTS bed_details TEXT NOT NULL DEFAULT '';
        ALTER TABLE rooms ADD COLUMN IF NOT EXISTS amenities TEXT NOT NULL DEFAULT '';
        ALTER TABLE rooms ADD COLUMN IF NOT EXISTS image_url TEXT NOT NULL DEFAULT '';
        ALTER TABLE rooms ADD COLUMN IF NOT EXISTS service_fee NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK(service_fee >= 0);
        ALTER TABLE bookings ADD COLUMN IF NOT EXISTS service_fee NUMERIC(12,2) NOT NULL DEFAULT 0;
        ALTER TABLE bookings ADD COLUMN IF NOT EXISTS payment_reference TEXT NOT NULL DEFAULT '';

        CREATE TABLE IF NOT EXISTS admins(
            id BIGSERIAL PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS guest_requests(
            id BIGSERIAL PRIMARY KEY,
            reference TEXT UNIQUE NOT NULL,
            guest_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT,
            category TEXT NOT NULL,
            preferred_date TEXT,
            message TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'New' CHECK(status IN ('New','In Progress','Replied','Resolved')),
            auto_reply TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS guest_requests_created_idx ON guest_requests(created_at DESC);
        CREATE TABLE IF NOT EXISTS site_content(
            content_key TEXT PRIMARY KEY,
            content_value TEXT NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        """)
        if c.execute("SELECT COUNT(*) AS n FROM rooms").fetchone()["n"] == 0:
            c.execute(
                "INSERT INTO rooms(name,description,capacity,quantity,rate) VALUES(%s,%s,%s,%s,%s)",
                ("Family Room", "Sample listing — replace with your actual room details.", 5, 1, 0),
            )
        # Owner-confirmed inventory: replace only the untouched sample listing
        # and only when no booking references it.
        sample = c.execute(
            """SELECT id FROM rooms
               WHERE description LIKE 'Sample listing%'
               ORDER BY id LIMIT 1"""
        ).fetchone()
        if sample and c.execute(
            "SELECT COUNT(*) AS n FROM bookings WHERE room_id=%s", (sample["id"],)
        ).fetchone()["n"] == 0:
            c.execute(
                """UPDATE rooms SET name=%s, description=%s, capacity=12,
                   quantity=10, rate=0 WHERE id=%s""",
                (
                    "Family Room",
                    "A welcoming choice for family holidays and group getaways, with room for up to 12 guests. Contact NOVA to confirm the exact bed setup, amenities and final quotation.",
                    sample["id"],
                ),
            )
            c.execute(
                """INSERT INTO rooms(name,description,capacity,quantity,rate)
                   SELECT %s,%s,2,6,0
                   WHERE NOT EXISTS (SELECT 1 FROM rooms WHERE name=%s)""",
                (
                    "Couple Room",
                    "A relaxing option for two, ideal for couples enjoying a peaceful Boracay escape. Contact NOVA to confirm the exact bed setup, amenities and final quotation.",
                    "Couple Room",
                ),
            )
        default_content = {
            "hero_eyebrow": "YOUR ISLAND ESCAPE · BORACAY, AKLAN",
            "hero_title": "Find your island state of mind.",
            "hero_copy": "A tropical escape begins with the right stay. Discover Boracay’s beaches, blue waters, and unforgettable island moments.",
            "intro_title": "Slow down. Sea more.",
            "intro_copy": "Let the island set the pace. From powder-soft shores to calm coves and ocean adventures, Boracay is a destination worth exploring.",
            "promo_title": "Christmas & New Year by the sea.",
            "promo_copy": "Make the holidays memorable with a Boracay island escape. Send your preferred stay dates and guest count to request NOVA's seasonal room options and a written quotation.",
            "announcement": "",
            "footer_tagline": "Find your island state of mind.",
            "payment_instructions": "",
            "payment_method": "",
            "payment_account_name": "",
            "payment_account_number": ""
        }
        for key, value in default_content.items():
            c.execute(
                "INSERT INTO site_content(content_key,content_value) VALUES(%s,%s) ON CONFLICT(content_key) DO NOTHING",
                (key, value),
            )
        # Payment is handled directly by the booking agent. Clear legacy wallet
        # settings so old account details cannot be repopulated or displayed.
        c.execute(
            """UPDATE site_content
               SET content_value='', updated_at=CURRENT_TIMESTAMP
               WHERE content_key IN ('payment_instructions','payment_method','payment_account_name','payment_account_number')"""
        )
        username = os.environ.get("ADMIN_USERNAME", "novaowner").strip()
        password = os.environ.get("ADMIN_PASSWORD", "")
        if username and password:
            c.execute(
                """INSERT INTO admins(username,password_hash) VALUES(%s,%s)
                   ON CONFLICT(username) DO UPDATE SET password_hash=EXCLUDED.password_hash""",
                (username, generate_password_hash(password)),
            )

@app.before_request
def csrf_setup():
    session.setdefault("_csrf_token", secrets.token_urlsafe(32))

@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cache-Control"] = "no-store" if request.path.startswith("/admin") else "public, max-age=0, must-revalidate"
    return response
def csrf_protect():
    token = request.form.get("_csrf_token", "")
    if not token or not secrets.compare_digest(token, session.get("_csrf_token", "")):
        abort(400, description="Invalid or expired form token. Please reload and try again.")

@app.route("/")
def home():
    with db() as c:
        rooms = c.execute("SELECT * FROM rooms ORDER BY id").fetchall()
        content_rows = c.execute("SELECT content_key,content_value FROM site_content").fetchall()
    content = {row["content_key"]: row["content_value"] for row in content_rows}
    return render_template("index.html", rooms=rooms, content=content)


SECTION_PAGES = {
    "stay": {"title":"Stay","kicker":"YOUR PLACE IN PARADISE","description":"Explore room options at NOVA Boracay Resort. Room availability, final rates and inclusions are confirmed directly by NOVA."},
    "explore": {"title":"Explore Boracay","kicker":"THE ISLAND AWAITS","description":"Discover beaches, coastal scenery and island tours. Confirm tour operators, schedules, prices and safety details before making arrangements."},
    "experience": {"title":"Island Experiences","kicker":"MAKE MEMORIES","description":"Plan meaningful island moments—from beach days to ocean adventures and sunset views."},
    "spa": {"title":"Spa & Massage","kicker":"RELAX & RECHARGE","description":"Take a pause during your island escape. Contact NOVA to ask about available spa and massage services, prices and schedules."},
    "promos": {"title":"Christmas & Stay Promos","kicker":"SEASONAL CELEBRATIONS","description":"Enjoy seasonal inspiration and recommended stay offers. All rates, availability and campaign mechanics are subject to official confirmation."},
    "guest-guide": {"title":"Guest Guide","kicker":"PLAN WITH CONFIDENCE","description":"Helpful steps for choosing a room, sending your dates and understanding NOVA's reservation and payment process."},
    "contact-booking": {"title":"Contact & Booking","kicker":"WE'RE HERE TO HELP","description":"Send your reservation request or contact NOVA about room availability, rates, spa services and your stay in Katipunan, Buruanga, Aklan."},
}

@app.get("/section/<slug>")
def section(slug):
    page = SECTION_PAGES.get(slug)
    if not page:
        abort(404)
    rooms = []
    if slug in ("stay", "contact-booking"):
        with db() as c:
            rooms = c.execute("SELECT * FROM rooms ORDER BY id").fetchall()
    return render_template("section.html", page=page, slug=slug, rooms=rooms,
                           now_date=datetime.now(ZoneInfo("Asia/Manila")).date().isoformat())


@app.get("/search")
def search_rooms():
    try:
        ci = date.fromisoformat(request.args.get("checkin", ""))
        co = date.fromisoformat(request.args.get("checkout", ""))
        guests = int(request.args.get("guests", "2"))
        qty = int(request.args.get("rooms", "1"))
        if ci < datetime.now(ZoneInfo("Asia/Manila")).date() or co <= ci or not 1 <= guests <= 30 or not 1 <= qty <= 10:
            raise ValueError()
    except (TypeError, ValueError):
        flash("Please choose valid stay dates and guest numbers.")
        return redirect(url_for("home") + "#search-stay")

    with db() as c:
        candidates = c.execute("""
            SELECT r.*,
              GREATEST(r.quantity - COALESCE((
                SELECT SUM(b.rooms) FROM bookings b
                WHERE b.room_id=r.id
                  AND (b.status='Confirmed' OR (b.status='Pending' AND b.created_at > CURRENT_TIMESTAMP - INTERVAL '24 hours'))
                  AND b.checkin < %s AND b.checkout > %s
              ),0),0) AS available_rooms
            FROM rooms r
            WHERE r.rate > 0
              AND COALESCE(r.description,'') NOT LIKE 'Sample listing%%'
              AND r.capacity >= 1
            ORDER BY r.rate ASC
        """, (co, ci)).fetchall()
    matches = [r for r in candidates if int(r["available_rooms"]) >= qty and int(r["capacity"]) * qty >= guests]
    return render_template("search_results.html", rooms=matches, checkin=ci.isoformat(),
                           checkout=co.isoformat(), guests=guests, qty=qty,
                           nights=(co-ci).days, requested=qty)

@app.post("/book")
def book():
    csrf_protect()
    try:
        guest = request.form["guest"].strip()
        email = request.form["email"].strip()
        phone = request.form.get("phone", "").strip()
        ci = date.fromisoformat(request.form["checkin"])
        co = date.fromisoformat(request.form["checkout"])
        guests = int(request.form["guests"])
        qty = int(request.form["rooms"])
        room_id = int(request.form["room_id"])
        if not guest or len(guest) > 120 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 254 or len(phone) > 40:
            raise ValueError()
        if ci < datetime.now(ZoneInfo("Asia/Manila")).date() or co <= ci or guests < 1 or guests > 30 or qty < 1 or qty > 10:
            raise ValueError()
    except (KeyError, ValueError):
        flash("Please check your booking details and dates.")
        return redirect(url_for("home"))

    with db() as c:
        room = c.execute("SELECT * FROM rooms WHERE id=%s FOR UPDATE", (room_id,)).fetchone()
        if (
            not room
            or room["rate"] <= 0
            or (room["description"] or "").startswith("Sample listing")
        ):
            flash("This room is not yet available for online booking. Please contact NOVA for a confirmed room and written quotation.")
            return redirect(url_for("home"))
        if guests > room["capacity"] * qty or qty > room["quantity"]:
            flash("Guest count or room quantity exceeds this room's capacity.")
            return redirect(url_for("home"))
        overlap = c.execute(
            """SELECT COALESCE(SUM(rooms),0) AS n FROM bookings
               WHERE room_id=%s AND (status='Confirmed' OR (status='Pending' AND created_at > CURRENT_TIMESTAMP - INTERVAL '24 hours')) AND checkin < %s AND checkout > %s""",
            (room_id, co, ci),
        ).fetchone()["n"]
        if overlap + qty > room["quantity"]:
            flash("Sorry, this room is not available for those dates.")
            return redirect(url_for("home"))
        nights = (co - ci).days
        room_subtotal = nights * qty * room["rate"]
        service_fee_total = qty * room["service_fee"]
        total = room_subtotal + service_fee_total
        deposit_estimate = 0
        ref = "NOVA-" + secrets.token_hex(4).upper()
        c.execute(
            """INSERT INTO bookings(reference,guest,email,phone,checkin,checkout,guests,rooms,room_id,total,reservation_fee,service_fee)
               VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (ref, guest, email, phone, ci, co, guests, qty, room_id, total, deposit_estimate, service_fee_total),
        )
    return render_template("confirmation.html", reference=ref, total=total, deposit_estimate=deposit_estimate, room_subtotal=room_subtotal, service_fee_total=service_fee_total, nights=nights, qty=qty)


@app.route("/booking-status", methods=["GET", "POST"])
def booking_status():
    booking = None
    error = None
    if request.method == "POST":
        csrf_protect()
        reference = request.form.get("reference", "").strip().upper()
        email = request.form.get("email", "").strip().lower()
        if not re.fullmatch(r"NOVA-[A-F0-9]{8}", reference) or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            error = "Please enter the booking reference and the email used for the reservation."
        else:
            with db() as c:
                booking = c.execute("""
                    SELECT b.reference,b.guest,b.email,b.checkin,b.checkout,b.guests,b.rooms,
                           b.total,b.service_fee,b.status,b.payment_status,b.created_at,r.name AS room_name,
                           b.reservation_fee AS deposit_due
                    FROM bookings b JOIN rooms r ON r.id=b.room_id
                    WHERE UPPER(b.reference)= %s AND LOWER(b.email)= %s
                """, (reference, email)).fetchone()
            if not booking:
                error = "We couldn't find a booking with those details. Please check the reference and email."
    return render_template("booking_status.html", booking=booking, error=error)

@app.get("/favicon.ico")
def favicon():
    """Serve a lightweight NOVA brand mark for browsers requesting /favicon.ico."""
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
      <rect width="100" height="100" rx="20" fill="#103f3b"/>
      <text x="50" y="68" text-anchor="middle" font-family="Georgia,serif" font-size="62" fill="#d9bd8e">N</text>
    </svg>"""
    response = Response(svg, mimetype="image/svg+xml")
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response

@app.get("/robots.txt")
def robots_txt():
    body = "User-agent: *\nAllow: /\nDisallow: /admin\nDisallow: /owner-access/\nSitemap: https://nova-boracay-resort.onrender.com/sitemap.xml\n"
    return Response(body, mimetype="text/plain")

@app.get("/sitemap.xml")
def sitemap_xml():
    urls = [
        "https://nova-boracay-resort.onrender.com/",
        "https://nova-boracay-resort.onrender.com/section/stay",
        "https://nova-boracay-resort.onrender.com/section/explore",
        "https://nova-boracay-resort.onrender.com/section/experience",
        "https://nova-boracay-resort.onrender.com/section/spa",
        "https://nova-boracay-resort.onrender.com/section/promos",
        "https://nova-boracay-resort.onrender.com/section/guest-guide",
        "https://nova-boracay-resort.onrender.com/section/contact-booking",
    ]
    entries = "".join(f"<url><loc>{u}</loc></url>" for u in urls)
    xml = '<?xml version="1.0" encoding="UTF-8"?>' + '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + entries + '</urlset>'
    return Response(xml, mimetype="application/xml")

@app.get("/health")
def health():
    try:
        with db() as c:
            c.execute("SELECT 1")
        return {"status": "ok", "app": "NOVA Boracay Resort", "database": "connected"}, 200
    except Exception:
        app.logger.exception("Database health check failed")
        return {"status": "error", "database": "unavailable"}, 503

def admin_required(fn):
    @wraps(fn)
    def wrapped(*a, **kw):
        if not session.get("admin_id"):
            return redirect(url_for("login"), code=303)
        return fn(*a, **kw)
    return wrapped


REQUEST_AUTO_REPLIES = {
    "Reservation": "Hello! Thank you for choosing NOVA Boracay Resort. We received your reservation inquiry. To help us check your request, please provide: (1) check-in and check-out dates, (2) number of adults and children, (3) preferred room type and number of rooms, and (4) a contact number or email. Our team will check availability and send a written quotation. Your request is not yet a confirmed booking. Please wait for NOVA's confirmation of the final amount and official payment instructions before sending any payment.",
    "Room availability": "Hello! Thank you for your interest in NOVA Boracay Resort. Please send your preferred check-in/check-out dates, number of guests, and preferred room type. We will review availability and reply with the room options and written quotation. Availability and rates are confirmed by our team only.",
    "Cancellation / refund": "Hello! We received your cancellation/refund inquiry. Please reply with your NOVA booking reference, guest name, and the specific request. Our team will review the reservation and the applicable owner-approved cancellation/refund terms, then respond. Any refund or cancellation is subject to review and written confirmation; this message is not an approval.",
    "Date change": "Hello! We received your date-change request. Please provide your booking reference and your requested new check-in/check-out dates. Our team will check availability and any applicable approved terms. A date change is not final until NOVA confirms it in writing.",
    "Spa / massage": "Hello! Thank you for asking about NOVA spa/massage services. Please share your preferred date, time and number of guests. Our team will confirm whether the service is currently available and provide the verified schedule and rates. Please wait for confirmation before making arrangements or payment.",
    "Other": "Hello! Thank you for contacting NOVA Boracay Resort. We received your message. Please share your booking reference (if applicable), preferred dates, number of guests, and the details of your question. Our team will review your request and reply with the correct information. We will not assume availability, rates or policy details until verified."
}

@app.route("/request", methods=["POST"])
def submit_guest_request():
    csrf_protect()
    try:
        name = request.form.get("guest_name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip()
        category = request.form.get("category", "Other")
        preferred_date = request.form.get("preferred_date", "").strip()
        checkin_text = request.form.get("checkin", "").strip()
        checkout_text = request.form.get("checkout", "").strip()
        guest_count_text = request.form.get("guest_count", "2").strip()
        room_preference = request.form.get("room_preference", "Any suitable room").strip()
        message = request.form.get("message", "").strip()
        if checkin_text or checkout_text:
            checkin_date = date.fromisoformat(checkin_text)
            checkout_date = date.fromisoformat(checkout_text)
            if checkin_date < datetime.now(ZoneInfo("Asia/Manila")).date() or checkout_date <= checkin_date:
                raise ValueError()
            date_summary = f"{checkin_date.isoformat()} to {checkout_date.isoformat()}"
            preferred_date = (date_summary + (" · " + preferred_date if preferred_date else ""))[:180]
        guest_count = int(guest_count_text)
        if not 1 <= guest_count <= 30 or not room_preference or len(room_preference) > 100:
            raise ValueError()
        message = f"Guests: {guest_count}\nRoom preference: {room_preference}\n\n{message}".strip()
        if (not name or len(name) > 100 or not re.fullmatch(r"[+0-9() .-]{7,25}", phone)
            or (email and (len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email)))
            or category not in REQUEST_AUTO_REPLIES or len(preferred_date) > 180
            or not message or len(message) > 2000):
            raise ValueError()
        phone_digits = re.sub(r"\D", "", phone)
        if phone_digits.startswith("0") and len(phone_digits) == 11:
            phone_digits = "63" + phone_digits[1:]
        if not 8 <= len(phone_digits) <= 15:
            raise ValueError()
        phone = phone_digits
    except ValueError:
        flash("Pakisuri ang iyong pangalan, contact number at mensahe.")
        return redirect(url_for("section", slug="contact-booking"))
    reference = "NVR-" + secrets.token_hex(4).upper()
    auto_reply = REQUEST_AUTO_REPLIES[category]
    with db() as c:
        c.execute(
            """INSERT INTO guest_requests(reference,guest_name,phone,email,category,preferred_date,message,auto_reply)
               VALUES(%s,%s,%s,%s,%s,%s,%s,%s)""",
            (reference, name, phone, email or None, category, preferred_date or None, message, auto_reply),
        )
    return render_template("request_received.html", reference=reference, guest_name=name, auto_reply=auto_reply)

@app.get("/admin/requests")
@admin_required
def admin_requests():
    status = request.args.get("status", "All")
    if status not in ("All", "New", "In Progress", "Replied", "Resolved"):
        status = "All"
    with db() as c:
        if status == "All":
            requests_list = c.execute("SELECT * FROM guest_requests ORDER BY created_at DESC LIMIT 300").fetchall()
        else:
            requests_list = c.execute("SELECT * FROM guest_requests WHERE status=%s ORDER BY created_at DESC LIMIT 300", (status,)).fetchall()
        counts = c.execute("SELECT status,COUNT(*) AS total FROM guest_requests GROUP BY status").fetchall()
    return render_template("admin_requests.html", requests=requests_list, selected_status=status, counts={r["status"]:r["total"] for r in counts}, templates=REQUEST_AUTO_REPLIES)

@app.post("/admin/request/<int:request_id>")
@admin_required
def update_guest_request(request_id):
    csrf_protect()
    status = request.form.get("status", "")
    if status not in ("New", "In Progress", "Replied", "Resolved"):
        abort(400)
    with db() as c:
        result = c.execute("UPDATE guest_requests SET status=%s WHERE id=%s", (status, request_id))
        if result.rowcount == 0:
            abort(404)
    flash("Guest request status updated.")
    return redirect(url_for("admin_requests", status=request.form.get("filter", "All")))

@app.route("/admin/login", methods=["GET", "POST"])
def login():
    if session.get("admin_id"):
        return redirect(url_for("admin"), code=303)
    now = int(time.time())
    locked_until = int(session.get("login_locked_until", 0))
    error = None
    if request.method == "POST":
        csrf_protect()
        if now < locked_until:            error = "Too many attempts. Please wait 15 minutes before trying again."
        else:
            username = request.form.get("username", "").strip()[:120]
            password = request.form.get("password", "")
            with db() as c:
                admin_user = c.execute(
                    "SELECT id,username,password_hash FROM admins WHERE username=%s",
                    (username,),
                ).fetchone()
            valid = bool(admin_user and password and check_password_hash(admin_user["password_hash"], password))
            if valid:
                session.clear()
                session["admin_id"] = admin_user["id"]
                session["admin_username"] = admin_user["username"]
                session.permanent = True
                session["_csrf_token"] = secrets.token_urlsafe(32)
                return redirect(url_for("admin"), code=303)
            attempts = int(session.get("login_attempts", 0)) + 1
            session["login_attempts"] = attempts
            if attempts >= 5:
                session["login_locked_until"] = now + 900
                session["login_attempts"] = 0
                error = "Too many incorrect attempts. Login is locked for 15 minutes."
            else:
                error = "Incorrect username or password."
    elif now < locked_until:
        error = "Too many attempts. Please wait 15 minutes before trying again."
    response = app.make_response(render_template("admin_pin.html", error=error, csrf_token=session.get("_csrf_token", "")))
    response.headers["Cache-Control"] = "no-store"
    return response

@app.post("/admin/logout")
@admin_required
def logout():
    csrf_protect()
    session.clear()
    return redirect(url_for("home"))

@app.get("/admin/manifest.webmanifest")
@admin_required
def admin_manifest():
    manifest = {
        "id": "/admin/",
        "name": "NOVA Boracay Admin",
        "short_name": "NOVA Admin",
        "description": "Private NOVA reservations and guest request dashboard.",
        "start_url": "/admin/",
        "scope": "/admin/",
        "display": "standalone",
        "background_color": "#f5f2ec",
        "theme_color": "#103f3b",
        "orientation": "any",
        "icons": [
            {"src": "/static/nova-admin-icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any maskable"}
        ]
    }
    import json
    return Response(json.dumps(manifest), mimetype="application/manifest+json")

@app.get("/admin/sw.js")
@admin_required
def admin_service_worker():
    script = """
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));
// Admin pages contain private guest and booking information. Never cache them offline.
"""
    response = Response(script, mimetype="application/javascript")
    response.headers["Service-Worker-Allowed"] = "/admin/"
    response.headers["Cache-Control"] = "no-store"
    return response

@app.get("/admin/")
@admin_required
def admin():
    with db() as c:
        bookings = c.execute(
            """SELECT b.*,r.name AS room_name FROM bookings b
               JOIN rooms r ON r.id=b.room_id ORDER BY b.created_at DESC"""
        ).fetchall()
        rooms = c.execute("SELECT * FROM rooms ORDER BY id").fetchall()
        content_rows = c.execute("SELECT content_key,content_value FROM site_content").fetchall()
        new_request_count = c.execute("SELECT COUNT(*) AS n FROM guest_requests WHERE status='New'").fetchone()["n"]
        total_request_count = c.execute("SELECT COUNT(*) AS n FROM guest_requests").fetchone()["n"]
    content = {row["content_key"]: row["content_value"] for row in content_rows}
    return render_template("admin.html", bookings=bookings, rooms=rooms, content=content,
                           new_request_count=new_request_count, total_request_count=total_request_count)

@app.get("/admin/export")
@admin_required
def admin_export():
    """Download an owner-only CSV archive of operational data; never export admin password hashes."""
    export_queries = {
        "rooms.csv": "SELECT id,name,description,capacity,quantity,rate,bed_details,amenities,image_url,service_fee FROM rooms ORDER BY id",
        "bookings.csv": "SELECT id,reference,guest,email,phone,checkin,checkout,guests,rooms,room_id,total,status,payment_status,created_at,reservation_fee,payment_method,service_fee,payment_reference FROM bookings ORDER BY created_at",
        "guest_requests.csv": "SELECT id,reference,guest_name,phone,email,category,preferred_date,message,status,auto_reply,created_at FROM guest_requests ORDER BY created_at",
        "site_content.csv": "SELECT content_key,content_value,updated_at FROM site_content ORDER BY content_key",
    }
    archive_buffer = io.BytesIO()
    with db() as c:
        with zipfile.ZipFile(archive_buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for filename, query in export_queries.items():
                rows = c.execute(query).fetchall()
                output = io.StringIO(newline="")
                if rows:
                    fieldnames = list(rows[0].keys())
                else:
                    fieldnames = []
                writer = csv.DictWriter(output, fieldnames=fieldnames)
                if fieldnames:
                    writer.writeheader()
                    for row in rows:
                        safe_row = {}
                        for key, value in row.items():
                            if value is None:
                                safe_row[key] = ""
                            elif isinstance(value, (date, datetime)):
                                safe_row[key] = value.isoformat()
                            elif isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
                                safe_row[key] = "'" + value
                            else:
                                safe_row[key] = str(value)
                        writer.writerow(safe_row)
                archive.writestr(filename, output.getvalue())
    archive_buffer.seek(0)
    filename = "nova-resort-backup-" + datetime.now(ZoneInfo("Asia/Manila")).strftime("%Y%m%d-%H%M%S") + ".zip"
    response = Response(archive_buffer.getvalue(), mimetype="application/zip")
    response.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    response.headers["Cache-Control"] = "no-store"
    return response

@app.post("/admin/booking/<int:booking_id>")
@admin_required
def update_booking(booking_id):
    csrf_protect()
    status = request.form.get("status")
    payment_status = request.form.get("payment_status", "Unpaid")
    payment_reference = request.form.get("payment_reference", "").strip()
    try:
        reservation_fee = float(request.form.get("reservation_fee", "0") or 0)
        if reservation_fee < 0 or reservation_fee > 10000000:
            raise ValueError()
    except ValueError:
        flash("Invalid owner-approved reservation amount.")
        return redirect(url_for("admin") + "#booking-list")
    if status not in ("Pending", "Confirmed", "Cancelled") or payment_status not in ("Unpaid", "Deposit Verified") or len(payment_reference) > 100:
        abort(400)
    if payment_status == "Deposit Verified" and status != "Confirmed":
        flash("I-confirm muna ang reservation bago markahang verified ang deposit.")
        return redirect(url_for("admin") + "#booking-list")
    if payment_status == "Deposit Verified" and reservation_fee <= 0:
        flash("Ilagay muna ang owner-approved reservation amount bago markahang verified ang payment.")
        return redirect(url_for("admin") + "#booking-list")
    if payment_status == "Deposit Verified" and not payment_reference:
        flash("Ilagay ang payment transaction reference bago markahang Deposit Verified.")
        return redirect(url_for("admin") + "#booking-list")
    with db() as c:
        current = c.execute(
            "SELECT total FROM bookings WHERE id=%s FOR UPDATE",
            (booking_id,),
        ).fetchone()
        if not current:
            abort(404)
        if reservation_fee > float(current["total"]):
            flash("The owner-approved reservation amount cannot exceed the booking total.")
            return redirect(url_for("admin") + "#booking-list")
        if payment_status == "Deposit Verified" and reservation_fee <= 0:
            flash("A verified deposit must have a positive owner-approved amount.")
            return redirect(url_for("admin") + "#booking-list")
        if payment_status == "Unpaid":
            payment_reference = ""
        c.execute(
            "UPDATE bookings SET status=%s, payment_status=%s, payment_reference=%s, reservation_fee=%s WHERE id=%s",
            (status, payment_status, payment_reference, reservation_fee, booking_id),
        )
    flash("Booking and payment record updated.")
    return redirect(url_for("admin"))

@app.post("/admin/room")
@admin_required
def add_room():
    csrf_protect()
    try:
        name = request.form["name"].strip()
        cap = int(request.form["capacity"])
        qty = int(request.form["quantity"])
        rate = float(request.form["rate"])
        desc = request.form.get("description", "").strip()
        beds = request.form.get("bed_details", "").strip()
        amenities = request.form.get("amenities", "").strip()
        image_url = request.form.get("image_url", "").strip()
        service_fee = float(request.form.get("service_fee", "0"))
        if not name or len(name) > 100 or len(desc) > 500 or len(beds) > 160 or len(amenities) > 500 or len(image_url) > 1000 or (image_url and not image_url.startswith("https://")) or cap < 1 or qty < 1 or qty > 500 or rate < 0 or rate > 10000000 or service_fee < 0 or service_fee > 10000000:
            raise ValueError()
    except (KeyError, ValueError):
        flash("Invalid room details.")
        return redirect(url_for("admin"))
    with db() as c:
        c.execute(
            "INSERT INTO rooms(name,description,capacity,quantity,rate,bed_details,amenities,image_url,service_fee) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (name, desc, cap, qty, rate, beds, amenities, image_url, service_fee),
        )
    flash("Room added.")
    return redirect(url_for("admin"))

@app.post("/admin/room/<int:room_id>")
@admin_required
def update_room(room_id):
    csrf_protect()
    try:
        name = request.form["name"].strip()
        description = request.form.get("description", "").strip()
        beds = request.form.get("bed_details", "").strip()
        amenities = request.form.get("amenities", "").strip()
        image_url = request.form.get("image_url", "").strip()
        capacity = int(request.form["capacity"])
        quantity = int(request.form["quantity"])
        rate = float(request.form["rate"])
        service_fee = float(request.form.get("service_fee", "0"))
        if (not name or len(name) > 100 or len(description) > 500 or len(beds) > 160
            or len(amenities) > 500 or len(image_url) > 1000
            or (image_url and not image_url.startswith("https://"))
            or capacity < 1 or quantity < 1 or quantity > 500 or rate < 0 or rate > 10000000 or service_fee < 0 or service_fee > 10000000):
            raise ValueError()
    except (KeyError, ValueError):
        flash("Invalid room details. Please check each field.")
        return redirect(url_for("admin") + "#room-inventory")
    with db() as c:
        room = c.execute("SELECT id FROM rooms WHERE id=%s FOR UPDATE", (room_id,)).fetchone()
        if not room:
            abort(404)

        active_filter = """(status='Confirmed' OR
            (status='Pending' AND created_at > CURRENT_TIMESTAMP - INTERVAL '24 hours'))"""
        capacity_conflicts = c.execute(
            f"""SELECT COUNT(*) AS n FROM bookings
                WHERE room_id=%s AND {active_filter} AND guests > %s * rooms""",
            (room_id, capacity),
        ).fetchone()["n"]
        if capacity_conflicts:
            flash("Hindi puwedeng bawasan ang room capacity: may existing reservation na lalampas sa bagong kapasidad.")
            return redirect(url_for("admin") + "#room-inventory")

        peak_rooms = c.execute(
            f"""SELECT COALESCE(MAX(daily.booked_rooms),0) AS peak
                FROM (
                    SELECT SUM(b.rooms) AS booked_rooms
                    FROM bookings b
                    CROSS JOIN LATERAL generate_series(
                        b.checkin::timestamp,
                        (b.checkout - 1)::timestamp,
                        INTERVAL '1 day'
                    ) AS stay_days(stay_day)
                    WHERE b.room_id=%s AND
                        (b.status='Confirmed' OR
                         (b.status='Pending' AND b.created_at > CURRENT_TIMESTAMP - INTERVAL '24 hours'))
                    GROUP BY stay_days.stay_day
                ) AS daily""",
            (room_id,),
        ).fetchone()["peak"]
        if quantity < peak_rooms:
            flash(f"Hindi puwedeng gawing {quantity} ang quantity: may hanggang {peak_rooms} room(s) na nakalaan sa parehong petsa.")
            return redirect(url_for("admin") + "#room-inventory")

        c.execute(
            """UPDATE rooms SET name=%s,description=%s,bed_details=%s,amenities=%s,
               image_url=%s,capacity=%s,quantity=%s,rate=%s,service_fee=%s WHERE id=%s""",
            (name, description, beds, amenities, image_url, capacity, quantity, rate, service_fee, room_id),
        )
    flash("Room details updated. Existing active reservations were checked before saving.")
    return redirect(url_for("admin") + "#room-inventory")

@app.post("/admin/content")
@admin_required
def update_site_content():
    csrf_protect()
    allowed = {
        "hero_eyebrow": 100, "hero_title": 120, "hero_copy": 500,
        "intro_title": 120, "intro_copy": 500, "promo_title": 120,
        "promo_copy": 700, "announcement": 240, "footer_tagline": 160,
    }
    values = {}
    for key, limit in allowed.items():
        value = request.form.get(key, "").strip()
        if len(value) > limit:
            flash("May field na lampas sa character limit. Pakisuri at subukan muli.")
            return redirect(url_for("admin") + "#site-content")
        values[key] = value
    with db() as c:
        for key, value in values.items():
            c.execute(
                """INSERT INTO site_content(content_key,content_value,updated_at)
                   VALUES(%s,%s,CURRENT_TIMESTAMP)
                   ON CONFLICT(content_key) DO UPDATE
                   SET content_value=EXCLUDED.content_value,updated_at=CURRENT_TIMESTAMP""",
                (key, value),
            )
    flash("Website content saved. Live na ang mga pagbabago sa public homepage.")
    return redirect(url_for("admin") + "#site-content")

init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))