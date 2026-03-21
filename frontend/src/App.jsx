import { useEffect, useMemo, useState } from "react";
import { motion as Motion } from "framer-motion";
import {
  CheckCircle2,
  Download,
  GraduationCap,
  Image as ImageIcon,
  Loader2,
  LogOut,
  Play,
  Search,
  Upload,
  UserCircle2,
  Video,
  XCircle,
  Moon,
  Sun,
} from "lucide-react";
import { attendanceCsvUrl, recordsCsvUrl, runProcess, uploadGroupPhotos, uploadVideo } from "./api/client";
import { Button } from "./components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "./components/ui/card";
import { Input } from "./components/ui/input";
import { Table, TBody, THead } from "./components/ui/table";

const defaultSettings = {
  session_id: "class_session_001",
  t1: 0.45,
  t2: 0.55,
  quality_threshold: 0.35,
  top_k: 5,
  liveness_threshold: 0.1,
  hash_salt: "attendance_salt",
};

export default function App() {
  const [role, setRole] = useState(null);
  const [theme, setTheme] = useState(() => localStorage.getItem("cbir-theme") || "light");
  const [groupFiles, setGroupFiles] = useState([]);
  const [videoFile, setVideoFile] = useState(null);
  const [settings, setSettings] = useState(defaultSettings);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState({ attendance: [], records: [], summary: null });
  const [query, setQuery] = useState("");

  const filteredAttendance = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return result.attendance;
    return result.attendance.filter((row) =>
      [row.student_id, row.name, row.enrollment_no].some((value) => String(value || "").toLowerCase().includes(q)),
    );
  }, [result.attendance, query]);

  useEffect(() => {
    localStorage.setItem("cbir-theme", theme);
  }, [theme]);

  const isDark = theme === "dark";
  const pageBg = isDark ? "bg-[#0f172a]" : "bg-[#eef3ff]";
  const panelBg = isDark ? "bg-[#111b34]" : "bg-[#edf2ff]";
  const cardBg = isDark ? "bg-[#16213e]" : "bg-white";
  const borderColor = isDark ? "border-indigo-900/60" : "border-indigo-100";
  const headingColor = isDark ? "text-indigo-100" : "text-igdtuw-primary";
  const subColor = isDark ? "text-indigo-300" : "text-indigo-500";
  const mutedColor = isDark ? "text-slate-300" : "text-slate-500";

  async function handleGenerate() {
    setError("");
    setLoading(true);
    try {
      if (groupFiles.length) await uploadGroupPhotos(groupFiles);
      if (videoFile) await uploadVideo(videoFile);
      const data = await runProcess(settings);
      setResult(data);
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || "Something went wrong.");
    } finally {
      setLoading(false);
    }
  }

  if (!role) {
    return (
      <main className={`min-h-screen py-10 ${pageBg}`}>
        <div className={`mx-auto max-w-5xl rounded-2xl border p-8 shadow-soft ${isDark ? "bg-[#111b34]" : "bg-[#f3f6ff]"} ${borderColor}`}>
          <div className="mb-6 flex justify-end">
            <ThemeToggle theme={theme} setTheme={setTheme} />
          </div>
          <div className="mb-6 flex justify-center">
            <div className="rounded-2xl bg-indigo-600 p-4 shadow-soft">
              <GraduationCap className="h-8 w-8 text-[#f2b21d]" />
            </div>
          </div>
          <h1 className={`text-center text-4xl font-extrabold md:text-5xl ${headingColor}`}>CBIR Attendance System</h1>
          <p className={`mt-3 text-center text-lg md:text-2xl ${isDark ? "text-indigo-200" : "text-indigo-600"}`}>
            Secure attendance from group photos and video
          </p>
          <div className="mt-10 grid gap-6 md:grid-cols-2">
            <RoleCard
              isDark={isDark}
              title="Login as Teacher / CR"
              subtitle="Access full attendance management and analytics"
              points={["Upload group photos & videos", "Generate attendance reports", "Download detailed records"]}
              onClick={() => setRole("teacher")}
              icon={<GraduationCap className="h-10 w-10 text-[#f2b21d]" />}
            />
            <RoleCard
              isDark={isDark}
              title="Login as Student"
              subtitle="View your attendance records and status"
              points={["Search attendance records", "View attendance status", "Download attendance data"]}
              onClick={() => setRole("student")}
              icon={<UserCircle2 className="h-10 w-10 text-[#f2b21d]" />}
            />
          </div>
        </div>
      </main>
    );
  }

  return (
    <main className={`min-h-screen p-6 md:p-8 ${pageBg}`}>
      <div className={`mx-auto max-w-7xl overflow-hidden rounded-2xl border shadow-soft ${borderColor} ${panelBg}`}>
        <header className={`flex items-center justify-between border-b px-6 py-4 ${borderColor} ${cardBg}`}>
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-indigo-600 p-2">
              <GraduationCap className="h-6 w-6 text-[#f2b21d]" />
            </div>
            <div>
              <h2 className={`text-2xl font-extrabold ${headingColor}`}>CBIR Attendance</h2>
              <p className={`text-sm ${subColor}`}>{role === "teacher" ? "Teacher Portal" : "Student Portal"}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <ThemeToggle theme={theme} setTheme={setTheme} />
            <Button variant="outline" onClick={() => setRole(null)}>
              <LogOut className="mr-2 h-4 w-4" />
              Logout
            </Button>
          </div>
        </header>

        <div className="space-y-6 p-6">
          {role === "teacher" ? (
            <TeacherView
              isDark={isDark}
              headingColor={headingColor}
              subColor={subColor}
              cardBg={cardBg}
              mutedColor={mutedColor}
              groupFiles={groupFiles}
              setGroupFiles={setGroupFiles}
              videoFile={videoFile}
              setVideoFile={setVideoFile}
              settings={settings}
              setSettings={setSettings}
              loading={loading}
              error={error}
              result={result}
              onGenerate={handleGenerate}
            />
          ) : (
            <StudentView
              isDark={isDark}
              headingColor={headingColor}
              subColor={subColor}
              cardBg={cardBg}
              mutedColor={mutedColor}
              query={query}
              setQuery={setQuery}
              rows={filteredAttendance}
            />
          )}
        </div>
      </div>
    </main>
  );
}

