# Architecture Review of Ollix Free

> **Last updated:** 2026-03-29 — **Phase 2: Ollama LLM + RAG pipeline live.** Chat is no longer a placeholder — `generate_chat_response()` in `ai/services.py` embeds the user query via Ollama, retrieves top-K document chunks by cosine similarity, builds a structured system prompt, and calls the local Ollama chat model. New modules: `ai/ollama_client.py` (Ollama HTTP client), `ai/prompting.py` (system-prompt builder + injection guard), `ai/retrieval.py` (text extraction, chunking, cosine retrieval). New `document_chunks` table stores vectors. `users` table gains `student_group` for bulk group enrollment. Test suite added under `tests/`.

## 1. High-Level Structure

**Backend:** Pure Python, service-layered, running on **Chainlit** (a Python chat-UI framework). There are no REST/HTTP endpoints — all user interaction flows through Chainlit's decorator-based event hooks (`@cl.on_chat_start`, `@cl.on_message`, `@cl.action_callback`).

**Frontend:** Chainlit chat plus **custom JS/CSS** and two **custom React elements** in `public/elements/`. **Management is separated from chat:** teachers and admins use **Workspace** (course-scoped dashboard in `cl.ElementSidebar` + `WorkspacePanel.jsx`) for assistants, documents, and enrollment; admins also use **Admin** (same sidebar pattern + `AdminPanel.jsx`) for users and global course assignments. **Chat** is only for assistant threads and placeholder replies. A **fixed left dock** (`#ollix-app-dock`) shows **Workspace** + **Admin** (admin only); it discovers role via `data-ollix-role` with a **shadow-DOM–deep** query (Chainlit often nests messages under open shadow roots) and toggles `body.ollix-dock-padding` so content is not covered. Nav actions still submit **`/workspace`** / **`/admin`** through the composer (with optional suppression of the slash-only user bubble in JS). **Students** get no dock, no `/workspace`; `/workspace` → "Unknown command." **Students** see course → assistant → chat only.

**Folder structure:**

