import { useState, useRef, useEffect } from "react";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Badge } from "@/components/ui/badge";
import {
  Users,
  BookOpen,
  Link2,
  Plus,
  RefreshCw,
  CheckCircle,
  XCircle,
  Search,
  Trash2,
} from "lucide-react";

export default function AdminPanel() {
  const [tab, setTab] = useState(props._activeTab || "users");

  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [role, setRole] = useState("");
  const [studentGroup, setStudentGroup] = useState("");

  const [courseTitle, setCourseTitle] = useState("");
  const [courseDesc, setCourseDesc] = useState("");

  const [teacherCourseId, setTeacherCourseId] = useState("");
  const [teacherId, setTeacherId] = useState("");
  const [groupCourseId, setGroupCourseId] = useState("");
  const [groupName, setGroupName] = useState("");

  const [userSearch, setUserSearch] = useState("");
  const [busy, setBusy] = useState(false);
  const prevUpdate = useRef(props._updateId);

  useEffect(() => {
    if (props._updateId !== undefined && props._updateId !== prevUpdate.current) {
      prevUpdate.current = props._updateId;
      setBusy(false);
      if (props.messageType === "success") {
        setUsername("");
        setDisplayName("");
        setRole("");
        setStudentGroup("");
        setCourseTitle("");
        setCourseDesc("");
        setTeacherCourseId("");
        setTeacherId("");
        setGroupCourseId("");
        setGroupName("");
      }
    }
  }, [props._updateId, props.messageType]);

  useEffect(() => {
    if (props._activeTab) {
      setTab(props._activeTab);
    }
  }, [props._activeTab]);

  async function doAction(name, payload) {
    setBusy(true);
    try {
      await callAction({ name, payload: { ...payload, _tab: tab } });
    } catch {
      setBusy(false);
    } finally {
      // Safety net: if the panel update never arrives (e.g. transport failure),
      // ensure busy is always reset so the UI doesn't deadlock.
      // The useEffect still handles _updateId-based form clearing on success.
      setBusy(false);
    }
  }

  const users = props.users || [];
  const courses = props.courses || [];
  const teachers = props.teachers || [];
  const studentGroups = props.student_groups || [];

  const filteredUsers = userSearch.trim()
    ? (() => {
        const q = userSearch.trim().toLowerCase();
        return users.filter(
          (u) =>
            (u.username || "").toLowerCase().includes(q) ||
            (u.display_name || "").toLowerCase().includes(q) ||
            (u.role || "").toLowerCase().includes(q) ||
            (u.student_group || "").toLowerCase().includes(q)
        );
      })()
    : users;

  const sel =
    "flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-sm transition-colors focus:outline-none focus:ring-1 focus:ring-ring";

  const tabs = [
    { id: "users", label: "Users", Icon: Users },
    { id: "courses", label: "Courses", Icon: BookOpen },
    { id: "assign", label: "Assign", Icon: Link2 },
  ];

  return (
    <div className="flex flex-col gap-3 p-2 min-w-0">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold tracking-tight">Admin Panel</h2>
        <Button
          variant="ghost"
          size="icon"
          onClick={() => doAction("admin_panel_refresh", {})}
          disabled={busy}
          title="Refresh data"
        >
          <RefreshCw className={`h-4 w-4 ${busy ? "animate-spin" : ""}`} />
        </Button>
      </div>

      {props.message && (
        <div
          className={`flex items-start gap-2 px-3 py-2 rounded-md text-sm ${
            props.messageType === "success"
              ? "bg-green-500/15 text-green-700 dark:text-green-400"
              : "bg-destructive/15 text-destructive"
          }`}
        >
          {props.messageType === "success" ? (
            <CheckCircle className="h-4 w-4 mt-0.5 flex-shrink-0" />
          ) : (
            <XCircle className="h-4 w-4 mt-0.5 flex-shrink-0" />
          )}
          <span>{props.message}</span>
        </div>
      )}

      <div className="flex gap-1 border-b pb-1">
        {tabs.map((t) => (
          <Button
            key={t.id}
            variant={tab === t.id ? "secondary" : "ghost"}
            size="sm"
            onClick={() => setTab(t.id)}
            className="gap-1.5 text-xs"
          >
            <t.Icon className="h-3.5 w-3.5" />
            {t.label}
          </Button>
        ))}
      </div>

      {/* ── Users ── */}
      {tab === "users" && (
        <div className="flex flex-col gap-3">
          <Card>
            <CardHeader className="py-3 px-4">
              <CardTitle className="text-sm font-medium">
                Users (
                {userSearch.trim() && filteredUsers.length !== users.length
                  ? `${filteredUsers.length} of ${users.length}`
                  : users.length}
                )
              </CardTitle>
            </CardHeader>
            <CardContent className="px-4 pb-3 pt-0 flex flex-col gap-2">
              <div className="relative">
                <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-muted-foreground pointer-events-none" />
                <Input
                  value={userSearch}
                  onChange={(e) => setUserSearch(e.target.value)}
                  placeholder="Search by name, username, role or group…"
                  className="h-8 text-sm pl-8"
                />
              </div>
              {users.length === 0 ? (
                <p className="text-sm text-muted-foreground">No users yet.</p>
              ) : filteredUsers.length === 0 ? (
                <p className="text-sm text-muted-foreground italic">No users match your search.</p>
              ) : (
                <div className="flex flex-col gap-1 max-h-52 overflow-y-auto">
                  {filteredUsers.map((u) => (
                    <div
                      key={u.id}
                      className="flex items-center justify-between text-sm py-1 border-b last:border-0"
                    >
                      <span className="font-medium truncate max-w-[45%]">
                        {u.username}
                      </span>
                      <div className="flex items-center gap-1.5 min-w-0">
                        <span className="text-muted-foreground text-xs truncate max-w-[80px]">
                          {u.display_name}
                        </span>
                        <Badge variant="outline" className="text-[10px] px-1.5">
                          {u.role}
                        </Badge>
                        {u.student_group && (
                          <Badge variant="secondary" className="text-[10px] px-1.5">
                            {u.student_group}
                          </Badge>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="py-3 px-4">
              <CardTitle className="text-sm font-medium">Create User</CardTitle>
            </CardHeader>
            <CardContent className="px-4 pb-3 pt-0 flex flex-col gap-2.5">
              <div>
                <Label className="text-xs mb-1">Username *</Label>
                <Input
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="username"
                  className="h-8 text-sm"
                />
              </div>
              <div>
                <Label className="text-xs mb-1">Display Name</Label>
                <Input
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  placeholder="Optional"
                  className="h-8 text-sm"
                />
              </div>
              <div>
                <Label className="text-xs mb-1">Role *</Label>
                <select
                  className={sel}
                  value={role}
                  onChange={(e) => setRole(e.target.value)}
                >
                  <option value="">Select role</option>
                  <option value="admin">admin</option>
                  <option value="teacher">teacher</option>
                  <option value="student">student</option>
                </select>
              </div>
              {role === "student" ? (
                <div>
                  <Label className="text-xs mb-1">Student group</Label>
                  <Input
                    value={studentGroup}
                    onChange={(e) => setStudentGroup(e.target.value)}
                    placeholder="e.g. Biology, Chemistry"
                    className="h-8 text-sm"
                  />
                  <p className="text-[10px] text-muted-foreground mt-1">
                    Used for bulk enroll in Workspace (same label for everyone in the cohort).
                  </p>
                </div>
              ) : null}
              <Button
                size="sm"
                onClick={() =>
                  doAction("admin_panel_create_user", {
                    username: username.trim(),
                    display_name: displayName.trim(),
                    role,
                    student_group: studentGroup.trim(),
                  })
                }
                disabled={busy || !username.trim() || !role}
                className="gap-1.5"
              >
                <Plus className="h-3.5 w-3.5" /> Create User
              </Button>
            </CardContent>
          </Card>
        </div>
      )}

      {/* ── Courses ── */}
      {tab === "courses" && (
        <div className="flex flex-col gap-3">
          <Card>
            <CardHeader className="py-3 px-4">
              <CardTitle className="text-sm font-medium">
                Courses ({courses.length})
              </CardTitle>
            </CardHeader>
            <CardContent className="px-4 pb-3 pt-0">
              {courses.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No courses yet.
                </p>
              ) : (
                <div className="flex flex-col gap-1 max-h-52 overflow-y-auto">
                  {courses.map((c) => (
                    <div
                      key={c.id}
                      className="flex items-start justify-between gap-2 py-1.5 border-b last:border-0"
                    >
                      <div className="min-w-0">
                        <span className="text-sm font-medium">{c.title}</span>
                        {c.description && (
                          <p className="text-xs text-muted-foreground truncate">
                            {c.description}
                          </p>
                        )}
                      </div>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-6 w-6 flex-shrink-0 text-white/70 hover:text-white hover:bg-white/10"
                        title={`Delete "${c.title}"`}
                        disabled={busy}
                        onClick={() => {
                          if (confirm(`Delete course "${c.title}"? This cannot be undone.`)) {
                            doAction("admin_panel_delete_course", {
                              course_id: c.id,
                              course_title: c.title,
                            });
                          }
                        }}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="py-3 px-4">
              <CardTitle className="text-sm font-medium">
                Create Course
              </CardTitle>
            </CardHeader>
            <CardContent className="px-4 pb-3 pt-0 flex flex-col gap-2.5">
              <div>
                <Label className="text-xs mb-1">Title *</Label>
                <Input
                  value={courseTitle}
                  onChange={(e) => setCourseTitle(e.target.value)}
                  placeholder="Course title"
                  className="h-8 text-sm"
                />
              </div>
              <div>
                <Label className="text-xs mb-1">Description</Label>
                <Input
                  value={courseDesc}
                  onChange={(e) => setCourseDesc(e.target.value)}
                  placeholder="Optional"
                  className="h-8 text-sm"
                />
              </div>
              <Button
                size="sm"
                onClick={() =>
                  doAction("admin_panel_create_course", {
                    title: courseTitle.trim(),
                    description: courseDesc.trim(),
                  })
                }
                disabled={busy || !courseTitle.trim()}
                className="gap-1.5"
              >
                <Plus className="h-3.5 w-3.5" /> Create Course
              </Button>
            </CardContent>
          </Card>
        </div>
      )}

      {/* ── Assignments ── */}
      {tab === "assign" && (
        <div className="flex flex-col gap-3">
          <Card>
            <CardHeader className="py-3 px-4">
              <CardTitle className="text-sm font-medium">
                Assign Teacher to Course
              </CardTitle>
            </CardHeader>
            <CardContent className="px-4 pb-3 pt-0 flex flex-col gap-2.5">
              <div>
                <Label className="text-xs mb-1">Course</Label>
                <select
                  className={sel}
                  value={teacherCourseId}
                  onChange={(e) => setTeacherCourseId(e.target.value)}
                >
                  <option value="">Select course</option>
                  {courses.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.title}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <Label className="text-xs mb-1">Teacher</Label>
                <select
                  className={sel}
                  value={teacherId}
                  onChange={(e) => setTeacherId(e.target.value)}
                >
                  <option value="">Select teacher</option>
                  {teachers.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.username} ({u.display_name})
                    </option>
                  ))}
                </select>
              </div>
              <Button
                size="sm"
                onClick={() =>
                  doAction("admin_panel_assign_teacher", {
                    course_id: teacherCourseId,
                    teacher_id: teacherId,
                  })
                }
                disabled={busy || !teacherCourseId || !teacherId}
                className="gap-1.5"
              >
                Assign Teacher
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="py-3 px-4">
              <CardTitle className="text-sm font-medium">
                Assign Student Group to Course
              </CardTitle>
            </CardHeader>
            <CardContent className="px-4 pb-3 pt-0 flex flex-col gap-2.5">
              <p className="text-xs text-muted-foreground -mt-1">
                Bulk-enroll every student whose <em>Student group</em> matches
                (e.g. Biology). Groups come from the value set on each student
                in the Users tab.
              </p>
              <div>
                <Label className="text-xs mb-1">Course</Label>
                <select
                  className={sel}
                  value={groupCourseId}
                  onChange={(e) => setGroupCourseId(e.target.value)}
                >
                  <option value="">Select course</option>
                  {courses.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.title}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <Label className="text-xs mb-1">Student group</Label>
                {studentGroups.length === 0 ? (
                  <p className="text-xs text-muted-foreground py-1.5">
                    No student groups yet. Set <em>Student group</em> when
                    creating student users.
                  </p>
                ) : (
                  <select
                    className={sel}
                    value={groupName}
                    onChange={(e) => setGroupName(e.target.value)}
                  >
                    <option value="">Select group</option>
                    {studentGroups.map((g) => (
                      <option key={g.label} value={g.label}>
                        {g.label} ({g.count})
                      </option>
                    ))}
                  </select>
                )}
              </div>
              <Button
                size="sm"
                onClick={() =>
                  doAction("admin_panel_assign_group", {
                    course_id: groupCourseId,
                    group_name: groupName,
                  })
                }
                disabled={
                  busy ||
                  !groupCourseId ||
                  !groupName ||
                  studentGroups.length === 0
                }
                className="gap-1.5"
              >
                Assign Group
              </Button>
            </CardContent>
          </Card>

        </div>
      )}
    </div>
  );
}
