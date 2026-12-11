export interface RoleBrief {
  code: string;
  name: string;
  color: string;
}

export interface Me {
  id: number;
  username: string;
  name: string;
  role: RoleBrief | null;
  edit_scope: "all" | "own";
  permissions: Record<string, string[]>;
}

export interface ModuleInfo {
  app: string;
  code: string;
  title: string;
  icon: string;
  description: string;
  actions: Record<string, string>;
  allowed: string[];
}

export interface Note {
  id: number;
  title: string;
  body: string;
  author: number;
  author_name: string;
  created_at: string;
  updated_at: string;
  comments_count: number;
}

export interface Comment {
  id: number;
  note: number;
  author: number;
  author_name: string;
  body: string;
  created_at: string;
}

export interface AdminUser {
  id: number;
  username: string;
  display_name: string;
  role_code: string | null;
  role_name: string;
  role_color: string;
  is_active: boolean;
  date_joined: string;
}

export interface RoleFull {
  id: number;
  code: string;
  name: string;
  description: string;
  color: string;
  is_system: boolean;
  edit_scope: "all" | "own";
  permissions: string[];
  users_count: number;
}

export type EventKind = "xss" | "sqli" | "csrf" | "bruteforce" | "authz" | "auth";

export interface SecurityEvent {
  id: number;
  created_at: string;
  username: string;
  kind: EventKind;
  payload: string;
  blocked: boolean;
  details: string;
  ip: string;
}

export interface Protection {
  code: string;
  title: string;
  icon: string;
  summary: string;
  points: string[];
}

export interface XssResult {
  original: string;
  stored: string;
  detected: string | null;
  explanation: string;
}

export interface SqliResult {
  payload: string;
  detected: string | null;
  matches: number;
  sql: string;
  explanation: string;
}

export interface BruteResult {
  attempts: { n: number; status: number }[];
  limit: string;
  explanation: string;
}
