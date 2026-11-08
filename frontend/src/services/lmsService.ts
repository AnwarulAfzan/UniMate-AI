import api from './api';
import { LMSConnection } from '../types';

export interface Course {
  id: string;
  external_course_id: string;
  course_name: string;
  course_code?: string;
  is_monitored: boolean;
}

export interface SyncResponse {
  success: boolean;
  connection_id: string;
  message: string;
  summary: {
    site_name?: string;
    student_name?: string;
    courses_created: number;
    courses_updated: number;
    assignments_detected: number;
    assignments_updated: number;
    files_downloaded: number;
    last_synced_at: string;
  };
}

export const lmsService = {
  async connectLMS(data: {
    lms_type: string;
    base_url: string;
    token?: string;
    username?: string;
    password?: string;
    sync_interval_minutes: number;
  }): Promise<LMSConnection> {
    const res = await api.post<LMSConnection>('/lms/connect', data);
    return res.data;
  },

  async getConnections(): Promise<LMSConnection[]> {
    const res = await api.get<LMSConnection[]>('/lms/connections');
    return res.data;
  },

  async syncConnection(connectionId: string): Promise<SyncResponse> {
    const res = await api.post<SyncResponse>(`/lms/connections/${connectionId}/sync`);
    return res.data;
  },

  async deleteConnection(connectionId: string): Promise<void> {
    await api.delete(`/lms/connections/${connectionId}`);
  },

  async getCourses(): Promise<Course[]> {
    const res = await api.get<Course[]>('/lms/courses');
    return res.data;
  },

  async toggleCourseMonitoring(courseId: string, isMonitored: boolean): Promise<Course> {
    const res = await api.patch<Course>(`/lms/courses/${courseId}/monitor`, {
      is_monitored: isMonitored,
    });
    return res.data;
  },
};
