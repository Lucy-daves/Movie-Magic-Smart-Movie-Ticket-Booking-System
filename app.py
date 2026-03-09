"""
CinePlex — app.py
=================
Full Flask backend with:
  • SQLite database (sqlite3 stdlib — no ORM needed)
  • User registration & login (session-based, SHA-256 + salt)
  • Booking creation & history stored in DB
  • Atomic seat locking (prevents double-booking)
  • REST JSON API endpoints
  • Booking cancellation
  • Admin view route
  • Flash messages for form feedback
"""

import sqlite3
import uuid
import json
import hashlib
import os
import secrets
from datetime import datetime, date, timedelta
from functools import wraps
from flask import (Flask, render_template, request, jsonify,
                   session, redirect, url_for, flash, g)

# ─── App setup ─────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(32))

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH  = os.path.join(BASE_DIR, 'cineplex.db')

TICKET_PRICE   = 250          # ₹ per seat
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'admin123')


# ─── Seed data ─────────────────────────────────────────────────────────────────
MOVIES = [
    {"id": 1, "title": "Dune: Part Two",
     "genre": "Sci-Fi / Adventure", "duration": "166 min", "rating": "8.5",
     "description": ("Paul Atreides unites with Chani and the Fremen while seeking revenge "
                     "against the conspirators who destroyed his family. Facing a choice between "
                     "the love of his life and the fate of the universe, he endeavors to prevent "
                     "a terrible future only he can foresee."),
     "poster": "https://image.tmdb.org/t/p/w500/8b8R8l88Qje9dn9OE8PY05Nxl1X.jpg",
     "banner": "https://image.tmdb.org/t/p/original/xOMo8BRK7PfcJv9JCnx7s5hj0PX.jpg",
     "year": "2024", "language": "English",
     "cast": "Timothée Chalamet, Zendaya, Rebecca Ferguson"},

    {"id": 2, "title": "Oppenheimer",
     "genre": "Biography / Drama", "duration": "180 min", "rating": "8.9",
     "description": ("The story of American scientist J. Robert Oppenheimer and his role in "
                     "the development of the atomic bomb during World War II. A stunning portrait "
                     "of a man paradoxically destroying the world in order to save it."),
     "poster": "https://image.tmdb.org/t/p/w500/8Gxv8gSFCU0XGDykEGv7zR1n2ua.jpg",
     "banner": "https://image.tmdb.org/t/p/original/rLb2cwF3Pazuxaj0sRXQ037tGI1.jpg",
     "year": "2023", "language": "English",
     "cast": "Cillian Murphy, Emily Blunt, Matt Damon"},

    {"id": 3, "title": "Killers of the Flower Moon",
     "genre": "Crime / Drama", "duration": "206 min", "rating": "7.7",
     "description": ("Members of the Osage Nation in Oklahoma are murdered under mysterious "
                     "circumstances in the 1920s, sparking a major FBI investigation. "
                     "A sprawling American epic of greed, betrayal, and survival."),
     "poster": "https://encrypted-tbn1.gstatic.com/images?q=tbn:ANd9GcR1IZPJZTL1tKD_-frnk1QWinwnWbhQp-Ls0Ws4fLVRvYyiDlIE",
     "banner": "https://image.tmdb.org/t/p/original/1X7vow16X7CnCoexXh4H4F2yDJv.jpg",
     "year": "2023", "language": "English",
     "cast": "Leonardo DiCaprio, Robert De Niro, Lily Gladstone"},

    {"id": 4, "title": "The Zone of Interest",
     "genre": "Drama / War", "duration": "105 min", "rating": "7.9",
     "description": ("The commandant of Auschwitz, Rudolf Höss, and his wife Hedwig strive "
                     "to build a dream life for their family in a house and garden next to "
                     "the camp. A chilling portrait of the banality of evil."),
     "poster": "https://images.savoysystems.co.uk/GCL/1625280.jpg",
     "banner": "https://image.tmdb.org/t/p/original/if8O3jBCuqEpEA5oVwm2U6x8jHD.jpg",
     "year": "2023", "language": "English / German",
     "cast": "Christian Friedel, Sandra Hüller"},

    {"id": 5, "title": "Poor Things",
     "genre": "Fantasy / Romance", "duration": "141 min", "rating": "8.1",
     "description": ("Bella Baxter is brought back to life by the brilliant and unorthodox "
                     "scientist Dr. Godwin Baxter. Hungry for the worldliness she is lacking, "
                     "Bella runs off with lawyer Duncan Wedderburn on a whirlwind adventure."),
     "poster": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcRYd-tLvmTdG7AWFHknuGSbkoGs1PdP0tzM8g&s",
     "banner": "https://image.tmdb.org/t/p/original/bQXAqRx2Fgc46uCVWgoPz5L5Dtr.jpg",
     "year": "2023", "language": "English",
     "cast": "Emma Stone, Mark Ruffalo, Willem Dafoe"},

    {"id": 6, "title": "Godzilla x Kong",
     "genre": "Action / Sci-Fi", "duration": "115 min", "rating": "6.3",
     "description": ("The epic battle continues as Godzilla and Kong must reunite against a "
                     "colossal undiscovered threat hidden within our world. Two titans, one "
                     "incredible destiny — in a spectacular clash of legends."),
     "poster": "https://image.tmdb.org/t/p/w500/tMefBSflR6PGQLv7WvFPpKLZkyk.jpg",
     "banner": "https://image.tmdb.org/t/p/original/xRd1eJIDe7JHO5u4gtEYwGn5wtf.jpg",
     "year": "2024", "language": "English",
     "cast": "Rebecca Hall, Brian Tyree Henry, Dan Stevens"},
]

