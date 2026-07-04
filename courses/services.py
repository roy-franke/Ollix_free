from auth.models import get_user, get_user_by_username
from courses.models import (
    create_course,
    delete_course,
    assign_teacher,
    assign_student,
    assign_students_by_group,
    remove_student,
    get_courses_for_user,
    get_course,
    list_courses,
    list_student_groups,
    get_course_students,
)
from courses.access import require_admin, require_teacher_access, require_admin_or_teacher_in_course, AccessDenied


def create_course_admin(
    title: str,
    description: str,
    admin_id: str,
    initial_teacher_id: str | None = None,
) -> dict:
    """Create a course. Admin only. Optionally assign an initial teacher."""
    require_admin(admin_id)
    course = create_course(title, description, admin_id)
    if initial_teacher_id:
        assign_teacher(course["id"], initial_teacher_id)
    return course


def enroll_student_group_in_course(course_id: str, group_label: str, teacher_id: str) -> tuple[int, int, int]:
    """Enroll all students whose student_group matches. Returns (matched, newly_enrolled, already_in_course)."""
    require_teacher_access(teacher_id, course_id)
    matched, new_c, already_c = assign_students_by_group(course_id, group_label)
    if matched == 0:
        raise ValueError(
            f'No students with group "{group_label}". '
            "Admins set **Student group** when creating accounts (Admin panel, Users)."
        )
    return matched, new_c, already_c


def assign_student_group_as_admin(course_id: str, group_label: str, admin_id: str) -> tuple[int, int, int]:
    require_admin(admin_id)
    matched, new_c, already_c = assign_students_by_group(course_id, group_label)
    if matched == 0:
        raise ValueError(
            f'No students with group "{group_label}". '
            "Set **Student group** on student users, or edit users.student_group in the database."
        )
    return matched, new_c, already_c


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


def delete_course_as_admin(course_id: str, admin_id: str) -> bool:
    """Delete a course and all its data. Admin only."""
    require_admin(admin_id)
    return delete_course(course_id)


def list_courses_as_admin(admin_id: str) -> list[dict]:
    """List all courses. Admin only."""
    require_admin(admin_id)
    return list_courses()


def list_student_groups_as_admin(admin_id: str) -> list[dict]:
    """List distinct student-group labels with member counts. Admin only."""
    require_admin(admin_id)
    return list_student_groups()


def assign_teacher_as_admin(course_id: str, teacher_id: str, admin_id: str) -> bool:
    """Assign a teacher to a course. Admin only. Target must be a teacher."""
    require_admin(admin_id)
    user = get_user(teacher_id)
    if user is None or user["role"] != "teacher":
        raise ValueError("Target user is not a teacher")
    return assign_teacher(course_id, teacher_id)


def assign_student_as_admin(course_id: str, student_id: str, admin_id: str) -> bool:
    """Enroll a student in a course. Admin only. Target must be a student."""
    require_admin(admin_id)
    user = get_user(student_id)
    if user is None or user["role"] != "student":
        raise ValueError("Target user is not a student")
    return assign_student(course_id, student_id)


def unenroll_student_as_admin(course_id: str, student_id: str, admin_id: str) -> bool:
    """Remove a student from a course. Admin only."""
    require_admin(admin_id)
    return remove_student(course_id, student_id)


def get_course_detail(course_id: str, user_id: str) -> dict | None:
    """Get course detail with membership check."""
    from courses.access import require_course_access
    require_course_access(user_id, course_id)
    return get_course(course_id)


def get_course_enrolled_students(course_id: str, user_id: str) -> list[dict]:
    """List students enrolled in a course. Admin or course teacher only."""
    require_admin_or_teacher_in_course(user_id, course_id)
    return get_course_students(course_id)


def find_student_by_username(username: str) -> dict | None:
    """Look up a student by username. Returns None if not found or not a student."""
    user = get_user_by_username(username)
    if user is None or user["role"] != "student":
        return None
    return user
