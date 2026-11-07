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

  getGeneratedFiles: async (assignmentId: string): Promise<GeneratedFileItem[]> => {
    const response = await api.get<GeneratedFileItem[]>(`/workflows/${assignmentId}/files`);
    return response.data;
  },

  downloadFileUrl: (assignmentId: string, fileId: string): string => {
    return `/api/v1/workflows/${assignmentId}/files/${fileId}/download`;
  },
};