THEATRES = {
    1: ["PVR Cinemas - IMAX", "Cinepolis - Dolby Atmos", "INOX Multiplex", "Miraj Cinemas"],
    2: ["PVR Cinemas - IMAX", "Cinepolis - Dolby Atmos", "INOX Multiplex"],
    3: ["PVR Cinemas - IMAX", "Cinepolis - Dolby Atmos", "INOX Multiplex", "Miraj Cinemas"],
    4: ["Cinepolis - Dolby Atmos", "INOX Multiplex"],
    5: ["PVR Cinemas - IMAX", "Cinepolis - Dolby Atmos", "INOX Multiplex"],
    6: ["PVR Cinemas - IMAX", "Cinepolis - Dolby Atmos", "INOX Multiplex", "Miraj Cinemas"],
}

SHOWTIMES = ["10:00 AM", "1:00 PM", "4:30 PM", "7:00 PM", "10:00 PM"]

DEFAULT_BOOKED = {
    1: ["A3","A4","B7","B8","C1","C2","D5","D6","E9","E10"],
    2: ["A1","A2","B3","B4","C5","C6","D7","D8","E2","E3"],
    3: ["A5","A6","B1","B2","C9","C10","D3","D4","E7","E8"],
    4: ["A7","A8","B5","B6","C3","C4","D1","D2","E5","E6"],
    5: ["A9","A10","B7","B8","C5","C6","D3","D4","E1","E2"],
    6: ["A2","A3","B8","B9","C6","C7","D4","D5","E9","E10"],
}


# ═══════════════════════════════════════════════════════════════════════════════
# Database layer
# ═══════════════════════════════════════════════════════════════════════════════

def get_db():
    """Return a per-request SQLite connection stored on Flask g."""
    if 'db' not in g:
        g.db = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA journal_mode=WAL")
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db


@app.teardown_appcontext
def close_db(exc=None):
    db = g.pop('db', None)
    if db:
        db.close()


