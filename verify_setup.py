"""
Verify that the database schema, seed data, and access control work correctly.
Run: python verify_setup.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from core.database import init_db, seed_demo_data, get_db
from auth.models import get_user_by_username, list_users
from courses.models import get_courses_for_user, get_course_teachers, get_course_students
from courses.access import is_course_member, is_course_teacher, is_course_student, AccessDenied
from ai.models import list_assistants_for_course
from ai.services import (
    get_course_assistants,
    start_course_chat,
    add_message_to_chat,
    create_course_assistant,
)

def main():
    print("=" * 60)
    print("Ollix Free — Phase 1 Verification")
    print("=" * 60)

    print("\n[1] Initializing database...")
    init_db()
    seed_demo_data()
    print("    OK — Database initialized and seeded.")

    print("\n[2] Checking users...")
    teacher = get_user_by_username("teacher1")
    student = get_user_by_username("student1")
    assert teacher is not None, "teacher1 not found"
    assert student is not None, "student1 not found"
    assert teacher["role"] == "teacher"
    assert student["role"] == "student"
    print(f"    teacher1: id={teacher['id'][:8]}… role={teacher['role']}")
    print(f"    student1: id={student['id'][:8]}… role={student['role']}")

    print("\n[3] Checking courses...")
    teacher_courses = get_courses_for_user(teacher["id"])
    student_courses = get_courses_for_user(student["id"])
    assert len(teacher_courses) >= 1, "Teacher has no courses"
    assert len(student_courses) >= 1, "Student has no courses"
    course = teacher_courses[0]
    print(f"    Course: '{course['title']}' (id={course['id'][:8]}…)")

    print("\n[4] Checking membership...")
    assert is_course_teacher(teacher["id"], course["id"]), "Teacher not assigned"
    assert is_course_student(student["id"], course["id"]), "Student not enrolled"
    assert is_course_member(teacher["id"], course["id"]), "Teacher not a member"
    assert is_course_member(student["id"], course["id"]), "Student not a member"
    teachers = get_course_teachers(course["id"])
    students = get_course_students(course["id"])
    print(f"    Teachers: {[t['username'] for t in teachers]}")
    print(f"    Students: {[s['username'] for s in students]}")

    print("\n[5] Checking assistants (course-scoped)...")
    assistants = list_assistants_for_course(course["id"])
    assert len(assistants) >= 1, "No assistants in course"
    assistant = assistants[0]
    print(f"    Assistant: '{assistant['name']}' (course_id={assistant['course_id'][:8]}…)")

    print("\n[6] Checking course-scoped chat...")
    chat = start_course_chat(course["id"], student["id"], assistant["id"], "Test Chat")
    assert chat is not None
    assert chat["course_id"] == course["id"]
    msg = add_message_to_chat(chat["id"], student["id"], "user", "Hello, AI tutor!")
    assert msg is not None
    print(f"    Chat: id={chat['id'][:8]}… course_id={chat['course_id'][:8]}…")
    print(f"    Message: role={msg['role']} content='{msg['content']}'")

    print("\n[7] Checking access control...")

    # Student should NOT be able to create an assistant
    try:
        create_course_assistant(course["id"], "Bad", "test", student["id"])
        print("    FAIL — Student created an assistant (should be blocked)")
        sys.exit(1)
    except AccessDenied:
        print("    OK — Student blocked from creating assistant")

    # Non-member should NOT access course assistants
    from auth.models import create_user
    outsider = create_user("outsider", "student", "Outsider")
    try:
        get_course_assistants(course["id"], outsider["id"])
        print("    FAIL — Outsider accessed course assistants (should be blocked)")
        sys.exit(1)
    except AccessDenied:
        print("    OK — Non-member blocked from accessing course")

    # Non-member should NOT start a chat
    try:
        start_course_chat(course["id"], outsider["id"])
        print("    FAIL — Outsider started a chat (should be blocked)")
        sys.exit(1)
    except AccessDenied:
        print("    OK — Non-member blocked from starting chat")

    print("\n[8] Checking no global assistants/chats exist...")
    with get_db() as conn:
        orphan_assistants = conn.execute(
            "SELECT COUNT(*) FROM assistants WHERE course_id IS NULL OR course_id = ''"
        ).fetchone()[0]
        orphan_chats = conn.execute(
            "SELECT COUNT(*) FROM chats WHERE course_id IS NULL OR course_id = ''"
        ).fetchone()[0]
        orphan_docs = conn.execute(
            "SELECT COUNT(*) FROM documents WHERE course_id IS NULL OR course_id = ''"
        ).fetchone()[0]
    assert orphan_assistants == 0, f"Found {orphan_assistants} global assistants"
    assert orphan_chats == 0, f"Found {orphan_chats} global chats"
    assert orphan_docs == 0, f"Found {orphan_docs} global documents"
    print("    OK — No global/orphaned assistants, chats, or documents")

    print("\n" + "=" * 60)
    print("ALL CHECKS PASSED — Phase 1 foundation is working.")
    print("=" * 60)


if __name__ == "__main__":
    main()
