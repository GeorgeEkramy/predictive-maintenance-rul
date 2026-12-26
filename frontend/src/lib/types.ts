/** The shapes the server answers with. */
export type Role = "admin" | "analyst";

export interface Session {
  access_token: string;
  username: string;
  role: Role;
  /** Sent once, when an account is made or its password reset. */
  recovery_code?: string | null;
}

export interface UserAccount {
  id: number;
  username: string;
  role: Role;
  active: boolean;
}

export interface AuditEvent {
  at: string;
  actor: string;
  action: string;
  detail: string;
  ip: string;
}

export type Severity = "ok" | "watch" | "high";
export type Kind = "engine" | "fleet" | "tool" | "disk" | "bearing" | "log";

export interface Check {
  id: number;
  kind: Kind;
  asset: string;
  severity: Severity;
  facts: { probability?: number; model?: string; part?: string | null; component?: string; machines?: number; periods?: number; life?: number };
  created_by: string;
  created_at: string;
  done_at: string | null;
  note: string;
}

export interface Reason {
  feature: string;
  value: number | null;
  push: number;
}

export interface ToolResult {
  check_id: number;
  probability: number;
  band: Severity;
  modes: Record<"heat" | "power" | "overstrain", number>;
  changes: { setting: "speed_rpm" | "torque_nm" | "wear_min"; value: number }[];
  unfamiliar: string[];
}

export interface DiskResult {
  check_id: number;
  probability: number;
  usual: number;
  band: Severity;
  reasons: Reason[];
  model: string;
  capacity_tb: number | null;
}

export interface BearingResult {
  check_id: number;
  probability: number;
  band: Severity;
  part: "inner" | "ball" | "outer" | null;
  knocks: boolean;
  shape: Record<string, number>;
  marks: Record<"inner" | "ball" | "outer", number>;
  spectrum_hz: number[];
  spectrum: number[];
}

export interface AlarmPeriod {
  start: number;
  end: number;
  start_at: string | null;
  end_at: string | null;
  channels: { name: string; share: number }[];
}

export interface LogResult {
  check_id: number;
  band: Severity;
  rows: number;
  healthy_rows: number;
  channels: string[];
  ignored: string[];
  level: number;
  points: number[];
  score: number[];
  periods: AlarmPeriod[];
}

export interface Machine {
  machine: number;
  at: string;
  band: Severity;
  risks: Record<string, number>;
  alarms: string[];
  reasons: Reason[];
}
