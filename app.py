import os
import json
import shutil
import chainlit as cl

from core.database import init_db, seed_demo_data
from auth.services import authenticate, create_user_as_admin, list_users_as_admin, VALID_ROLES
from courses.services import (
    get_accessible_courses,
    create_course_admin,
    list_courses_as_admin,
    assign_teacher_as_admin,
    assign_student_as_admin,
    enroll_student_in_course,
    unenroll_student_from_course,
    get_course_enrolled_students,
    find_student_by_username,
)
from courses.access import AccessDenied
from ai.services import (
    get_course_assistants,
    start_course_chat,
    add_message_to_chat,
    create_course_assistant,
    upload_course_document,
    get_course_documents,
    delete_course_document,
)

FORBIDDEN_MESSAGE = "This action is not permitted."

os.makedirs(".files", exist_ok=True)

init_db()
seed_demo_data()


# ---------------------------------------------------------------------------
# Admin panel helpers
# ---------------------------------------------------------------------------


async def _open_admin_panel(user_id: str):
    """Create and display the admin CustomElement panel in the sidebar."""
    try:
        users = list_users_as_admin(user_id)
        courses = list_courses_as_admin(user_id)
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return

    panel = cl.CustomElement(
        name="AdminPanel",
        props={
            "users": users,
            "courses": courses,
            "teachers": [u for u in users if u["role"] == "teacher"],
            "students": [u for u in users if u["role"] == "student"],
            "message": "",
            "messageType": "",
            "_updateId": 0,
        },
    )
    cl.user_session.set("admin_panel", panel)
    os.makedirs(".files", exist_ok=True)
    await cl.ElementSidebar.set_title("Admin Panel")
    await cl.ElementSidebar.set_elements([panel])
    await cl.Message(content="Admin panel opened.").send()


async def _refresh_admin_panel(user_id: str, message: str = "", message_type: str = ""):
    """Refresh the admin panel element with fresh data from the database."""
    panel = cl.user_session.get("admin_panel")
    if not panel:
        return
    try:
        users = list_users_as_admin(user_id)
        courses = list_courses_as_admin(user_id)
    except AccessDenied:
        return

    panel.props = {
        "users": users,
        "courses": courses,
        "teachers": [u for u in users if u["role"] == "teacher"],
        "students": [u for u in users if u["role"] == "student"],
        "message": message,
        "messageType": message_type,
        "_updateId": (panel.props.get("_updateId", 0) or 0) + 1,
    }
    panel.content = json.dumps(panel.props)
    await panel.update()


@cl.password_auth_callback
def auth_callback(username: str, password: str):
    user = authenticate(username, password)
    if user is None:
        return None
    return cl.User(
        identifier=user["username"],
        metadata={"user_id": user["id"], "role": user["role"], "display_name": user["display_name"]},
    )


def _role_marker(role: str) -> str:
    """Hidden span for frontend role detection (admin-ui.js). Backend-controlled only."""
    return f'<span data-ollix-role="{role}" style="display:none;height:0;overflow:hidden"></span>'


def _admin_menu_actions():
    """Admin management actions (shown only when admin explicitly opens admin tools)."""
    return [
        cl.Action(name="admin_list_users", payload={}, label="List users"),
        cl.Action(name="admin_create_user", payload={}, label="Create user"),
        cl.Action(name="admin_list_courses", payload={}, label="List courses"),
        cl.Action(name="admin_create_course", payload={}, label="Create course"),
        cl.Action(name="admin_assign_teacher", payload={}, label="Assign teacher to course"),
        cl.Action(name="admin_assign_student", payload={}, label="Assign student to course"),
    ]


