export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_superuser: boolean;
  created_at: string;
  updated_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface AssignmentFile {
  id: string;
  filename: string;
  file_size_bytes: number;
  mime_type?: string;
  sha256_checksum: string;
  created_at: string;
}

export interface Assignment {
  id: string;
  course_id: string;
  course_name?: string;
  course_code?: string;
  external_assignment_id: string;
  title: string;
  description_text?: string;
  deadline?: string;
  status: AssignmentStatus;
  category?: string;
  created_at: string;
  updated_at: string;
}

export interface AssignmentDetail extends Assignment {
  description_html?: string;
  task_specification?: Record<string, any>;
  needs_clarification_prompt?: string;
  student_clarification_response?: string;
  files: AssignmentFile[];
}

export interface GeneratedFileItem {
  id: string;
  assignment_id: string;
  version_number: number;
  file_type: string;
  filename: string;
  sha256_checksum: string;
  content_summary?: string;
  created_at: string;
}

export type AssignmentStatus =
  | 'DETECTED'
  | 'DOWNLOADING'
  | 'DOWNLOADED'
  | 'ANALYZING'
  | 'GENERATING'
  | 'TESTING'
  | 'REVIEWING'
  | 'CORRECTING'
  | 'READY_FOR_APPROVAL'
  | 'APPROVED'
  | 'SUBMITTING'
  | 'SUBMITTED'
  | 'FAILED'
  | 'NEEDS_STUDENT_INPUT'
  | 'REJECTED';

export interface DashboardStats {
  total_assignments: number;
  new_assignments: number;
  in_progress_assignments: number;
  ready_for_approval: number;
  submitted_assignments: number;
  failed_assignments: number;
  active_courses_count: number;
  lms_connected: boolean;
  recent_assignments: Assignment[];
}

export interface LMSConnection {
  id: string;
  lms_type: string;
  base_url: string;
  sync_interval_minutes: number;
  is_active: boolean;
  last_synced_at?: string;
  created_at: string;
}
