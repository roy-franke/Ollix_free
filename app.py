import asyncio
import html
import os
import json
import re
import shutil
import chainlit as cl

from core.database import init_db, seed_demo_data
from auth.services import authenticate, create_user_as_admin, list_users_as_admin, VALID_ROLES
from courses.services import (
    get_accessible_courses,
    create_course_admin,
    list_courses_as_admin,
    list_student_groups_as_admin,
    assign_teacher_as_admin,
    assign_student_as_admin,
    enroll_student_in_course,
    enroll_student_group_in_course,
    assign_student_group_as_admin,
    unenroll_student_from_course,
    unenroll_student_as_admin,
    get_course_enrolled_students,
)
from courses.models import list_student_groups
from courses.access import AccessDenied
from ai.ollama_client import OllamaError
from ai.services import (
    get_course_assistants,
    start_course_chat,
    create_course_assistant,
    upload_course_document,
    get_course_documents,
    delete_course_document,
    generate_chat_response,
)
from core import config as ollix_config

FORBIDDEN_MESSAGE = "This action is not permitted."
STUDENT_COURSE_CMD = re.compile(r"^/course\s+(\S+)\s*$", re.I)
STUDENT_PICK_CMD = re.compile(r"^/pick\s+(\S+)\s+(\S+)\s*$", re.I)
STUDENT_ASSISTANT_CMD = re.compile(r"^/assistant\s+(\S+)\s*$", re.I)
HEADER_CHAT_ROLES = ("student", "teacher", "admin")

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
        student_groups = list_student_groups_as_admin(user_id)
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
            "student_groups": student_groups,
            "message": "",
            "messageType": "",
            "_updateId": 0,
        },
    )
    cl.user_session.set("admin_panel", panel)
    os.makedirs(".files", exist_ok=True)
    await cl.ElementSidebar.set_title("Admin Panel")
    await cl.ElementSidebar.set_elements([panel])


async def _refresh_admin_panel(
    user_id: str,
    message: str = "",
    message_type: str = "",
    *,
    active_tab: str = "users",
):
    """Refresh the admin panel by mounting a brand-new CustomElement each time.

    Creating a fresh element (new UUID) forces Chainlit to fully unmount the old
    React component and mount a new one with the latest props.  Re-using the same
    element object causes Chainlit to emit an internal update_element event that
    only reliably propagates scalar props — not array props like users/courses.
    """
    old_panel = cl.user_session.get("admin_panel")
    if not old_panel:
        return
    try:
        users = list_users_as_admin(user_id)
        courses = list_courses_as_admin(user_id)
        student_groups = list_student_groups_as_admin(user_id)
    except AccessDenied:
        return

    new_props = {
        "users": users,
        "courses": courses,
        "teachers": [u for u in users if u["role"] == "teacher"],
        "students": [u for u in users if u["role"] == "student"],
        "student_groups": student_groups,
        "message": message,
        "messageType": message_type,
        "_updateId": (old_panel.props.get("_updateId", 0) or 0) + 1,
        "_activeTab": active_tab,
    }
    panel = cl.CustomElement(name="AdminPanel", props=new_props)
    panel.content = json.dumps(new_props)
    cl.user_session.set("admin_panel", panel)
    await cl.ElementSidebar.set_title("Admin Panel")
    await cl.ElementSidebar.set_elements([panel])


def _empty_workspace_snapshot() -> dict:
    return {"students": [], "documents": [], "assistants": []}


def _workspace_snapshot(user_id: str, course_id: str) -> dict:
    if not course_id:
        return _empty_workspace_snapshot()
    try:
        return {
            "students": get_course_enrolled_students(course_id, user_id),
            "documents": get_course_documents(course_id, user_id),
            "assistants": get_course_assistants(course_id, user_id),
        }
    except AccessDenied:
        return _empty_workspace_snapshot()


def _workspace_courses(user_id: str, role: str) -> list[dict]:
    if role == "admin":
        return list_courses_as_admin(user_id)
    return get_accessible_courses(user_id)


