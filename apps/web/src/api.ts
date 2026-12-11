export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...options,
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", ...options.headers },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new ApiError(
      response.status,
      typeof body.detail === "string"
        ? body.detail
        : `Request failed (${response.status}). Please try again.`,
    );
  }
  return response.json() as Promise<T>;
}
export const post = <T>(path: string, body?: unknown) =>
  api<T>(path, { method: "POST", body: JSON.stringify(body ?? {}) });
export type Source = {
  provider: string;
  state: string;
  last_success: number | null;
  next_sync: number | null;
  item_count: number;
  error: string | null;
  stale?: boolean;
};
export type Job = {
  id: string;
  subject: string;
  role_title?: string;
  sender: string;
  url: string;
  relevance_score: number;
  match_band: string;
  reasons: string[];
  gaps: string[];
  evidence: string;
  repeats: number;
  received_at?: string;
};
export type Alert = {
  id: string;
  created_at: number;
  new_count: number;
  discord_state: string;
};
export type NotificationState = {
  configured: boolean;
  enabled: boolean;
  recent: Alert[];
};
export type Dashboard = {
  generated_at: number;
  worker_healthy: boolean;
  priorities: {
    title: string;
    reason: string;
    category: string;
    urgency: string;
    url?: string;
    timestamp?: number;
  }[];
  jobs: Job[];
  job_count: number;
  job_groups: number;
  deadline_count: number;
  event_count: number;
  sources: Source[];
  gmail: Source;
  resume: {
    summary: string;
    skills: string[];
    documents: { name: string; url: string; available: boolean }[];
    preferences_unconfirmed: string[];
  };
  linkedin: { name: string | null; scope: string };
  notifications: NotificationState;
  timeline: {
    external_id: string;
    title: string;
    context: string;
    starts_at: number;
    source_url?: string;
    kind: string;
  }[];
};
export type Jobs = {
  emails: Job[];
  email_count: number;
  group_count: number;
  note: string;
  sync: Source;
};
export function safeLink(url?: string): string | undefined {
  if (!url) return undefined;
  try {
    const parsed = new URL(url, window.location.origin);
    return ["http:", "https:"].includes(parsed.protocol)
      ? parsed.href
      : undefined;
  } catch {
    return undefined;
  }
}
export function date(stamp?: number | null) {
  return stamp
    ? new Intl.DateTimeFormat("en-US", {
        timeZone: "America/Chicago",
        month: "short",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
      }).format(stamp * 1000)
    : "Not scheduled";
}

export async function downloadNetryxa(projectName: string): Promise<Blob> {
  const response = await fetch("/api/projects/netryxa/download", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ project_name: projectName }),
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new ApiError(
      response.status,
      typeof body.detail === "string"
        ? body.detail
        : "Your project could not be downloaded. Please try again.",
    );
  }
  if (!response.headers.get("Content-Type")?.includes("application/zip")) {
    throw new Error(
      "The server did not return a project ZIP. Please try again.",
    );
  }
  return response.blob();
}
