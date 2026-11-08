import api from './api';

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

export interface WorkflowActionResponse {
  assignment_id: string;
  status: string;
  message?: string;
  task_specification?: Record<string, any>;
  is_ambiguous?: boolean;
  clarification_prompt?: string;
  files_count?: number;
  files?: Array<{
    id: string;
    filename: string;
    file_type: string;
    file_path: string;
    sha256_checksum: string;
    version_number: number;
  }>;
}

export interface ReviewResultItem {
  id: string;
  generated_file_id: string;
  iteration: number;
  is_passed: boolean;
  quality_score: number;
  rubric_evaluation: Array<{
    criterion_name: string;
    max_points: number;
    awarded_points: number;
    evaluation_notes: string;
  }>;
  code_test_results?: {
    success: boolean;
    exit_code: number;
    stdout: string;
    stderr: string;
    execution_time_ms: number;
    tests_run: number;
    tests_passed: number;
    tests_failed: number;
    errors_detected: string[];
  };
  detected_flaws?: Array<{
    severity: string;
    category: string;
    description: string;
    suggested_fix: string;
  }>;
  reviewer_agent_comments?: string;
  created_at: string;
}

export interface VerificationActionResponse {
  assignment_id: string;
  status: string;
  is_passed: boolean;
  quality_score: number;
  iterations_used: number;
  max_iterations: number;
  review_id?: string;
  message?: string;
  sandbox_results?: Record<string, any>;
  evaluation?: Record<string, any>;
}

export interface ApprovalItem {
  id: string;
  assignment_id: string;
  user_id: string;
  generated_file_id: string;
  file_sha256_checksum: string;
  is_active: boolean;
  student_notes?: string;
  approved_at: string;
}

export interface SubmissionItem {
  id: string;
  assignment_id: string;
  approval_id: string;
  generated_file_id: string;
  lms_submission_id?: string;
  status: string;
  lms_response_payload?: Record<string, any>;
  submitted_at?: string;
  verified_at?: string;
  created_at: string;
}

export const workflowService = {
  analyzeAssignment: async (assignmentId: string): Promise<WorkflowActionResponse> => {
    const response = await api.post<WorkflowActionResponse>(`/workflows/${assignmentId}/analyze`);
    return response.data;
  },

  clarifyAssignment: async (
    assignmentId: string,
    clarification: string
  ): Promise<WorkflowActionResponse> => {
    const response = await api.post<WorkflowActionResponse>(`/workflows/${assignmentId}/clarify`, {
      clarification,
    });
    return response.data;
  },

  generateAssignment: async (assignmentId: string): Promise<WorkflowActionResponse> => {
    const response = await api.post<WorkflowActionResponse>(`/workflows/${assignmentId}/generate`);
    return response.data;
  },

  verifyAssignment: async (assignmentId: string): Promise<VerificationActionResponse> => {
    const response = await api.post<VerificationActionResponse>(`/workflows/${assignmentId}/verify`);
    return response.data;
  },

  getAssignmentReviews: async (assignmentId: string): Promise<ReviewResultItem[]> => {
    const response = await api.get<ReviewResultItem[]>(`/workflows/${assignmentId}/reviews`);
    return response.data;
  },

  getGeneratedFiles: async (assignmentId: string): Promise<GeneratedFileItem[]> => {
    const response = await api.get<GeneratedFileItem[]>(`/workflows/${assignmentId}/files`);
    return response.data;
  },

  grantApproval: async (
    assignmentId: string,
    generatedFileId: string,
    studentNotes?: string
  ): Promise<ApprovalItem> => {
    const response = await api.post<ApprovalItem>(`/workflows/${assignmentId}/approve`, {
      generated_file_id: generatedFileId,
      student_notes: studentNotes,
    });
    return response.data;
  },

  submitAssignment: async (assignmentId: string): Promise<SubmissionItem> => {
    const response = await api.post<SubmissionItem>(`/workflows/${assignmentId}/submit`);
    return response.data;
  },

  getActiveApproval: async (assignmentId: string): Promise<ApprovalItem | null> => {
    const response = await api.get<ApprovalItem | null>(`/workflows/${assignmentId}/approval`);
    return response.data;
  },

  getLatestSubmission: async (assignmentId: string): Promise<SubmissionItem | null> => {
    const response = await api.get<SubmissionItem | null>(`/workflows/${assignmentId}/submission`);
    return response.data;
  },

  downloadFileUrl: (assignmentId: string, fileId: string): string => {
    const token = localStorage.getItem('token') || '';
    const query = token ? `?token=${encodeURIComponent(token)}` : '';
    return `/api/v1/workflows/${assignmentId}/files/${fileId}/download${query}`;
  },

  downloadFile: async (assignmentId: string, fileId: string, filename: string): Promise<void> => {
    const response = await api.get(`/workflows/${assignmentId}/files/${fileId}/download`, {
      responseType: 'blob',
    });
    const blob = new Blob([response.data]);
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', filename);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};
