from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

app = Flask(__name__)
app.secret_key = "stayease-college-project-key"
DB = "hotel.db"

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    db = get_db()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        phone TEXT,
        password TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS rooms(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        room_no TEXT UNIQUE NOT NULL,
        room_type TEXT NOT NULL,
        price REAL NOT NULL,
        description TEXT,
        status TEXT DEFAULT 'Available'
    );
    CREATE TABLE IF NOT EXISTS bookings(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        room_id INTEGER NOT NULL,
        checkin TEXT NOT NULL,
        checkout TEXT NOT NULL,
        guests INTEGER DEFAULT 1,
        status TEXT DEFAULT 'Pending',
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(room_id) REFERENCES rooms(id)
    );
    """)
    if db.execute("SELECT COUNT(*) FROM rooms").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO rooms(room_no,room_type,price,description) VALUES(?,?,?,?)",
            [
                ("101","Standard Room",1800,"Comfortable room with Wi-Fi and attached bathroom."),
                ("102","Deluxe Room",2800,"Spacious deluxe room for a comfortable stay."),
                ("201","Suite Room",4500,"Premium suite with a sitting area and modern facilities."),
                ("202","Family Room",3500,"Large room suitable for family stays."),
                ("301","Executive Room",3200,"Business-friendly room with a comfortable workspace.")
            ]
        )
    db.commit()
    db.close()

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please login first.")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper

def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return wrapper

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/rooms")
def rooms():
    db=get_db()
    rooms=db.execute("SELECT * FROM rooms ORDER BY id DESC").fetchall()
    db.close()
    return render_template("rooms.html", rooms=rooms)

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method=="POST":
        name=request.form["name"].strip()
        email=request.form["email"].strip()
        phone=request.form["phone"].strip()
        password=generate_password_hash(request.form["password"])
        db=get_db()
        try:
            db.execute("INSERT INTO users(name,email,phone,password) VALUES(?,?,?,?)",
                       (name,email,phone,password))
            db.commit()
            flash("Registration successful. Please login.")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("This email is already registered.")
        finally:
            db.close()
    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        email=request.form["email"].strip()
        password=request.form["password"]
        db=get_db()
        user=db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        db.close()
        if user and check_password_hash(user["password"], password):
            session["user_id"]=user["id"]
            session["user_name"]=user["name"]
            return redirect(url_for("index"))
        flash("Invalid email or password.")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/booking/<int:room_id>", methods=["GET","POST"])
@login_required
def booking(room_id):
    db=get_db()
    room=db.execute("SELECT * FROM rooms WHERE id=?", (room_id,)).fetchone()
    if not room:
        db.close()
        flash("Room not found.")
        return redirect(url_for("rooms"))
    if request.method=="POST":
        checkin=request.form["checkin"]
        checkout=request.form["checkout"]
        guests=int(request.form["guests"])
        if checkout <= checkin:
            flash("Check-out date must be after check-in date.")
        else:
            db.execute("""INSERT INTO bookings(user_id,room_id,checkin,checkout,guests)
                          VALUES(?,?,?,?,?)""",
                       (session["user_id"],room_id,checkin,checkout,guests))
            db.execute("UPDATE rooms SET status='Booked' WHERE id=?", (room_id,))
            db.commit()
            db.close()
            flash("Booking submitted successfully.")
            return redirect(url_for("my_bookings"))
    db.close()
    return render_template("booking.html", room=room)

@app.route("/my-bookings")
@login_required
def my_bookings():
    db=get_db()
    bookings=db.execute("""
        SELECT b.*, r.room_no, r.room_type, r.price
        FROM bookings b JOIN rooms r ON b.room_id=r.id
        WHERE b.user_id=? ORDER BY b.id DESC
    """,(session["user_id"],)).fetchall()
    db.close()
    return render_template("my_bookings.html", bookings=bookings)

@app.route("/admin/login", methods=["GET","POST"])
def admin_login():
    if request.method=="POST":
        if request.form["username"]=="admin" and request.form["password"]=="admin123":
            session["admin"]=True
            return redirect(url_for("dashboard"))
        flash("Invalid admin login.")
    return render_template("admin_login.html")

@app.route("/admin/logout")
def admin_logout():
    session.pop("admin",None)
    return redirect(url_for("index"))

@app.route("/admin")
@admin_required
def dashboard():
    db=get_db()
    stats={
        "rooms":db.execute("SELECT COUNT(*) FROM rooms").fetchone()[0],
        "users":db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "bookings":db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]
    }
    db.close()
    return render_template("dashboard.html", stats=stats)

@app.route("/admin/rooms", methods=["GET","POST"])
@admin_required
def manage_rooms():
    db=get_db()
    if request.method=="POST":
        db.execute("""INSERT INTO rooms(room_no,room_type,price,description,status)
                      VALUES(?,?,?,?,?)""",
                   (request.form["room_no"],request.form["room_type"],
                    float(request.form["price"]),request.form["description"],
                    request.form["status"]))
        db.commit()
    rooms=db.execute("SELECT * FROM rooms ORDER BY id DESC").fetchall()
    db.close()
    return render_template("manage_rooms.html", rooms=rooms)

@app.route("/admin/rooms/delete/<int:room_id>")
@admin_required
def delete_room(room_id):
    db=get_db()
    db.execute("DELETE FROM rooms WHERE id=?", (room_id,))
    db.commit()
    db.close()
    return redirect(url_for("manage_rooms"))

@app.route("/admin/bookings")
@admin_required
def manage_bookings():
    db=get_db()
    bookings=db.execute("""
      SELECT b.*,u.name,u.email,r.room_no,r.room_type
      FROM bookings b
      JOIN users u ON b.user_id=u.id
      JOIN rooms r ON b.room_id=r.id
      ORDER BY b.id DESC
    """).fetchall()
    db.close()
    return render_template("manage_bookings.html", bookings=bookings)

@app.route("/admin/bookings/<int:booking_id>/<status>")
@admin_required
def update_booking(booking_id,status):
    if status not in ["Confirmed","Cancelled","Pending"]:
        return redirect(url_for("manage_bookings"))
    db=get_db()
    db.execute("UPDATE bookings SET status=? WHERE id=?", (status,booking_id))
    db.commit()
    db.close()
    return redirect(url_for("manage_bookings"))

if __name__=="__main__":
    init_db()
    app.run(debug=True)