def init_db():
    """Create all tables and seed initial seat data on first run."""
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")

    # Users
    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT NOT NULL,
            email      TEXT NOT NULL UNIQUE,
            password   TEXT NOT NULL,
            salt       TEXT NOT NULL,
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)

    # Bookings
    db.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id  TEXT NOT NULL UNIQUE,
            user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
            movie_id    INTEGER NOT NULL,
            movie_title TEXT NOT NULL,
            theatre     TEXT NOT NULL,
            showtime    TEXT NOT NULL,
            show_date   TEXT NOT NULL,
            seats       TEXT NOT NULL,
            num_tickets INTEGER NOT NULL,
            total_price INTEGER NOT NULL,
            status      TEXT DEFAULT 'confirmed',
            created_at  TEXT DEFAULT (datetime('now'))
        )
    """)

    # Seat locks — unique constraint prevents double-booking
    db.execute("""
        CREATE TABLE IF NOT EXISTS seat_locks (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            movie_id   INTEGER NOT NULL,
            theatre    TEXT NOT NULL,
            showtime   TEXT NOT NULL,
            show_date  TEXT NOT NULL,
            seat       TEXT NOT NULL,
            booking_id TEXT NOT NULL,
            UNIQUE(movie_id, theatre, showtime, show_date, seat)
        )
    """)

    # Seed default booked seats (only on first run)
    existing = db.execute("SELECT COUNT(*) FROM seat_locks").fetchone()[0]
    if existing == 0:
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        for mid, slist in DEFAULT_BOOKED.items():
            theatre = THEATRES[mid][0]
            for seat in slist:
                db.execute("""
                    INSERT OR IGNORE INTO seat_locks
                      (movie_id, theatre, showtime, show_date, seat, booking_id)
                    VALUES (?,?,?,?,?,'SEED')
                """, (mid, theatre, "7:00 PM", tomorrow, seat))

    db.commit()
    db.close()
    print("✅  Database ready →", DB_PATH)


# ═══════════════════════════════════════════════════════════════════════════════
# Auth helpers
# ═══════════════════════════════════════════════════════════════════════════════

def _hash(password: str, salt: str) -> str:
    return hashlib.sha256((salt + password).encode()).hexdigest()


def create_user(name, email, password):
    db   = get_db()
    salt = secrets.token_hex(16)
    try:
        db.execute("INSERT INTO users (name,email,password,salt) VALUES (?,?,?,?)",
                   (name.strip(), email.strip().lower(), _hash(password, salt), salt))
        db.commit()
        return db.execute("SELECT * FROM users WHERE email=?",
                          (email.lower(),)).fetchone(), None
    except sqlite3.IntegrityError:
        return None, "An account with that email already exists."


def authenticate_user(email, password):
    db   = get_db()
    user = db.execute("SELECT * FROM users WHERE email=?",
                      (email.strip().lower(),)).fetchone()
    if user and _hash(password, user['salt']) == user['password']:
        return user
    return None


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to continue.', 'warning')
            return redirect(url_for('login', next=request.path))
        return f(*args, **kwargs)
    return decorated


def current_user():
    uid = session.get('user_id')
    return get_db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone() if uid else None


@app.context_processor
def inject_user():
    return dict(user=current_user())


# ═══════════════════════════════════════════════════════════════════════════════
# Booking service
# ═══════════════════════════════════════════════════════════════════════════════

def get_booked_seats(movie_id, theatre, showtime, show_date):
    rows = get_db().execute("""
        SELECT seat FROM seat_locks
        WHERE movie_id=? AND theatre=? AND showtime=? AND show_date=?
    """, (movie_id, theatre, showtime, show_date)).fetchall()
    return [r['seat'] for r in rows]


def create_booking(user_id, movie_id, movie_title, theatre,
                   showtime, show_date, seats, total_price):
    """Atomically lock seats + save booking. Returns (booking_dict, None) or (None, error)."""
    db         = get_db()
    booking_id = "CPX" + uuid.uuid4().hex.upper()[:8]
    try:
        for seat in seats:
            db.execute("""
                INSERT INTO seat_locks
                  (movie_id, theatre, showtime, show_date, seat, booking_id)
                VALUES (?,?,?,?,?,?)
            """, (movie_id, theatre, showtime, show_date, seat, booking_id))

        db.execute("""
            INSERT INTO bookings
              (booking_id, user_id, movie_id, movie_title, theatre, showtime,
               show_date, seats, num_tickets, total_price)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, (booking_id, user_id, movie_id, movie_title, theatre, showtime,
              show_date, json.dumps(seats), len(seats), total_price))

        db.commit()
        row = db.execute("SELECT * FROM bookings WHERE booking_id=?",
                         (booking_id,)).fetchone()
        return dict(row), None

    except sqlite3.IntegrityError:
        db.rollback()
        return None, "One or more seats were just booked. Please choose again."


