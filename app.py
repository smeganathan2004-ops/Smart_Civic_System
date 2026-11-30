
from flask import Flask, render_template, request, redirect, url_for, session
from database import get_db_connection
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__)

# Secret key from .env
app.secret_key = os.environ.get("FLASK_SECRET_KEY")

# Check secret key
if not app.secret_key:
    raise RuntimeError("FLASK_SECRET_KEY is missing!")

# Absolute upload folder path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app.config["UPLOAD_FOLDER"] = os.path.join(
    BASE_DIR, "static", "uploads"
)
# --------------------------------
# AUTOMATIC PRIORITY ASSIGNMENT
# --------------------------------

def get_priority(category, description):

    category = (category or "").strip().lower()
    description = (description or "").strip().lower()

    text = category + " " + description

    # HIGH PRIORITY
    high_keywords = [
        "major road damage",
        "large pothole",
        "dangerous pothole",
        "dangerous potholes",
        "high risk of accidents",
        "risk of accidents",
        "accident risk",
        "water pipe burst",
        "severe water leakage",
        "electric wire",
        "flooding",
        "emergency",
        "very dangerous",
        "immediate repair",
        "urgent action",
        "severe"
    ]

    for keyword in high_keywords:
        if keyword in text:
            return "High"

    # MEDIUM PRIORITY
    medium_keywords = [
        "garbage",
        "streetlight",
        "street light",
        "road damage",
        "pothole",
        "water leakage",
        "waste",
        "cleaning",
        "not working"
    ]

    for keyword in medium_keywords:
        if keyword in text:
            return "Medium"

    # LOW PRIORITY
    return "Low"



# --------------------------------
# TEST DATABASE
# --------------------------------

@app.route("/test-db")
def test_db():
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("SELECT COUNT(*) FROM complaints")
        result = cursor.fetchone()

        cursor.close()
        connection.close()

        return f"Database Connected! Complaints: {result[0]}"

    except Exception as e:
        return f"Database Connection Failed: {e}"


# --------------------------------
# REGISTER
# --------------------------------

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip()
        password = request.form["password"]

        hashed_password = generate_password_hash(password)

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor()

            query = """
                INSERT INTO users (name, email, password)
                VALUES (%s, %s, %s)
            """

            cursor.execute(
                query,
                (name, email, hashed_password)
            )

            connection.commit()

            return redirect(url_for("login"))

        except Exception as e:
            return f"Registration Failed: {e}"

        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()

    return render_template("register.html")


# --------------------------------
# LOGIN
# --------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":
        email = request.form["email"].strip()
        password = request.form["password"]

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            query = "SELECT * FROM users WHERE email = %s"
            cursor.execute(query, (email,))

            user = cursor.fetchone()

            if user and check_password_hash(
                user["password"], password
            ):
                session["user_id"] = user["id"]
                session["user_name"] = user["name"]
                session["user_role"] = user["role"]

                if user["role"] == "admin":
                    return redirect(url_for("admin_dashboard"))

                return redirect(url_for("dashboard"))

            return "Invalid email or password"

        except Exception as e:
            return f"Login Failed: {e}"

        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()

    return render_template("login.html")


# --------------------------------
# CITIZEN DASHBOARD
# --------------------------------

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "citizen":
        return redirect(url_for("admin_dashboard"))

    return render_template(
        "dashboard.html",
        user_name=session["user_name"]
    )


# --------------------------------
# REPORT CIVIC ISSUE
# --------------------------------

