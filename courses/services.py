from auth.models import get_user
from courses.models import (
    create_course,
    assign_teacher,
    assign_student,
    remove_student,
    get_courses_for_user,
    get_course,
)
from courses.access import require_teacher_access, AccessDenied


def create_course_with_teacher(title: str, description: str, teacher_id: str) -> dict:
    """Create a course and automatically assign the creator as a teacher."""
    user = get_user(teacher_id)
    if user is None or user["role"] != "teacher":
        raise AccessDenied("Only teachers can create courses")

    course = create_course(title, description, teacher_id)
    assign_teacher(course["id"], teacher_id)
    return course


def enroll_student_in_course(course_id: str, student_id: str, teacher_id: str) -> bool:
    """Enroll a student in a course. Only a course teacher can do this."""
    require_teacher_access(teacher_id, course_id)
    user = get_user(student_id)
    if user is None or user["role"] != "student":
        raise ValueError("Target user is not a student")
    return assign_student(course_id, student_id)


def unenroll_student_from_course(course_id: str, student_id: str, teacher_id: str) -> bool:
    require_teacher_access(teacher_id, course_id)
    return remove_student(course_id, student_id)


def get_accessible_courses(user_id: str) -> list[dict]:
    """Get all courses a user can access based on their membership."""
    return get_courses_for_user(user_id)


def get_course_detail(course_id: str, user_id: str) -> dict | None:
    """Get course detail with membership check."""
    from courses.access import require_course_access
    require_course_access(user_id, course_id)
    return get_course(course_id)