def get_user_bookings(user_id):
    rows = get_db().execute("""
        SELECT * FROM bookings WHERE user_id=? ORDER BY created_at DESC
    """, (user_id,)).fetchall()
    result = []
    for r in rows:
        b = dict(r)
        b['seats'] = json.loads(b['seats'])
        result.append(b)
    return result


def cancel_booking(booking_id, user_id):
    db      = get_db()
    booking = db.execute(
        "SELECT * FROM bookings WHERE booking_id=? AND user_id=?",
        (booking_id, user_id)).fetchone()
    if not booking:
        return False, "Booking not found or permission denied."
    if booking['status'] == 'cancelled':
        return False, "Already cancelled."
    db.execute("UPDATE bookings SET status='cancelled' WHERE booking_id=?", (booking_id,))
    db.execute("DELETE FROM seat_locks WHERE booking_id=?", (booking_id,))
    db.commit()
    return True, "Booking cancelled successfully."


# ═══════════════════════════════════════════════════════════════════════════════
# Routes — Pages
# ═══════════════════════════════════════════════════════════════════════════════

@app.route('/')
def index():
    return render_template('index.html', movies=MOVIES)


@app.route('/movie/<int:movie_id>')
def movie_details(movie_id):
    movie = next((m for m in MOVIES if m['id'] == movie_id), None)
    if not movie:
        flash('Movie not found.', 'danger')
        return redirect(url_for('index'))
    return render_template('movie_details.html', movie=movie,
                           theatres=THEATRES.get(movie_id, []),
                           showtimes=SHOWTIMES)


@app.route('/seats/<int:movie_id>')
def seats(movie_id):
    movie = next((m for m in MOVIES if m['id'] == movie_id), None)
    if not movie:
        return redirect(url_for('index'))

    theatre   = request.args.get('theatre',  THEATRES[movie_id][0])
    showtime  = request.args.get('showtime', SHOWTIMES[0])
    show_date = request.args.get('date',
                    (date.today() + timedelta(days=1)).isoformat())

    booked = get_booked_seats(movie_id, theatre, showtime, show_date)
    return render_template('seats.html',
                           movie=movie,
                           theatre=theatre,
                           showtime=showtime,
                           show_date=show_date,
                           booked_seats=json.dumps(booked),
                           ticket_price=TICKET_PRICE)


# ── Auth routes ────────────────────────────────────────────────────────────────

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('index'))

    if request.method == 'POST':
        name    = request.form.get('name', '').strip()
        email   = request.form.get('email', '').strip()
        pwd     = request.form.get('password', '')
        cpwd    = request.form.get('confirm_password', '')

        if not all([name, email, pwd, cpwd]):
            flash('All fields are required.', 'danger')
        elif len(pwd) < 6:
            flash('Password must be at least 6 characters.', 'danger')
        elif pwd != cpwd:
            flash('Passwords do not match.', 'danger')
        else:
            user, err = create_user(name, email, pwd)
            if err:
                flash(err, 'danger')
            else:
                session['user_id']   = user['id']
                session['user_name'] = user['name']
                flash(f'Welcome to CinePlex, {user["name"]}! 🎬', 'success')
                return redirect(request.args.get('next') or url_for('index'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('index'))

    if request.method == 'POST':
        user = authenticate_user(
            request.form.get('email', ''),
            request.form.get('password', ''))
        if user:
            session['user_id']   = user['id']
            session['user_name'] = user['name']
            flash(f'Welcome back, {user["name"]}! 🎬', 'success')
            return redirect(request.args.get('next') or url_for('index'))
        flash('Invalid email or password.', 'danger')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))


# ── Booking routes ─────────────────────────────────────────────────────────────

