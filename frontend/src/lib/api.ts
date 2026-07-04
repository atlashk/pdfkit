import axios, { AxiosError } from "axios";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://localhost:8000";

export type JobState = "pending" | "processing" | "done" | "error";

export interface JobStatus {
  job_id: string;
  state: JobState;
  filename?: string | null;
  error?: string | null;
}

const http = axios.create({
  baseURL: `${API_BASE_URL}/api`,
});

/** Turn an axios error into a human-readable message. */
function parseError(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const axiosErr = err as AxiosError<{ detail?: unknown }>;
    const body = axiosErr.response?.data;
    const detail = body?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) return detail.map((d: { msg?: string }) => d.msg).join(", ");
    if (body) return JSON.stringify(body);
    if (axiosErr.response) return `${axiosErr.response.status} ${axiosErr.response.statusText}`;
    return axiosErr.message;
  }
  return err instanceof Error ? err.message : String(err);
}

/** Submit an operation. Returns the created job id. */
export async function submitJob(endpoint: string, form: FormData): Promise<string> {
  try {
    const { data } = await http.post<{ job_id: string }>(`/${endpoint}`, form);
    return data.job_id;
  } catch (err) {
    throw new Error(parseError(err));
  }
}

export async function getJobStatus(jobId: string): Promise<JobStatus> {
  try {
    const { data } = await http.get<JobStatus>(`/jobs/${jobId}`, {
      headers: { "Cache-Control": "no-store" },
    });
    return data;
  } catch (err) {
    throw new Error(parseError(err));
  }
}

export function resultUrl(jobId: string): string {
  return `${API_BASE_URL}/api/jobs/${jobId}/result`;
}

/** Poll a job until it finishes, resolving with the final status. */
export async function pollJob(
  jobId: string,
  {
    intervalMs = 1000,
    timeoutMs = 10 * 60 * 1000,
    onStatus,
  }: {
    intervalMs?: number;
    timeoutMs?: number;
    onStatus?: (status: JobStatus) => void;
  } = {},
): Promise<JobStatus> {
  const deadline = Date.now() + timeoutMs;
  for (;;) {
    const status = await getJobStatus(jobId);
    onStatus?.(status);
    if (status.state === "done" || status.state === "error") return status;
    if (Date.now() > deadline) throw new Error("Timed out waiting for the job to finish.");
    await new Promise((r) => setTimeout(r, intervalMs));
  }
}

/** Trigger a browser download of a finished job's result. */
export function downloadResult(jobId: string, filename?: string | null): void {
  const a = document.createElement("a");
  a.href = resultUrl(jobId);
  if (filename) a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
}
