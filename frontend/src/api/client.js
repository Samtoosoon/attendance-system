import axios from "axios";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";
const client = axios.create({ baseURL: API_BASE });

export async function uploadGroupPhotos(files) {
  const form = new FormData();
  files.forEach((file) => form.append("files", file));
  return (await client.post("/upload/group-photos", form)).data;
}

export async function uploadVideo(file) {
  const form = new FormData();
  form.append("file", file);
  return (await client.post("/upload/video", form)).data;
}

export async function runProcess(settings) {
  const form = new FormData();
  Object.entries(settings).forEach(([k, v]) => form.append(k, String(v)));
  return (await client.post("/process", form)).data;
}

export function attendanceCsvUrl() {
  return `${API_BASE}/attendance.csv`;
}

export function recordsCsvUrl() {
  return `${API_BASE}/records.csv`;
}
