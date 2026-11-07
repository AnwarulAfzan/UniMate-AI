import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { assignmentService } from '../services/assignmentService';
import { DashboardStats, Assignment } from '../types';
import { StatusBadge } from '../components/common/StatusBadge';
import {
  BookOpen,
  Clock,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  RefreshCw,
  Sparkles,
  Link2,
  FileCheck2,
  ShieldAlert,
} from 'lucide-react';

export const DashboardPage: React.FC = () => {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchStats = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await assignmentService.getDashboardStats();
      setStats(data);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load dashboard metrics.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStats();
  }, []);

  return (
    <div className="space-y-8">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Academic Overview</h1>
          <p className="text-sm text-slate-500 mt-1">
            Real-time assignment tracking, autonomous agent preparation, and verification status.
          </p>
        </div>
        <button
          onClick={fetchStats}
          disabled={loading}
          className="inline-flex items-center px-4 py-2 border border-slate-300 rounded-xl text-sm font-medium text-slate-700 bg-white hover:bg-slate-50 shadow-sm transition-all"
        >
          <RefreshCw className={`w-4 h-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 px-4 py-3 rounded-xl flex items-center space-x-3">
          <ShieldAlert className="w-5 h-5 text-rose-600 shrink-0" />
          <p className="text-sm">{error}</p>
        </div>
      )}

      {/* Moodle Status Alert */}
      {stats && !stats.lms_connected && (
        <div className="bg-gradient-to-r from-brand-50 to-indigo-50 border border-brand-200/80 rounded-2xl p-5 shadow-sm">
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
            <div className="flex items-center space-x-3">
              <div className="w-10 h-10 rounded-xl bg-brand-600 text-white flex items-center justify-center shrink-0">
                <Link2 className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-slate-900">Connect Your University Moodle Account</h3>
                <p className="text-xs text-slate-600 mt-0.5">
                  Link your LMS to automatically detect new assignments, rubrics, and deadlines.
                </p>
              </div>
            </div>
            <Link
              to="/lms-connections"
              className="inline-flex items-center px-4 py-2 bg-brand-600 text-white text-xs font-semibold rounded-xl hover:bg-brand-700 transition shadow-sm"
            >
              Configure Connection
              <ArrowRight className="w-4 h-4 ml-1.5" />
            </Link>
          </div>
        </div>
      )}

      {/* Stats Metrics Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm hover:shadow-md transition">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Total Assignments</span>
            <div className="w-8 h-8 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center">
              <BookOpen className="w-4 h-4" />
            </div>
          </div>
          <p className="text-3xl font-bold text-slate-900 mt-3">{stats?.total_assignments ?? 0}</p>
          <p className="text-xs text-slate-500 mt-1">Across {stats?.active_courses_count ?? 0} active courses</p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm hover:shadow-md transition">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">In Preparation</span>
            <div className="w-8 h-8 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center">
              <Clock className="w-4 h-4" />
            </div>
          </div>
          <p className="text-3xl font-bold text-purple-600 mt-3">{stats?.in_progress_assignments ?? 0}</p>
          <p className="text-xs text-slate-500 mt-1">Under multi-agent analysis</p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm hover:shadow-md transition">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Ready for Approval</span>
            <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <FileCheck2 className="w-4 h-4" />
            </div>
          </div>
          <p className="text-3xl font-bold text-emerald-600 mt-3">{stats?.ready_for_approval ?? 0}</p>
          <p className="text-xs text-slate-500 mt-1">Verified & awaiting your review</p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm hover:shadow-md transition">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Submitted to LMS</span>
            <div className="w-8 h-8 rounded-lg bg-teal-50 text-teal-600 flex items-center justify-center">
              <CheckCircle2 className="w-4 h-4" />
            </div>
          </div>
          <p className="text-3xl font-bold text-teal-600 mt-3">{stats?.submitted_assignments ?? 0}</p>
          <p className="text-xs text-slate-500 mt-1">Confirmed with LMS receipt</p>
        </div>
      </div>

      {/* Multi-Agent Architectural Pipeline Card */}
      <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center space-x-2">
            <Sparkles className="w-5 h-5 text-brand-600" />
            <h2 className="text-base font-semibold text-slate-900">Multi-Agent Workflow Pipeline</h2>
          </div>
          <span className="text-xs text-slate-400">Deterministic QA Active</span>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-5 gap-3 pt-2">
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 text-center">
            <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Step 1</div>
            <div className="text-xs font-semibold text-slate-800 mt-0.5">Detection & Ingest</div>
            <div className="text-[11px] text-slate-500 mt-1">LMS attachments & rubrics</div>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 text-center">
            <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Step 2</div>
            <div className="text-xs font-semibold text-slate-800 mt-0.5">Requirement Analysis</div>
            <div className="text-[11px] text-slate-500 mt-1">Task spec & constraints</div>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 text-center">
            <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Step 3</div>
            <div className="text-xs font-semibold text-slate-800 mt-0.5">Specialized Solver</div>
            <div className="text-[11px] text-slate-500 mt-1">Code, Math, or Report Agent</div>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 text-center border-emerald-200 bg-emerald-50/50">
            <div className="text-[10px] font-bold uppercase tracking-wider text-emerald-600">Step 4</div>
            <div className="text-xs font-semibold text-emerald-900 mt-0.5">Independent QA</div>
            <div className="text-[11px] text-emerald-700 mt-1">Sandbox tests & 3-cycle loop</div>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 text-center border-brand-200 bg-brand-50/50">
            <div className="text-[10px] font-bold uppercase tracking-wider text-brand-600">Step 5</div>
            <div className="text-xs font-semibold text-brand-900 mt-0.5">Student Sign-off</div>
            <div className="text-[11px] text-brand-700 mt-1">Cryptographic approval & submit</div>
          </div>
        </div>
      </div>

      {/* Recent Assignments Table */}
      <div className="bg-white border border-slate-200 rounded-2xl shadow-sm overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-900">Recent Assignments</h2>
          <Link
            to="/assignments"
            className="text-xs font-medium text-brand-600 hover:text-brand-700 flex items-center"
          >
            View all
            <ArrowRight className="w-3.5 h-3.5 ml-1" />
          </Link>
        </div>

        {stats?.recent_assignments && stats.recent_assignments.length > 0 ? (
          <div className="divide-y divide-slate-100">
            {stats.recent_assignments.map((assignment: Assignment) => (
              <div
                key={assignment.id}
                className="p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 hover:bg-slate-50/80 transition"
              >
                <div className="space-y-1">
                  <div className="flex items-center space-x-2">
                    <span className="text-xs font-semibold text-brand-700 bg-brand-50 px-2 py-0.5 rounded">
                      {assignment.course_code || 'COURSE'}
                    </span>
                    <h3 className="text-sm font-semibold text-slate-900">{assignment.title}</h3>
                  </div>
                  <p className="text-xs text-slate-500 line-clamp-1">{assignment.description_text || 'No description provided.'}</p>
                </div>

                <div className="flex items-center space-x-4 shrink-0">
                  <StatusBadge status={assignment.status} />
                  <Link
                    to={`/assignments/${assignment.id}`}
                    className="inline-flex items-center text-xs font-medium text-slate-600 hover:text-slate-900 px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-slate-100 transition"
                  >
                    Open
                  </Link>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="p-12 text-center">
            <BookOpen className="w-12 h-12 text-slate-300 mx-auto mb-3" />
            <h3 className="text-sm font-medium text-slate-900">No Assignments Synchronized Yet</h3>
            <p className="text-xs text-slate-500 max-w-sm mx-auto mt-1 mb-4">
              Connect your Moodle account or trigger synchronization to begin managing your coursework.
            </p>
            <Link
              to="/lms-connections"
              className="inline-flex items-center px-4 py-2 bg-brand-600 text-white text-xs font-semibold rounded-xl hover:bg-brand-700 transition"
            >
              Configure Moodle Connection
            </Link>
          </div>
        )}
      </div>
    </div>
  );
};