| Path | Purpose |
|---|---|
| `app.py` | Chainlit entry — auth, **`/admin`** / **`/workspace`**, `_open_admin_panel` / `_refresh_admin_panel`, `_open_workspace_panel` / `_refresh_workspace_panel`, `admin_panel_*`, **`workspace_*`** callbacks, legacy chat `admin_*` actions, `on_chat_start`, `select_course` / `select_assistant` (chat actions only for staff — no in-chat course management), `_role_marker()`, **live chat via `generate_chat_response`**; `_admin_menu_actions()` unused |
| `core/config.py` | `DATABASE_PATH`, `DEMO_*_PASSWORD` env vars; **Ollama/RAG settings**: `OLLAMA_BASE_URL`, `OLLAMA_CHAT_MODEL`, `OLLAMA_EMBED_MODEL`, `LOCAL_ONLY`, `MAX_DOCUMENT_SIZE_MB`, `RAG_TOP_K`, `CHUNK_SIZE`, `CHUNK_OVERLAP`, `ALLOW_EXAM_SOLUTIONS`, `ALLOW_DIRECT_ANSWERS`, `OLLAMA_REQUEST_TIMEOUT_SEC`, `CHAT_HISTORY_MESSAGE_LIMIT` |
| `core/database.py` | SQLite schema, connection manager, seed data, role migration; **`document_chunks` table** for RAG vector storage; `users.student_group` column |
| `auth/models.py` | User CRUD (create, get, list) |
| `auth/services.py` | Login authentication, user management (create/list, admin-only), role validation, duplicate-username check; `create_user_as_admin` accepts `student_group` |
| `courses/models.py` | Course CRUD, teacher/student assignment, membership queries; **`assign_students_by_group`** bulk enroll by `student_group` |
| `courses/services.py` | Course business logic: create_course_admin, list_courses_as_admin, assign_teacher_as_admin, assign_student_as_admin, **enroll_student_in_course**, **unenroll_student_from_course**, **unenroll_student_as_admin**, **`enroll_student_group_in_course`** (teacher), **`assign_student_group_as_admin`** (admin), **get_course_enrolled_students**, **find_student_by_username** |
| `courses/access.py` | RBAC guards: require_admin, require_role, require_admin_or_teacher_in_course, course access (admin can access any course) |
| `ai/models.py` | Assistant, chat, message, document CRUD; **`insert_document_chunks`**, **`delete_chunks_for_document`**, **`list_chunk_rows_for_course`**, **`count_chunks_for_document`** |
| `ai/ollama_client.py` | **New.** Pure stdlib HTTP client for local Ollama only — `chat_with_ollama()` (non-streaming), `embed_texts()` (batch); `OllamaError` exception; `LOCAL_ONLY` guard validates host is `localhost`/`127.0.0.1` |
| `ai/prompting.py` | **New.** `sanitize_user_message()` — regex-based prompt-injection guard (returns `is_injection` bool); `build_system_prompt()` — assembles platform rules → course → assistant instructions → RAG knowledge block; `injection_fallback_message()` |
| `ai/retrieval.py` | **New.** `extract_text_from_file()` — local TXT/PDF/DOCX parsing (pypdf, python-docx); `chunk_text()` — sliding-window splitter (`CHUNK_SIZE`/`CHUNK_OVERLAP`); `cosine_similarity()`; `retrieve_relevant_chunks()` — loads embeddings from SQLite, ranks by cosine sim, returns top-K |
| `ai/services.py` | AI business logic with course-scoped access checks; **`generate_chat_response()`** — full RAG + Ollama chat pipeline (embed query → retrieve chunks → build prompt → call Ollama → persist messages); `upload_course_document()` now extracts text, chunks, embeds, and stores vectors |
| `tests/conftest.py` | pytest fixtures: `isolated_db` — temp SQLite DB seeded with demo data |
| `tests/test_chunking.py` | Unit tests for `chunk_text()` |
| `tests/test_prompting.py` | Unit tests for `sanitize_user_message()` and `build_system_prompt()` |
| `tests/test_rag_services.py` | Integration tests for upload RBAC, chunk indexing, RAG retrieval, and `generate_chat_response` (mock embeddings + mock Ollama) |
| `verify_setup.py` | RBAC verification script (course creation, user mgmt, assistants, documents) |
| `public/admin-ui.js` | Fixed **`#ollix-app-dock`**: **Workspace** + **Admin** (admin only); **`queryShadowDeep`** for `data-ollix-role`; `sessionStorage` cache; debounced inject + 5s poll; submits `/workspace` / `/admin` via composer; **`cleanupForLoginPage()`** — comprehensive login page guard that removes dock, course/assistant `<select>` wrap, any `data-ollix-*` injected elements, hides Chainlit's own header comboboxes, and wipes all `sessionStorage` keys; runs from both the debounced `scheduleInject` callback and the 5s `setInterval` |
| `public/admin-ui.css` | Dock layout, **`body.ollix-dock-padding`**, nav rows; optional legacy `.ollix-header-tool-btn` rules |
| `public/elements/AdminPanel.jsx` | Custom element: Users / Courses / Assignments; `callAction` → `admin_panel_*`; **student_group** field shown in Users tab |
| `public/elements/WorkspacePanel.jsx` | Custom element: course picker, assistants (create form), documents (list/upload via chat prompt/delete), students (enroll by username **or group**, remove); admin vs teacher props; `callAction` → `workspace_*` |
| `.chainlit/config.toml` | Chainlit config: `custom_js`, `custom_css` (with `?v=2` cache-bust), `unsafe_allow_html = true` for role marker |
| `.env.example` | **New.** Documents all env vars: demo passwords, Ollama URL/models, RAG tuning, policy flags |
| `ollix.db` (default) | SQLite database path from `DATABASE_PATH` in `core/config.py` (default: project root / `ollix.db`). There is **no** `ollix/` package directory in this repo. |
| `.chainlit/` | Chainlit framework config (incl. `generated_by` / Chainlit version metadata) + translations |
| `.files/` | Chainlit element file storage — required by `cl.ElementSidebar.set_elements()` to persist element content for frontend retrieval; created at startup via `os.makedirs(".files", exist_ok=True)` |

