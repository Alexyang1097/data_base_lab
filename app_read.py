# ===================== 1. 导入需要的工具包（相当于拿现成工具）=====================
# os：操作系统工具，用来读取配置文件里的账号密码
import os
# wraps：配合权限校验功能使用，固定写法
from functools import wraps

# mysql.connector：Python连接MySQL数据库的工具，用来读写数据库数据
import mysql.connector
# dotenv：读取 .env 配置文件（把数据库账号密码单独放文件，不写死在代码里）
from dotenv import load_dotenv
# flask核心工具：搭建网站、跳转页面、存登录状态、网页提示、接收表单数据
from flask import Flask, flash, redirect, render_template, request, session, url_for

# ===================== 2. 加载配置文件 & 初始化网站 =====================
# 读取项目里的 .env 配置文件（数据库地址、账号、密码、网站密钥都存在这里）
load_dotenv()

# 创建一个Flask网站实例，整个网站从这里开始
app = Flask(__name__)

# 网站密钥：用来加密登录状态(session)，防止别人篡改登录信息
# 优先从.env文件读取，读不到就用默认值 dev-secret-key
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key")

# ===================== 3. 数据库通用工具函数（所有功能都要读写数据库，统一封装）=====================
# 【函数作用】创建并返回一个MySQL数据库连接
# 每次要查/改数据，先调用这个函数连上数据库
def get_db():
    # 从.env配置文件读取数据库信息，没有则使用默认本地配置
    conn = mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),    # 数据库地址：127.0.0.1 代表本地电脑
        port=int(os.getenv("MYSQL_PORT", "3306")),    # 数据库端口，MySQL默认都是3306
        user=os.getenv("MYSQL_USER", "root"),         # 数据库登录用户名，默认root
        password=os.getenv("MYSQL_PASSWORD", "123456"),# 数据库密码
        database=os.getenv("MYSQL_DATABASE", "student_status_system"), # 要使用的数据库名
    )
    # 返回数据库连接对象
    return conn

# 【函数作用】查询多条数据（比如查所有学生、所有课程）
# sql：要执行的查询语句；params：语句里需要填充的参数
def query_all(sql, params=None):
    # 1. 连接数据库
    conn = get_db()
    # 2. 创建游标（相当于数据库的“操作手柄”，用来执行指令）
    # dictionary=True：查询结果以 字典形式返回，方便读取字段
    cur = conn.cursor(dictionary=True)
    # 3. 执行查询语句，params为空就传空元组
    cur.execute(sql, params or ())
    # 4. 取出所有查询结果
    rows = cur.fetchall()
    # 5. 关闭游标、关闭数据库连接（用完必须关，避免占用资源）
    cur.close()
    conn.close()
    # 6. 返回查询到的所有数据
    return rows

# 【函数作用】查询单条数据（比如查当前登录人的信息、单个学生）
def query_one(sql, params=None):
    # 先调用上面查多条数据的函数
    rows = query_all(sql, params)
    # 如果查到数据，返回第一条；没查到返回空
    return rows[0] if rows else None

# 【函数作用】执行增/改/删操作（添加学生、修改信息、删除记录、提交申请）
def execute(sql, params=None):
    # 1. 连接数据库
    conn = get_db()
    cur = conn.cursor()
    # 2. 执行增删改SQL语句
    cur.execute(sql, params or ())
    # 3. 提交修改（MySQL必须commit，数据才会真正保存）
    conn.commit()
    # 4. 获取刚插入数据的自增ID（新增账号/记录时用到）
    last_id = cur.lastrowid
    # 5. 关闭连接
    cur.close()
    conn.close()
    # 返回新增数据的ID
    return last_id