@app.route("/report", methods=["GET", "POST"])
def report():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "citizen":
        return "Access Denied! Citizen only."

    if request.method == "POST":

        category = request.form["category"]
        title = request.form["title"]
        description = request.form["description"]

        department = get_department(category)
        priority = get_priority(category, description)

        latitude = request.form.get("latitude") or None
        longitude = request.form.get("longitude") or None

        image = request.files.get("image")
        image_path = None

        # --------------------------------
        # SAVE IMAGE
        # --------------------------------

        if image and image.filename:

            image_filename = secure_filename(image.filename)

            if not image_filename:
                return "Invalid image filename!"

            os.makedirs(
                app.config["UPLOAD_FOLDER"],
                exist_ok=True
            )

            absolute_image_path = os.path.join(
                app.config["UPLOAD_FOLDER"],
                image_filename
            )

            image.save(absolute_image_path)

            # Store a web-friendly relative path in MySQL
            image_path = "static/uploads/" + image_filename

        # --------------------------------
        # SAVE COMPLAINT TO DATABASE
        # --------------------------------

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor()

            query = """
    INSERT INTO complaints
    (
        user_id,
        title,
        description,
        category,
        latitude,
        longitude,
        image_path,
        department,
        priority
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
"""

            cursor.execute(
                query,
                (
                    session["user_id"],
                    title,
                    description,
                    category,
                    latitude,
                    longitude,
                    image_path,
                    department,
                    priority
                )
            )

            connection.commit()

            return redirect(url_for("my_complaints"))

        except Exception as e:
            return f"Complaint Submission Failed: {e}"

        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()

    return render_template("report.html")


# --------------------------------
# MY COMPLAINTS
# --------------------------------

