"""
Verify that the database schema, seed data, and RBAC access control work correctly.
Run: python verify_setup.py
"""
import sys
import os
import tempfile
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(__file__))

from core.database import init_db, seed_demo_data, get_db
from auth.models import get_user_by_username, create_user as model_create_user
from auth.services import create_user_as_admin, list_users_as_admin
from courses.models import get_courses_for_user, get_course_teachers, get_course_students
from courses.services import create_course_admin, get_accessible_courses
from courses.access import is_course_member, is_course_teacher, is_course_student, AccessDenied
from ai.models import list_assistants_for_course, count_chunks_for_document
from ai.services import (
    get_course_assistants,
    start_course_chat,
    add_message_to_chat,
    create_course_assistant,
    upload_course_document,
)


def main():
    print("=" * 60)
    print("Ollix Free — RBAC Verification")
    print("=" * 60)

    print("\n[1] Initializing database...")
    init_db()
    seed_demo_data()
    print("    OK — Database initialized and seeded.")

    print("\n[2] Checking users (including admin)...")
    admin = get_user_by_username("admin1")
    teacher = get_user_by_username("teacher1")
    student = get_user_by_username("student1")
    assert admin is not None, "admin1 not found"
    assert teacher is not None, "teacher1 not found"
    assert student is not None, "student1 not found"
    assert admin["role"] == "admin"
    assert teacher["role"] == "teacher"
    assert student["role"] == "student"
    print(f"    admin1: id={admin['id'][:8]}… role={admin['role']}")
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

    print("\n[7] RBAC — Course creation...")
    try:
        create_course_admin("Bad", "test", student["id"])
        print("    FAIL — Student created course (should be blocked)")
        sys.exit(1)
    except AccessDenied:
        print("    OK — Student blocked from creating course")

    try:
        create_course_admin("Bad", "test", teacher["id"])
        print("    FAIL — Teacher created course (should be blocked)")
        sys.exit(1)
    except AccessDenied:
        print("    OK — Teacher blocked from creating course")

    new_course = create_course_admin("Test Course", "RBAC test", admin["id"], teacher["id"])
    assert new_course is not None
    print("    OK — Admin can create course")

    print("\n[8] RBAC — User management...")
    try:
        create_user_as_admin(student["id"], "baduser", "student", "Bad")
        print("    FAIL — Student created user (should be blocked)")
        sys.exit(1)
    except AccessDenied:
        print("    OK — Student blocked from creating user")

    try:
        create_user_as_admin(teacher["id"], "baduser", "student", "Bad")
        print("    FAIL — Teacher created user (should be blocked)")
        sys.exit(1)
    except AccessDenied:
        print("    OK — Teacher blocked from creating user")

    created = create_user_as_admin(admin["id"], "rbac_test_user", "student", "RBAC Test")
    assert created is not None
    print("    OK — Admin can create user")

    try:
        list_users_as_admin(student["id"])
        print("    FAIL — Student listed users (should be blocked)")
        sys.exit(1)
    except AccessDenied:
        print("    OK — Student blocked from listing users")

    try:
        list_users_as_admin(teacher["id"])
        print("    FAIL — Teacher listed users (should be blocked)")
        sys.exit(1)
    except AccessDenied:
        print("    OK — Teacher blocked from listing users")

    users = list_users_as_admin(admin["id"])
    assert len(users) >= 1
    print("    OK — Admin can list users")

    print("\n[9] RBAC — Assistant creation...")
    try:
        create_course_assistant(course["id"], "Bad", "test", student["id"])
        print("    FAIL — Student created assistant (should be blocked)")
        sys.exit(1)
    except AccessDenied:
        print("    OK — Student blocked from creating assistant")

    asst = create_course_assistant(course["id"], "Teacher Assistant", "test", teacher["id"])
    assert asst is not None
    print("    OK — Teacher can create assistant in assigned course")

    asst_admin = create_course_assistant(course["id"], "Admin Assistant", "test", admin["id"])
    assert asst_admin is not None
    print("    OK — Admin can create assistant (override)")

    outsider = model_create_user("outsider_rbac", "teacher", "Outsider")
    try:
        create_course_assistant(course["id"], "Bad", "test", outsider["id"])
        print("    FAIL — Teacher outside course created assistant (should be blocked)")
        sys.exit(1)
    except AccessDenied:
        print("    OK — Teacher outside course blocked from creating assistant")

    print("\n[10] RBAC — Document upload...")
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("test content for chunking " * 20)
        tmp_path = f.name

    def _fake_embed(texts):
        return [[float(i % 7) / 10.0] * 8 for i, _ in enumerate(texts)]

    try:
        with patch("ai.services.embed_texts", side_effect=_fake_embed):
            try:
                upload_course_document(course["id"], "bad.txt", tmp_path, student["id"])
                print("    FAIL — Student uploaded document (should be blocked)")
                sys.exit(1)
            except AccessDenied:
                print("    OK — Student blocked from uploading document")

            doc = upload_course_document(course["id"], "teacher_doc.txt", tmp_path, teacher["id"])
            assert doc is not None and doc.get("chunks_indexed", 0) > 0
            assert count_chunks_for_document(doc["document"]["id"]) == doc["chunks_indexed"]
            print("    OK — Teacher can upload document in assigned course")

            doc_admin = upload_course_document(course["id"], "admin_doc.txt", tmp_path, admin["id"])
            assert doc_admin is not None
            print("    OK — Admin can upload document (override)")

            outsider_student = model_create_user("outsider_student_rbac", "student", "Outsider Student")
            try:
                upload_course_document(course["id"], "bad.txt", tmp_path, outsider_student["id"])
                print("    FAIL — User outside course uploaded document (should be blocked)")
                sys.exit(1)
            except AccessDenied:
                print("    OK — User outside course blocked from uploading document")
    finally:
        os.unlink(tmp_path)

    print("\n[11] Non-member blocked from course access...")
    try:
        get_course_assistants(course["id"], outsider_student["id"])
        print("    FAIL — Outsider accessed course assistants (should be blocked)")
        sys.exit(1)
    except AccessDenied:
        print("    OK — Non-member blocked from accessing course")

    try:
        start_course_chat(course["id"], outsider_student["id"])
        print("    FAIL — Outsider started a chat (should be blocked)")
        sys.exit(1)
    except AccessDenied:
        print("    OK — Non-member blocked from starting chat")

    print("\n[12] No global assistants/chats/documents...")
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
    print("ALL RBAC CHECKS PASSED.")
    print("=" * 60)


if __name__ == "__main__":
    main()