# ===================== 4. 权限校验工具：登录+角色判断（核心安全功能）=====================
# 装饰器：用来给页面加“门禁”
# 作用：访问页面前，先检查「是否登录」「是否拥有对应角色权限」
def login_required(role=None):
    # 外层函数接收指定角色：student(学生) / admin(管理员)
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            # 第一步：判断是否登录 —— session里没有user_id = 未登录
            if "user_id" not in session:
                # 跳转到登录页面
                return redirect(url_for("login"))
            # 第二步：判断角色权限 —— 指定了角色，但当前用户角色不匹配
            if role and session.get("role") != role:
                # 网页弹出提示
                flash("没有访问权限。")
                # 跳转到首页
                return redirect(url_for("index"))
            # 校验通过，正常打开页面
            return view(*args, **kwargs)
        return wrapped
    return decorator

# 【工具函数】获取当前登录学生的学号
# 学生所有功能都需要用到自己学号，单独封装简化代码
def current_student_no():
    # 从登录会话(session)中取出账号（学生账号就是学号）
    return session.get("account")

# ===================== 5. 所有网页路由（访问地址 + 对应功能逻辑）=====================
# 路由规则：@app.route("网页地址")
# 例：浏览器输入 127.0.0.1:5000/  就会执行下面 index 函数

# 首页路由：访问网站根地址 /
@app.route("/")
def index():
    # 判断当前登录用户角色，自动跳转对应主页
    if session.get("role") == "admin":
        # 管理员 → 跳转到管理员仪表盘
        return redirect(url_for("admin_dashboard"))
    if session.get("role") == "student":
        # 学生 → 跳转到学生仪表盘
        return redirect(url_for("student_dashboard"))
    # 未登录 → 跳转到登录页
    return redirect(url_for("login"))

# 登录页面路由：地址 /login，支持打开页面(GET) 和 提交账号密码(POST)
@app.route("/login", methods=["GET", "POST"])
def login():
    # 如果是【提交表单】操作（输入账号密码点登录）
    if request.method == "POST":
        # 从网页表单中获取输入的账号、密码，去掉首尾空格
        account = request.form["account"].strip()
        password = request.form["password"]
        
        # 去数据库查询：是否存在该账号+密码的用户
        user = query_one(
            "SELECT * FROM users WHERE account=%s AND password=%s",
            (account, password),
        )
        
        # 数据库没查到 → 账号或密码错误
        if not user:
            flash("账号或密码错误。")  # 网页提示
            return render_template("login.html")  # 重新返回登录页面
        
        # 登录成功：清空旧会话，写入新的登录信息
        session.clear()
        session["user_id"] = user["user_id"]   # 存入用户ID
        session["account"] = user["account"]   # 存入账号
        session["role"] = user["role"]         # 存入角色（学生/管理员）
        # 跳转到首页（首页会自动根据角色分流）
        return redirect(url_for("index"))
    
    # 如果是【单纯打开页面】，返回登录HTML页面
    return render_template("login.html")

# 登出路由：地址 /logout
@app.route("/logout")
def logout():
    session.clear()  # 清空登录信息，退出登录
    flash("已退出登录。")
    return redirect(url_for("login"))  # 回到登录页

# -------------------- 以下是【学生端】所有页面路由 --------------------
# 学生主页：/student ，必须是学生角色才能访问
@app.route("/student")
@login_required("student")  # 门禁：仅登录且角色为学生可进入
def student_dashboard():
    # 根据当前学号，查询该学生的全部基本信息
    student = query_one("SELECT * FROM students WHERE student_no=%s", (current_student_no(),))
    # 把学生数据传给前端页面，渲染展示
    return render_template("student/dashboard.html", student=student)

# 学生个人资料页：查看+修改个人非核心信息（电话、邮箱、地址）
@app.route("/student/profile", methods=["GET", "POST"])
@login_required("student")
def student_profile():
    student_no = current_student_no()  # 获取当前学生学号
    
    # 提交修改信息（POST）
    if request.method == "POST":
        # 执行SQL：更新学生电话、邮箱、地址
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
        # 修改完成，刷新当前页面
        return redirect(url_for("student_profile"))
    
    # 打开页面（GET）：查询并展示当前学生信息
    student = query_one("SELECT * FROM students WHERE student_no=%s", (student_no,))
    return render_template("student/profile.html", student=student)

