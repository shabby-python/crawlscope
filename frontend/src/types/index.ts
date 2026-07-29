export interface User {
  id: string;
  email: string;
  full_name: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  role: string | null;
}

export interface Project {
  id: string;
  organization_id: string;
  name: string;
  domain: string;
  preferred_protocol: string;
  preferred_hostname: string | null;
  timezone: string;
  sitemap_url: string | null;
  robots_txt_url: string | null;
  created_at: string;
}

export interface ProjectSettings {
  force_https: boolean;
  force_www: "strip" | "force" | "ignore";
  strip_trailing_slash: boolean;
  lowercase_host: boolean;
  sort_query_params: boolean;
  tracking_parameters: string[];
  crawl_waste_rules: Record<string, number>;
  response_time_good_ms: number;
  response_time_attention_ms: number;
  response_time_slow_ms: number;
  bot_verification_enabled: boolean;
  raw_file_retention_days: number;
  parsed_event_retention_days: number;
  export_retention_days: number;
  dns_cache_hours: number;
  default_date_range_days: number;
}

export interface Paginated<T> {
  data: T[];
  meta: { page: number; page_size: number; total: number };
}

export interface Upload {
  id: string;
  project_id: string;
  label: string | null;
  created_at: string;
}

export type UploadStatus =
  | "uploaded"
  | "waiting"
  | "processing"
  | "completed"
  | "completed_with_warnings"
  | "failed"
  | "cancelled";

export interface UploadFileSummary {
  id: string;
  upload_id: string;
  original_filename: string;
  size_bytes: number;
  sha256_checksum: string;
  detected_format: string | null;
  confirmed_format: string | null;
  status: UploadStatus;
  detection_sample: string[] | null;
  detection_confidence: number | null;
  created_at: string;
}

export interface ParsingJobProgress {
  id: string;
  upload_file_id: string;
  status: UploadStatus;
  total_lines: number;
  processed_lines: number;
  valid_rows: number;
  rejected_rows: number;
  lines_per_second: number | null;
  sample_errors: { line_number: number; reason: string; raw?: string }[];
  error_message: string | null;
}