@app.route("/my-complaints")
def my_complaints():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT
                id,
                title,
                description,
                category,
                priority,
                status,
                latitude,
                longitude,
                image_path,
                department,
                admin_remark,
                created_at
            FROM complaints
            WHERE user_id = %s
            ORDER BY id DESC
        """

        cursor.execute(query, (session["user_id"],))
        complaints = cursor.fetchall()

        # GET STATUS HISTORY FOR EACH COMPLAINT
        for complaint in complaints:

            history_query = """
                SELECT
                    status,
                    department,
                    admin_remark,
                    updated_at
                FROM complaint_status_history
                WHERE complaint_id = %s
                ORDER BY updated_at ASC, id ASC
            """

            cursor.execute(
                history_query,
                (complaint["id"],)
            )

            complaint["history"] = cursor.fetchall()

            print("Complaint ID:", complaint["id"])
            print("Status History:", complaint["history"])


        # Normalize old Windows paths for template display
        for complaint in complaints:
            path = complaint.get("image_path")

            if path:
                path = path.replace("\\", "/")
                if path.startswith("static/"):
                    path = path[len("static/"):]

                complaint["image_path"] = path

        return render_template(
            "complaints.html",
            complaints=complaints
        )

    except Exception as e:
        return f"Failed to load complaints: {e}"

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


# --------------------------------
# ADMIN DASHBOARD
# --------------------------------

@app.route("/admin")
def admin_dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "admin":
        return "Access Denied! Admin only."

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # 1. DASHBOARD STATISTICS
        stats_query = """
            SELECT
                COUNT(*) AS total_complaints,

                SUM(
    CASE
        WHEN LOWER(status) IN ('submitted', 'assigned', 'in progress')
        THEN 1 ELSE 0
    END
) AS pending_complaints,

                SUM(
                    CASE
                        WHEN LOWER(status) = 'resolved'
                        THEN 1 ELSE 0
                    END
                ) AS resolved_complaints,

                SUM(
                    CASE
                        WHEN LOWER(priority) = 'high'
                        THEN 1 ELSE 0
                    END
                ) AS high_priority_complaints

            FROM complaints
        """

        cursor.execute(stats_query)
        stats = cursor.fetchone()

        # 2. GET ALL COMPLAINTS
        query = """
            SELECT
                complaints.id,
                complaints.title,
                complaints.category,
                complaints.priority,
                complaints.status,
                complaints.department,
                complaints.latitude,
                complaints.longitude,
                complaints.image_path,
                complaints.admin_remark,
                complaints.created_at,
                users.name AS citizen_name
            FROM complaints
            JOIN users
                ON complaints.user_id = users.id
            ORDER BY complaints.id DESC
        """

        cursor.execute(query)
        complaints = cursor.fetchall()

        # FIX COMPLAINT IMAGE PATHS
        for complaint in complaints:
            path = complaint.get("image_path")

            if path:
                path = path.replace("\\", "/")

                while path.startswith("static/"):
                    path = path[len("static/"):]

                complaint["image_path"] = path


        # 2. COMPLAINT STATUS CHART DATA
        chart_query = """
            SELECT
                status,
                COUNT(*) AS count
            FROM complaints
            GROUP BY status
        """

        cursor.execute(chart_query)
        status_data = cursor.fetchall()

        chart_labels = [
            row["status"] for row in status_data
        ]

        chart_values = [
            row["count"] for row in status_data
        ]


                   # DEPARTMENT-WISE COMPLAINT STATISTICS
        department_query = """
            SELECT
                COALESCE(department, 'Other') AS department,
                COUNT(*) AS count
            FROM complaints
            GROUP BY COALESCE(department, 'Other')
            ORDER BY count DESC
        """

        cursor.execute(department_query)
        department_data = cursor.fetchall()

        department_labels = [
            row["department"] for row in department_data
        ]

        department_values = [
            row["count"] for row in department_data
        ]


        # 3. SEND DATA TO HTML
        return render_template(
            "admin_dashboard.html",
            complaints=complaints,
            stats=stats,
            chart_labels=chart_labels,
            chart_values=chart_values,
            department_labels=department_labels,
            department_values=department_values
        )

    except Exception as e:
        return f"Admin Dashboard Error: {e}"

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()
# --------------------------------
# UPDATE COMPLAINT STATUS & REMARK
# SAVE COMPLAINT STATUS HISTORY
# --------------------------------

@app.route("/admin/update-status/<int:complaint_id>", methods=["POST"])
def update_status(complaint_id):

    # STEP 1: Check login
    if "user_id" not in session:
        return redirect(url_for("login"))

    # STEP 2: Check admin permission
    if session.get("user_role") != "admin":
        return "Access Denied! Admin only."

    # STEP 3: Allowed statuses
    allowed_statuses = [
        "Submitted",
        "Assigned",
        "In Progress",
        "Resolved",
        "Closed"
    ]

    # STEP 4: Allowed departments
    allowed_departments = [
        "Road Maintenance",
        "Sanitation",
        "Electrical",
        "Water Supply",
        "Other"
    ]

    # STEP 5: Get form data
    status = request.form.get("status", "").strip()
    remark = request.form.get("admin_remark", "").strip()
    department = request.form.get("department", "").strip()

    # STEP 6: Validate status and department
    if status not in allowed_statuses:
        return "Invalid complaint status!"

    if department not in allowed_departments:
        return "Invalid department!"

    connection = None
    cursor = None

    try:
        # STEP 7: Connect to database
        connection = get_db_connection()
        cursor = connection.cursor()

        # STEP 8: Get existing complaint details
        cursor.execute(
            """
            SELECT id, status, department, admin_remark
            FROM complaints
            WHERE id = %s
            FOR UPDATE
            """,
            (complaint_id,)
        )

        complaint = cursor.fetchone()

        if not complaint:
            return "Complaint not found!"

        old_status = complaint[1]
        old_department = complaint[2]
        old_remark = complaint[3] or ""

        # STEP 9: Check whether details changed
        details_changed = (
            old_status != status
            or old_department != department
            or old_remark != remark
        )

        # STEP 10: Update complaint details
        cursor.execute(
            """
            UPDATE complaints
            SET status = %s,
                admin_remark = %s,
                department = %s
            WHERE id = %s
            """,
            (
                status,
                remark,
                department,
                complaint_id
            )
        )

        # STEP 11: Save history only when details change
        if details_changed:

            cursor.execute(
                """
                INSERT INTO complaint_status_history
                (
                    complaint_id,
                    status,
                    department,
                    admin_remark,
                    updated_by
                )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    complaint_id,
                    status,
                    department,
                    remark,
                    session["user_id"]
                )
            )

        # STEP 12: Save changes
        connection.commit()

        # STEP 13: Return to admin dashboard
        return redirect(url_for("admin_dashboard"))

    except Exception as e:

        # Undo changes if an error occurs
        if connection:
            connection.rollback()

        return f"Complaint Update Failed: {e}"

    finally:

        # Close database resources
        if cursor:
            cursor.close()

        if connection:
            connection.close()
# --------------------------------
# LOGOUT
# --------------------------------

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


    # --------------------------------
# HOME PAGE
# --------------------------------

@app.route("/")
def home():
    return redirect(url_for("login"))


# --------------------------------
# START FLASK SERVER
# --------------------------------

if __name__ == "__main__":
    app.run(debug=True)