---
## 2. User Roles Found

### Admin

- **Found:** Yes
- **Where defined:** Schema CHECK constraint (`'admin'`), seed data in `core/database.py`, auth in `auth/services.py` via `_password_for_role()`
- **Where stored:** `users.role = 'admin'` in SQLite. Schema: `CHECK(role IN ('admin', 'teacher', 'student'))`
- **Where enforced in backend:** `courses/access.py` → `require_admin()` for course creation, user management, list courses, assign teacher/student. `require_admin_or_teacher_in_course()` allows admin override for assistant/document operations.
- **Where reflected in frontend:** Course selection (or no-courses welcome with **Admin** / **Workspace** in the **left dock** + `/admin` / `/workspace` fallbacks). **Admin** in the dock opens **`AdminPanel`** (`cl.ElementSidebar` + `cl.CustomElement("AdminPanel")`); **Workspace** opens **`WorkspacePanel`** for **all courses** (`list_courses_as_admin`). `callAction` targets `admin_panel_*`. Legacy chat `admin_list_users`, etc. remain. `_admin_menu_actions()` is still **unused**. Opening panels sends **no** extra “panel opened” chat line from the backend.
- **Issues/gaps:** Remove-teacher UI not implemented (assign only). **Workspace** is the staff dashboard: assistants, documents, enrolled students (admin may **remove** via `unenroll_student_as_admin`), enroll by username uses **`assign_student_as_admin`**. User assignment UX is split: rosters also manageable in Workspace; bulk assign in Admin panel.

### Teacher

- **Found:** Yes
- **Where defined:** Schema CHECK constraint (`'teacher'`), seed data in `core/database.py`, auth in `auth/services.py`
- **Where stored:** `users.role = 'teacher'` in SQLite; course membership in `course_teachers` junction table
- **Where enforced in backend:** `courses/access.py` → `require_teacher_access()` for enrollment/unenrollment. `require_admin_or_teacher_in_course()` for assistant create/update/delete, document upload/delete. Teachers **cannot** create courses (admin-only).
- **Where reflected in frontend:** Welcome shows "(teacher)" when applicable; zero courses → contact an **administrator**. **Left dock:** **Workspace** only (no **Admin**). **`WorkspacePanel`** lists **accessible** courses (`get_accessible_courses`). After **select_course**, only **Chat: {name}** actions — **no** in-chat management menu; copy points to **Workspace** for setup. Creating an assistant / uploading files / enroll / rosters happens in the sidebar element, not in chat threads (except **`AskFileMessage`** file prompt for uploads).
- **Issues/gaps:** Course creation remains admin-only. No remove-teacher-from-course UI. Chainlit version / layout changes can affect dock visibility — rely on Shadow DOM role detection + hard refresh if `custom_js` is cached.

### Student