@cl.on_chat_start
async def on_chat_start():
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    role = cl_user.metadata["role"]

    if role == "admin":
        try:
            courses = list_courses_as_admin(user_id)
        except AccessDenied:
            courses = []
        if not courses:
            await cl.Message(
                content=f"Welcome, **{cl_user.metadata['display_name']}** (admin).\n\n"
                "No courses yet. Use **Admin Settings** in the top-right menu, or type **/admin**."
                + _role_marker(role),
            ).send()
            return
        actions = [
            cl.Action(
                name="select_course",
                payload={"course_id": c["id"]},
                label=c["title"],
                description=c["description"][:80] if c["description"] else "",
            )
            for c in courses
        ]
        await cl.Message(
            content=f"Welcome, **{cl_user.metadata['display_name']}** (admin).\n\n"
            "Select a course to chat, or use **Admin Settings** in the top-right menu."
            + _role_marker(role),
            actions=actions,
        ).send()
        return

    courses = get_accessible_courses(user_id)

    if not courses:
        no_courses_hint = (
            "You are not assigned to any courses yet. Contact an administrator."
            if role == "teacher"
            else "You are not enrolled in any courses yet. Contact your teacher to get enrolled."
        )
        await cl.Message(content=no_courses_hint + _role_marker(role)).send()
        return

    actions = [
        cl.Action(
            name="select_course",
            payload={"course_id": c["id"]},
            label=c["title"],
            description=c["description"][:80] if c["description"] else "",
        )
        for c in courses
    ]

    if role == "teacher":
        await cl.Message(
            content=f"Welcome, **{cl_user.metadata['display_name']}** (teacher).\n\n"
            "Select a course to manage or start chatting:"
            + _role_marker(role),
            actions=actions,
        ).send()
    else:
        await cl.Message(
            content=f"Welcome, **{cl_user.metadata['display_name']}**!\n\nSelect a course to begin:"
            + _role_marker(role),
            actions=actions,
        ).send()


# ---------------------------------------------------------------------------
# Admin action callbacks
# ---------------------------------------------------------------------------


