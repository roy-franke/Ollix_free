import { useState, useRef, useEffect } from "react";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import {
  LayoutDashboard,
  RefreshCw,
  CheckCircle,
  XCircle,
  Bot,
  FileText,
  Users,
  Plus,
  Trash2,
  Upload,
} from "lucide-react";

export default function WorkspacePanel() {
  const role = props.role || "";
  const isAdmin = role === "admin";
  const courses = props.courses || [];
  const selectedCourseId = props.selectedCourseId || "";
  const students = props.students || [];
  const documents = props.documents || [];
  const assistants = props.assistants || [];

  const [asstName, setAsstName] = useState("");
  const [asstInstructions, setAsstInstructions] = useState("");
  const [enrollGroup, setEnrollGroup] = useState("");
  const [busy, setBusy] = useState(false);
  const prevUpdate = useRef(props._updateId);

  const sel =
    "flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-sm transition-colors focus:outline-none focus:ring-1 focus:ring-ring";

  useEffect(() => {
    if (props._updateId !== undefined && props._updateId !== prevUpdate.current) {
      prevUpdate.current = props._updateId;
      setBusy(false);
      if (props.messageType === "success") {
        setAsstName("");
        setAsstInstructions("");
        setEnrollGroup("");
      }
    }
  }, [props._updateId, props.messageType]);

  function doAction(name, payload) {
    setBusy(true);
    const timeoutId = setTimeout(() => setBusy(false), 10000);
    const done = () => { clearTimeout(timeoutId); setBusy(false); };
    Promise.resolve(callAction({ name, payload })).then(done, done);
  }

  function refresh(courseId) {
    doAction("workspace_panel_refresh", { course_id: courseId ?? selectedCourseId });
  }

  function courseTitle() {
    const c = courses.find((x) => x.id === selectedCourseId);
    return c?.title || "Course";
  }

  const canManage = selectedCourseId && courses.some((c) => c.id === selectedCourseId);

  return (
    <div className="flex flex-col gap-3 p-2 min-w-0 max-w-full">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2 min-w-0">
          <LayoutDashboard className="h-5 w-5 shrink-0 text-muted-foreground" />
          <h2 className="text-lg font-semibold tracking-tight truncate">Workspace</h2>
          <Badge variant={isAdmin ? "default" : "secondary"} className="text-[10px] shrink-0">
            {isAdmin ? "Admin" : "Teacher"}
          </Badge>
        </div>
        <Button
          variant="ghost"
          size="icon"
          onClick={() => refresh(selectedCourseId)}
          disabled={busy || !courses.length}
          title="Refresh"
        >
          <RefreshCw className={`h-4 w-4 ${busy ? "animate-spin" : ""}`} />
        </Button>
      </div>

      {isAdmin && (
        <p className="text-xs text-muted-foreground">
          Full catalog — all courses. Chat stays in the main thread; manage courses here.
        </p>
      )}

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

      <div>
        <Label className="text-xs mb-1">Course</Label>
        <select
          className={sel}
          value={selectedCourseId}
          disabled={!courses.length}
          onChange={(e) => {
            const id = e.target.value;
            doAction("workspace_panel_refresh", { course_id: id });
          }}
        >
          {!courses.length ? (
            <option value="">No courses</option>
          ) : (
            courses.map((c) => (
              <option key={c.id} value={c.id}>
                {c.title}
              </option>
            ))
          )}
        </select>
      </div>

      {!courses.length && (
        <p className="text-sm text-muted-foreground">
          {isAdmin
            ? "Create a course from Admin Settings first."
            : "You have no courses yet. Contact an administrator."}
        </p>
      )}

      {/* Assistants */}
      <Card>
        <CardHeader className="py-3 px-4">
          <CardTitle className="text-sm font-medium flex items-center gap-2">
            <Bot className="h-4 w-4" />
            Assistants ({assistants.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="px-4 pb-3 pt-0 flex flex-col gap-3">
          {canManage && assistants.length > 0 && (
            <ul className="text-sm space-y-1 max-h-32 overflow-y-auto">
              {assistants.map((a) => (
                <li key={a.id} className="truncate border-b border-border/50 last:border-0 py-1">
                  <span className="font-medium">{a.name}</span>
                </li>
              ))}
            </ul>
          )}
          {canManage && (
            <div className="flex flex-col gap-2 border-t pt-3 border-border/60">
              <span className="text-xs font-medium text-muted-foreground">Create assistant</span>
              <div>
                <Label className="text-xs mb-1">Name *</Label>
                <Input
                  value={asstName}
                  onChange={(e) => setAsstName(e.target.value)}
                  className="h-8 text-sm"
                  placeholder="e.g. Tutor"
                  disabled={busy}
                />
              </div>
              <div>
                <Label className="text-xs mb-1">Instructions</Label>
                <Input
                  value={asstInstructions}
                  onChange={(e) => setAsstInstructions(e.target.value)}
                  className="h-8 text-sm"
                  placeholder="What should it do?"
                  disabled={busy}
                />
              </div>
              <Button
                size="sm"
                className="gap-1.5 w-fit"
                disabled={busy || !asstName.trim()}
                onClick={() =>
                  doAction("workspace_create_assistant", {
                    course_id: selectedCourseId,
                    name: asstName.trim(),
                    instructions: asstInstructions.trim(),
                  })
                }
              >
                <Plus className="h-3.5 w-3.5" />
                Create
              </Button>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Documents */}
      <Card>
        <CardHeader className="py-3 px-4">
          <CardTitle className="text-sm font-medium flex items-center gap-2">
            <FileText className="h-4 w-4" />
            Documents ({documents.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="px-4 pb-3 pt-0 flex flex-col gap-2">
          {!canManage ? null : documents.length === 0 ? (
            <p className="text-sm text-muted-foreground">No documents yet.</p>
          ) : (
            <ul className="text-sm space-y-2 max-h-40 overflow-y-auto">
              {documents.map((d) => (
                <li
                  key={d.id}
                  className="flex items-center justify-between gap-2 py-1 border-b border-border/50 last:border-0"
                >
                  <span className="truncate min-w-0">{d.filename}</span>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-8 w-8 shrink-0 text-destructive"
                    title="Delete"
                    disabled={busy}
                    onClick={() =>
                      doAction("workspace_delete_document", {
                        course_id: selectedCourseId,
                        document_id: d.id,
                        filename: d.filename,
                      })
                    }
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </li>
              ))}
            </ul>
          )}
          {canManage && (
            <Button
              variant="outline"
              size="sm"
              className="gap-1.5 w-fit mt-1"
              disabled={busy}
              onClick={() =>
                doAction("workspace_upload_document", { course_id: selectedCourseId })
              }
            >
              <Upload className="h-3.5 w-3.5" />
              Upload (chat prompt)
            </Button>
          )}
        </CardContent>
      </Card>

      {/* Students */}
      <Card>
        <CardHeader className="py-3 px-4">
          <CardTitle className="text-sm font-medium flex items-center gap-2">
            <Users className="h-4 w-4" />
            Students ({students.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="px-4 pb-3 pt-0 flex flex-col gap-3">
          {!canManage ? null : students.length === 0 ? (
            <p className="text-sm text-muted-foreground">No students enrolled.</p>
          ) : (
            <ul className="text-sm space-y-2 max-h-44 overflow-y-auto">
              {students.map((s) => (
                <li
                  key={s.id}
                  className="flex items-center justify-between gap-2 py-1 border-b border-border/50 last:border-0"
                >
                  <span className="truncate min-w-0">
                    <span className="font-medium">{s.username}</span>
                    <span className="text-muted-foreground text-xs ml-1">{s.display_name}</span>
                    {s.student_group ? (
                      <Badge variant="outline" className="text-[10px] ml-1 font-normal">
                        {s.student_group}
                      </Badge>
                    ) : null}
                  </span>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-7 text-xs text-destructive shrink-0"
                    disabled={busy}
                    onClick={() =>
                      doAction("workspace_unenroll_student", {
                        course_id: selectedCourseId,
                        student_id: s.id,
                        username: s.username,
                      })
                    }
                  >
                    Remove
                  </Button>
                </li>
              ))}
            </ul>
          )}
          {canManage && (
            <div className="flex flex-col gap-2 border-t pt-3 border-border/60">
              <span className="text-xs font-medium text-muted-foreground">
                Enroll by student group (cohort)
              </span>
              <p className="text-[10px] text-muted-foreground leading-snug">
                Adds every student whose <strong>Student group</strong> matches (e.g. Biology, Chemistry).
                Admins set that field when creating users. Matching is case-insensitive.
              </p>
              <div className="flex gap-2 flex-wrap">
                <Input
                  value={enrollGroup}
                  onChange={(e) => setEnrollGroup(e.target.value)}
                  className="h-8 text-sm max-w-[220px]"
                  placeholder="e.g. Biology"
                  disabled={busy}
                />
                <Button
                  size="sm"
                  disabled={busy || !enrollGroup.trim()}
                  onClick={() =>
                    doAction("workspace_enroll_group", {
                      course_id: selectedCourseId,
                      group_name: enrollGroup.trim(),
                    })
                  }
                >
                  Enroll group
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      <p className="text-[10px] text-muted-foreground leading-snug">
        Upload opens a file prompt in the chat thread. After uploading, use refresh to update lists.
        {selectedCourseId ? ` Selected: ${courseTitle()}.` : ""}
      </p>
    </div>
  );
}
