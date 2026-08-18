from datetime import datetime
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, relationship, Session

DATABASE_URL = "mysql+pymysql://root:19112006@localhost:3306/school_db"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)

    students = relationship("Student", back_populates="department")

class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(255), nullable=False)
    status = Column(String(50), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)

    department = relationship("Department", back_populates="students")
    enrollments = relationship("Enrollment", back_populates="student")

class Course(Base):
    __tablename__ = "courses"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    status = Column(String(50), nullable=False)

    enrollments = relationship("Enrollment", back_populates="course")

class Enrollment(Base):
    __tablename__ = "enrollments"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)

    student = relationship("Student", back_populates="enrollments")
    course = relationship("Course", back_populates="enrollments")

Base.metadata.create_all(bind=engine)

def init_seed_data():
    db = SessionLocal()
    try:
        if db.query(Department).count() == 0:
            dept1 = Department(name="Công nghệ thông tin")
            dept2 = Department(name="Kinh tế")
            db.add_all([dept1, dept2])
            db.commit()

            student1 = Student(full_name="Nguyễn Văn A", status="ACTIVE", department_id=dept1.id)
            student2 = Student(full_name="Trần Thị B", status="INACTIVE", department_id=dept2.id)
            db.add_all([student1, student2])
            db.commit()

            course1 = Course(name="FastAPI Cơ bản", status="OPEN")
            course2 = Course(name="Python Nâng cao", status="OPEN")
            course3 = Course(name="Cấu trúc dữ liệu", status="CLOSED")
            db.add_all([course1, course2, course3])
            db.commit()

            enrollment1 = Enrollment(student_id=student1.id, course_id=course1.id)
            db.add(enrollment1)
            db.commit()
    finally:
        db.close()

init_seed_data()

class DepartmentResponse(BaseModel):
    id: int
    name: str

    class Config:
        from_attributes = True

class CourseResponse(BaseModel):
    id: int
    name: str
    status: str

    class Config:
        from_attributes = True

class StudentDetailResponse(BaseModel):
    id: int
    full_name: str
    status: str
    department: DepartmentResponse
    courses: List[CourseResponse]

    class Config:
        from_attributes = True

class EnrollmentCreate(BaseModel):
    student_id: int
    course_id: int

class EnrollmentResponse(BaseModel):
    id: int
    student_id: int
    course_id: int

    class Config:
        from_attributes = True

app = FastAPI(title="Management System API")

@app.get("/students/{student_id}", response_model=StudentDetailResponse)
def get_student_detail(student_id: int, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found"
        )

    enrolled_courses = [enrollment.course for enrollment in student.enrollments]

    return {
        "id": student.id,
        "full_name": student.full_name,
        "status": student.status,
        "department": student.department,
        "courses": enrolled_courses
    }

@app.post("/enrollments", response_model=EnrollmentResponse, status_code=status.HTTP_201_CREATED)
def create_enrollment(payload: EnrollmentCreate, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == payload.student_id).first()
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found"
        )

    if student.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student status is not ACTIVE"
        )

    course = db.query(Course).filter(Course.id == payload.course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found"
        )

    if course.status != "OPEN":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Course status is not OPEN"
        )

    existing_enrollment = db.query(Enrollment).filter(
        Enrollment.student_id == payload.student_id,
        Enrollment.course_id == payload.course_id
    ).first()
    if existing_enrollment:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student already enrolled in this course"
        )

    new_enrollment = Enrollment(
        student_id=payload.student_id,
        course_id=payload.course_id
    )

    db.add(new_enrollment)
    db.commit()
    db.refresh(new_enrollment)

    return new_enrollment