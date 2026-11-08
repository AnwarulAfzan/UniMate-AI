import api from './api';
import { Assignment, AssignmentDetail, DashboardStats } from '../types';

export const assignmentService = {
  async getDashboardStats(): Promise<DashboardStats> {
    const res = await api.get<DashboardStats>('/dashboard/stats');
    return res.data;
  },

  async getAssignments(status?: string): Promise<Assignment[]> {
    const params = status ? { status } : {};
    const res = await api.get<Assignment[]>('/assignments', { params });
    return res.data;
  },

  async getAssignmentDetail(id: string): Promise<AssignmentDetail> {
    const res = await api.get<AssignmentDetail>(`/assignments/${id}`);
    return res.data;
  },

  async createManualAssignment(data: {
    title: string;
    course_name: string;
    course_code?: string;
    description_text: string;
    deadline?: string;
  }): Promise<AssignmentDetail> {
    const res = await api.post<AssignmentDetail>('/assignments/manual', data);
    return res.data;
  },
};
