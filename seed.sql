USE student_status_system;

INSERT INTO users (account, password, role) VALUES
('admin', 'admin123', 'admin'),
('20230001', '123456', 'student'),
('20230002', '123456', 'student');

INSERT INTO colleges (college_id, college_name) VALUES
(1, '计算机学院'),
(2, '理学院'),
(3, '外国语学院');

INSERT INTO majors (major_id, college_id, major_name) VALUES
(1, 1, '软件工程'),
(2, 1, '数据科学与大数据技术'),
(3, 1, '计算机科学与技术'),
(4, 2, '数学与应用数学'),
(5, 3, '英语');

INSERT INTO classes (class_id, major_id, class_name, enrollment_year) VALUES
(1, 1, '软工2301', 2023),
(2, 2, '大数据2301', 2023),
(3, 3, '计科2301', 2023),
(4, 4, '数学2301', 2023),
(5, 5, '英语2301', 2023);

INSERT INTO students
(student_no, user_id, class_id, name, gender, political_status, id_card, native_place, phone, email, address, enrollment_date, school_years)
VALUES
('20230001', 2, 1, '张明', '男', '共青团员', '110101200501011234', '北京', '13800000001', 'zhangming@example.com', '学生公寓1号楼', '2023-09-01', 4),
('20230002', 3, 2, '李晴', '女', '群众', '110101200502021235', '上海', '13800000002', 'liqing@example.com', '学生公寓2号楼', '2023-09-01', 4);

INSERT INTO courses (course_no, course_name, credit, hours, college_id, term, prerequisite) VALUES
('CS101', '程序设计基础', 4.0, 64, 1, '2023-2024-1', NULL),
('CS102', '数据库原理', 3.0, 48, 1, '2023-2024-2', '程序设计基础'),
('CS201', '数据结构', 4.0, 64, 1, '2023-2024-2', '程序设计基础'),
('MATH101', '高等数学A', 5.0, 80, 2, '2023-2024-1', NULL);

INSERT INTO course_plans (student_no, course_no, term) VALUES
('20230001', 'CS101', '2023-2024-1'),
('20230001', 'MATH101', '2023-2024-1'),
('20230002', 'CS101', '2023-2024-1');

INSERT INTO grades (student_no, course_no, score, term) VALUES
('20230001', 'CS101', 91.00, '2023-2024-1'),
('20230001', 'MATH101', 86.50, '2023-2024-1'),
('20230002', 'CS101', 88.00, '2023-2024-1');

INSERT INTO rewards_punishments (student_no, record_type, name, record_time, reason, content, organization) VALUES
('20230001', '奖励', '校级三好学生', '2024-06-20', '综合表现优秀', '学习成绩优良，积极参加集体活动。', '学生工作处'),
('20230002', '奖励', '优秀志愿者', '2024-05-12', '志愿服务突出', '参与迎新志愿服务表现突出。', '团委');

INSERT INTO physical_exam_slots (slot_id, exam_time, location, capacity, notes) VALUES
(1, '2026-09-10 09:00:00', '校医院一层', 30, '空腹，携带学生证'),
(2, '2026-09-10 10:00:00', '校医院一层', 30, '空腹，携带学生证');

INSERT INTO physical_exam_appointments
(slot_id, student_no, appointment_status, result_summary, completed_at)
VALUES
(1, '20230001', '已预约', NULL, NULL),
(2, '20230002', '已完成', '体检合格', '2026-09-10 11:00:00');

INSERT INTO major_transfer_applications
(student_no, old_major_id, target_major_id, reason, related_grades, review_status, review_opinion)
VALUES
('20230002', 2, 1, '希望深入学习软件系统开发。', '程序设计基础 88', '待审核', NULL);
