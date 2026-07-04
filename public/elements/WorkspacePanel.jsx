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
  BookOpen,
} from "lucide-react";

export default function WorkspacePanel() {
  const role = props.role || "";
  const isAdmin = role === "admin";
  const courses = props.courses || [];
  const studentGroups = props.student_groups || [];

  const [selectedCourseId, setSelectedCourseId] = useState(props.selectedCourseId || "");
  const [assistants, setAssistants] = useState(props.assistants || []);
  const [documents, setDocuments] = useState(props.documents || []);
  const [students, setStudents] = useState(props.students || []);
  const [asstName, setAsstName] = useState("");
  const [asstInstructions, setAsstInstructions] = useState("");
  const [enrollGroup, setEnrollGroup] = useState("");
  const [message, setMessage] = useState(props.message || "");
  const [messageType, setMessageType] = useState(props.messageType || "");
  const [busy, setBusy] = useState(false);
  const prevUpdate = useRef(props._updateId);
  const fileInputRef = useRef(null);

  const sel =
    "flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-sm transition-colors focus:outline-none focus:ring-1 focus:ring-ring";

  // Sync data from backend whenever _updateId changes (course switch or explicit refresh)
  useEffect(() => {
    if (props._updateId !== undefined && props._updateId !== prevUpdate.current) {
      prevUpdate.current = props._updateId;
      setBusy(false);
      setAssistants(props.assistants || []);
      setDocuments(props.documents || []);
      setStudents(props.students || []);
      setMessage(props.message || "");
      setMessageType(props.messageType || "");
      if (props.selectedCourseId) setSelectedCourseId(props.selectedCourseId);
      if (props.messageType === "success") {
        setAsstName("");
        setAsstInstructions("");
        setEnrollGroup("");
        // Reset group dropdown after successful enrolment too
      }
    }
  }, [props._updateId, props.messageType]);

  async function doAction(name, payload) {
    setBusy(true);
    try {
      await callAction({ name, payload });
    } catch {
      setBusy(false);
    } finally {
      // Safety net: if the panel update never arrives (e.g. transport failure),
      // ensure busy is always reset so the UI doesn't deadlock.
      // The useEffect still handles _updateId-based form clearing on success.
      setBusy(false);
    }
  }

  function refresh(courseId) {
    doAction("workspace_panel_refresh", { course_id: courseId ?? selectedCourseId });
  }

  async function handleFileSelected(e) {
    const file = e.target.files[0];
    e.target.value = "";
    if (!file) return;
    setBusy(true);
    try {
      const base64 = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result.split(",")[1]);
        reader.onerror = reject;
        reader.readAsDataURL(file);
      });
      await doAction("workspace_upload_document_direct", {
        course_id: selectedCourseId,
        filename: file.name,
        mimetype: file.type || "application/octet-stream",
        data: base64,
      });
    } catch {
      setBusy(false);
    }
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

      {message && (
        <div
          className={`flex items-start gap-2 px-3 py-2 rounded-md text-sm ${
            messageType === "success"
              ? "bg-green-500/15 text-green-700 dark:text-green-400"
              : "bg-destructive/15 text-destructive"
          }`}
        >
          {messageType === "success" ? (
            <CheckCircle className="h-4 w-4 mt-0.5 flex-shrink-0" />
          ) : (
            <XCircle className="h-4 w-4 mt-0.5 flex-shrink-0" />
          )}
          <span>{message}</span>
        </div>
      )}

      {/* ── Section 1: Select Course ── */}
      <div className="flex flex-col gap-1.5">
        <div className="flex items-center gap-2">
          <BookOpen className="h-4 w-4 shrink-0 text-muted-foreground" />
          <span className="text-sm font-semibold">Select Course</span>
        </div>
        <p className="text-xs text-muted-foreground leading-snug">
          {isAdmin
            ? "Full catalog — all courses visible to you as admin."
            : "Choose the class you want to manage."}
        </p>
        <select
          className={sel}
          value={selectedCourseId}
          disabled={!courses.length || busy}
          onChange={(e) => {
            const id = e.target.value;
            setSelectedCourseId(id);
            setAssistants([]);
            setDocuments([]);
            setStudents([]);
            refresh(id);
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
        {!courses.length && (
          <p className="text-xs text-muted-foreground italic">
            {isAdmin
              ? "Create a course from Admin Settings first."
              : "You have no courses yet. Contact an administrator."}
          </p>
        )}
      </div>

      <hr className="border-border/50" />

      {/* ── Section 2: Assistants ── */}
      <Card>
        <CardHeader className="py-3 px-4">
          <CardTitle className="text-sm font-medium flex items-center gap-2">
            <Bot className="h-4 w-4" />
            Assistants ({assistants.length})
          </CardTitle>
          <p className="text-xs text-muted-foreground leading-snug mt-0.5">
            Create an AI tutor for this course. The instructions define how the tutor should behave.
          </p>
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
            <div className="flex flex-col gap-3 border-t pt-3 border-border/60">
              <span className="text-xs font-medium text-muted-foreground">Create assistant</span>
              <div className="flex flex-col gap-1">
                <Label className="text-xs">Name *</Label>
                <Input
                  value={asstName}
                  onChange={(e) => setAsstName(e.target.value)}
                  className="h-8 text-sm"
                  placeholder="e.g. Math Tutor"
                  disabled={busy}
                />
                <p className="text-[10px] text-muted-foreground leading-snug">
                  Examples: Math Tutor, Essay Coach, Biology Helper
                </p>
              </div>
              <div className="flex flex-col gap-1">
                <Label className="text-xs">Instructions</Label>
                <textarea
                  value={asstInstructions}
                  onChange={(e) => setAsstInstructions(e.target.value)}
                  rows={3}
                  className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm shadow-sm transition-colors focus:outline-none focus:ring-1 focus:ring-ring resize-none disabled:opacity-50"
                  placeholder="Describe how the assistant should teach…"
                  disabled={busy}
                />
                <p className="text-[10px] text-muted-foreground leading-snug">
                  Example: "Guide students step by step and do not give the final answer immediately."
                </p>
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

      {/* ── Section 3: Documents ── */}
      <Card>
        <CardHeader className="py-3 px-4">
          <CardTitle className="text-sm font-medium flex items-center gap-2">
            <FileText className="h-4 w-4" />
            Documents ({documents.length})
          </CardTitle>
          <p className="text-xs text-muted-foreground leading-snug mt-0.5">
            Upload course materials. The assistant will use these documents when answering student questions.
          </p>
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
            <>
              <input
                ref={fileInputRef}
                type="file"
                accept=".txt,.pdf,.doc,.docx"
                style={{ display: "none" }}
                onChange={handleFileSelected}
              />
              <Button
                variant="outline"
                size="sm"
                className="gap-1.5 w-fit mt-1"
                disabled={busy}
                onClick={() => fileInputRef.current?.click()}
              >
                <Upload className="h-3.5 w-3.5" />
                {busy ? "Uploading…" : "Upload Document"}
              </Button>
              <p className="text-[10px] text-muted-foreground leading-snug">
                Accepted: PDF, TXT, DOCX · Max 20 MB
              </p>
            </>
          )}
        </CardContent>
      </Card>

      {/* ── Section 4: Students ── */}
      <Card>
        <CardHeader className="py-3 px-4">
          <CardTitle className="text-sm font-medium flex items-center gap-2">
            <Users className="h-4 w-4" />
            Students ({students.length})
          </CardTitle>
          <p className="text-xs text-muted-foreground leading-snug mt-0.5">
            Manage which students can access this course.
          </p>
        </CardHeader>
        <CardContent className="px-4 pb-3 pt-0 flex flex-col gap-3">
          {!canManage ? null : students.length === 0 ? (
            <p className="text-sm text-muted-foreground">No students enrolled.</p>
          ) : (() => {
            const groups = students.reduce((acc, s) => {
              const g = s.student_group || "(no group)";
              acc[g] = (acc[g] || 0) + 1;
              return acc;
            }, {});
            return (
              <ul className="text-sm space-y-1">
                {Object.entries(groups).map(([group, count]) => (
                  <li
                    key={group}
                    className="flex items-center justify-between gap-2 py-1 border-b border-border/50 last:border-0"
                  >
                    <span className="font-medium">
                      {group} <span className="text-muted-foreground font-normal">({count} student{count !== 1 ? "s" : ""})</span>
                    </span>
                    <Button
                      variant="ghost"
                      size="sm"
                      className="h-7 text-xs text-destructive shrink-0"
                      disabled={busy}
                      onClick={() =>
                        doAction("workspace_unenroll_group", {
                          course_id: selectedCourseId,
                          group_name: group,
                        })
                      }
                    >
                      Remove
                    </Button>
                  </li>
                ))}
              </ul>
            );
          })()}
          {canManage && (
            <div className="flex flex-col gap-2 border-t pt-3 border-border/60 mt-1">
              <span className="text-xs font-medium text-muted-foreground">Enrol a student group</span>
              {studentGroups.length === 0 ? (
                <p className="text-[10px] text-muted-foreground italic leading-snug">
                  No student groups available. An admin must create student accounts and assign them a
                  {" "}<strong>Student group</strong> label in the Admin panel first.
                </p>
              ) : (
                <>
                  <select
                    className={sel}
                    value={enrollGroup}
                    onChange={(e) => setEnrollGroup(e.target.value)}
                    disabled={busy}
                  >
                    <option value="">Select a group…</option>
                    {studentGroups.map((g) => (
                      <option key={g.label} value={g.label}>
                        {g.label} ({g.count} student{g.count !== 1 ? "s" : ""})
                      </option>
                    ))}
                  </select>
                  <Button
                    size="sm"
                    variant="outline"
                    className="gap-1.5 w-fit"
                    disabled={busy || !enrollGroup}
                    onClick={() =>
                      doAction("workspace_enrol_group", {
                        course_id: selectedCourseId,
                        group_name: enrollGroup,
                      })
                    }
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Enrol Group
                  </Button>
                </>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {selectedCourseId && (
        <p className="text-[10px] text-muted-foreground leading-snug">
          Selected course: <strong>{courseTitle()}</strong>. Use ↻ to manually refresh if needed.
        </p>
      )}
    </div>
  );
}
