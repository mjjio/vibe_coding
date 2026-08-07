export type User = { id: number; username: string; role: string };
export type Project = {
  id: number; project_name: string; source_type: string; source_path: string;
  task_content: string; project_status: string; environment_id?: string;
  created_by: number; last_started_at?: string; last_finished_at?: string;
  created_at: string; updated_at: string;
};

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    credentials: "include",
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) }
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `请求失败（${response.status}）`);
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}

export const api = {
  initStatus: () => request<{ initialized: boolean }>("/api/system/init-status"),
  init: (body: object) => request<User>("/api/system/init", { method: "POST", body: JSON.stringify(body) }),
  login: (body: object) => request<User>("/api/system/login", { method: "POST", body: JSON.stringify(body) }),
  logout: () => request("/api/system/logout", { method: "POST" }),
  me: () => request<User>("/api/system/me"),
  projects: () => request<Project[]>("/api/projects"),
  createProject: (body: object) => request<Project>("/api/projects", { method: "POST", body: JSON.stringify(body) }),
  project: (id: number) => request<Project>(`/api/projects/${id}`),
  start: (id: number) => request(`/api/projects/${id}/start`, { method: "POST" }),
  stop: (id: number) => request(`/api/projects/${id}/stop`, { method: "POST" }),
  remove: (id: number) => request(`/api/projects/${id}`, { method: "DELETE" }),
  section: <T,>(id: number, section: string) => request<T>(`/api/projects/${id}/${section}`),
  config: () => request<Record<string, string>>("/api/config"),
  updateConfig: (body: object) => request("/api/config", { method: "PUT", body: JSON.stringify(body) }),
  users: () => request<(User & { status: string; created_at: string })[]>("/api/system/users"),
  createUser: (body: object) => request("/api/system/users", { method: "POST", body: JSON.stringify(body) }),
  setUserStatus: (id: number, status: string) => request(`/api/system/users/${id}/status`, { method: "PATCH", body: JSON.stringify({ status }) })
};
