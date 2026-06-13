DROP DATABASE IF EXISTS student_status_system;
CREATE DATABASE student_status_system DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE student_status_system;

CREATE TABLE users (
  user_id INT PRIMARY KEY AUTO_INCREMENT,
  account VARCHAR(32) NOT NULL UNIQUE,
  password VARCHAR(255) NOT NULL,
  role ENUM('student', 'admin') NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE colleges (
  college_id INT PRIMARY KEY AUTO_INCREMENT,
  college_name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE majors (
  major_id INT PRIMARY KEY AUTO_INCREMENT,
  college_id INT NOT NULL,
  major_name VARCHAR(100) NOT NULL,
  UNIQUE KEY uk_major (college_id, major_name),
  FOREIGN KEY (college_id) REFERENCES colleges(college_id)
);

CREATE TABLE classes (
  class_id INT PRIMARY KEY AUTO_INCREMENT,
  major_id INT NOT NULL,
  class_name VARCHAR(50) NOT NULL,
  enrollment_year YEAR NOT NULL,
  UNIQUE KEY uk_class (major_id, class_name),
  FOREIGN KEY (major_id) REFERENCES majors(major_id)
);

CREATE TABLE students (
  student_no VARCHAR(20) PRIMARY KEY,
  user_id INT NOT NULL UNIQUE,
  class_id INT NOT NULL,
  name VARCHAR(50) NOT NULL,
  gender ENUM('男', '女') NOT NULL,
  political_status VARCHAR(50),
  id_card VARCHAR(18) NOT NULL,
  native_place VARCHAR(100),
  phone VARCHAR(30),
  email VARCHAR(100),
  address VARCHAR(255),
  enrollment_date DATE NOT NULL,
  school_years TINYINT NOT NULL,
  FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
  FOREIGN KEY (class_id) REFERENCES classes(class_id)
);

CREATE TABLE rewards_punishments (
  record_id INT PRIMARY KEY AUTO_INCREMENT,
  student_no VARCHAR(20) NOT NULL,
  record_type ENUM('奖励', '处分') NOT NULL,
  name VARCHAR(100) NOT NULL,
  record_time DATE NOT NULL,
  reason VARCHAR(255),
  content TEXT,
  organization VARCHAR(100),
  FOREIGN KEY (student_no) REFERENCES students(student_no) ON DELETE CASCADE
);

CREATE TABLE courses (
  course_no VARCHAR(20) PRIMARY KEY,
  course_name VARCHAR(100) NOT NULL,
  credit DECIMAL(3,1) NOT NULL,
  hours INT NOT NULL,
  college_id INT NOT NULL,
  term VARCHAR(20) NOT NULL,
  prerequisite VARCHAR(100),
  FOREIGN KEY (college_id) REFERENCES colleges(college_id)
);

CREATE TABLE course_plans (
  plan_id INT PRIMARY KEY AUTO_INCREMENT,
  student_no VARCHAR(20) NOT NULL,
  course_no VARCHAR(20) NOT NULL,
  term VARCHAR(20) NOT NULL,
  UNIQUE KEY uk_plan (student_no, course_no, term),
  FOREIGN KEY (student_no) REFERENCES students(student_no) ON DELETE CASCADE,
  FOREIGN KEY (course_no) REFERENCES courses(course_no) ON DELETE CASCADE
);

CREATE TABLE grades (
  grade_id INT PRIMARY KEY AUTO_INCREMENT,
  student_no VARCHAR(20) NOT NULL,
  course_no VARCHAR(20) NOT NULL,
  score DECIMAL(5,2) NOT NULL,
  term VARCHAR(20) NOT NULL,
  UNIQUE KEY uk_grade (student_no, course_no, term),
  FOREIGN KEY (student_no) REFERENCES students(student_no) ON DELETE CASCADE,
  FOREIGN KEY (course_no) REFERENCES courses(course_no) ON DELETE CASCADE
);

CREATE TABLE media_files (
  file_id INT PRIMARY KEY AUTO_INCREMENT,
  owner_type ENUM('student_profile', 'transfer_application', 'exam_appointment', 'course', 'system') NOT NULL,
  owner_id VARCHAR(32) NOT NULL,
  uploaded_by INT NOT NULL,
  file_category ENUM('证件照', '证明材料', '转专业材料', '体检报告', '图片', '视频', '文档') NOT NULL,
  original_name VARCHAR(255) NOT NULL,
  stored_name VARCHAR(255) NOT NULL UNIQUE,
  mime_type VARCHAR(120),
  file_size BIGINT NOT NULL DEFAULT 0,
  description VARCHAR(255),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (uploaded_by) REFERENCES users(user_id)
);

CREATE TABLE student_profile_files (
  student_no VARCHAR(20) NOT NULL,
  file_id INT NOT NULL,
  PRIMARY KEY (student_no, file_id),
  FOREIGN KEY (student_no) REFERENCES students(student_no) ON DELETE CASCADE,
  FOREIGN KEY (file_id) REFERENCES media_files(file_id) ON DELETE CASCADE
);

CREATE TABLE physical_exam_slots (
  slot_id INT PRIMARY KEY AUTO_INCREMENT,
  exam_time DATETIME NOT NULL,
  location VARCHAR(100) NOT NULL,
  capacity INT NOT NULL DEFAULT 30,
  notes VARCHAR(255),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE physical_exam_appointments (
  appointment_id INT PRIMARY KEY AUTO_INCREMENT,
  slot_id INT NOT NULL,
  student_no VARCHAR(20) NOT NULL,
  appointment_status ENUM('已预约', '已完成', '已取消') NOT NULL DEFAULT '已预约',
  result_summary VARCHAR(255),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  completed_at DATETIME,
  UNIQUE KEY uk_exam_appointment (slot_id, student_no),
  FOREIGN KEY (slot_id) REFERENCES physical_exam_slots(slot_id) ON DELETE CASCADE,
  FOREIGN KEY (student_no) REFERENCES students(student_no) ON DELETE CASCADE
);

CREATE TABLE exam_appointment_files (
  appointment_id INT NOT NULL,
  file_id INT NOT NULL,
  PRIMARY KEY (appointment_id, file_id),
  FOREIGN KEY (appointment_id) REFERENCES physical_exam_appointments(appointment_id) ON DELETE CASCADE,
  FOREIGN KEY (file_id) REFERENCES media_files(file_id) ON DELETE CASCADE
);

CREATE TABLE major_transfer_applications (
  application_id INT PRIMARY KEY AUTO_INCREMENT,
  student_no VARCHAR(20) NOT NULL,
  old_major_id INT NOT NULL,
  target_major_id INT NOT NULL,
  reason TEXT NOT NULL,
  related_grades VARCHAR(255),
  apply_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  review_status ENUM('待审核', '通过', '驳回') NOT NULL DEFAULT '待审核',
  review_opinion VARCHAR(255),
  FOREIGN KEY (student_no) REFERENCES students(student_no) ON DELETE CASCADE,
  FOREIGN KEY (old_major_id) REFERENCES majors(major_id),
  FOREIGN KEY (target_major_id) REFERENCES majors(major_id),
  CONSTRAINT chk_transfer_major_diff CHECK (old_major_id <> target_major_id)
);

CREATE TABLE transfer_application_files (
  application_id INT NOT NULL,
  file_id INT NOT NULL,
  PRIMARY KEY (application_id, file_id),
  FOREIGN KEY (application_id) REFERENCES major_transfer_applications(application_id) ON DELETE CASCADE,
  FOREIGN KEY (file_id) REFERENCES media_files(file_id) ON DELETE CASCADE
);

DELIMITER //

CREATE FUNCTION fn_exam_slot_remaining(p_slot_id INT)
RETURNS INT
READS SQL DATA
BEGIN
  DECLARE v_capacity INT DEFAULT 0;
  DECLARE v_booked INT DEFAULT 0;

  SELECT COALESCE((
    SELECT capacity
    FROM physical_exam_slots
    WHERE slot_id = p_slot_id
  ), 0) INTO v_capacity;

  SELECT COUNT(*) INTO v_booked
  FROM physical_exam_appointments
  WHERE slot_id = p_slot_id AND appointment_status <> '已取消';

  RETURN GREATEST(v_capacity - v_booked, 0);
END//

CREATE PROCEDURE sp_book_physical_exam(
  IN p_student_no VARCHAR(20),
  IN p_slot_id INT
)
BEGIN
  DECLARE v_capacity INT DEFAULT 0;
  DECLARE v_booked INT DEFAULT 0;
  DECLARE v_not_found BOOLEAN DEFAULT FALSE;

  DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = TRUE;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    RESIGNAL;
  END;

  START TRANSACTION;

  SELECT capacity INTO v_capacity
  FROM physical_exam_slots
  WHERE slot_id = p_slot_id
  FOR UPDATE;

  IF v_not_found THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '体检时段不存在。';
  END IF;

  SELECT COUNT(*) INTO v_booked
  FROM physical_exam_appointments
  WHERE slot_id = p_slot_id AND appointment_status <> '已取消';

  IF v_booked >= v_capacity THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该体检时段已约满。';
  END IF;

  INSERT INTO physical_exam_appointments (slot_id, student_no)
  VALUES (p_slot_id, p_student_no)
  ON DUPLICATE KEY UPDATE appointment_status='已预约';

  COMMIT;
END//

CREATE PROCEDURE sp_submit_major_transfer(
  IN p_student_no VARCHAR(20),
  IN p_target_major_id INT,
  IN p_reason TEXT,
  IN p_related_grades VARCHAR(255)
)
BEGIN
  DECLARE v_old_major_id INT;
  DECLARE v_college_id INT;
  DECLARE v_target_college_id INT;

  SELECT m.major_id, m.college_id
  INTO v_old_major_id, v_college_id
  FROM students s
  JOIN classes cl ON s.class_id=cl.class_id
  JOIN majors m ON cl.major_id=m.major_id
  WHERE s.student_no = p_student_no;

  SELECT (
    SELECT college_id
    FROM majors
    WHERE major_id = p_target_major_id
  ) INTO v_target_college_id;

  IF v_target_college_id IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '申请专业不存在。';
  END IF;

  IF v_old_major_id = p_target_major_id THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '不能申请当前专业。';
  END IF;

  IF v_college_id <> v_target_college_id THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '不能跨学院申请转专业。';
  END IF;

  INSERT INTO major_transfer_applications
  (student_no, old_major_id, target_major_id, reason, related_grades)
  VALUES (p_student_no, v_old_major_id, p_target_major_id, p_reason, p_related_grades);

  SELECT LAST_INSERT_ID() AS application_id;
END//

CREATE TRIGGER trg_exam_completed_time
BEFORE UPDATE ON physical_exam_appointments
FOR EACH ROW
BEGIN
  IF NEW.appointment_status = '已完成'
     AND OLD.appointment_status <> '已完成'
     AND NEW.completed_at IS NULL THEN
    SET NEW.completed_at = NOW();
  END IF;
END//

DELIMITER ;
