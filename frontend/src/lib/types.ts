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
export type Kind = "engine" | "fleet" | "tool" | "disk" | "bearing" | "log" | "part" | "vibration";

export interface Check {
  id: number;
  kind: Kind;
  asset: string;
  severity: Severity;
  facts: { probability?: number; model?: string; part?: string | null; component?: string; machines?: number; periods?: number; life?: number; parts?: number; engines?: number; due?: boolean; velocity?: number; zone?: "A" | "B" | "C" | "D"; usual?: number };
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

export interface EngineLife {
  engine: number;
  cycles: number;
  remaining: number;
  low: number;
  high: number;
  band: Severity;
  unfamiliar: boolean;
  at: number[];
  history: number[];
}

export interface EnginesResult {
  clip: number;
  engines: EngineLife[];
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

export interface VibrationResult {
  check_id: number;
  zone: "A" | "B" | "C" | "D";
  band: Severity;
  limits: [number, number, number]; // upper edge of zones A, B and C
  usual: number | null; // set when this reading is well above what the machine used to give
}

export interface PartsResult {
  failures: number;
  running: number;
  shape: number;
  typical_life: number;
  early_life: number;
  early_life_low: number;
  early_life_high: number;
  pattern: "wearout" | "early" | "unclear";
  replace_at: number | null;
  saving: number | null;
  in_service: { name: string; age: number; chance: number; band: Severity }[];
  ages: number[];
  working: number[];
}