function ThemeToggle({ theme, setTheme }) {
  return (
    <Button variant="outline" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>
      {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
    </Button>
  );
}

function RoleCard({ title, subtitle, points, icon, onClick, isDark }) {
  return (
    <Motion.div whileHover={{ y: -4 }}>
      <button className="w-full text-left" onClick={onClick} type="button">
        <Card className={`h-full rounded-3xl border-2 border-indigo-200 ${isDark ? "bg-[#16213e]" : "bg-white"}`}>
          <CardHeader className="pb-0">
            <div className="mx-auto mb-4 w-fit rounded-3xl bg-indigo-600 p-4 shadow-soft">{icon}</div>
            <CardTitle className={`text-center text-3xl md:text-4xl ${isDark ? "text-indigo-100" : ""}`}>{title}</CardTitle>
          </CardHeader>
          <CardContent className="px-8 pb-8 text-center">
            <p className={`text-base md:text-xl ${isDark ? "text-indigo-200" : "text-indigo-600"}`}>{subtitle}</p>
            <ul className={`mt-4 space-y-2 text-left ${isDark ? "text-slate-200" : "text-slate-700"}`}>
              {points.map((point) => (
                <li key={point} className="flex items-center gap-2 text-base md:text-lg">
                  <span className="h-2 w-2 rounded-full bg-[#f2b21d]" />
                  {point}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </button>
    </Motion.div>
  );
}

function TeacherView(props) {
  const {
    isDark, headingColor, subColor, cardBg, mutedColor,
    groupFiles, setGroupFiles, videoFile, setVideoFile,
    settings, setSettings, loading, error, result, onGenerate,
  } = props;
  const summary = result.summary || { total: 0, present: 0, absent: 0 };
  return (
    <div className="space-y-6">
      <div>
        <h1 className={`text-3xl font-extrabold md:text-5xl ${headingColor}`}>Teacher Dashboard</h1>
        <p className={`text-base md:text-xl ${subColor}`}>Manage attendance with AI-powered image recognition</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <UploadCard
          isDark={isDark}
          title="Group Photos"
          subtitle="Upload classroom photos"
          icon={<ImageIcon className="h-6 w-6 text-white" />}
          hint="Images only"
          multiple
          onChange={setGroupFiles}
          files={groupFiles}
        />
        <UploadCard
          isDark={isDark}
          title="Video Upload"
          subtitle="Upload classroom video (optional)"
          icon={<Play className="h-6 w-6 text-white" />}
          hint="Video only"
          onChange={(files) => setVideoFile(files[0] || null)}
          files={videoFile ? [videoFile] : []}
          accept="video/*"
        />
      </div>

      <Card className={cardBg}>
        <CardHeader className="text-center">
          <CardTitle className={`text-2xl md:text-3xl ${headingColor}`}>Session Settings</CardTitle>
          <p className={`text-sm md:text-lg ${mutedColor}`}>Configure processing parameters</p>
        </CardHeader>
        <CardContent className="space-y-5">
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className={`mb-2 block text-center text-sm font-semibold md:text-base ${isDark ? "text-slate-200" : "text-slate-700"}`}>Session ID</label>
              <Input
                value={settings.session_id}
                placeholder="e.g., CS101_2024"
                onChange={(e) => setSettings((p) => ({ ...p, session_id: e.target.value }))}
              />
            </div>
            <div>
              <label className={`mb-2 block text-center text-sm font-semibold md:text-base ${isDark ? "text-slate-200" : "text-slate-700"}`}>Hash Salt</label>
              <Input
                value={settings.hash_salt}
                placeholder="Security salt"
                onChange={(e) => setSettings((p) => ({ ...p, hash_salt: e.target.value }))}
              />
            </div>
          </div>

          <div className="grid gap-6 md:grid-cols-2">
            <RangeSetting isDark={isDark} label="T1 Threshold" value={settings.t1} min={0.1} max={0.95} step={0.01} onChange={(v) => setSettings((p) => ({ ...p, t1: v }))} />
            <RangeSetting isDark={isDark} label="T2 Threshold" value={settings.t2} min={0.1} max={0.95} step={0.01} onChange={(v) => setSettings((p) => ({ ...p, t2: v }))} />
            <RangeSetting isDark={isDark} label="Quality Threshold" value={settings.quality_threshold} min={0} max={1} step={0.01} onChange={(v) => setSettings((p) => ({ ...p, quality_threshold: v }))} />
            <RangeSetting isDark={isDark} label="Top-K" value={settings.top_k} min={1} max={10} step={1} onChange={(v) => setSettings((p) => ({ ...p, top_k: v }))} />
          </div>
        </CardContent>
      </Card>

      <Card className={cardBg}>
        <CardHeader className="text-center">
          <CardTitle className={`text-2xl md:text-3xl ${headingColor}`}>Run Pipeline</CardTitle>
          <p className={`text-sm md:text-lg ${mutedColor}`}>Process images and generate attendance</p>
        </CardHeader>
        <CardContent className="space-y-4">
          <Button className="h-12 w-full text-lg" size="lg" onClick={onGenerate} disabled={loading}>
            {loading ? <Loader2 className="mr-2 h-5 w-5 animate-spin" /> : null}
            {loading ? "Generating..." : "Generate Attendance"}
          </Button>
          {loading ? <div className="h-2 w-full overflow-hidden rounded bg-indigo-100"><div className="h-full w-1/2 animate-pulse rounded bg-indigo-500" /></div> : null}
          {error ? <p className="text-center text-red-600">{error}</p> : null}
        </CardContent>
      </Card>

      <div className="grid gap-4 md:grid-cols-3">
        <SummaryCard isDark={isDark} label="Total" value={summary.total} />
        <SummaryCard isDark={isDark} label="Present" value={summary.present} />
        <SummaryCard isDark={isDark} label="Absent" value={summary.absent} />
      </div>

      <AttendanceTable isDark={isDark} rows={result.attendance} />

      <div className="flex flex-wrap gap-3">
        <a href={attendanceCsvUrl()}><Button className="bg-[#f2b21d] text-white hover:bg-[#db9f16]"><Download className="mr-2 h-4 w-4" />Download attendance.csv</Button></a>
        <a href={recordsCsvUrl()}><Button variant="outline"><Download className="mr-2 h-4 w-4" />Download records.csv</Button></a>
      </div>
    </div>
  );
}

function RangeSetting({ label, value, min, max, step, onChange, isDark }) {
  return (
    <div>
      <label className={`mb-2 block text-center text-sm font-semibold md:text-base ${isDark ? "text-slate-200" : "text-slate-700"}`}>
        {label}: {Number(value).toFixed(step === 1 ? 0 : 2)}
      </label>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        className="w-full accent-indigo-500"
        onChange={(e) => onChange(step === 1 ? Number(e.target.value) : parseFloat(e.target.value))}
      />
    </div>
  );
}

function StudentView({ query, setQuery, rows, isDark, headingColor, subColor, cardBg, mutedColor }) {
  return (
    <div className="space-y-6">
      <div>
        <h1 className={`text-3xl font-extrabold md:text-5xl ${headingColor}`}>Student Dashboard</h1>
        <p className={`text-base md:text-xl ${subColor}`}>View attendance records</p>
      </div>

      <Card className={cardBg}>
        <CardHeader className="text-center">
          <CardTitle className={`text-2xl md:text-3xl ${headingColor}`}>Search Attendance</CardTitle>
          <p className={`text-sm md:text-lg ${mutedColor}`}>Search by name or enrollment number</p>
        </CardHeader>
        <CardContent className="mx-auto w-full max-w-3xl">
          <div className="grid gap-3 md:grid-cols-[1fr_auto]">
            <div className="relative">
              <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" />
              <Input className="pl-9" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search by name or enrollment no." />
            </div>
            <a href={attendanceCsvUrl()}>
              <Button className="h-10 w-full bg-[#f2b21d] text-white hover:bg-[#db9f16]">
                <Download className="mr-2 h-4 w-4" />
                Download CSV
              </Button>
            </a>
          </div>
        </CardContent>
      </Card>

      <Card className={cardBg}>
        <CardHeader className="text-center">
          <CardTitle className={`text-2xl md:text-3xl ${headingColor}`}>Attendance Results</CardTitle>
          <p className={`text-sm md:text-lg ${mutedColor}`}>{rows.length} students found</p>
        </CardHeader>
        <CardContent>
          <AttendanceTable isDark={isDark} rows={rows} hideConfidence />
        </CardContent>
      </Card>
    </div>
  );
}

function UploadCard({ title, subtitle, icon, hint, files, onChange, multiple = false, accept, webkitdirectory = false, isDark }) {
  return (
    <Card className={isDark ? "bg-[#16213e]" : "bg-white"}>
      <CardHeader>
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-indigo-600 p-3">{icon}</div>
          <div>
            <CardTitle className={`text-2xl ${isDark ? "text-indigo-100" : ""}`}>{title}</CardTitle>
            <p className={`text-sm md:text-base ${isDark ? "text-slate-300" : "text-slate-500"}`}>{subtitle}</p>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-indigo-200 p-8 text-center text-indigo-500">
          <Upload className="mb-2 h-7 w-7" />
          <span className="text-lg font-semibold">Click to upload {multiple ? "files" : "file"}</span>
          <span className={`text-sm ${isDark ? "text-slate-300" : "text-slate-500"}`}>{hint}</span>
          <input
            className="hidden"
            type="file"
            multiple={multiple}
            accept={accept}
            ref={(node) => {
              if (node && webkitdirectory) {
                node.setAttribute("webkitdirectory", "");
                node.setAttribute("directory", "");
              }
            }}
            onChange={(e) => onChange(Array.from(e.target.files || []))}
          />
        </label>
        <p className={`mt-3 text-center text-sm ${isDark ? "text-slate-300" : "text-slate-500"}`}>{files.length} selected</p>
      </CardContent>
    </Card>
  );
}

function SummaryCard({ label, value, isDark }) {
  return (
    <Card className={isDark ? "bg-[#16213e]" : "bg-white"}>
      <CardContent className="p-4 text-center">
        <p className={`text-xs uppercase ${isDark ? "text-slate-300" : "text-slate-500"}`}>{label}</p>
        <p className={`text-2xl font-bold ${isDark ? "text-indigo-100" : "text-igdtuw-primary"}`}>{value}</p>
      </CardContent>
    </Card>
  );
}

function AttendanceTable({ rows, hideConfidence = false, isDark }) {
  const colspan = hideConfidence ? 3 : 4;
  return (
    <div className="overflow-auto rounded-xl border border-indigo-100">
      <Table className={isDark ? "bg-[#16213e] text-slate-100" : "bg-white"}>
        <THead>
          <tr>
            <th className="px-3 py-3 text-left text-base">Name</th>
            <th className="px-3 py-3 text-left text-base">Enrollment Number</th>
            <th className="px-3 py-3 text-left text-base">Status</th>
            {!hideConfidence ? <th className="px-3 py-3 text-left text-base">Confidence</th> : null}
          </tr>
        </THead>
        <TBody>
          {rows.length === 0 ? (
            <tr>
              <td className="px-3 py-3 text-slate-500" colSpan={colspan}>No data yet. Run processing first.</td>
            </tr>
          ) : null}
          {rows.map((row, idx) => (
            <tr key={`${row.student_id}-${idx}`}>
              <td className="px-3 py-2">{row.name || row.student_id}</td>
              <td className="px-3 py-2">{row.enrollment_no || "-"}</td>
              <td className="px-3 py-2">
                {row.status === "PRESENT" ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-1 text-sm font-semibold text-emerald-700">
                    <CheckCircle2 className="h-4 w-4" /> Present
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2 py-1 text-sm font-semibold text-rose-700">
                    <XCircle className="h-4 w-4" /> Absent
                  </span>
                )}
              </td>
              {!hideConfidence ? <td className="px-3 py-2">{Number(row.confidence || 0).toFixed(3)}</td> : null}
            </tr>
          ))}
        </TBody>
      </Table>
    </div>
  );
}
