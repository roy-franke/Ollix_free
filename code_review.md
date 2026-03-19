# Architecture Review of Ollix Free

> **Last updated:** After admin side panel implementation (`cl.CustomElement` + `cl.ElementSidebar` with `AdminPanel.jsx`).

## 1. High-Level Structure

**Backend:** Pure Python, service-layered, running on **Chainlit** (a Python chat-UI framework). There are no REST/HTTP endpoints — all user interaction flows through Chainlit's decorator-based event hooks (`@cl.on_chat_start`, `@cl.on_message`, `@cl.action_callback`).

**Frontend:** Chainlit's built-in chat interface, enhanced with custom JS/CSS loaded from `public/` and a custom React element in `public/elements/`. All roles see the same course-select → assistant-select → chat flow on login. For **admin**, a custom "Admin" button (with gear icon) is injected into the top-right header area via `public/admin-ui.js`. Clicking the button (or typing `/admin`) opens a dedicated **Admin Panel** in Chainlit's sidebar via `cl.ElementSidebar` + `cl.CustomElement`. The sidebar renders `public/elements/AdminPanel.jsx` — a tabbed React panel with Users, Courses, and Assignments sections. Non-admin users do not see the button or the panel.

**Folder structure:**

| Path | Purpose |
|---|---|
| `app.py` | Chainlit entry point — auth callback, `/admin` handler, `_open_admin_panel` / `_refresh_admin_panel` helpers, admin panel action callbacks (via `callAction`), legacy chat-based admin callbacks (fallback), role marker for frontend, chat flow, AccessDenied handling |
| `core/config.py` | Env vars: DB path, demo passwords (admin, teacher, student) |
| `core/database.py` | SQLite schema, connection manager, seed data, role migration |
| `auth/models.py` | User CRUD (create, get, list) |
| `auth/services.py` | Login authentication, user management (create/list, admin-only), role validation, duplicate-username check |
| `courses/models.py` | Course CRUD, teacher/student assignment, membership queries |
| `courses/services.py` | Course business logic: create_course_admin, list_courses_as_admin, assign_teacher_as_admin, assign_student_as_admin |
| `courses/access.py` | RBAC guards: require_admin, require_role, require_admin_or_teacher_in_course, course access (admin can access any course) |
| `ai/models.py` | Assistant, chat, message, document CRUD |
| `ai/services.py` | AI business logic with course-scoped access checks (admin override for teacher actions) |
| `verify_setup.py` | RBAC verification script (course creation, user mgmt, assistants, documents) |
| `public/admin-ui.js` | Custom JS: detects admin role from hidden `data-ollix-role` span, injects "Admin" button into Chainlit header, triggers `/admin` via `#chat-input` + `#chat-submit` |
| `public/admin-ui.css` | Styles for the injected Admin button (transparent, subtle border, matches Chainlit header) |
| `public/elements/AdminPanel.jsx` | Custom React element: tabbed admin panel (Users, Courses, Assignments) rendered in the sidebar; uses shadcn UI components + `callAction` to invoke backend callbacks |
| `.chainlit/config.toml` | Chainlit config: `custom_js`, `custom_css`, `unsafe_allow_html = true` for role marker |
| `ollix/` | **Empty directory** — dead/unused |
| `.chainlit/` | Chainlit framework config + translations |
| `.files/` | Chainlit element file storage — required by `cl.ElementSidebar.set_elements()` to persist element content for frontend retrieval; created at startup via `os.makedirs(".files", exist_ok=True)` |

---

## 2. User Roles Found

### Admin

- **Found:** Yes
- **Where defined:** Schema CHECK constraint (`'admin'`), seed data in `core/database.py`, auth in `auth/services.py` via `_password_for_role()`
- **Where stored:** `users.role = 'admin'` in SQLite. Schema: `CHECK(role IN ('admin', 'teacher', 'student'))`
- **Where enforced in backend:** `courses/access.py` → `require_admin()` for course creation, user management, list courses, assign teacher/student. `require_admin_or_teacher_in_course()` allows admin override for assistant/document operations.
- **Where reflected in frontend:** Admin sees course selection on login (same as teacher/student); can chat in any course. An "Admin" button (gear icon) is injected into the top-right header via `public/admin-ui.js` — clicking it sends `/admin` to the chat, which opens the **Admin Panel** in Chainlit's sidebar (via `cl.ElementSidebar` + `cl.CustomElement("AdminPanel")`). The sidebar renders `AdminPanel.jsx`, a tabbed React panel with Users, Courses, and Assignments sections. Panel actions use `callAction` to invoke backend callbacks (`admin_panel_create_user`, `admin_panel_create_course`, `admin_panel_assign_teacher`, `admin_panel_assign_student`, `admin_panel_refresh`). The button only appears for admin. Fallback: typing `/admin` still works. Legacy chat-based admin actions (`admin_list_users`, etc.) also remain as fallback.
- **Issues/gaps:** Teacher/student cleanup (unenroll, remove teacher) not yet in UI.