async def _open_workspace_panel(user_id: str):
    """Open the Workspace custom element in the side panel (teachers and admins)."""
    cl_user = cl.user_session.get("user")
    role = cl_user.metadata.get("role", "")
    if role not in ("teacher", "admin"):
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    try:
        courses = _workspace_courses(user_id, role)
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return

    selected = courses[0]["id"] if courses else ""
    snap = _workspace_snapshot(user_id, selected) if selected else _empty_workspace_snapshot()

    panel = cl.CustomElement(
        name="WorkspacePanel",
        props={
            "role": role,
            "courses": courses,
            "selectedCourseId": selected,
            "student_groups": list_student_groups(),
            **snap,
            "message": "",
            "messageType": "",
            "_updateId": 0,
        },
    )
    cl.user_session.set("workspace_panel", panel)
    os.makedirs(".files", exist_ok=True)
    await cl.ElementSidebar.set_title("Workspace")
    await cl.ElementSidebar.set_elements([panel])


async def _refresh_workspace_panel(
    user_id: str,
    message: str = "",
    message_type: str = "",
    *,
    selected_course_id: str | None = None,
):
    panel = cl.user_session.get("workspace_panel")
    if not panel:
        return
    cl_user = cl.user_session.get("user")
    role = cl_user.metadata.get("role", "")
    if role not in ("teacher", "admin"):
        return
    try:
        courses = _workspace_courses(user_id, role)
    except AccessDenied:
        return

    if selected_course_id is not None:
        sel = selected_course_id
    else:
        sel = panel.props.get("selectedCourseId", "")

    if sel and not any(c["id"] == sel for c in courses):
        sel = courses[0]["id"] if courses else ""
    elif not sel and courses:
        sel = courses[0]["id"]

    snap = _workspace_snapshot(user_id, sel) if sel else _empty_workspace_snapshot()
    new_props = {
        "role": role,
        "courses": courses,
        "selectedCourseId": sel,
        "student_groups": list_student_groups(),
        **snap,
        "message": message,
        "messageType": message_type,
        "_updateId": (panel.props.get("_updateId", 0) or 0) + 1,
    }
    panel = cl.CustomElement(name="WorkspacePanel", props=new_props)
    panel.content = json.dumps(new_props)
    cl.user_session.set("workspace_panel", panel)
    await cl.ElementSidebar.set_title("Workspace")
    await cl.ElementSidebar.set_elements([panel])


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


def _chat_header_contexts_bootstrap(user_id: str, courses: list[dict]) -> str:
    """Hidden JSON for header class/assistant menus (admin-ui.js). Same shape for students, teachers, admins."""
    rows = []
    for c in courses:
        try:
            alist = get_course_assistants(c["id"], user_id)
        except AccessDenied:
            alist = []
        rows.append(
            {
                "id": c["id"],
                "title": c["title"],
                "assistants": [{"id": a["id"], "name": a["name"]} for a in alist],
            }
        )
    payload = json.dumps(rows, separators=(",", ":"))
    esc = html.escape(payload, quote=True)
    return (
        '<span data-ollix-chat-contexts="'
        + esc
        + '" data-ollix-student-courses="'
        + esc
        + '" style="display:none;width:0;height:0;overflow:hidden" aria-hidden="true"></span>'
    )


def _student_assistants_list_marker(course_id: str, assistants: list) -> str:
    """Hidden assistant ids for a class after /course (multi-assistant); keeps header in sync if bootstrap is stale."""
    payload = json.dumps(
        [{"id": a["id"], "name": a["name"]} for a in assistants],
        separators=(",", ":"),
    )
    return (
        '<span data-ollix-assistants-course-id="'
        + html.escape(course_id, quote=True)
        + '" data-ollix-student-assistants="'
        + html.escape(payload, quote=True)
        + '" style="display:none;width:0;height:0;overflow:hidden" aria-hidden="true"></span>'
    )


def _header_assistant_state_marker(assistant_id: str, assistant_name: str) -> str:
    """Sync header assistant dropdown with active chat."""
    return (
        '<span data-ollix-current-assistant-id="'
        + html.escape(assistant_id, quote=True)
        + '" data-ollix-current-assistant-name="'
        + html.escape(assistant_name, quote=True)
        + '" style="display:none;width:0;height:0;overflow:hidden" aria-hidden="true"></span>'
    )