- **Found:** Yes
- **Where defined:** Schema CHECK constraint (`'student'`), seed data in `core/database.py`, auth in `auth/services.py`
- **Where stored:** `users.role = 'student'` in SQLite; course enrollment in `course_students` junction table
- **Where enforced in backend:** `courses/access.py` → `require_course_access()` for read/chat. Students blocked from teacher-only actions (assistant/document) and admin-only actions (course creation, user management).
- **Where reflected in frontend:** Streamlined welcome (display name only, no role label). With **no** enrollments: "You are not enrolled in any courses yet. Contact your teacher to get enrolled." On course selection: no **Manage Course**; **one** assistant → chat starts automatically; **several** → action buttons labeled by assistant **name**; **zero** assistants → "This course has no assistants configured yet. Please check back later."
- **Issues/gaps:** No management UI; **`/workspace`** rejected (same pattern as non-admin `/admin`). Unauthorized `workspace_*` or `admin_panel_*` calls get `AccessDenied` / UI checks as implemented in `app.py`.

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
| `on_chat_start` | Role-based — admin: `list_courses_as_admin` or no-courses hint (dock + `/admin` / `/workspace`); teacher/student: `get_accessible_courses`; **no courses:** teacher → administrator; student → teacher |
| `admin_list_users` | Yes — `require_admin` (legacy chat fallback) |
| `admin_create_user` | Yes — `require_admin` (legacy chat fallback) |
| `admin_list_courses` | Yes — `require_admin` (legacy chat fallback) |
| `admin_create_course` | Yes — `require_admin` (legacy chat fallback) |
| `admin_assign_teacher*` | Yes — `require_admin` (legacy chat fallback) |
| `admin_assign_student*` | Yes — `require_admin` (legacy chat fallback) |
| `admin_panel_refresh` | Yes — inside `_refresh_admin_panel`; `AccessDenied` → **silent return** |
| `admin_panel_create_user` | Yes — `create_user_as_admin` + `_refresh_admin_panel` |
| `admin_panel_create_course` | Yes — `create_course_admin` + `_refresh_admin_panel` |
| `admin_panel_assign_teacher` | Yes — `assign_teacher_as_admin` + `_refresh_admin_panel` |
| `admin_panel_assign_student` | Yes — `assign_student_as_admin` + `_refresh_admin_panel` |
| `workspace_panel_refresh` | Yes — `_require_workspace_role` + `_refresh_workspace_panel`; rebuilds course list + snapshot |
| `workspace_create_assistant` | Yes — `create_course_assistant`; `_refresh_workspace_panel` on result |
| `workspace_upload_document` | Yes — `upload_course_document` after `AskFileMessage`; refresh panel |
| `workspace_delete_document` | Yes — `delete_course_document` |
| `workspace_enroll_student` | Yes — teacher: `enroll_student_in_course`; admin: `assign_student_as_admin` |
| `workspace_unenroll_student` | Yes — teacher: `unenroll_student_from_course`; admin: **`unenroll_student_as_admin`** |
| `select_course` | Yes — `get_course_assistants`; staff: **chat-only** actions + copy → Workspace; student: assistants / auto-start only |
| `select_assistant` | Yes — `start_course_chat`; AccessDenied caught |
| `on_message` | Yes — **`/admin`** (admin), **`/workspace`** (teacher+admin); else normal chat requires course + assistant; AccessDenied caught |

`AccessDenied` is usually surfaced as "This action is not permitted." **Exceptions:** `_refresh_admin_panel` and `_refresh_workspace_panel` may swallow `AccessDenied` without UI feedback on refresh paths. **Workspace** callbacks use **`_require_workspace_role`** (teacher or admin) before services; students cannot invoke them through the shipped UI.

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
| Enroll student in course | `require_teacher_access` (teacher in course) **or** admin assigns via `assign_student_as_admin` (Workspace enroll for admin) |
| Unenroll student from course | `require_teacher_access` **or** admin via **`unenroll_student_as_admin`** |
| List enrolled students | `require_admin_or_teacher_in_course` |
| Find student by username | No caller `user_id` guard; returns a row **only if** `role == student` (**Workspace** enroll by username) |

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
| Enroll/unenroll student (teacher path) | Teacher in course (`enroll_student_in_course` / `unenroll_student_from_course`) |
| Enroll/unenroll student (admin path in Workspace) | `assign_student_as_admin` / `unenroll_student_as_admin` |
| Access course (assistants, chat, messages) | Admin (any course) or teacher/student in course |

### Main risks (remaining)

1. **Raw model access** — `auth.models.create_user` and `list_users` remain unprotected; use `auth.services.create_user_as_admin` and `list_users_as_admin` for privileged operations
2. **password_hash** is always empty — works for demo; real hashing needed for production

---

## 4. Frontend Review

### Role-aware UI status

**Implemented.** Distinct experiences:

- **Admin:** Course selection; **left dock** → **Workspace** (all courses) + **Admin** (users / courses / assignments). In-chat course view: **Chat: {name}** only — management is in **Workspace**.
- **Teacher:** **Workspace** in dock only; accessible courses in panel; chat flow same as admin (no in-chat management).
- **Student:** No dock; no `/workspace`. Course → assistant(s) → chat as before.