@app.route('/confirm', methods=['POST'])
def confirm():
    """JSON API — create a booking, lock seats atomically."""
    data = request.get_json(silent=True)
    if not data:
        return jsonify({'success': False, 'error': 'Invalid request.'}), 400

    movie_id    = int(data.get('movie_id', 0))
    movie_title = data.get('movie_title', '')
    theatre     = data.get('theatre', '')
    showtime    = data.get('showtime', '')
    show_date   = data.get('show_date',
                      (date.today() + timedelta(days=1)).isoformat())
    seats_list  = data.get('seats', [])
    total_price = int(data.get('total_price_raw', len(seats_list) * TICKET_PRICE))
    user_id     = session.get('user_id')   # None → guest booking

    if not seats_list:
        return jsonify({'success': False, 'error': 'No seats selected.'}), 400

    booking, err = create_booking(
        user_id, movie_id, movie_title, theatre,
        showtime, show_date, seats_list, total_price)

    if err:
        return jsonify({'success': False, 'error': err}), 409

    session['last_booking'] = {
        'booking_id':  booking['booking_id'],
        'movie_title': booking['movie_title'],
        'theatre':     booking['theatre'],
        'showtime':    booking['showtime'],
        'show_date':   booking['show_date'],
        'seats':       json.loads(booking['seats']),
        'total_price': f"₹{booking['total_price']}",
    }
    return jsonify({'success': True, 'booking_id': booking['booking_id']})


@app.route('/confirmation')
def confirmation():
    booking = session.get('last_booking')
    if not booking:
        flash('No recent booking found.', 'warning')
        return redirect(url_for('index'))
    return render_template('confirmation.html', booking=booking)


@app.route('/bookings')
@login_required
def bookings():
    return render_template('bookings.html',
                           bookings=get_user_bookings(session['user_id']))


@app.route('/bookings/cancel/<booking_id>', methods=['POST'])
@login_required
def cancel(booking_id):
    ok, msg = cancel_booking(booking_id, session['user_id'])
    flash(msg, 'success' if ok else 'danger')
    return redirect(url_for('bookings'))


# ═══════════════════════════════════════════════════════════════════════════════
# REST API endpoints
# ═══════════════════════════════════════════════════════════════════════════════

@app.route('/api/movies')
def api_movies():
    """GET /api/movies — full movie catalogue."""
    return jsonify(MOVIES)


@app.route('/api/movies/<int:movie_id>')
def api_movie(movie_id):
    """GET /api/movies/<id> — single movie."""
    m = next((m for m in MOVIES if m['id'] == movie_id), None)
    return jsonify(m) if m else (jsonify({'error': 'Not found'}), 404)


@app.route('/api/seats')
def api_seats():
    """
    GET /api/seats?movie_id=1&theatre=PVR&showtime=7:00+PM&date=2024-12-01
    Returns booked seat list.
    """
    movie_id  = request.args.get('movie_id', type=int)
    theatre   = request.args.get('theatre', '')
    showtime  = request.args.get('showtime', '')
    show_date = request.args.get('date',
                    (date.today() + timedelta(days=1)).isoformat())

    if not all([movie_id, theatre, showtime]):
        return jsonify({'error': 'movie_id, theatre, showtime required'}), 400

    return jsonify({
        'booked':    get_booked_seats(movie_id, theatre, showtime, show_date),
        'show_date': show_date,
    })


@app.route('/api/bookings')
@login_required
def api_bookings():
    """GET /api/bookings — logged-in user's booking history as JSON."""
    return jsonify(get_user_bookings(session['user_id']))


# ─── Admin ────────────────────────────────────────────────────────────────────
@app.route('/admin/bookings')
def admin_bookings():
    """
    GET /admin/bookings?key=<ADMIN_PASSWORD>
    Returns all bookings joined with user info.
    """
    if request.args.get('key') != ADMIN_PASSWORD:
        return jsonify({'error': 'Forbidden'}), 403

    rows = get_db().execute("""
        SELECT b.*, u.name AS user_name, u.email AS user_email
        FROM bookings b
        LEFT JOIN users u ON b.user_id = u.id
        ORDER BY b.created_at DESC
    """).fetchall()

    result = []
    for r in rows:
        b = dict(r)
        b['seats'] = json.loads(b['seats'])
        result.append(b)

    return jsonify({'total': len(result), 'bookings': result})


# ─── Error handlers ────────────────────────────────────────────────────────────
@app.errorhandler(404)
def not_found(e):
    return render_template('error.html', code=404, message="Page not found."), 404


@app.errorhandler(500)
def server_error(e):
    return render_template('error.html', code=500, message="Internal server error."), 500


# ═══════════════════════════════════════════════════════════════════════════════
if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)