@cl.action_callback("admin_list_users")
async def on_admin_list_users(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    try:
        users = list_users_as_admin(user_id)
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    if not users:
        await cl.Message(content="No users found.").send()
        return
    lines = [f"- **{u['username']}** ({u['role']}) — {u['display_name']}" for u in users]
    await cl.Message(content="**Users:**\n\n" + "\n".join(lines)).send()


@cl.action_callback("admin_create_user")
async def on_admin_create_user(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    try:
        res = await cl.AskUserMessage(content="Enter username:", timeout=60).send()
        if not res:
            await cl.Message(content="Cancelled.").send()
            return
        username = (res.get("output") or "").strip()
        if not username:
            await cl.Message(content="Username cannot be empty.").send()
            return

        res = await cl.AskUserMessage(content="Enter display name (optional, press Enter to skip):", timeout=60).send()
        display_name = (res.get("output") or "").strip() if res else ""

        res = await cl.AskUserMessage(
            content=f"Enter role ({', '.join(VALID_ROLES)}):",
            timeout=60,
        ).send()
        if not res:
            await cl.Message(content="Cancelled.").send()
            return
        role = (res.get("output") or "").strip().lower()
        if not role:
            await cl.Message(content="Role cannot be empty.").send()
            return

        created = create_user_as_admin(user_id, username, role, display_name)
        await cl.Message(content=f"User **{created['username']}** ({created['role']}) created successfully.").send()
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
    except ValueError as e:
        await cl.Message(content=str(e)).send()


@cl.action_callback("admin_list_courses")
async def on_admin_list_courses(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    try:
        courses = list_courses_as_admin(user_id)
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    if not courses:
        await cl.Message(content="No courses found.").send()
        return
    lines = [f"- **{c['title']}** — {c['description'][:60] if c['description'] else 'No description'}…" for c in courses]
    await cl.Message(content="**Courses:**\n\n" + "\n".join(lines)).send()


@cl.action_callback("admin_create_course")
async def on_admin_create_course(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    try:
        res = await cl.AskUserMessage(content="Enter course title:", timeout=60).send()
        if not res:
            await cl.Message(content="Cancelled.").send()
            return
        title = (res.get("output") or "").strip()
        if not title:
            await cl.Message(content="Title cannot be empty.").send()
            return

        res = await cl.AskUserMessage(content="Enter course description (optional, press Enter to skip):", timeout=60).send()
        description = (res.get("output") or "").strip() if res else ""

        course = create_course_admin(title, description, user_id)
        await cl.Message(content=f"Course **{course['title']}** created successfully.").send()
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()


@cl.action_callback("admin_assign_teacher")
async def on_admin_assign_teacher(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    try:
        courses = list_courses_as_admin(user_id)
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    if not courses:
        await cl.Message(content="No courses found. Create a course first.").send()
        return
    actions = [
        cl.Action(name="admin_assign_teacher_pick", payload={"course_id": c["id"], "course_title": c["title"]}, label=c["title"])
        for c in courses
    ]
    await cl.Message(content="Select a course to assign a teacher to:", actions=actions).send()


@cl.action_callback("admin_assign_teacher_pick")
async def on_admin_assign_teacher_pick(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    course_id = action.payload["course_id"]
    course_title = action.payload.get("course_title", course_id[:8])
    try:
        users = list_users_as_admin(user_id, role="teacher")
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    teachers = [u for u in users if u["role"] == "teacher"]
    if not teachers:
        await cl.Message(content="No teachers found. Create a teacher user first.").send()
        return
    actions = [
        cl.Action(
            name="admin_assign_teacher_confirm",
            payload={"course_id": course_id, "user_id": u["id"], "username": u["username"]},
            label=f"{u['username']} ({u['display_name']})",
        )
        for u in teachers
    ]
    await cl.Message(content=f"Assign teacher to **{course_title}**:", actions=actions).send()


@cl.action_callback("admin_assign_teacher_confirm")
async def on_admin_assign_teacher_confirm(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    course_id = action.payload["course_id"]
    target_id = action.payload["user_id"]
    username = action.payload.get("username", "?")
    try:
        assign_teacher_as_admin(course_id, target_id, user_id)
        await cl.Message(content=f"Teacher **{username}** assigned to course successfully.").send()
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
    except ValueError as e:
        await cl.Message(content=str(e)).send()


@cl.action_callback("admin_assign_student")
async def on_admin_assign_student(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    try:
        courses = list_courses_as_admin(user_id)
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    if not courses:
        await cl.Message(content="No courses found. Create a course first.").send()
        return
    actions = [
        cl.Action(name="admin_assign_student_pick", payload={"course_id": c["id"], "course_title": c["title"]}, label=c["title"])
        for c in courses
    ]
    await cl.Message(content="Select a course to assign a student to:", actions=actions).send()


@cl.action_callback("admin_assign_student_pick")
async def on_admin_assign_student_pick(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    course_id = action.payload["course_id"]
    course_title = action.payload.get("course_title", course_id[:8])
    try:
        users = list_users_as_admin(user_id, role="student")
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    students = [u for u in users if u["role"] == "student"]
    if not students:
        await cl.Message(content="No students found. Create a student user first.").send()
        return
    actions = [
        cl.Action(
            name="admin_assign_student_confirm",
            payload={"course_id": course_id, "user_id": u["id"], "username": u["username"]},
            label=f"{u['username']} ({u['display_name']})",
        )
        for u in students
    ]
    await cl.Message(content=f"Assign student to **{course_title}**:", actions=actions).send()


@cl.action_callback("admin_assign_student_confirm")
async def on_admin_assign_student_confirm(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    course_id = action.payload["course_id"]
    target_id = action.payload["user_id"]
    username = action.payload.get("username", "?")
    try:
        assign_student_as_admin(course_id, target_id, user_id)
        await cl.Message(content=f"Student **{username}** assigned to course successfully.").send()
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
    except ValueError as e:
        await cl.Message(content=str(e)).send()


# ---------------------------------------------------------------------------
# Admin panel action callbacks (called from AdminPanel.jsx via callAction)
# ---------------------------------------------------------------------------


@cl.action_callback("admin_panel_refresh")
async def on_panel_refresh(action: cl.Action):
    cl_user = cl.user_session.get("user")
    await _refresh_admin_panel(cl_user.metadata["user_id"])


@cl.action_callback("admin_panel_create_user")
async def on_panel_create_user(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    try:
        created = create_user_as_admin(
            user_id,
            action.payload.get("username", ""),
            action.payload.get("role", ""),
            action.payload.get("display_name", ""),
        )
        await _refresh_admin_panel(
            user_id, f"User '{created['username']}' ({created['role']}) created.", "success",
        )
    except AccessDenied:
        await _refresh_admin_panel(user_id, FORBIDDEN_MESSAGE, "error")
    except ValueError as e:
        await _refresh_admin_panel(user_id, str(e), "error")


@cl.action_callback("admin_panel_create_course")
async def on_panel_create_course(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    try:
        course = create_course_admin(
            action.payload.get("title", ""),
            action.payload.get("description", ""),
            user_id,
        )
        await _refresh_admin_panel(
            user_id, f"Course '{course['title']}' created.", "success",
        )
    except AccessDenied:
        await _refresh_admin_panel(user_id, FORBIDDEN_MESSAGE, "error")
    except ValueError as e:
        await _refresh_admin_panel(user_id, str(e), "error")


@cl.action_callback("admin_panel_assign_teacher")
async def on_panel_assign_teacher(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    try:
        assign_teacher_as_admin(
            action.payload.get("course_id", ""),
            action.payload.get("teacher_id", ""),
            user_id,
        )
        await _refresh_admin_panel(user_id, "Teacher assigned to course.", "success")
    except AccessDenied:
        await _refresh_admin_panel(user_id, FORBIDDEN_MESSAGE, "error")
    except ValueError as e:
        await _refresh_admin_panel(user_id, str(e), "error")


@cl.action_callback("admin_panel_assign_student")
async def on_panel_assign_student(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    try:
        assign_student_as_admin(
            action.payload.get("course_id", ""),
            action.payload.get("student_id", ""),
            user_id,
        )
        await _refresh_admin_panel(user_id, "Student assigned to course.", "success")
    except AccessDenied:
        await _refresh_admin_panel(user_id, FORBIDDEN_MESSAGE, "error")
    except ValueError as e:
        await _refresh_admin_panel(user_id, str(e), "error")


# ---------------------------------------------------------------------------
# Teacher course-management callbacks
# ---------------------------------------------------------------------------


def _require_teacher_or_admin(role: str) -> bool:
    return role in ("teacher", "admin")


@cl.action_callback("teacher_manage_course")
async def on_teacher_manage_course(action: cl.Action):
    cl_user = cl.user_session.get("user")
    role = cl_user.metadata.get("role", "")
    if not _require_teacher_or_admin(role):
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    course_id = action.payload["course_id"]
    course_title = action.payload.get("course_title", "Course")
    p = {"course_id": course_id, "course_title": course_title}
    actions = [
        cl.Action(name="teacher_create_assistant", payload=p, label="Create Assistant"),
        cl.Action(name="teacher_upload_document", payload=p, label="Upload Document"),
        cl.Action(name="teacher_list_documents", payload=p, label="View Documents"),
    ]
    # Enroll/unenroll uses require_teacher_access (not admin); admin has the Admin Panel instead
    if role == "teacher":
        actions.append(cl.Action(name="teacher_enroll_student", payload=p, label="Enroll Student"))
    actions.append(cl.Action(name="teacher_list_students", payload=p, label="View Enrolled Students"))
    await cl.Message(
        content=f"**{course_title}** — Course Management:",
        actions=actions,
    ).send()


@cl.action_callback("teacher_create_assistant")
async def on_teacher_create_assistant(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    if not _require_teacher_or_admin(cl_user.metadata.get("role", "")):
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    course_id = action.payload["course_id"]
    course_title = action.payload.get("course_title", "Course")
    try:
        res = await cl.AskUserMessage(content="Enter a name for the new assistant:", timeout=60).send()
        if not res:
            await cl.Message(content="Cancelled.").send()
            return
        name = (res.get("output") or "").strip()
        if not name:
            await cl.Message(content="Name cannot be empty.").send()
            return

        res = await cl.AskUserMessage(
            content="Enter instructions for the assistant (what should it do?):",
            timeout=120,
        ).send()
        instructions = (res.get("output") or "").strip() if res else ""

        assistant = create_course_assistant(course_id, name, instructions, user_id)
        chat_action = cl.Action(
            name="select_assistant",
            payload={"course_id": course_id, "assistant_id": assistant["id"]},
            label=f"Chat with {assistant['name']}",
        )
        await cl.Message(
            content=f"Assistant **{assistant['name']}** created in **{course_title}**.",
            actions=[chat_action],
        ).send()
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
    except ValueError as e:
        await cl.Message(content=str(e)).send()


@cl.action_callback("teacher_upload_document")
async def on_teacher_upload_document(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    if not _require_teacher_or_admin(cl_user.metadata.get("role", "")):
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    course_id = action.payload["course_id"]
    course_title = action.payload.get("course_title", "Course")
    try:
        files = await cl.AskFileMessage(
            content=f"Upload a document for **{course_title}**:",
            accept=["text/plain", "application/pdf", "application/msword",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"],
            max_size_mb=10,
            timeout=120,
        ).send()
        if not files:
            await cl.Message(content="Cancelled.").send()
            return
        f = files[0]
        dest = os.path.join(".files", f.name)
        shutil.copy2(f.path, dest)
        doc = upload_course_document(course_id, f.name, dest, user_id, f.type or "")
        await cl.Message(content=f"Document **{doc['filename']}** uploaded to **{course_title}**.").send()
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
    except ValueError as e:
        await cl.Message(content=str(e)).send()


@cl.action_callback("teacher_list_documents")
async def on_teacher_list_documents(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    if not _require_teacher_or_admin(cl_user.metadata.get("role", "")):
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    course_id = action.payload["course_id"]
    course_title = action.payload.get("course_title", "Course")
    try:
        docs = get_course_documents(course_id, user_id)
        if not docs:
            await cl.Message(content=f"No documents in **{course_title}** yet.").send()
            return
        lines = [f"- **{d['filename']}** (uploaded {d['created_at'][:10]})" for d in docs]
        actions = [
            cl.Action(
                name="teacher_delete_document",
                payload={"document_id": d["id"], "filename": d["filename"],
                         "course_id": course_id, "course_title": course_title},
                label=f"Delete {d['filename']}",
            )
            for d in docs
        ]
        await cl.Message(
            content=f"**{course_title}** — Documents:\n\n" + "\n".join(lines),
            actions=actions,
        ).send()
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()


@cl.action_callback("teacher_delete_document")
async def on_teacher_delete_document(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    if not _require_teacher_or_admin(cl_user.metadata.get("role", "")):
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    document_id = action.payload["document_id"]
    filename = action.payload.get("filename", "document")
    try:
        deleted = delete_course_document(document_id, user_id)
        if deleted:
            await cl.Message(content=f"Document **{filename}** deleted.").send()
        else:
            await cl.Message(content="Document not found or already deleted.").send()
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()


@cl.action_callback("teacher_enroll_student")
async def on_teacher_enroll_student(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    if not _require_teacher_or_admin(cl_user.metadata.get("role", "")):
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    course_id = action.payload["course_id"]
    course_title = action.payload.get("course_title", "Course")
    try:
        res = await cl.AskUserMessage(
            content="Enter the student's username to enroll:", timeout=60
        ).send()
        if not res:
            await cl.Message(content="Cancelled.").send()
            return
        username = (res.get("output") or "").strip()
        if not username:
            await cl.Message(content="Username cannot be empty.").send()
            return
        student = find_student_by_username(username)
        if student is None:
            await cl.Message(content=f"No student found with username **{username}**.").send()
            return
        enroll_student_in_course(course_id, student["id"], user_id)
        await cl.Message(content=f"Student **{username}** enrolled in **{course_title}**.").send()
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
    except ValueError as e:
        await cl.Message(content=str(e)).send()


@cl.action_callback("teacher_list_students")
async def on_teacher_list_students(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    role = cl_user.metadata.get("role", "")
    if not _require_teacher_or_admin(role):
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    course_id = action.payload["course_id"]
    course_title = action.payload.get("course_title", "Course")
    try:
        students = get_course_enrolled_students(course_id, user_id)
        if not students:
            await cl.Message(content=f"No students enrolled in **{course_title}** yet.").send()
            return
        lines = [f"- **{s['username']}** ({s['display_name']})" for s in students]
        actions = []
        if role == "teacher":
            actions = [
                cl.Action(
                    name="teacher_unenroll_student",
                    payload={"course_id": course_id, "course_title": course_title,
                             "student_id": s["id"], "username": s["username"]},
                    label=f"Remove {s['username']}",
                )
                for s in students
            ]
        await cl.Message(
            content=f"**{course_title}** — Enrolled students:\n\n" + "\n".join(lines),
            actions=actions,
        ).send()
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()


@cl.action_callback("teacher_unenroll_student")
async def on_teacher_unenroll_student(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    if not _require_teacher_or_admin(cl_user.metadata.get("role", "")):
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    course_id = action.payload["course_id"]
    course_title = action.payload.get("course_title", "Course")
    student_id = action.payload["student_id"]
    username = action.payload.get("username", "?")
    try:
        unenroll_student_from_course(course_id, student_id, user_id)
        await cl.Message(content=f"Student **{username}** removed from **{course_title}**.").send()
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
    except ValueError as e:
        await cl.Message(content=str(e)).send()


# ---------------------------------------------------------------------------
# Course chat flow
# ---------------------------------------------------------------------------


@cl.action_callback("select_course")
async def on_select_course(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    role = cl_user.metadata.get("role", "")
    course_id = action.payload["course_id"]
    course_title = action.label or "Course"

    try:
        assistants = get_course_assistants(course_id, user_id)
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return

    cl.user_session.set("course_id", course_id)
    cl.user_session.set("chat_record", None)

    # --- Teacher / Admin: show assistant chat options + course management ---
    if role in ("teacher", "admin"):
        actions = [
            cl.Action(
                name="select_assistant",
                payload={"course_id": course_id, "assistant_id": a["id"]},
                label=f"Chat: {a['name']}",
            )
            for a in assistants
        ]
        actions.append(
            cl.Action(
                name="teacher_manage_course",
                payload={"course_id": course_id, "course_title": course_title},
                label="Manage Course",
            )
        )
        if assistants:
            msg = f"**{course_title}** — Select an assistant to chat, or manage this course:"
        else:
            msg = f"**{course_title}** — No assistants yet. Use **Manage Course** to create one:"
        await cl.Message(content=msg, actions=actions).send()
        return

    # --- Student: straight to assistant selection / chat ---
    if not assistants:
        await cl.Message(content="This course has no assistants configured yet. Please check back later.").send()
        return

    if len(assistants) == 1:
        assistant = assistants[0]
        chat_record = start_course_chat(course_id, user_id, assistant["id"], f"Chat - {assistant['name']}")
        cl.user_session.set("chat_record", chat_record)
        cl.user_session.set("assistant_record", assistant)
        await cl.Message(content=f"You're now in **{course_title}** with assistant **{assistant['name']}**. Ask anything!").send()
        return

    assistant_actions = [
        cl.Action(
            name="select_assistant",
            payload={"course_id": course_id, "assistant_id": a["id"]},
            label=a["name"],
        )
        for a in assistants
    ]
    await cl.Message(content=f"**{course_title}** — Choose an assistant:", actions=assistant_actions).send()


@cl.action_callback("select_assistant")
async def on_select_assistant(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    course_id = action.payload["course_id"]
    assistant_id = action.payload["assistant_id"]

    from ai.models import get_assistant
    assistant = get_assistant(assistant_id)
    if assistant is None:
        await cl.Message(content="Assistant not found.").send()
        return

    try:
        chat_record = start_course_chat(course_id, user_id, assistant_id, f"Chat - {assistant['name']}")
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    cl.user_session.set("course_id", course_id)
    cl.user_session.set("chat_record", chat_record)
    cl.user_session.set("assistant_record", assistant)

    await cl.Message(content=f"Now chatting with **{assistant['name']}**. Ask anything!").send()


@cl.on_message
async def on_message(message: cl.Message):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    role = cl_user.metadata.get("role", "")

    if message.content.strip() == "/admin":
        if role == "admin":
            await _open_admin_panel(user_id)
        else:
            await cl.Message(content="Unknown command.").send()
        return

    course_id = cl.user_session.get("course_id")
    chat_record = cl.user_session.get("chat_record")

    if not course_id:
        await cl.Message(content="Please select a course first. Type `/start` or refresh to see your courses.").send()
        return

    if not chat_record:
        await cl.Message(content="No assistant is available in this course yet. A teacher needs to create one.").send()
        return

    try:
        add_message_to_chat(chat_record["id"], user_id, "user", message.content)
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return

    assistant_record = cl.user_session.get("assistant_record")
    instructions = assistant_record["instructions"] if assistant_record else ""

    response_text = (
        f"[Phase 1 placeholder — no LLM connected yet]\n\n"
        f"**Course:** {course_id[:8]}…\n"
        f"**Assistant:** {assistant_record['name'] if assistant_record else 'N/A'}\n"
        f"**Your message:** {message.content}\n\n"
        f"_Connect an LLM in Phase 2 to get real responses._"
    )

    try:
        add_message_to_chat(chat_record["id"], user_id, "assistant", response_text)
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return

    await cl.Message(content=response_text).send()