def _header_course_state_marker(course_id: str, course_title: str) -> str:
    """Sync header class dropdown after a course switch."""
    return (
        '<span data-ollix-current-course-id="'
        + html.escape(course_id, quote=True)
        + '" data-ollix-current-course-title="'
        + html.escape(course_title, quote=True)
        + '" style="display:none;width:0;height:0;overflow:hidden" aria-hidden="true"></span>'
    )


async def _push_header_context_refresh(user_id: str, role: str) -> None:
    """Re-emit the hidden bootstrap span so the header **Class** and
    **Assistant** dropdowns pick up newly created courses/assistants in the
    *current* session without requiring a logout/login round-trip.

    The frontend (``public/admin-ui.js``) watches the DOM with a
    ``MutationObserver`` and rebuilds the menus whenever it sees a fresh
    ``data-ollix-chat-contexts`` marker.
    """
    try:
        if role == "admin":
            courses = list_courses_as_admin(user_id)
        else:
            courses = get_accessible_courses(user_id)
    except AccessDenied:
        return
    marker = _chat_header_contexts_bootstrap(user_id, courses)
    await cl.Message(content=marker).send()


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
                "No courses yet. Use **Admin** in the **left sidebar**, or type **/admin**. "
                "When you have courses, open **Workspace** in the sidebar for assistants, files, and rosters."
                + _role_marker(role),
            ).send()
            return
        await cl.Message(
            content=(
                f"Welcome, **{cl_user.metadata['display_name']}** (admin).\n\n"
                "Use the **Class** and **Assistant** menus in the **header** (left) to chat. "
                "Manage assistants, documents, and enrollments in **Workspace**; full catalog in **Admin**."
                + _role_marker(role)
                + _chat_header_contexts_bootstrap(user_id, courses)
            ),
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

    if role == "teacher":
        await cl.Message(
            content=(
                f"Welcome, **{cl_user.metadata['display_name']}** (teacher).\n\n"
                "Use the **Class** and **Assistant** menus in the **header** (left) to chat. "
                "**Workspace** in the sidebar is where you create assistants, upload documents, and enroll groups."
                + _role_marker(role)
                + _chat_header_contexts_bootstrap(user_id, courses)
            ),
        ).send()
    else:
        await cl.Message(
            content=(
                f"Welcome, **{cl_user.metadata['display_name']}**!\n\n"
                "Use the **Class** and **Assistant** menus in the **header** (left) to start."
                + _role_marker(role)
                + _chat_header_contexts_bootstrap(user_id, courses)
            ),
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

        student_group = ""
        if role == "student":
            res = await cl.AskUserMessage(
                content="Student group / cohort (optional, e.g. Biology — press Enter to skip):",
                timeout=60,
            ).send()
            student_group = (res.get("output") or "").strip() if res else ""

        created = create_user_as_admin(user_id, username, role, display_name, student_group=student_group)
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
    tab = (action.payload or {}).get("_tab") or "users"
    await _refresh_admin_panel(cl_user.metadata["user_id"], active_tab=tab)


@cl.action_callback("admin_panel_create_user")
async def on_panel_create_user(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    tab = (action.payload or {}).get("_tab") or "users"
    try:
        created = create_user_as_admin(
            user_id,
            action.payload.get("username", ""),
            action.payload.get("role", ""),
            action.payload.get("display_name", ""),
            student_group=(action.payload.get("student_group") or "").strip(),
        )
        await _refresh_admin_panel(
            user_id, f"User '{created['username']}' ({created['role']}) created.", "success",
            active_tab=tab,
        )
    except AccessDenied:
        await _refresh_admin_panel(user_id, FORBIDDEN_MESSAGE, "error", active_tab=tab)
    except ValueError as e:
        await _refresh_admin_panel(user_id, str(e), "error", active_tab=tab)


@cl.action_callback("admin_panel_create_course")
async def on_panel_create_course(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    role = cl_user.metadata.get("role", "")
    tab = (action.payload or {}).get("_tab") or "courses"
    try:
        course = create_course_admin(
            action.payload.get("title", ""),
            action.payload.get("description", ""),
            user_id,
        )
        await _refresh_admin_panel(
            user_id, f"Course '{course['title']}' created.", "success",
            active_tab=tab,
        )
        await _push_header_context_refresh(user_id, role)
    except AccessDenied:
        await _refresh_admin_panel(user_id, FORBIDDEN_MESSAGE, "error", active_tab=tab)
    except ValueError as e:
        await _refresh_admin_panel(user_id, str(e), "error", active_tab=tab)


@cl.action_callback("admin_panel_assign_teacher")
async def on_panel_assign_teacher(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    tab = (action.payload or {}).get("_tab") or "assign"
    try:
        assign_teacher_as_admin(
            action.payload.get("course_id", ""),
            action.payload.get("teacher_id", ""),
            user_id,
        )
        await _refresh_admin_panel(user_id, "Teacher assigned to course.", "success", active_tab=tab)
    except AccessDenied:
        await _refresh_admin_panel(user_id, FORBIDDEN_MESSAGE, "error", active_tab=tab)
    except ValueError as e:
        await _refresh_admin_panel(user_id, str(e), "error", active_tab=tab)


@cl.action_callback("admin_panel_assign_group")
async def on_panel_assign_group(action: cl.Action):
    """Bulk-enroll every student in a group (e.g. "Biology") into a course."""
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    tab = (action.payload or {}).get("_tab") or "assign"
    course_id = (action.payload.get("course_id") or "").strip()
    group_name = (action.payload.get("group_name") or "").strip()
    if not course_id or not group_name:
        await _refresh_admin_panel(
            user_id, "Course and student group are required.", "error", active_tab=tab
        )
        return
    try:
        matched, new_c, already_c = assign_student_group_as_admin(
            course_id, group_name, user_id
        )
        msg = (
            f"Group **{group_name}**: **{new_c}** newly enrolled, "
            f"**{already_c}** already in this course "
            f"({matched} students in that group)."
        )
        await _refresh_admin_panel(user_id, msg, "success", active_tab=tab)
    except AccessDenied:
        await _refresh_admin_panel(user_id, FORBIDDEN_MESSAGE, "error", active_tab=tab)
    except ValueError as e:
        await _refresh_admin_panel(user_id, str(e), "error", active_tab=tab)


# ---------------------------------------------------------------------------
# Workspace panel (teacher / admin course management UI)
# ---------------------------------------------------------------------------


def _require_workspace_role(role: str) -> bool:
    return role in ("teacher", "admin")


@cl.action_callback("workspace_panel_refresh")
async def on_workspace_panel_refresh(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    role = cl_user.metadata.get("role", "")
    if not _require_workspace_role(role):
        return
    p = action.payload or {}
    course_id = (p.get("course_id") or "").strip()
    if course_id:
        cl.user_session.set("workspace_selected_course", course_id)
    else:
        course_id = cl.user_session.get("workspace_selected_course") or ""
    await _refresh_workspace_panel(
        user_id, "", "", selected_course_id=course_id or None,
    )


@cl.action_callback("workspace_create_assistant")
async def on_workspace_create_assistant(action: cl.Action):
    """Single-button flow: enroll the chosen student group, then create the assistant."""
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    role = cl_user.metadata.get("role", "")
    if not _require_workspace_role(role):
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    payload = action.payload or {}
    course_id = (payload.get("course_id") or "").strip()
    name = (payload.get("name") or "").strip()
    instructions = (payload.get("instructions") or "").strip()
    group_name = (payload.get("group_name") or "").strip()
    if not course_id or not name or not group_name:
        await _refresh_workspace_panel(
            user_id,
            "Course, student group and assistant name are required.",
            "error",
            selected_course_id=course_id or None,
        )
        return
    try:
        if role == "admin":
            matched, new_c, _already_c = assign_student_group_as_admin(course_id, group_name, user_id)
        else:
            matched, new_c, _already_c = enroll_student_group_in_course(course_id, group_name, user_id)
        create_course_assistant(course_id, name, instructions, user_id)
        if new_c:
            msg = (
                f"Assistant **{name}** created. Enrolled **{new_c}** new "
                f"student(s) from group **{group_name}** "
                f"({matched} total in cohort)."
            )
        else:
            msg = (
                f"Assistant **{name}** created. Group **{group_name}** "
                f"already enrolled ({matched} student(s))."
            )
        await _refresh_workspace_panel(user_id, msg, "success", selected_course_id=course_id)
        await _push_header_context_refresh(user_id, role)
    except AccessDenied:
        await _refresh_workspace_panel(user_id, FORBIDDEN_MESSAGE, "error", selected_course_id=course_id)
    except ValueError as e:
        await _refresh_workspace_panel(user_id, str(e), "error", selected_course_id=course_id)


@cl.action_callback("workspace_upload_document")
async def on_workspace_upload_document(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    role = cl_user.metadata.get("role", "")
    if not _require_workspace_role(role):
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    course_id = (action.payload or {}).get("course_id", "")
    course_title = "Course"
    try:
        for c in _workspace_courses(user_id, role):
            if c["id"] == course_id:
                course_title = c.get("title") or course_title
                break
    except AccessDenied:
        pass
    if not course_id:
        await _refresh_workspace_panel(
            user_id, "Select a course in Workspace first.", "error", selected_course_id=None,
        )
        return
    try:
        files = await cl.AskFileMessage(
            content=f"Upload a document for **{course_title}**:",
            accept=["text/plain", "application/pdf", "application/msword",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"],
            max_size_mb=ollix_config.MAX_DOCUMENT_SIZE_MB,
            timeout=120,
        ).send()
        if not files:
            await _refresh_workspace_panel(
                user_id, "Upload cancelled.", "error", selected_course_id=course_id,
            )
            return
        f = files[0]
        dest = os.path.join(".files", f.name)
        shutil.copy2(f.path, dest)
        result = await asyncio.to_thread(
            upload_course_document, course_id, f.name, dest, user_id, f.type or ""
        )
        doc = result["document"]
        await _refresh_workspace_panel(
            user_id,
            (
                f"Uploaded **{doc['filename']}** — **{result['chunks_indexed']}** chunks indexed; "
                f"embeddings: **{result['embedding_model']}** ({result['embedding_status']})."
            ),
            "success",
            selected_course_id=course_id,
        )
    except AccessDenied:
        await _refresh_workspace_panel(user_id, FORBIDDEN_MESSAGE, "error", selected_course_id=course_id)
    except OllamaError as e:
        await _refresh_workspace_panel(user_id, str(e), "error", selected_course_id=course_id)
    except ValueError as e:
        await _refresh_workspace_panel(user_id, str(e), "error", selected_course_id=course_id)


@cl.action_callback("workspace_delete_document")
async def on_workspace_delete_document(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    role = cl_user.metadata.get("role", "")
    if not _require_workspace_role(role):
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    payload = action.payload or {}
    course_id = payload.get("course_id", "")
    document_id = payload.get("document_id", "")
    try:
        deleted = delete_course_document(document_id, user_id)
        msg = (
            f"Deleted **{payload.get('filename', 'document')}**."
            if deleted
            else "Document not found or already deleted."
        )
        mtype = "success" if deleted else "error"
        await _refresh_workspace_panel(user_id, msg, mtype, selected_course_id=course_id)
    except AccessDenied:
        await _refresh_workspace_panel(user_id, FORBIDDEN_MESSAGE, "error", selected_course_id=course_id)


@cl.action_callback("workspace_unenroll_student")
async def on_workspace_unenroll_student(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    role = cl_user.metadata.get("role", "")
    if not _require_workspace_role(role):
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    payload = action.payload or {}
    course_id = payload.get("course_id", "")
    student_id = payload.get("student_id", "")
    username = payload.get("username", "?")
    try:
        if role == "admin":
            unenroll_student_as_admin(course_id, student_id, user_id)
        else:
            unenroll_student_from_course(course_id, student_id, user_id)
        await _refresh_workspace_panel(
            user_id, f"Removed **{username}** from the course.", "success", selected_course_id=course_id,
        )
    except AccessDenied:
        await _refresh_workspace_panel(user_id, FORBIDDEN_MESSAGE, "error", selected_course_id=course_id)
    except ValueError as e:
        await _refresh_workspace_panel(user_id, str(e), "error", selected_course_id=course_id)


# ---------------------------------------------------------------------------
# Course chat flow
# ---------------------------------------------------------------------------


async def _finalize_assistant_chat(
    user_id: str, role: str, course_id: str, course_title: str, assistant_id: str
) -> None:
    """Start or switch the active course chat to the given assistant; send confirmation."""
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
    hdr_c = _header_course_state_marker(course_id, course_title)
    hdr_a = _header_assistant_state_marker(assistant_id, assistant["name"])
    await cl.Message(
        content=f"Now chatting with **{assistant['name']}**. Ask anything!" + hdr_c + hdr_a
    ).send()


async def _apply_course_selection(user_id: str, role: str, course_id: str, course_title: str) -> None:
    """Shared course switch: session, assistants, and Chainlit messages (mirrors select_course action)."""
    try:
        assistants = get_course_assistants(course_id, user_id)
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return

    cl.user_session.set("course_id", course_id)
    cl.user_session.set("chat_record", None)

    hdr_c = _header_course_state_marker(course_id, course_title)

    if not assistants:
        if role == "student":
            msg = "This course has no assistants configured yet. Please check back later."
        else:
            msg = (
                f"**{course_title}** has no assistants yet. Create one in **Workspace** (sidebar), "
                "then pick it from the **header**."
            )
        await cl.Message(content=msg + hdr_c).send()
        return

    if len(assistants) == 1:
        assistant = assistants[0]
        chat_record = start_course_chat(course_id, user_id, assistant["id"], f"Chat - {assistant['name']}")
        cl.user_session.set("chat_record", chat_record)
        cl.user_session.set("assistant_record", assistant)
        hdr_a = _header_assistant_state_marker(assistant["id"], assistant["name"])
        await cl.Message(
            content=(
                f"You're now in **{course_title}** with assistant **{assistant['name']}**. Ask anything!"
            )
            + hdr_c
            + hdr_a
        ).send()
        return

    # Several assistants: chat stays clean — pick from header (same as students).
    amark = _student_assistants_list_marker(course_id, assistants)
    await cl.Message(content=amark + hdr_c).send()


@cl.action_callback("select_course")
async def on_select_course(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    role = cl_user.metadata.get("role", "")
    course_id = action.payload["course_id"]
    course_title = action.label or "Course"
    await _apply_course_selection(user_id, role, course_id, course_title)


@cl.action_callback("select_assistant")
async def on_select_assistant(action: cl.Action):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    role = cl_user.metadata.get("role", "")
    course_id = action.payload["course_id"]
    assistant_id = action.payload["assistant_id"]
    course_title = ""
    try:
        catalog = _workspace_courses(user_id, role)
    except AccessDenied:
        catalog = []
    for c in catalog:
        if c["id"] == course_id:
            course_title = c["title"]
            break
    await _finalize_assistant_chat(user_id, role, course_id, course_title or "Course", assistant_id)


@cl.on_message
async def on_message(message: cl.Message):
    cl_user = cl.user_session.get("user")
    user_id = cl_user.metadata["user_id"]
    role = cl_user.metadata.get("role", "")

    content_stripped = message.content.strip()
    if content_stripped == "/admin":
        if role == "admin":
            await _open_admin_panel(user_id)
        else:
            await cl.Message(content="Unknown command.").send()
        return

    if content_stripped == "/workspace":
        if role in ("teacher", "admin"):
            await _open_workspace_panel(user_id)
        else:
            await cl.Message(content="Unknown command.").send()
        return

    m_pick = STUDENT_PICK_CMD.match(content_stripped)
    if m_pick and role in HEADER_CHAT_ROLES:
        want_course, want_asst = m_pick.group(1), m_pick.group(2)
        try:
            catalog = _workspace_courses(user_id, role)
        except AccessDenied:
            await cl.Message(content=FORBIDDEN_MESSAGE).send()
            return
        if not any(c["id"] == want_course for c in catalog):
            if role == "student":
                err = "That class is not available or you are not enrolled."
            elif role == "teacher":
                err = "That course is not assigned to you."
            else:
                err = "That course was not found."
            await cl.Message(content=err).send()
            return
        try:
            alist = get_course_assistants(want_course, user_id)
        except AccessDenied:
            await cl.Message(content=FORBIDDEN_MESSAGE).send()
            return
        if not any(a["id"] == want_asst for a in alist):
            await cl.Message(content="That assistant is not available in this class.").send()
            return
        ct = next((c["title"] for c in catalog if c["id"] == want_course), "Course")
        await _finalize_assistant_chat(user_id, role, want_course, ct, want_asst)
        return

    m_asst_only = STUDENT_ASSISTANT_CMD.match(content_stripped)
    if m_asst_only and role in HEADER_CHAT_ROLES:
        want_asst = m_asst_only.group(1)
        session_course = cl.user_session.get("course_id")
        if not session_course:
            await cl.Message(content="Select a class in the header first.").send()
            return
        try:
            catalog = _workspace_courses(user_id, role)
        except AccessDenied:
            await cl.Message(content=FORBIDDEN_MESSAGE).send()
            return
        if not any(c["id"] == session_course for c in catalog):
            await cl.Message(content="That course is no longer available. Pick a class in the header.").send()
            return
        try:
            alist = get_course_assistants(session_course, user_id)
        except AccessDenied:
            await cl.Message(content=FORBIDDEN_MESSAGE).send()
            return
        if not any(a["id"] == want_asst for a in alist):
            await cl.Message(content="That assistant is not available in this class.").send()
            return
        ct = next((c["title"] for c in catalog if c["id"] == session_course), "Course")
        await _finalize_assistant_chat(user_id, role, session_course, ct, want_asst)
        return

    m_course = STUDENT_COURSE_CMD.match(content_stripped)
    if m_course and role in HEADER_CHAT_ROLES:
        want_id = m_course.group(1)
        try:
            catalog = _workspace_courses(user_id, role)
        except AccessDenied:
            await cl.Message(content=FORBIDDEN_MESSAGE).send()
            return
        found = next((c for c in catalog if c["id"] == want_id), None)
        if not found:
            if role == "student":
                err = "That course is not available or you are not enrolled."
            elif role == "teacher":
                err = "That course is not assigned to you."
            else:
                err = "That course was not found."
            await cl.Message(content=err).send()
            return
        await _apply_course_selection(user_id, role, found["id"], found["title"])
        return

    course_id = cl.user_session.get("course_id")
    chat_record = cl.user_session.get("chat_record")

    if not course_id:
        await cl.Message(
            content="Select a **class** in the **header** first, or type `/start` if your menu is empty."
        ).send()
        return

    if not chat_record:
        if role == "student":
            await cl.Message(
                content="Pick your **class** and **assistant** from the **header** on the left, then chat here."
            ).send()
        else:
            await cl.Message(
                content=(
                    "Choose an **assistant** from the **header** for this class, or add one in **Workspace** "
                    "if the course has none yet."
                )
            ).send()
        return

    try:
        response_text = await asyncio.to_thread(
            generate_chat_response, chat_record["id"], user_id, message.content
        )
    except AccessDenied:
        await cl.Message(content=FORBIDDEN_MESSAGE).send()
        return
    except ValueError as e:
        await cl.Message(content=str(e)).send()
        return
    except OllamaError as e:
        await cl.Message(
            content=(
                f"**The local AI service (Ollama) is not available or returned an error.**\n\n{str(e)}\n\n"
                "Check that Ollama is running, models are pulled (e.g. "
                f"`ollama pull {ollix_config.OLLAMA_CHAT_MODEL}` and "
                f"`ollama pull {ollix_config.OLLAMA_EMBED_MODEL}`), and that `OLLAMA_BASE_URL` points to your server."
            )
        ).send()
        return

    await cl.Message(content=response_text).send()
