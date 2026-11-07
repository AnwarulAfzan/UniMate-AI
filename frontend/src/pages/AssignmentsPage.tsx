import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { assignmentService } from '../services/assignmentService';
import { Assignment, AssignmentStatus } from '../types';
import { StatusBadge } from '../components/common/StatusBadge';
import { BookOpen, Search, Filter, Calendar, ArrowRight, RefreshCw } from 'lucide-react';

export const AssignmentsPage: React.FC = () => {
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [activeTab, setActiveTab] = useState<'ALL' | 'IN_PROGRESS' | 'READY' | 'SUBMITTED'>('ALL');

  const fetchAssignments = async () => {
    setLoading(true);
    try {
      const data = await assignmentService.getAssignments();
      setAssignments(data);
    } catch (err) {
      console.error('Failed to load assignments', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAssignments();
  }, []);

  const filtered = assignments.filter((a) => {
    const matchesSearch =
      a.title.toLowerCase().includes(search.toLowerCase()) ||
      (a.course_name && a.course_name.toLowerCase().includes(search.toLowerCase())) ||
      (a.course_code && a.course_code.toLowerCase().includes(search.toLowerCase()));

    if (!matchesSearch) return false;

    if (activeTab === 'READY') return a.status === 'READY_FOR_APPROVAL';
    if (activeTab === 'IN_PROGRESS')
      return ['ANALYZING', 'GENERATING', 'TESTING', 'REVIEWING', 'CORRECTING'].includes(a.status);
    if (activeTab === 'SUBMITTED') return a.status === 'SUBMITTED';
    return true;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Assignments</h1>
          <p className="text-sm text-slate-500 mt-1">
            Browse and monitor all assignments ingested from your LMS courses.
          </p>
        </div>
        <button
          onClick={fetchAssignments}
          disabled={loading}
          className="inline-flex items-center px-4 py-2 border border-slate-300 rounded-xl text-sm font-medium text-slate-700 bg-white hover:bg-slate-50 shadow-sm"
        >
          <RefreshCw className={`w-4 h-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {/* Tabs and Search Bar */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4">
        <div className="flex space-x-1 bg-slate-200/70 p-1 rounded-xl">
          <button
            onClick={() => setActiveTab('ALL')}
            className={`px-3.5 py-1.5 text-xs font-semibold rounded-lg transition ${
              activeTab === 'ALL' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            All ({assignments.length})
          </button>
          <button
            onClick={() => setActiveTab('READY')}
            className={`px-3.5 py-1.5 text-xs font-semibold rounded-lg transition ${
              activeTab === 'READY' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Ready for Approval
          </button>
          <button
            onClick={() => setActiveTab('IN_PROGRESS')}
            className={`px-3.5 py-1.5 text-xs font-semibold rounded-lg transition ${
              activeTab === 'IN_PROGRESS' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            In Preparation
          </button>
          <button
            onClick={() => setActiveTab('SUBMITTED')}
            className={`px-3.5 py-1.5 text-xs font-semibold rounded-lg transition ${
              activeTab === 'SUBMITTED' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Submitted
          </button>
        </div>

        <div className="relative w-full sm:w-72">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
          <input
            type="text"
            placeholder="Search assignments..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-4 py-2 bg-white border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-brand-500"
          />
        </div>
      </div>

      {/* Assignments List */}
      <div className="bg-white border border-slate-200 rounded-2xl shadow-sm divide-y divide-slate-100 overflow-hidden">
        {filtered.length > 0 ? (
          filtered.map((assignment) => (
            <div
              key={assignment.id}
              className="p-5 flex flex-col md:flex-row md:items-center justify-between gap-4 hover:bg-slate-50 transition"
            >
              <div className="space-y-1.5 max-w-2xl">
                <div className="flex items-center space-x-2">
                  <span className="text-xs font-semibold text-brand-700 bg-brand-50 px-2 py-0.5 rounded">
                    {assignment.course_code || 'COURSE'}
                  </span>
                  <span className="text-xs text-slate-500 font-medium">{assignment.course_name}</span>
                </div>
                <h3 className="text-base font-semibold text-slate-900">{assignment.title}</h3>
                <p className="text-xs text-slate-500 line-clamp-2">
                  {assignment.description_text || 'No description available.'}
                </p>
                {assignment.deadline && (
                  <div className="flex items-center text-xs text-slate-500 pt-1">
                    <Calendar className="w-3.5 h-3.5 mr-1 text-slate-400" />
                    Deadline: {new Date(assignment.deadline).toLocaleString()}
                  </div>
                )}
              </div>

              <div className="flex items-center space-x-4 shrink-0">
                <StatusBadge status={assignment.status} />
                <Link
                  to={`/assignments/${assignment.id}`}
                  className="inline-flex items-center px-4 py-2 bg-slate-900 text-white text-xs font-medium rounded-xl hover:bg-slate-800 transition"
                >
                  Review Assignment
                  <ArrowRight className="w-3.5 h-3.5 ml-1.5" />
                </Link>
              </div>
            </div>
          ))
        ) : (
          <div className="p-12 text-center">
            <BookOpen className="w-12 h-12 text-slate-300 mx-auto mb-3" />
            <h3 className="text-sm font-medium text-slate-900">No Assignments Match Criteria</h3>
            <p className="text-xs text-slate-500 mt-1">Try adjusting your filters or connect an LMS source.</p>
          </div>
        )}
      </div>
    </div>
  );
};