`public/admin-ui.js` builds **`#ollix-app-dock`** when `getRole()` resolves to `admin` or `teacher` (`queryShadowDeep` + `sessionStorage`). Students remove the dock. **`/admin`** / **`/workspace`** from non-authorized roles → "Unknown command." On the **login page** (detected via URL path containing `/login` or presence of `input[type="password"]`), `cleanupForLoginPage()` runs a comprehensive cleanup: removes the dock element, removes the custom course/assistant `<select>` wrapper (`#ollix-student-course-wrap`) including shadow DOM copies, removes any elements with `data-ollix-student-header` / `data-ollix-header-assistant` / `data-ollix-dock` attributes, hides Chainlit's own header comboboxes (profile selectors that would otherwise re-appear when the `ollix-hide-chainlit-profile` class was stripped), and wipes all `sessionStorage` keys. This cleanup runs from **three** paths: the `isLoginPage()` check in `getRole()`, the debounced `scheduleInject()` callback (triggered by MutationObserver), and the 5s `setInterval` poll. `cleanupStudentHeaderUi()` was also patched to NOT un-hide Chainlit's profile combobox when on the login page — only restores it during normal authenticated navigation.

### Admin UI — Side Panel

**Implemented.** **Admin** in the dock (or `/admin`) calls `_open_admin_panel` — **no** companion chat line on open. Same `ElementSidebar` + `AdminPanel.jsx` architecture as before.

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

Legacy `admin_list_*` / `admin_create_*` / `admin_assign_*` chat flows remain; primary UX is **`AdminPanel`**.

### Workspace UI — Side Panel (teachers + admins)

**Implemented.** **`WorkspacePanel.jsx`** props include `role`, `courses`, `selectedCourseId`, `students`, `documents`, `assistants`, `message`, `messageType`, `_updateId`. **Admin** course list = `list_courses_as_admin`; **teacher** = `get_accessible_courses`. Actions map to **`workspace_*`** callbacks; RBAC unchanged at the service layer. **File upload** still uses **`cl.AskFileMessage`** in the chat thread, then refreshes the panel. **`teacher_*` chat management callbacks have been removed** — there is no `teacher_manage_course` / inline manage actions in chat.

### Student UI — Streamlined

**Implemented.** Student experience is now distinct from teacher:

- Welcome message shows display name only (no role label)
- Course selection goes straight to assistant selection / chat (no management buttons)
- If course has no assistants: "This course has no assistants configured yet. Please check back later."
- If not enrolled in any courses: full sentence starting with "You are not enrolled in any courses yet…"
- No management actions (create assistant, upload document, enroll student, etc.) are visible or accessible from the UI
- If a student somehow triggers a teacher callback directly, the UI-level role check returns "This action is not permitted." before the service layer is even reached

### Custom JS/CSS enhancement