# 学生奖惩记录查询页
@app.route("/student/records")
@login_required("student")
def student_records():
    # 查询当前学生的所有奖惩记录，按时间倒序（新记录在前）
    records = query_all(
        "SELECT * FROM rewards_punishments WHERE student_no=%s ORDER BY record_time DESC",
        (current_student_no(),),
    )
    return render_template("student/records.html", records=records)

# 学生课程计划页面：查询课程、添加个人课程计划
@app.route("/student/courses", methods=["GET", "POST"])
@login_required("student")
def student_courses():
    student_no = current_student_no()
    # 提交操作：添加课程到个人计划
    if request.method == "POST":
        # 插入课程计划，IGNORE 避免重复添加同一课程
        execute(
            "INSERT IGNORE INTO course_plans (student_no, course_no, term) VALUES (%s, %s, %s)",
            (student_no, request.form["course_no"], request.form["term"]),
        )
        flash("课程已加入个人计划。")
        return redirect(url_for("student_courses"))

    # 接收搜索关键词、学期筛选条件
    keyword = request.args.get("keyword", "").strip()
    term = request.args.get("term", "").strip()
    conditions = []   # 存放查询条件
    params = []       # 存放查询参数

    # 按课程号/课程名模糊搜索
    if keyword:
        conditions.append("(course_no LIKE %s OR course_name LIKE %s)")
        params.extend([f"%{keyword}%", f"%{keyword}%"])
    # 按学期筛选
    if term:
        conditions.append("term LIKE %s")
        params.append(f"%{term}%")
    
    # 拼接完整查询语句
    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    # 查询所有符合条件的课程
    courses = query_all(f"SELECT * FROM courses {where} ORDER BY term, course_no", params)
    # 查询当前学生已添加的个人课程计划（关联课程表展示详情）
    plans = query_all(
        """
        SELECT p.plan_id, p.term, c.*
        FROM course_plans p
        JOIN courses c ON p.course_no=c.course_no
        WHERE p.student_no=%s
        ORDER BY p.term, c.course_no
        """,
        (student_no,),
    )
    # 把数据传给前端页面
    return render_template("student/courses.html", courses=courses, plans=plans, keyword=keyword, term=term)

# 删除个人课程计划（单独POST接口）
@app.post("/student/courses/<int:plan_id>/delete")
@login_required("student")
def student_delete_plan(plan_id):
    # 根据计划ID+学号删除对应课程计划
    execute(
        "DELETE FROM course_plans WHERE plan_id=%s AND student_no=%s",
        (plan_id, current_student_no()),
    )
    flash("已从个人计划移除课程。")
    return redirect(url_for("student_courses"))

# 学生成绩查询页
@app.route("/student/grades")
@login_required("student")
def student_grades():
    # 关联成绩表+课程表，查询当前学生所有成绩、课程名、学分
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

# 体检页面：查看体检安排、报名体检
@app.route("/student/exams", methods=["GET", "POST"])
@login_required("student")
def student_exams():
    student_no = current_student_no()
    # 提交报名操作
    if request.method == "POST":
        # 修改报名状态为「已报名」
        execute(
            "UPDATE physical_exams SET signup_status='已报名' WHERE exam_id=%s AND student_no=%s",
            (request.form["exam_id"], student_no),
        )
        flash("体检报名成功。")
        return redirect(url_for("student_exams"))
    # 查询当前学生所有体检记录/安排
    exams = query_all(
        "SELECT * FROM physical_exams WHERE student_no=%s ORDER BY exam_time DESC",
        (student_no,),
    )
    return render_template("student/exams.html", exams=exams)

