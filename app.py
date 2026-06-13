import os
import uuid
from functools import wraps

import mysql.connector
from dotenv import load_dotenv
from flask import Flask, abort, flash, redirect, render_template, request, send_from_directory, session, url_for
from werkzeug.utils import secure_filename


load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key")
MEDIA_UPLOAD_DIR = os.path.join(app.root_path, "uploads", "media")
os.makedirs(MEDIA_UPLOAD_DIR, exist_ok=True)


def get_db():
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", "123456"),
        database=os.getenv("MYSQL_DATABASE", "student_status_system"),
    )


def query_all(sql, params=None):
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.execute(sql, params or ())
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


def query_one(sql, params=None):
    rows = query_all(sql, params)
    return rows[0] if rows else None


def execute(sql, params=None):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(sql, params or ())
    conn.commit()
    last_id = cur.lastrowid
    cur.close()
    conn.close()
    return last_id


def call_one(sql, params=None):
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.execute(sql, params or ())
    row = None
    while True:
        if cur.with_rows:
            rows = cur.fetchall()
            if row is None and rows:
                row = rows[0]
        if not cur.nextset():
            break
    conn.commit()
    cur.close()
    conn.close()
    return row


def call_procedure_one(procedure_name, params=None):
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.callproc(procedure_name, params or ())
    row = None
    for result in cur.stored_results():
        rows = result.fetchall()
        if row is None and rows:
            row = rows[0]
    conn.commit()
    cur.close()
    conn.close()
    return row