### Teacher

- **Found:** Yes
- **Where defined:** Schema CHECK constraint (`'teacher'`), seed data in `core/database.py`, auth in `auth/services.py`
- **Where stored:** `users.role = 'teacher'` in SQLite; course membership in `course_teachers` junction table
- **Where enforced in backend:** `courses/access.py` → `require_teacher_access()` for enrollment/unenrollment. `require_admin_or_teacher_in_course()` for assistant create/update/delete, document upload/delete. Teachers **cannot** create courses (admin-only).
- **Where reflected in frontend:** Role displayed in welcome message. No actions shown/hidden by role.
- **Issues/gaps:** Teacher role works for course-scoped operations. Course creation correctly restricted to admin.

### Student

- **Found:** Yes
- **Where defined:** Schema CHECK constraint (`'student'`), seed data in `core/database.py`, auth in `auth/services.py`
- **Where stored:** `users.role = 'student'` in SQLite; course enrollment in `course_students` junction table
- **Where enforced in backend:** `courses/access.py` → `require_course_access()` for read/chat. Students blocked from teacher-only actions (assistant/document) and admin-only actions (course creation, user management).
- **Where reflected in frontend:** Role displayed in welcome message. Same UI flow as teachers.
- **Issues/gaps:** Student restrictions enforced at service layer. No explicit "student cannot do X" guard, but `require_admin_or_teacher_in_course` and `require_admin` block students from privileged actions.

---

## 3. Backend Review

### Auth status

Demo auth in `auth/services.py`. `authenticate()` uses `_password_for_role()` to match per-role passwords from env vars:

- `DEMO_ADMIN_PASSWORD` (default `admin123`) for admin
- `DEMO_TEACHER_PASSWORD` (default `teacher123`) for teacher
- `DEMO_STUDENT_PASSWORD` (default `student123`) for student

Each role has its own password; no fallback to student password for admin/teacher.

### RBAC status

**Implemented.** Guard functions in `courses/access.py`:

| Guard | What it checks |
|---|---|
| `require_admin(user_id)` | User has role `admin` |
| `require_role(user_id, allowed_roles)` | User has one of the allowed roles |
| `require_admin_or_teacher_in_course(user_id, course_id)` | User is admin OR teacher assigned to course |
| `require_course_access(user_id, course_id)` | User is admin (any course) OR teacher/student in the course |
| `require_teacher_access(user_id, course_id)` | User is in `course_teachers` for that course |

### Route protection status

There are no HTTP routes. All entry points are Chainlit callbacks:

| Callback | Protected? |
|---|---|
| `auth_callback` (login) | Yes — password check |
| `on_chat_start` | Role-based — admin sees all courses (or "no courses" + /admin hint); teacher/student see their courses |
| `admin_list_users` | Yes — `list_users_as_admin` uses `require_admin`; AccessDenied caught (legacy chat fallback) |
| `admin_create_user` | Yes — `create_user_as_admin` uses `require_admin`; AccessDenied caught (legacy chat fallback) |
| `admin_list_courses` | Yes — `list_courses_as_admin` uses `require_admin`; AccessDenied caught (legacy chat fallback) |
| `admin_create_course` | Yes — `create_course_admin` uses `require_admin`; AccessDenied caught (legacy chat fallback) |
| `admin_assign_teacher*` | Yes — `assign_teacher_as_admin` uses `require_admin`; AccessDenied caught (legacy chat fallback) |
| `admin_assign_student*` | Yes — `assign_student_as_admin` uses `require_admin`; AccessDenied caught (legacy chat fallback) |
| `admin_panel_refresh` | Yes — `list_users_as_admin` + `list_courses_as_admin`; AccessDenied caught (sidebar panel) |
| `admin_panel_create_user` | Yes — `create_user_as_admin`; AccessDenied + ValueError caught (sidebar panel) |
| `admin_panel_create_course` | Yes — `create_course_admin`; AccessDenied + ValueError caught (sidebar panel) |
| `admin_panel_assign_teacher` | Yes — `assign_teacher_as_admin`; AccessDenied + ValueError caught (sidebar panel) |
| `admin_panel_assign_student` | Yes — `assign_student_as_admin`; AccessDenied + ValueError caught (sidebar panel) |
| `select_course` | Yes — `get_course_assistants` checks membership; AccessDenied caught |
| `select_assistant` | Yes — `start_course_chat` checks membership; AccessDenied caught |
| `on_message` | Yes — `/admin` opens admin sidebar panel (admin only); `add_message_to_chat` checks membership; AccessDenied caught |