# 转专业申请页面：提交申请、查看历史申请
@app.route("/student/transfers", methods=["GET", "POST"])
@login_required("student")
def student_transfers():
    student_no = current_student_no()
    # 查询学生本人信息（取出原专业）
    student = query_one("SELECT * FROM students WHERE student_no=%s", (student_no,))
    # 提交转专业申请
    if request.method == "POST":
        # 插入一条转专业申请记录到数据库
        execute(
            """
            INSERT INTO major_transfer_applications
            (student_no, old_major, target_major, reason, related_grades)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                student_no,
                student["major"],
                request.form["target_major"].strip(),
                request.form["reason"].strip(),
                request.form.get("related_grades", "").strip(),
            ),
        )
        flash("转专业申请已提交。")
        return redirect(url_for("student_transfers"))
    # 查询该学生所有历史转专业申请
    applications = query_all(
        "SELECT * FROM major_transfer_applications WHERE student_no=%s ORDER BY apply_time DESC",
        (student_no,),
    )
    return render_template("student/transfers.html", student=student, applications=applications)

# -------------------- 以下是【管理员端】所有页面路由 --------------------
# 管理员首页/数据仪表盘
@app.route("/admin")
@login_required("admin")  # 门禁：仅管理员可进入
def admin_dashboard():
    # 统计数据：学生总数、课程总数、待审核转专业申请数
    stats = {
        "students": query_one("SELECT COUNT(*) AS total FROM students")["total"],
        "courses": query_one("SELECT COUNT(*) AS total FROM courses")["total"],
        "pending": query_one(
            "SELECT COUNT(*) AS total FROM major_transfer_applications WHERE review_status='待审核'"
        )["total"],
    }
    return render_template("admin/dashboard.html", stats=stats)

# 管理员-学生管理：新增、查询学生
@app.route("/admin/students", methods=["GET", "POST"])
@login_required("admin")
def admin_students():
    # 新增学生操作
    if request.method == "POST":
        # 第一步：先在用户账号表(users)创建登录账号，角色为学生
        user_id = execute(
            "INSERT INTO users (account, password, role) VALUES (%s, %s, 'student')",
            (request.form["student_no"].strip(), request.form.get("password", "123456")),
        )
        # 第二步：在学生信息表(students)插入完整学生资料，关联上面生成的user_id
        execute(
            """
            INSERT INTO students
            (student_no, user_id, name, gender, college, major, class_name, political_status,
             id_card, native_place, phone, email, address, enrollment_date, school_years)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                request.form["student_no"].strip(),
                user_id,
                request.form["name"].strip(),
                request.form["gender"],
                request.form["college"].strip(),
                request.form["major"].strip(),
                request.form["class_name"].strip(),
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
    # 按关键词搜索学生（学号、姓名、专业、班级）
    keyword = request.args.get("keyword", "").strip()
    if keyword:
        students = query_all(
            """
            SELECT * FROM students
            WHERE student_no LIKE %s OR name LIKE %s OR major LIKE %s OR class_name LIKE %s
            ORDER BY student_no
            """,
            (f"%{keyword}%", f"%{keyword}%", f"%{keyword}%", f"%{keyword}%"),
        )
    else:
        # 无关键词，查询所有学生
        students = query_all("SELECT * FROM students ORDER BY student_no")
    return render_template("admin/students.html", students=students, keyword=keyword)

# 管理员-修改学生信息
@app.post("/admin/students/<student_no>/update")
@login_required("admin")
def admin_update_student(student_no):
    # 根据学号更新学生信息
    execute(
        """
        UPDATE students
        SET name=%s, gender=%s, college=%s, major=%s, class_name=%s, phone=%s, email=%s, address=%s
        WHERE student_no=%s
        """,
        (
            request.form["name"].strip(),
            request.form["gender"],
            request.form["college"].strip(),
            request.form["major"].strip(),
            request.form["class_name"].strip(),
            request.form.get("phone", "").strip(),
            request.form.get("email", "").strip(),
            request.form.get("address", "").strip(),
            student_no,
        ),
    )
    flash("学生信息已更新。")
    return redirect(url_for("admin_students"))

# 管理员-课程管理：新增/编辑课程
@app.route("/admin/courses", methods=["GET", "POST"])
@login_required("admin")
def admin_courses():
    # 提交：新增或修改课程（存在则更新，不存在则新增）
    if request.method == "POST":
        execute(
            """
            INSERT INTO courses
            (course_no, course_name, credit, hours, college, term, prerequisite)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
              course_name=VALUES(course_name),
              credit=VALUES(credit),
              hours=VALUES(hours),
              college=VALUES(college),
              term=VALUES(term),
              prerequisite=VALUES(prerequisite)
            """,
            (
                request.form["course_no"].strip(),
                request.form["course_name"].strip(),
                request.form["credit"],
                request.form["hours"],
                request.form["college"].strip(),
                request.form["term"].strip(),
                request.form.get("prerequisite", "").strip() or None,
            ),
        )
        flash("课程信息已保存。")
        return redirect(url_for("admin_courses"))
    # 查询所有课程
    courses = query_all("SELECT * FROM courses ORDER BY term, course_no")
    return render_template("admin/courses.html", courses=courses)

# 管理员-成绩管理：录入/修改学生成绩
@app.route("/admin/grades", methods=["GET", "POST"])
@login_required("admin")
def admin_grades():
    # 提交：录入/更新成绩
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
    # 关联多表，查询所有学生成绩+姓名+课程名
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

# 管理员-奖惩记录管理：新增奖惩
@app.route("/admin/records", methods=["GET", "POST"])
@login_required("admin")
def admin_records():
    # 提交：新增一条奖惩记录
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
    # 查询所有奖惩记录，并关联学生姓名
    records = query_all(
        """
        SELECT r.*, s.name AS student_name
        FROM rewards_punishments r
        JOIN students s ON r.student_no=s.student_no
        ORDER BY r.record_time DESC
        """
    )
    return render_template("admin/records.html", records=records)

# 管理员-删除奖惩记录
@app.post("/admin/records/<int:record_id>/delete")
@login_required("admin")
def admin_delete_record(record_id):
    execute("DELETE FROM rewards_punishments WHERE record_id=%s", (record_id,))
    flash("奖惩记录已删除。")
    return redirect(url_for("admin_records"))

# 管理员-体检管理：发布体检安排、录入结果
@app.route("/admin/exams", methods=["GET", "POST"])
@login_required("admin")
def admin_exams():
    # 提交：新增体检安排
    if request.method == "POST":
        execute(
            """
            INSERT INTO physical_exams
            (student_no, exam_time, location, notes, signup_status, result)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                request.form["student_no"].strip(),
                request.form["exam_time"],
                request.form["location"].strip(),
                request.form.get("notes", "").strip(),
                request.form.get("signup_status", "未报名"),
                request.form.get("result", "").strip() or None,
            ),
        )
        flash("体检安排已发布。")
        return redirect(url_for("admin_exams"))
    # 查询所有体检记录+学生姓名
    exams = query_all(
        """
        SELECT e.*, s.name
        FROM physical_exams e
        JOIN students s ON e.student_no=s.student_no
        ORDER BY e.exam_time DESC
        """
    )
    return render_template("admin/exams.html", exams=exams)

# 管理员-更新体检结果/报名状态
@app.post("/admin/exams/<int:exam_id>/result")
@login_required("admin")
def admin_exam_result(exam_id):
    execute(
        "UPDATE physical_exams SET result=%s, signup_status=%s WHERE exam_id=%s",
        (request.form.get("result", "").strip(), request.form["signup_status"], exam_id),
    )
    flash("体检结果已更新。")
    return redirect(url_for("admin_exams"))

# 管理员-查看所有转专业申请
@app.route("/admin/transfers")
@login_required("admin")
def admin_transfers():
    # 查询所有转专业申请+学生姓名
    applications = query_all(
        """
        SELECT a.*, s.name
        FROM major_transfer_applications a
        JOIN students s ON a.student_no=s.student_no
        ORDER BY a.apply_time DESC
        """
    )
    return render_template("admin/transfers.html", applications=applications)

# 管理员-审核转专业申请（通过/驳回、填写意见）
@app.post("/admin/transfers/<int:application_id>/review")
@login_required("admin")
def admin_review_transfer(application_id):
    # 更新申请状态和审核意见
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

# ===================== 程序入口：运行网站 =====================
if __name__ == "__main__":
    # 启动Flask网站，debug=True 开启调试模式（代码改了自动重启，小白开发专用）
    app.run(debug=True)