def save_media_file(file_storage, owner_type, owner_id, file_category, description=""):
    original_name = file_storage.filename
    safe_name = secure_filename(original_name) or "upload"
    stored_name = f"{uuid.uuid4().hex}-{safe_name}"
    saved_path = os.path.join(MEDIA_UPLOAD_DIR, stored_name)
    file_storage.save(saved_path)
    return execute(
        """
        INSERT INTO media_files
        (owner_type, owner_id, uploaded_by, file_category, original_name,
         stored_name, mime_type, file_size, description)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            owner_type,
            str(owner_id),
            session["user_id"],
            file_category,
            original_name,
            stored_name,
            file_storage.mimetype,
            os.path.getsize(saved_path),
            description.strip() if description else None,
        ),
    )


def get_media_or_404(file_id):
    media = query_one("SELECT * FROM media_files WHERE file_id=%s", (file_id,))
    if not media:
        abort(404)
    if session.get("role") == "admin":
        return media
    student_no = current_student_no()
    student_file = query_one(
        """
        SELECT 1
        FROM student_profile_files
        WHERE student_no=%s AND file_id=%s
        """,
        (student_no, file_id),
    )
    if student_file:
        return media
    appointment = query_one(
        """
        SELECT student_no
        FROM exam_appointment_files eaf
        JOIN physical_exam_appointments ap ON eaf.appointment_id=ap.appointment_id
        WHERE eaf.file_id=%s
        """,
        (file_id,),
    )
    if appointment and appointment["student_no"] == student_no:
        return media
    application = query_one(
        """
        SELECT a.student_no
        FROM transfer_application_files taf
        JOIN major_transfer_applications a ON taf.application_id=a.application_id
        WHERE taf.file_id=%s
        """,
        (file_id,),
    )
    if application and application["student_no"] == student_no:
        return media
    abort(403)


def login_required(role=None):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            if role and session.get("role") != role:
                flash("没有访问权限。")
                return redirect(url_for("index"))
            return view(*args, **kwargs)

        return wrapped

    return decorator


def current_student_no():
    return session.get("account")


STUDENT_WITH_ORG_SQL = """
SELECT s.*, cl.class_name, cl.class_id, m.major_id, m.major_name AS major,
       co.college_id, co.college_name AS college
FROM students s
JOIN classes cl ON s.class_id=cl.class_id
JOIN majors m ON cl.major_id=m.major_id
JOIN colleges co ON m.college_id=co.college_id
"""


def get_student(student_no):
    return query_one(STUDENT_WITH_ORG_SQL + " WHERE s.student_no=%s", (student_no,))


def get_class_options():
    return query_all(
        """
        SELECT cl.class_id, cl.class_name, cl.enrollment_year,
               m.major_name, co.college_name
        FROM classes cl
        JOIN majors m ON cl.major_id=m.major_id
        JOIN colleges co ON m.college_id=co.college_id
        ORDER BY co.college_name, m.major_name, cl.class_name
        """
    )


def get_colleges():
    return query_all("SELECT * FROM colleges ORDER BY college_name")


def files_by_owner_ids(owner_ids, relation_table, id_column):
    if not owner_ids:
        return {}
    placeholders = ", ".join(["%s"] * len(owner_ids))
    files = query_all(
        f"""
        SELECT rel.{id_column} AS owner_record_id, mf.*
        FROM {relation_table} rel
        JOIN media_files mf ON rel.file_id=mf.file_id
        WHERE rel.{id_column} IN ({placeholders})
        ORDER BY mf.created_at DESC
        """,
        owner_ids,
    )
    result = {}
    for media in files:
        result.setdefault(media["owner_record_id"], []).append(media)
    return result


@app.route("/")
def index():
    if session.get("role") == "admin":
        return redirect(url_for("admin_dashboard"))
    if session.get("role") == "student":
        return redirect(url_for("student_dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        account = request.form["account"].strip()
        password = request.form["password"]
        user = query_one(
            "SELECT * FROM users WHERE account=%s AND password=%s",
            (account, password),
        )
        if not user:
            flash("账号或密码错误。")
            return render_template("login.html")
        session.clear()
        session["user_id"] = user["user_id"]
        session["account"] = user["account"]
        session["role"] = user["role"]
        return redirect(url_for("index"))
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("已退出登录。")
    return redirect(url_for("login"))


@app.route("/student")
@login_required("student")
def student_dashboard():
    return render_template("student/dashboard.html", student=get_student(current_student_no()))


@app.route("/student/profile", methods=["GET", "POST"])
@login_required("student")
def student_profile():
    student_no = current_student_no()
    if request.method == "POST":
        execute(
            """
            UPDATE students
            SET phone=%s, email=%s, address=%s
            WHERE student_no=%s
            """,
            (
                request.form.get("phone", "").strip(),
                request.form.get("email", "").strip(),
                request.form.get("address", "").strip(),
                student_no,
            ),
        )
        flash("个人联系方式已更新。")
        return redirect(url_for("student_profile"))
    return render_template("student/profile.html", student=get_student(student_no))


@app.route("/student/records")
@login_required("student")
def student_records():
    records = query_all(
        "SELECT * FROM rewards_punishments WHERE student_no=%s ORDER BY record_time DESC",
        (current_student_no(),),
    )
    return render_template("student/records.html", records=records)


@app.route("/student/courses", methods=["GET", "POST"])
@login_required("student")
def student_courses():
    student_no = current_student_no()
    if request.method == "POST":
        course_no = request.form["course_no"]
        term_value = request.form["term"]
        existing_plan = query_one(
            """
            SELECT plan_id
            FROM course_plans
            WHERE student_no=%s AND course_no=%s AND term=%s
            """,
            (student_no, course_no, term_value),
        )
        if existing_plan:
            flash("该课程已经在你的课程计划内。")
            return redirect(url_for("student_courses"))
        execute(
            "INSERT INTO course_plans (student_no, course_no, term) VALUES (%s, %s, %s)",
            (student_no, course_no, term_value),
        )
        flash("课程已加入个人计划。")
        return redirect(url_for("student_courses"))

    keyword = request.args.get("keyword", "").strip()
    term = request.args.get("term", "").strip()
    conditions = []
    params = []
    if keyword:
        conditions.append("(c.course_no LIKE %s OR c.course_name LIKE %s)")
        params.extend([f"%{keyword}%", f"%{keyword}%"])
    if term:
        conditions.append("c.term LIKE %s")
        params.append(f"%{term}%")
    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    courses = query_all(
        f"""
        SELECT c.*, co.college_name AS college
        FROM courses c
        JOIN colleges co ON c.college_id=co.college_id
        {where}
        ORDER BY c.term, c.course_no
        """,
        params,
    )
    plans = query_all(
        """
        SELECT p.plan_id, p.term, c.course_no, c.course_name, c.credit
        FROM course_plans p
        JOIN courses c ON p.course_no=c.course_no
        WHERE p.student_no=%s
        ORDER BY p.term, c.course_no
        """,
        (student_no,),
    )
    return render_template("student/courses.html", courses=courses, plans=plans, keyword=keyword, term=term)


@app.post("/student/courses/<int:plan_id>/delete")
@login_required("student")
def student_delete_plan(plan_id):
    execute(
        "DELETE FROM course_plans WHERE plan_id=%s AND student_no=%s",
        (plan_id, current_student_no()),
    )
    flash("已从个人计划移除课程。")
    return redirect(url_for("student_courses"))


@app.route("/student/grades")
@login_required("student")
def student_grades():
    grades = query_all(
        """
        SELECT g.*, c.course_name, c.credit
        FROM grades g
        JOIN courses c ON g.course_no=c.course_no
        WHERE g.student_no=%s
        ORDER BY g.term, g.course_no
        """,
        (current_student_no(),),
    )
    return render_template("student/grades.html", grades=grades)


@app.route("/student/exams", methods=["GET", "POST"])
@login_required("student")
def student_exams():
    student_no = current_student_no()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "book":
            slot_id = request.form["slot_id"]
            # 原 Flask 后端逻辑保留用于对照：
            # booked = query_one(
            #     """
            #     SELECT COUNT(*) AS total
            #     FROM physical_exam_appointments
            #     WHERE slot_id=%s AND appointment_status <> '已取消'
            #     """,
            #     (slot_id,),
            # )["total"]
            # slot = query_one("SELECT * FROM physical_exam_slots WHERE slot_id=%s", (slot_id,))
            # if not slot:
            #     flash("体检时段不存在。")
            # elif booked >= slot["capacity"]:
            #     flash("该体检时段已约满。")
            # else:
            #     execute(
            #         """
            #         INSERT INTO physical_exam_appointments (slot_id, student_no)
            #         VALUES (%s, %s)
            #         ON DUPLICATE KEY UPDATE appointment_status='已预约'
            #         """,
            #         (slot_id, student_no),
            #     )
            try:
                call_procedure_one("sp_book_physical_exam", [student_no, slot_id])
                flash("体检预约已提交。")
            except mysql.connector.Error as exc:
                flash(exc.msg or "体检预约失败。")
        elif action == "cancel":
            execute(
                """
                UPDATE physical_exam_appointments
                SET appointment_status='已取消'
                WHERE appointment_id=%s AND student_no=%s AND appointment_status='已预约'
                """,
                (request.form["appointment_id"], student_no),
            )
            flash("体检预约已取消。")
        return redirect(url_for("student_exams"))

    slots = query_all(
        """
        SELECT sl.*,
               sl.capacity - fn_exam_slot_remaining(sl.slot_id) AS booked_count,
               fn_exam_slot_remaining(sl.slot_id) AS remaining_count
        FROM physical_exam_slots sl
        ORDER BY sl.exam_time
        """
    )
    appointments = query_all(
        """
        SELECT ap.*, sl.exam_time, sl.location, sl.notes
        FROM physical_exam_appointments ap
        JOIN physical_exam_slots sl ON ap.slot_id=sl.slot_id
        WHERE ap.student_no=%s AND ap.appointment_status <> '已取消'
        ORDER BY sl.exam_time DESC
        """,
        (student_no,),
    )
    exam_files = files_by_owner_ids(
        [a["appointment_id"] for a in appointments],
        "exam_appointment_files",
        "appointment_id",
    )
    return render_template("student/exams.html", slots=slots, appointments=appointments, exam_files=exam_files)


@app.route("/media/<int:file_id>")
@login_required()
def view_media(file_id):
    media = get_media_or_404(file_id)
    return send_from_directory(
        MEDIA_UPLOAD_DIR,
        media["stored_name"],
        as_attachment=False,
        download_name=media["original_name"],
    )


@app.route("/media/<int:file_id>/download")
@login_required()
def download_media(file_id):
    media = get_media_or_404(file_id)
    return send_from_directory(
        MEDIA_UPLOAD_DIR,
        media["stored_name"],
        as_attachment=True,
        download_name=media["original_name"],
    )


@app.route("/student/media", methods=["GET", "POST"])
@login_required("student")
def student_media():
    student_no = current_student_no()
    if request.method == "POST":
        upload = request.files.get("media_file")
        if not upload or not upload.filename:
            flash("请选择要上传的文件。")
        else:
            file_id = save_media_file(
                upload,
                owner_type="student_profile",
                owner_id=student_no,
                file_category=request.form["file_category"],
                description=request.form.get("description", ""),
            )
            execute(
                "INSERT INTO student_profile_files (student_no, file_id) VALUES (%s, %s)",
                (student_no, file_id),
            )
            flash("个人资料文件已上传。")
        return redirect(url_for("student_media"))

    files = query_all(
        """
        SELECT mf.*
        FROM student_profile_files spf
        JOIN media_files mf ON spf.file_id=mf.file_id
        WHERE spf.student_no=%s
        ORDER BY mf.created_at DESC
        """,
        (student_no,),
    )
    return render_template("student/media.html", files=files)


@app.route("/student/transfers", methods=["GET", "POST"])
@login_required("student")
def student_transfers():
    student_no = current_student_no()
    student = get_student(student_no)
    target_majors = query_all(
        """
        SELECT major_id, major_name
        FROM majors
        WHERE college_id=%s AND major_id<>%s
        ORDER BY major_name
        """,
        (student["college_id"], student["major_id"]),
    )
    if request.method == "POST":
        target_major_id = request.form["target_major_id"]
        # 原 Flask 后端逻辑保留用于对照：
        # target = query_one(
        #     """
        #     SELECT *
        #     FROM majors
        #     WHERE major_id=%s AND college_id=%s AND major_id<>%s
        #     """,
        #     (target_major_id, student["college_id"], student["major_id"]),
        # )
        # if not target:
        #     flash("申请专业不存在，或不属于当前学院，不能提交。")
        #     return redirect(url_for("student_transfers"))
        # execute(
        #     """
        #     INSERT INTO major_transfer_applications
        #     (student_no, old_major_id, target_major_id, reason, related_grades)
        #     VALUES (%s, %s, %s, %s, %s)
        #     """,
        #     (
        #         student_no,
        #         student["major_id"],
        #         target_major_id,
        #         request.form["reason"].strip(),
        #         request.form.get("related_grades", "").strip(),
        #     ),
        # )
        try:
            result = call_procedure_one(
                "sp_submit_major_transfer",
                [
                    student_no,
                    target_major_id,
                    request.form["reason"].strip(),
                    request.form.get("related_grades", "").strip(),
                ],
            )
            application_id = result["application_id"]
            for upload in request.files.getlist("materials"):
                if upload and upload.filename:
                    file_id = save_media_file(
                        upload,
                        owner_type="transfer_application",
                        owner_id=application_id,
                        file_category="转专业材料",
                        description="转专业申请附件",
                    )
                    execute(
                        """
                        INSERT INTO transfer_application_files (application_id, file_id)
                        VALUES (%s, %s)
                        """,
                        (application_id, file_id),
                    )
            flash("转专业申请已提交。")
        except mysql.connector.Error as exc:
            flash(exc.msg or "转专业申请提交失败。")
        return redirect(url_for("student_transfers"))
    applications = query_all(
        """
        SELECT a.*, old_m.major_name AS old_major, target_m.major_name AS target_major
        FROM major_transfer_applications a
        JOIN majors old_m ON a.old_major_id=old_m.major_id
        JOIN majors target_m ON a.target_major_id=target_m.major_id
        WHERE a.student_no=%s
        ORDER BY a.apply_time DESC
        """,
        (student_no,),
    )
    transfer_files = {}
    if applications:
        placeholders = ", ".join(["%s"] * len(applications))
        files = query_all(
            f"""
            SELECT taf.application_id, mf.*
            FROM transfer_application_files taf
            JOIN media_files mf ON taf.file_id=mf.file_id
            WHERE taf.application_id IN ({placeholders})
            ORDER BY mf.created_at DESC
            """,
            [a["application_id"] for a in applications],
        )
        for media in files:
            transfer_files.setdefault(media["application_id"], []).append(media)
    return render_template(
        "student/transfers.html",
        student=student,
        target_majors=target_majors,
        applications=applications,
        transfer_files=transfer_files,
    )


@app.route("/admin")
@login_required("admin")
def admin_dashboard():
    stats = {
        "students": query_one("SELECT COUNT(*) AS total FROM students")["total"],
        "courses": query_one("SELECT COUNT(*) AS total FROM courses")["total"],
        "pending": query_one(
            "SELECT COUNT(*) AS total FROM major_transfer_applications WHERE review_status='待审核'"
        )["total"],
    }
    return render_template("admin/dashboard.html", stats=stats)


@app.route("/admin/students", methods=["GET", "POST"])
@login_required("admin")
def admin_students():
    if request.method == "POST":
        user_id = execute(
            "INSERT INTO users (account, password, role) VALUES (%s, %s, 'student')",
            (request.form["student_no"].strip(), request.form.get("password", "123456")),
        )
        execute(
            """
            INSERT INTO students
            (student_no, user_id, class_id, name, gender, political_status,
             id_card, native_place, phone, email, address, enrollment_date, school_years)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                request.form["student_no"].strip(),
                user_id,
                request.form["class_id"],
                request.form["name"].strip(),
                request.form["gender"],
                request.form.get("political_status", "").strip(),
                request.form["id_card"].strip(),
                request.form.get("native_place", "").strip(),
                request.form.get("phone", "").strip(),
                request.form.get("email", "").strip(),
                request.form.get("address", "").strip(),
                request.form["enrollment_date"],
                request.form["school_years"],
            ),
        )
        flash("学生已添加。")
        return redirect(url_for("admin_students"))

    keyword = request.args.get("keyword", "").strip()
    params = []
    where = ""
    if keyword:
        where = """
        WHERE s.student_no LIKE %s OR s.name LIKE %s OR m.major_name LIKE %s
              OR cl.class_name LIKE %s OR co.college_name LIKE %s
        """
        params = [f"%{keyword}%"] * 5
    students = query_all(STUDENT_WITH_ORG_SQL + f" {where} ORDER BY s.student_no", params)
    return render_template(
        "admin/students.html",
        students=students,
        keyword=keyword,
        class_options=get_class_options(),
    )


@app.post("/admin/students/<student_no>/update")
@login_required("admin")
def admin_update_student(student_no):
    execute(
        """
        UPDATE students
        SET name=%s, gender=%s, class_id=%s, phone=%s, email=%s, address=%s
        WHERE student_no=%s
        """,
        (
            request.form["name"].strip(),
            request.form["gender"],
            request.form["class_id"],
            request.form.get("phone", "").strip(),
            request.form.get("email", "").strip(),
            request.form.get("address", "").strip(),
            student_no,
        ),
    )
    flash("学生信息已更新。")
    return redirect(url_for("admin_students"))


@app.route("/admin/courses", methods=["GET", "POST"])
@login_required("admin")
def admin_courses():
    if request.method == "POST":
        execute(
            """
            INSERT INTO courses
            (course_no, course_name, credit, hours, college_id, term, prerequisite)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
              course_name=VALUES(course_name),
              credit=VALUES(credit),
              hours=VALUES(hours),
              college_id=VALUES(college_id),
              term=VALUES(term),
              prerequisite=VALUES(prerequisite)
            """,
            (
                request.form["course_no"].strip(),
                request.form["course_name"].strip(),
                request.form["credit"],
                request.form["hours"],
                request.form["college_id"],
                request.form["term"].strip(),
                request.form.get("prerequisite", "").strip() or None,
            ),
        )
        flash("课程信息已保存。")
        return redirect(url_for("admin_courses"))
    courses = query_all(
        """
        SELECT c.*, co.college_name AS college
        FROM courses c
        JOIN colleges co ON c.college_id=co.college_id
        ORDER BY c.term, c.course_no
        """
    )
    return render_template("admin/courses.html", courses=courses, colleges=get_colleges())


@app.route("/admin/grades", methods=["GET", "POST"])
@login_required("admin")
def admin_grades():
    if request.method == "POST":
        execute(
            """
            INSERT INTO grades (student_no, course_no, score, term)
            VALUES (%s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE score=VALUES(score)
            """,
            (
                request.form["student_no"].strip(),
                request.form["course_no"].strip(),
                request.form["score"],
                request.form["term"].strip(),
            ),
        )
        flash("成绩已保存。")
        return redirect(url_for("admin_grades"))
    grades = query_all(
        """
        SELECT g.*, s.name, c.course_name, c.credit
        FROM grades g
        JOIN students s ON g.student_no=s.student_no
        JOIN courses c ON g.course_no=c.course_no
        ORDER BY g.term DESC, g.student_no
        """
    )
    return render_template("admin/grades.html", grades=grades)


@app.route("/admin/records", methods=["GET", "POST"])
@login_required("admin")
def admin_records():
    if request.method == "POST":
        execute(
            """
            INSERT INTO rewards_punishments
            (student_no, record_type, name, record_time, reason, content, organization)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                request.form["student_no"].strip(),
                request.form["record_type"],
                request.form["name"].strip(),
                request.form["record_time"],
                request.form.get("reason", "").strip(),
                request.form.get("content", "").strip(),
                request.form.get("organization", "").strip(),
            ),
        )
        flash("奖惩记录已添加。")
        return redirect(url_for("admin_records"))
    records = query_all(
        """
        SELECT r.*, s.name AS student_name
        FROM rewards_punishments r
        JOIN students s ON r.student_no=s.student_no
        ORDER BY r.record_time DESC
        """
    )
    return render_template("admin/records.html", records=records)


@app.post("/admin/records/<int:record_id>/delete")
@login_required("admin")
def admin_delete_record(record_id):
    execute("DELETE FROM rewards_punishments WHERE record_id=%s", (record_id,))
    flash("奖惩记录已删除。")
    return redirect(url_for("admin_records"))


@app.route("/admin/exams", methods=["GET", "POST"])
@login_required("admin")
def admin_exams():
    if request.method == "POST":
        execute(
            """
            INSERT INTO physical_exam_slots (exam_time, location, capacity, notes)
            VALUES (%s, %s, %s, %s)
            """,
            (
                request.form["exam_time"],
                request.form["location"].strip(),
                request.form["capacity"],
                request.form.get("notes", "").strip(),
            ),
        )
        flash("体检可预约时段已发布。")
        return redirect(url_for("admin_exams"))
    slots = query_all(
        """
        SELECT sl.*,
               sl.capacity - fn_exam_slot_remaining(sl.slot_id) AS booked_count,
               fn_exam_slot_remaining(sl.slot_id) AS remaining_count
        FROM physical_exam_slots sl
        ORDER BY sl.exam_time DESC
        """
    )
    appointments = query_all(
        """
        SELECT ap.*, sl.exam_time, sl.location, s.name
        FROM physical_exam_appointments ap
        JOIN physical_exam_slots sl ON ap.slot_id=sl.slot_id
        JOIN students s ON ap.student_no=s.student_no
        ORDER BY sl.exam_time DESC, ap.created_at DESC
        """
    )
    exam_files = files_by_owner_ids(
        [a["appointment_id"] for a in appointments],
        "exam_appointment_files",
        "appointment_id",
    )
    return render_template("admin/exams.html", slots=slots, appointments=appointments, exam_files=exam_files)


@app.route("/admin/media")
@login_required("admin")
def admin_media():
    owner_type = request.args.get("owner_type", "").strip()
    file_category = request.args.get("file_category", "").strip()
    conditions = []
    params = []
    if owner_type:
        conditions.append("mf.owner_type=%s")
        params.append(owner_type)
    if file_category:
        conditions.append("mf.file_category=%s")
        params.append(file_category)
    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    files = query_all(
        f"""
        SELECT mf.*, u.account AS uploader_account
        FROM media_files mf
        JOIN users u ON mf.uploaded_by=u.user_id
        {where}
        ORDER BY mf.created_at DESC
        """,
        params,
    )
    return render_template(
        "admin/media.html",
        files=files,
        owner_type=owner_type,
        file_category=file_category,
    )


@app.post("/admin/exams/<int:appointment_id>/complete")
@login_required("admin")
def admin_complete_exam(appointment_id):
    report = request.files.get("report_file")
    fields = [
        "appointment_status=%s",
        "result_summary=%s",
    ]
    params = [
        request.form["appointment_status"],
        request.form.get("result_summary", "").strip() or None,
    ]
    # 原 Flask 后端逻辑保留用于对照：
    # fields.append("completed_at=CASE WHEN %s='已完成' THEN NOW() ELSE completed_at END")
    # params.append(request.form["appointment_status"])
    # 现在完成时间由数据库触发器 trg_exam_completed_time 自动维护。
    if report and report.filename:
        file_id = save_media_file(
            report,
            owner_type="exam_appointment",
            owner_id=appointment_id,
            file_category="体检报告",
            description="体检报告",
        )
        execute(
            """
            INSERT INTO exam_appointment_files (appointment_id, file_id)
            VALUES (%s, %s)
            """,
            (appointment_id, file_id),
        )
    params.append(appointment_id)
    execute(
        f"UPDATE physical_exam_appointments SET {', '.join(fields)} WHERE appointment_id=%s",
        params,
    )
    flash("体检预约状态和报告信息已更新。")
    return redirect(url_for("admin_exams"))


@app.route("/admin/transfers")
@login_required("admin")
def admin_transfers():
    applications = query_all(
        """
        SELECT a.*, s.name, old_m.major_name AS old_major, target_m.major_name AS target_major,
               co.college_name AS college
        FROM major_transfer_applications a
        JOIN students s ON a.student_no=s.student_no
        JOIN majors old_m ON a.old_major_id=old_m.major_id
        JOIN majors target_m ON a.target_major_id=target_m.major_id
        JOIN colleges co ON old_m.college_id=co.college_id
        ORDER BY a.apply_time DESC
        """
    )
    transfer_files = {}
    if applications:
        placeholders = ", ".join(["%s"] * len(applications))
        files = query_all(
            f"""
            SELECT taf.application_id, mf.*
            FROM transfer_application_files taf
            JOIN media_files mf ON taf.file_id=mf.file_id
            WHERE taf.application_id IN ({placeholders})
            ORDER BY mf.created_at DESC
            """,
            [a["application_id"] for a in applications],
        )
        for media in files:
            transfer_files.setdefault(media["application_id"], []).append(media)
    return render_template("admin/transfers.html", applications=applications, transfer_files=transfer_files)


@app.post("/admin/transfers/<int:application_id>/review")
@login_required("admin")
def admin_review_transfer(application_id):
    execute(
        """
        UPDATE major_transfer_applications
        SET review_status=%s, review_opinion=%s
        WHERE application_id=%s
        """,
        (request.form["review_status"], request.form.get("review_opinion", "").strip(), application_id),
    )
    flash("申请审核状态已更新。")
    return redirect(url_for("admin_transfers"))


if __name__ == "__main__":
    app.run(debug=True)