`AccessDenied` is caught in `app.py` and returns a clean "This action is not permitted." message.

### Course-scope enforcement status

Enforced at the **service layer** in `ai/services.py` and `courses/services.py`:

| Action | Guard used |
|---|---|
| Create course | `require_admin` (admin only) |
| List courses | `require_admin` (admin only) |
| Assign teacher to course | `require_admin` (admin only) |
| Assign student to course | `require_admin` (admin only) |
| Create user | `require_admin` (admin only) |
| List users | `require_admin` (admin only) |
| Create assistant | `require_admin_or_teacher_in_course` |
| Update assistant | `require_admin_or_teacher_in_course` |
| Delete assistant | `require_admin_or_teacher_in_course` |
| List assistants | `require_course_access` |
| Start chat | `require_course_access` |
| List chats | `require_course_access` |
| Add message | `require_course_access` + owner check |
| Upload document | `require_admin_or_teacher_in_course` |
| List documents | `require_course_access` |
| Delete document | `require_admin_or_teacher_in_course` |

### Authorization rules (enforced)

| Action | Allowed roles |
|--------|---------------|
| Create course | Admin only |
| List courses | Admin only |
| Assign teacher to course | Admin only |
| Assign student to course | Admin only |
| Create user | Admin only |
| List users | Admin only |
| Create/update/delete assistant | Admin or teacher in course |
| Upload/delete document | Admin or teacher in course |
| Enroll/unenroll student | Teacher in course |
| Access course (assistants, chat, messages) | Admin (any course) or teacher/student in course |

### Main risks (remaining)

1. **Raw model access** — `auth.models.create_user` and `list_users` remain unprotected; use `auth.services.create_user_as_admin` and `list_users_as_admin` for privileged operations
2. **password_hash** is always empty — works for demo; real hashing needed for production

---

## 4. Frontend Review

### Role-aware UI status

**Implemented.** All roles see the same course-select → assistant-select → chat flow on login. For admin, a custom "Admin" button is injected into the top-right header area (next to Readme, theme toggle, avatar) via `public/admin-ui.js`. The button is only visible when `data-ollix-role="admin"` is detected in the DOM (set by a hidden `<span>` in the backend-rendered welcome message). Non-admin users do not see the button. Non-admin who type `/admin` see "Unknown command."; non-admin who somehow trigger admin callbacks receive "This action is not permitted." via backend `AccessDenied`. Main chat stays clean; no persistent admin menu.

### Current admin UI — Side Panel

**Implemented.** Primary entry point: the "Admin" button (gear icon) in the top-right header. Clicking it sends `/admin` to the chat. Fallback: typing `/admin` manually. Either way, a dedicated **Admin Panel** opens in Chainlit's sidebar.

**Side panel architecture:**

1. **Trigger:** The `/admin` message handler in `on_message` calls `_open_admin_panel(user_id)`.
2. **Backend creates the element:** `_open_admin_panel` fetches all users and courses via the service layer, then creates a `cl.CustomElement(name="AdminPanel", props={...})`. The `name` must match the JSX filename in `public/elements/`.
3. **Sidebar opened via `cl.ElementSidebar`:** The panel is opened using two Chainlit API calls:
   - `cl.ElementSidebar.set_title("Admin Panel")` — sets the sidebar title and opens it
   - `cl.ElementSidebar.set_elements([panel])` — sends the element to the frontend; Chainlit persists the element's JSON content to `.files/{session_id}/` so the frontend can fetch it, then emits a WebSocket event to render the element in the sidebar
4. **JSX renders in sidebar:** Chainlit's frontend loads `public/elements/AdminPanel.jsx`, injects the `props` object as a global, and renders the component in the sidebar region.
5. **Panel stored in session:** The element reference is stored via `cl.user_session.set("admin_panel", panel)` so action callbacks can update it later.