- `custom_js` / `custom_css` in `.chainlit/config.toml` load `public/admin-ui.js` and `public/admin-ui.css`
- **`unsafe_allow_html = true`** — backend can emit `<span data-ollix-role="…">` in welcome content
- **Shadow DOM** — `queryShadowDeep()` searches open shadow roots so the role marker is found after Chainlit renders messages
- **Fixed dock** — `#ollix-app-dock` at high `z-index`; **`body.ollix-dock-padding`** reserves horizontal space
- **Commands** — dock buttons set composer value and trigger `#chat-submit` (~200ms delay); optional **slash-line hiding** heuristic for `/workspace` / `/admin`
- **Debounce** (~320ms) + **5s interval** re-runs injection while the app is open
- **Login page cleanup** — `isLoginPage()` checks `window.location.pathname` for `/login` or the presence of `input[type="password"]`. When detected, `cleanupForLoginPage()` executes a comprehensive teardown:
  1. `clearCachedSession()` removes all six `ollix_*` keys from `sessionStorage` (`ollix_user_role`, `ollix_student_courses_json`, `ollix_current_course_id`, `ollix_current_course_title`, `ollix_current_assistant_id`, `ollix_current_assistant_name`)
  2. Removes `#ollix-app-dock` element and `body.ollix-dock-padding` class
  3. Removes `#ollix-student-course-wrap` from both the document and shadow DOM (handles Chainlit's React shadow root)
  4. Removes any elements with `data-ollix-student-header`, `data-ollix-header-assistant`, or `data-ollix-dock` attributes (catch-all for injected elements)
  5. Finds all `button[role="combobox"]` in the header band (top 165px) via shadow-deep search and force-hides them (`display:none`) — this prevents Chainlit's own profile/class combobox from re-appearing after logout
  6. `cleanupStudentHeaderUi()` patched: only un-hides `ollix-hide-chainlit-profile` elements when **not** on the login page — avoids restoring Chainlit's profile combobox during logout
  - **Execution paths:** debounced `scheduleInject()` callback (MutationObserver-driven), 5s `setInterval` poll, and `getRole()` early return
  - **Root cause of previous leak:** (a) `setInterval` only ran `injectOllixDock()` and never cleaned course selectors; (b) `cleanupStudentHeaderUi()` un-hid Chainlit's combobox on login page; (c) no centralized cleanup function existed

### Remaining UI gaps

- **Admin panel** — complete (`AdminPanel` + `ElementSidebar`)
- **Workspace** — complete (`WorkspacePanel` + `workspace_*` callbacks)
- **Student** — chat-only; no dock
- **Remove teacher from course** — still no service/UI (`remove_teacher` in models only)
- **Login page leak** — **fixed (comprehensive):** `cleanupForLoginPage()` in `admin-ui.js` removes dock, course/assistant selectors, Chainlit profile comboboxes, and all `sessionStorage` keys. Runs from debounced observer, 5s interval, and `getRole()`. Covers all three original leak vectors (interval gap, combobox un-hide, scattered guards).
- **Brittleness** — dock visibility depends on role detection and `custom_js` load/cache; Chainlit DOM updates may require adjusting selectors. Cache-busting `?v=2` query strings added to `custom_css`/`custom_js` in `config.toml`; bump the version number on future deploys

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
    student_group TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
```

- `role` column exists with CHECK constraint allowing `admin`, `teacher`, `student`
- `student_group` — optional cohort label (e.g. `"Biology"`) set by admins on creation; used for bulk enrollment via `enroll_student_group_in_course` / `assign_student_group_as_admin`
- Migration runs on existing DBs to add `admin` to the constraint and backfill `student_group = ''`
- `password_hash` column exists but is always stored as empty string `""`

### Document chunks (RAG)

```
CREATE TABLE IF NOT EXISTS document_chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    course_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding_json TEXT NOT NULL,
    embedding_model TEXT NOT NULL DEFAULT '',
    metadata_json TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE
);
```

- Created at document upload time; each row is one text chunk + its embedding vector serialised as JSON
- `ON DELETE CASCADE` from `documents` — deleting a document removes all its chunks automatically
- Indexed on `course_id` and `document_id` for fast per-course retrieval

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
| `core/config.py` | `DATABASE_PATH`, `DEMO_ADMIN_PASSWORD`, `DEMO_TEACHER_PASSWORD`, `DEMO_STUDENT_PASSWORD` |
| `courses/access.py` | RBAC guards: `require_admin`, `require_role`, `require_admin_or_teacher_in_course`, course access (admin bypass) |
| `courses/services.py` | `create_course_admin`, `list_courses_as_admin`, `assign_teacher_as_admin`, `assign_student_as_admin`, `enroll_student_in_course`, `unenroll_student_from_course`, **`unenroll_student_as_admin`**, `get_course_enrolled_students`, `find_student_by_username` |
| `auth/services.py` | `authenticate`, `create_user_as_admin`, `list_users_as_admin`, `VALID_ROLES`, validation |
| `ai/ollama_client.py` | Ollama HTTP client — `chat_with_ollama`, `embed_texts`, `OllamaError`, `LOCAL_ONLY` guard |
| `ai/prompting.py` | `sanitize_user_message` (injection guard), `build_system_prompt` |
| `ai/retrieval.py` | `extract_text_from_file`, `chunk_text`, `cosine_similarity`, `retrieve_relevant_chunks` |
| `ai/services.py` | Assistant/document/chat services; **`generate_chat_response`** (RAG + Ollama); `upload_course_document` now indexes chunks |
| `app.py` | `_open_admin_panel`, `_open_workspace_panel`, `_refresh_*`, `admin_panel_*`, `workspace_*`, legacy `admin_*` chat, `on_chat_start`, `/admin`, `/workspace`, `_role_marker()`, **live chat via `generate_chat_response`**; `_admin_menu_actions()` unused |
| `public/elements/AdminPanel.jsx` | Admin sidebar UI; `admin_panel_*` |
| `public/elements/WorkspacePanel.jsx` | Workspace sidebar UI; `workspace_*` |
| `public/admin-ui.js` | Fixed dock, shadow-aware role, `/workspace` + `/admin` via composer, **`cleanupForLoginPage()`** comprehensive login cleanup |
| `public/admin-ui.css` | Dock + `body.ollix-dock-padding` |
| `.chainlit/config.toml` | `custom_js`, `custom_css` (with `?v=2` cache-bust), `unsafe_allow_html` |
| `verify_setup.py` | RBAC verification (course creation, user mgmt, assistants, documents) |

---

## 7. Gaps Before Next Step (Prioritized)

| Priority | Gap | Detail |
|---|---|---|
| **P1** | Raw model bypass | Callers must use `create_user_as_admin`/`list_users_as_admin`, not `auth.models` directly |
| **P2** | `password_hash` always empty | Demo works; real hashing needed for production |
| **P2** | Remove teacher from course | `remove_teacher` exists in `courses/models.py` but no service wrapper or UI callback; admin can assign but not unassign teachers |
| **P3** | Dead code | `_admin_menu_actions()` in `app.py` is unused; remove or wire up if chat shortcuts are desired |
| **P3** | Legacy chat admin callbacks | Old chat-based `admin_list_users`, `admin_create_user`, etc. remain as fallback; could be removed once side panel is confirmed stable |
| **P3** | LLM integration | **Done (Phase 2).** `generate_chat_response()` runs local RAG + Ollama chat; placeholder removed |
| **P3** | Dock / role UX | Relies on HTML role marker + Shadow DOM walk + `sessionStorage`; `cleanupForLoginPage()` nukes all injected elements + session on logout; `?v=2` cache-bust on `custom_js`/`custom_css` in `config.toml` (bump on future deploys) |

---

## 8. Phase 2 — RAG + Ollama Chat (added 2026-03-29)

### Architecture

Chat is now backed by a **local RAG pipeline** — no cloud APIs. Flow on every `on_message`:

1. **Injection guard** — `sanitize_user_message()` scans for prompt-injection patterns (regex list in `ai/prompting.py`); if detected, logs both turns and returns a fixed educational fallback without calling the model.
2. **Embed query** — `embed_texts([user_message])` via `ai/ollama_client.py` → Ollama `/api/embed`.
3. **Retrieve chunks** — `retrieve_relevant_chunks(course_id, query_embedding)` loads all `document_chunks` rows for the course from SQLite, computes cosine similarity, returns top-K. Chunks below `0.30` similarity are dropped so irrelevant context is not sent to the model.
4. **Build system prompt** — `build_system_prompt()` assembles: platform rules → course title → assistant name + instructions → retrieved context block (or "no documents" notice). `ALLOW_EXAM_SOLUTIONS` and `ALLOW_DIRECT_ANSWERS` env flags control two extra rules.
5. **Chat history** — last `CHAT_HISTORY_MESSAGE_LIMIT` (default 24) `user`/`assistant` messages from the DB are appended after the system prompt.
6. **Call model** — `chat_with_ollama(messages, model)` → Ollama `/api/chat` (non-streaming). Model resolved from assistant record; `gpt-*` values fall back to `OLLAMA_CHAT_MODEL`.
7. **Persist** — both user message and assistant reply saved to `messages` table.

### Document upload with embeddings

`upload_course_document()` now:
1. Validates file size (≤ `MAX_DOCUMENT_SIZE_MB`, default 20 MB)
2. Extracts text via `extract_text_from_file()` (TXT/PDF/DOCX, local-only)
3. Chunks with `chunk_text()` (sliding window, `CHUNK_SIZE`=1000 chars, `CHUNK_OVERLAP`=200)
4. Embeds all chunks in one `embed_texts()` call
5. Inserts rows into `document_chunks` atomically; rolls back + deletes doc record on failure

### New env vars (see `.env.example`)

| Variable | Default | Purpose |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama endpoint |
| `OLLAMA_CHAT_MODEL` | `llama3.2:1b` | Chat completion model |
| `OLLAMA_EMBED_MODEL` | `nomic-embed-text:latest` | Embedding model |
| `LOCAL_ONLY` | `true` | Reject non-localhost Ollama URLs |
| `MAX_DOCUMENT_SIZE_MB` | `20` | Upload size cap |
| `RAG_TOP_K` | `5` | Max chunks per query |
| `CHUNK_SIZE` | `1000` | Characters per chunk |
| `CHUNK_OVERLAP` | `200` | Overlap between chunks |
| `ALLOW_EXAM_SOLUTIONS` | `false` | If true, model may give full exam answers |
| `ALLOW_DIRECT_ANSWERS` | `false` | If true, model skips Socratic hinting |
| `OLLAMA_REQUEST_TIMEOUT_SEC` | `120` | Per-request timeout |
| `CHAT_HISTORY_MESSAGE_LIMIT` | `24` | Messages included in context window |

### Student groups (bulk enrollment)

- `users.student_group` (string, set by admin at user creation)
- `enroll_student_group_in_course(course_id, group_label, teacher_id)` — teacher enrolls all students matching a group label; raises `ValueError` if group is unknown
- `assign_student_group_as_admin(course_id, group_label, admin_id)` — same, admin path
- **WorkspacePanel.jsx** exposes a group-label input alongside the per-username enroll field

### Test suite

| File | Coverage |
|---|---|
| `tests/conftest.py` | `isolated_db` fixture — temp DB seeded with demo data |
| `tests/test_chunking.py` | `chunk_text()` edge cases (empty, overlap, size) |
| `tests/test_prompting.py` | Injection detection (true/false positives), `build_system_prompt` structure |
| `tests/test_rag_services.py` | Upload RBAC (student blocked), chunk indexing, chunk retrieval, `generate_chat_response` end-to-end (mock `embed_texts` + mock `chat_with_ollama`) |

Run with: `pytest tests/`

### Remaining gaps after Phase 2

**Phase 2 chat** — stable. **Phase 1 RBAC** — stable. **Remaining:**

| Priority | Gap | Detail |
|---|---|---|
| **P1** | Raw model bypass | Callers must use `create_user_as_admin`/`list_users_as_admin`, not `auth.models` directly |
| **P2** | `password_hash` always empty | Demo works; real hashing needed for production |
| **P2** | Remove teacher from course | `remove_teacher` in `courses/models.py` — no service wrapper or Workspace UI |
| **P3** | Dead code | `_admin_menu_actions()` in `app.py` is unused |
| **P3** | Legacy chat admin callbacks | Old chat-based `admin_list_users`, `admin_create_user`, etc. remain as fallback |
| **P3** | Streaming chat | `chat_with_ollama` is non-streaming; Chainlit supports streaming via `cl.Message.stream_token` |
| **P3** | Dock / role UX | `custom_js`/`custom_css` cache-bust version must be bumped on future deploys |

**Phase 1 RBAC** — stable. **Admin + Workspace** — both use **`cl.ElementSidebar`** custom elements; **chat** is for threads only (and file-upload prompts). **Teachers** use **Workspace** for course ops; **students** remain chat-only. **Login page leak** — fixed comprehensively. **RAG** — live via local Ollama; no cloud dependency.
