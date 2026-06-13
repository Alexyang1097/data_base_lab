# 学籍信息管理系统

Python + MySQL + Flask 的 B/S 课程实践项目，包含学生端与管理员端。

## 技术栈

- Python 3.11
- Flask
- MySQL 8
- mysql-connector-python

## 当前数据模型重点

- 学院、专业、班级是独立实体：`colleges`、`majors`、`classes`
- 学生通过 `class_id` 关联班级，再关联到专业和学院
- 课程通过 `college_id` 关联开课学院
- 转专业申请通过 `old_major_id`、`target_major_id` 关联真实专业
- 转专业提交时会校验目标专业存在，且必须属于学生当前学院，不能跨学院申请
- 体检拆成两个表：
  - `physical_exam_slots`：管理员发布可预约体检时段
  - `physical_exam_appointments`：学生预约记录，包含已预约、已完成、已取消状态
- 体检完成后，管理员可上传体检报告文件，学生可在线查看或下载
- 图片、视频、文档、体检报告、转专业附件统一进入 `media_files` 文件表
- 学生资料文件通过 `student_profile_files` 与学生强关联
- 转专业附件通过 `transfer_application_files` 与某一次申请强关联
- 体检报告通过 `exam_appointment_files` 与某一次预约强关联，支持一次体检预约关联多份报告文件
- 学生可上传证件照、证明材料图片、视频或文档
- 转专业申请可上传成绩证明、申请附件等材料

## 数据库对象

本项目包含课程实践要求中的四类数据库对象：

- 存储过程：`sp_book_physical_exam`，学生预约体检时调用
- 存储过程：`sp_submit_major_transfer`，提交转专业申请时调用，校验专业是否存在、是否同学院
- 函数：`fn_exam_slot_remaining`，计算体检时段剩余名额
- 事务：`sp_book_physical_exam` 内部使用 `START TRANSACTION`、`COMMIT`、`ROLLBACK`，避免并发超额预约
- 触发器：`trg_exam_completed_time`，体检预约状态变为已完成时自动写入完成时间

为方便对照，`app.py` 中保留了原 Flask 后端校验逻辑的注释版本，实际运行逻辑已改为调用数据库对象。

## 初始化数据库

在 MySQL 中执行：

```sql
SOURCE d:/code/py_work/data_base/schema.sql;
SOURCE d:/code/py_work/data_base/seed.sql;
```

或在项目目录命令行执行：

```bash
mysql -u root -p < schema.sql
mysql -u root -p student_status_system < seed.sql
```

## 启动项目

```bash
conda activate student_db_flask
pip install -r requirements.txt
copy .env.example .env
flask --app app run --debug
```

浏览器访问：

```text
http://127.0.0.1:5000
```

## 演示账号

| 角色 | 账号 | 密码 |
| --- | --- | --- |
| 学生 | 20230001 | 123456 |
| 学生 | 20230002 | 123456 |
| 管理员 | admin | admin123 |

## 功能范围

学生端：

- 登录、登出
- 查看个人基本信息，修改联系电话、邮箱、通讯地址
- 查询奖惩记录、成绩单
- 检索课程，维护个人课程计划
- 查看体检时段，提交/取消体检预约，在线查看或下载体检报告文件
- 在本学院内提交转专业申请，上传申请附件，查询审核状态
- 上传和查看个人资料文件

管理员端：

- 登录、登出
- 学生信息查询与维护
- 课程信息维护
- 成绩录入与修改
- 奖惩记录添加、删除
- 发布体检可预约时段，维护预约完成状态、结果摘要并上传报告文件
- 审核转专业申请
- 查看和下载系统中的媒体文件