**AdminPanel.jsx component:**

- Located at `public/elements/AdminPanel.jsx`
- Uses Chainlit's built-in React + shadcn UI components (`Card`, `Button`, `Input`, `Label`, `Badge`, `Separator`) and lucide-react icons
- Three tabs: **Users**, **Courses**, **Assignments** — toggled via local `useState`
- `props` is globally injected by Chainlit (not a function argument); contains `users`, `courses`, `teachers`, `students`, `message`, `messageType`, `_updateId`
- `callAction` is globally injected; used to invoke Python `@cl.action_callback` functions with payload data
- Native `<select>` elements used for dropdowns (avoids Radix portal issues in Chainlit's shadow DOM)
- `useEffect` watches `props._updateId` to detect backend updates and clear forms on success

**Panel actions (via `callAction`):**

| JSX action | Backend callback | What it does |
|------------|-----------------|--------------|
| Refresh button | `admin_panel_refresh` | Re-fetches all users and courses |
| Create User form | `admin_panel_create_user` | Creates user with username, display_name, role; validates and returns error/success |
| Create Course form | `admin_panel_create_course` | Creates course with title, description |
| Assign Teacher form | `admin_panel_assign_teacher` | Assigns selected teacher to selected course |
| Assign Student form | `admin_panel_assign_student` | Assigns selected student to selected course |

**Panel refresh flow:**

When a backend callback completes (e.g. user created), it calls `_refresh_admin_panel(user_id, message, message_type)` which:
1. Retrieves the stored panel from `cl.user_session`
2. Re-fetches all users and courses from the database
3. Updates `panel.props` with fresh data + success/error message
4. Syncs `panel.content = json.dumps(panel.props)` (required because `CustomElement` serializes props to content on init but doesn't auto-sync on prop changes)
5. Calls `await panel.update()` which pushes the updated element to the frontend, triggering a re-render of the JSX

**`.files` directory requirement:**

`cl.ElementSidebar.set_elements()` calls `element.send()` internally, which persists the element's content (JSON) to `.files/{session_id}/` via `context.session.persist_file()`. On Windows, this fails with `FileNotFoundError [WinError 3]` if `.files/` doesn't exist, because Chainlit uses `mkdir(exist_ok=True)` without `parents=True`. Fixed by calling `os.makedirs(".files", exist_ok=True)` at module load time and inside `_open_admin_panel`.

### Legacy chat-based admin actions (fallback)

The original chat-based admin actions (`admin_list_users`, `admin_create_user`, `admin_list_courses`, `admin_create_course`, `admin_assign_teacher*`, `admin_assign_student*`) remain in `app.py` as `@cl.action_callback` handlers. These use `AskUserMessage` flows in the chat. They are not the primary UX but serve as fallback if the sidebar panel fails.

### Current teacher UI
Does not exist as a distinct experience. Teachers see the same course-select → assistant-select → chat flow as students. Assistant creation and document upload are not yet wired to UI.

### Current student UI
Same flow as teacher. The student cannot trigger assistant creation or document upload because **those service functions aren't wired to any UI action** — they only exist as importable Python functions.

### Custom JS/CSS enhancement

- `public/admin-ui.js` loaded via `.chainlit/config.toml` (`custom_js = "/public/admin-ui.js"`)
- `public/admin-ui.css` loaded via `.chainlit/config.toml` (`custom_css = "/public/admin-ui.css"`)
- `unsafe_allow_html = true` enabled so the hidden `<span data-ollix-role="...">` renders in the DOM
- JS detects admin role via the `data-ollix-role` attribute + `sessionStorage` cache
- JS finds the Chainlit header (`div[class*="h-[60px]"]`), locates the right-side container (`div[class*="gap-1"]`), and injects the button
- On click: sets `#chat-input` value to `/admin` via native setter, dispatches `input` event, then clicks `#chat-submit` after 200ms delay (for React state sync)
- MutationObserver + periodic polling ensure the button reappears after React re-renders
- If JS fails or role marker is absent, the button simply doesn't appear; `/admin` fallback works

### Unsafe/missing pieces

- Admin side panel: implemented via `cl.CustomElement` + `cl.ElementSidebar`; AdminPanel.jsx renders in sidebar with Users, Courses, Assignments tabs; all CRUD actions wired via `callAction`
- Header button: "Admin" button in header triggers `/admin` which opens the sidebar panel
- Fallback: `/admin` typed manually still works; legacy chat-based callbacks remain
- Teacher/student UI: assistant creation, document upload, enrollment management not yet wired
- Backend RBAC enforced — unauthorized admin callback attempts return clean forbidden message

---

## 5. Database / Model Review

### Users and roles

```
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('admin', 'teacher', 'student')),
    display_name TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
```

- `role` column exists with CHECK constraint allowing `admin`, `teacher`, `student`
- Migration runs on existing DBs to add `admin` to the constraint
- `password_hash` column exists but is always stored as empty string `""`

### Course relations

- `course_teachers` — junction table (course_id, user_id) with CASCADE deletes. Correct.
- `course_students` — junction table (course_id, user_id) with CASCADE deletes. Correct.
- `courses.created_by` — FK to `users.id`. Correct.

### Assistants/chats/documents relations

- `assistants.course_id` — NOT NULL FK to courses. Correct, always course-scoped.
- `chats.course_id` — NOT NULL FK to courses. Correct.
- `chats.assistant_id` — nullable FK to assistants (SET NULL on delete). Correct.
- `documents.course_id` — NOT NULL FK to courses. Correct.
- All have appropriate indexes.

### Seeded users found

| Username | Role | Password | Display Name |
|---|---|---|---|
| `admin1` | admin | `admin123` | Demo Admin |
| `teacher1` | teacher | `teacher123` | Demo Teacher |
| `student1` | student | `student123` | Demo Student |

A demo course "Introduction to AI" is seeded with `teacher1` as teacher and `student1` as enrolled student. One assistant "AI Tutor" is seeded in that course. Admin is added on fresh DB or when no admin exists (migration path).

---

## 6. Files to Inspect First

| File | What it does |
|---|---|
| `core/database.py` | Schema (admin in role CHECK), migration for existing DBs, seed data with admin |
| `core/config.py` | `DEMO_ADMIN_PASSWORD`, `DEMO_TEACHER_PASSWORD`, `DEMO_STUDENT_PASSWORD` |
| `courses/access.py` | RBAC guards: `require_admin`, `require_role`, `require_admin_or_teacher_in_course`, course access (admin bypass) |
| `courses/services.py` | `create_course_admin`, `list_courses_as_admin`, `assign_teacher_as_admin`, `assign_student_as_admin`, enrollment (teacher-only) |
| `auth/services.py` | `authenticate`, `create_user_as_admin`, `list_users_as_admin`, `VALID_ROLES`, validation |
| `ai/services.py` | Assistant/document/chat services with `require_admin_or_teacher_in_course` |
| `app.py` | Chainlit handlers: `_open_admin_panel` / `_refresh_admin_panel`, panel action callbacks (`admin_panel_*`), legacy chat callbacks (`admin_list_*` etc.), `_role_marker()`, `/admin` handler, chat flow, AccessDenied handling |
| `public/elements/AdminPanel.jsx` | Custom React element: tabbed admin panel (Users, Courses, Assignments); uses shadcn components + `callAction` for backend interaction |
| `public/admin-ui.js` | Custom JS: header button injection, role detection, `/admin` trigger via `#chat-input` + `#chat-submit` |
| `public/admin-ui.css` | Admin button styles |
| `.chainlit/config.toml` | `custom_js`, `custom_css`, `unsafe_allow_html` |
| `verify_setup.py` | RBAC verification (course creation, user mgmt, assistants, documents) |

---

## 7. Gaps Before Next Step (Prioritized)

| Priority | Gap | Detail |
|---|---|---|
| **P1** | Raw model bypass | Callers must use `create_user_as_admin`/`list_users_as_admin`, not `auth.models` directly |
| **P2** | `password_hash` always empty | Demo works; real hashing needed for production |
| **P2** | Teacher/student UI cleanup | Assistant creation, document upload, enrollment management not yet wired to UI |
| **P3** | `ollix/` directory empty | Dead weight; can be removed |
| **P3** | Legacy chat admin callbacks | Old chat-based `admin_list_users`, `admin_create_user`, etc. remain as fallback; could be removed once side panel is confirmed stable |

**Phase 1 RBAC backend hardening is complete.** **Admin UI is complete:** header "Admin" button → `/admin` → `cl.ElementSidebar` opens `AdminPanel.jsx` in the sidebar. Legacy chat-based admin actions remain as fallback. Remaining work: teacher/student UI (assistant/document management), production auth (password hashing).
