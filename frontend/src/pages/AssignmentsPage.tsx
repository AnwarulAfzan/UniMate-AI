import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { assignmentService } from '../services/assignmentService';
import { Assignment, AssignmentStatus } from '../types';
import { StatusBadge } from '../components/common/StatusBadge';
import { BookOpen, Search, Filter, Calendar, ArrowRight, RefreshCw, Plus, X } from 'lucide-react';

export const AssignmentsPage: React.FC = () => {
  const navigate = useNavigate();
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [activeTab, setActiveTab] = useState<'UPCOMING' | 'READY' | 'IN_PROGRESS' | 'PAST' | 'ALL'>('UPCOMING');

  // Manual Creation Modal State
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [title, setTitle] = useState('');
  const [courseName, setCourseName] = useState('');
  const [courseCode, setCourseCode] = useState('');
  const [descriptionText, setDescriptionText] = useState('');
  const [deadline, setDeadline] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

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

  const handleCreateAssignment = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const created = await assignmentService.createManualAssignment({
        title: title.trim(),
        course_name: courseName.trim(),
        course_code: courseCode.trim() || undefined,
        description_text: descriptionText.trim(),
        deadline: deadline ? new Date(deadline).toISOString() : undefined,
      });
      setIsModalOpen(false);
      navigate(`/assignments/${created.id}`);
    } catch (err: any) {
      setErrorMsg(err?.response?.data?.detail || 'Failed to create assignment.');
    } finally {
      setSubmitting(false);
    }
  };

  const now = new Date();
  const isUpcoming = (a: Assignment) => !a.deadline || new Date(a.deadline) >= now;
  const isPast = (a: Assignment) => Boolean(a.deadline && new Date(a.deadline) < now);

  const counts = {
    upcoming: assignments.filter(isUpcoming).length,
    ready: assignments.filter((a) => a.status === 'READY_FOR_APPROVAL').length,
    inProgress: assignments.filter((a) =>
      ['ANALYZING', 'GENERATING', 'TESTING', 'REVIEWING', 'CORRECTING'].includes(a.status)
    ).length,
    past: assignments.filter(isPast).length,
    all: assignments.length,
  };

  const filtered = assignments.filter((a) => {
    const matchesSearch =
      a.title.toLowerCase().includes(search.toLowerCase()) ||
      (a.course_name && a.course_name.toLowerCase().includes(search.toLowerCase())) ||
      (a.course_code && a.course_code.toLowerCase().includes(search.toLowerCase()));

    if (!matchesSearch) return false;

    if (activeTab === 'UPCOMING') return isUpcoming(a);
    if (activeTab === 'READY') return a.status === 'READY_FOR_APPROVAL';
    if (activeTab === 'IN_PROGRESS')
      return ['ANALYZING', 'GENERATING', 'TESTING', 'REVIEWING', 'CORRECTING'].includes(a.status);
    if (activeTab === 'PAST') return isPast(a);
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
        <div className="flex items-center space-x-3">
          <button
            onClick={() => setIsModalOpen(true)}
            className="inline-flex items-center px-4 py-2 bg-brand-600 hover:bg-brand-700 text-white rounded-xl text-sm font-semibold shadow-sm transition space-x-2"
          >
            <Plus className="w-4 h-4" />
            <span>Create / Upload Brief</span>
          </button>
          <button
            onClick={fetchAssignments}
            disabled={loading}
            className="inline-flex items-center px-4 py-2 border border-slate-300 rounded-xl text-sm font-medium text-slate-700 bg-white hover:bg-slate-50 shadow-sm"
          >
            <RefreshCw className={`w-4 h-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Tabs and Search Bar */}
      <div className="flex flex-col lg:flex-row items-stretch lg:items-center justify-between gap-4">
        <div className="flex flex-wrap gap-1 bg-slate-200/70 p-1 rounded-xl">
          <button
            onClick={() => setActiveTab('UPCOMING')}
            className={`px-3.5 py-1.5 text-xs font-semibold rounded-lg transition flex items-center space-x-1.5 ${
              activeTab === 'UPCOMING' ? 'bg-white text-brand-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <span>Upcoming & Active</span>
            <span className={`px-1.5 py-0.5 rounded-full text-[10px] ${
              activeTab === 'UPCOMING' ? 'bg-brand-100 text-brand-700' : 'bg-slate-300 text-slate-700'
            }`}>
              {counts.upcoming}
            </span>
          </button>

          <button
            onClick={() => setActiveTab('READY')}
            className={`px-3.5 py-1.5 text-xs font-semibold rounded-lg transition flex items-center space-x-1.5 ${
              activeTab === 'READY' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <span>Ready for Approval</span>
            <span className={`px-1.5 py-0.5 rounded-full text-[10px] ${
              activeTab === 'READY' ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-300 text-slate-700'
            }`}>
              {counts.ready}
            </span>
          </button>

          <button
            onClick={() => setActiveTab('IN_PROGRESS')}
            className={`px-3.5 py-1.5 text-xs font-semibold rounded-lg transition flex items-center space-x-1.5 ${
              activeTab === 'IN_PROGRESS' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <span>In Preparation</span>
            <span className={`px-1.5 py-0.5 rounded-full text-[10px] ${
              activeTab === 'IN_PROGRESS' ? 'bg-indigo-100 text-indigo-700' : 'bg-slate-300 text-slate-700'
            }`}>
              {counts.inProgress}
            </span>
          </button>

          <button
            onClick={() => setActiveTab('PAST')}
            className={`px-3.5 py-1.5 text-xs font-semibold rounded-lg transition flex items-center space-x-1.5 ${
              activeTab === 'PAST' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <span>Past / Expired</span>
            <span className={`px-1.5 py-0.5 rounded-full text-[10px] ${
              activeTab === 'PAST' ? 'bg-amber-100 text-amber-800' : 'bg-slate-300 text-slate-700'
            }`}>
              {counts.past}
            </span>
          </button>

          <button
            onClick={() => setActiveTab('ALL')}
            className={`px-3.5 py-1.5 text-xs font-semibold rounded-lg transition flex items-center space-x-1.5 ${
              activeTab === 'ALL' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <span>All</span>
            <span className={`px-1.5 py-0.5 rounded-full text-[10px] ${
              activeTab === 'ALL' ? 'bg-slate-200 text-slate-800' : 'bg-slate-300 text-slate-700'
            }`}>
              {counts.all}
            </span>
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
          filtered.map((assignment) => {
            const assignmentPast = isPast(assignment);
            return (
              <div
                key={assignment.id}
                className="p-5 flex flex-col md:flex-row md:items-center justify-between gap-4 hover:bg-slate-50 transition"
              >
                <div className="space-y-1.5 max-w-2xl">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-semibold text-brand-700 bg-brand-50 px-2 py-0.5 rounded">
                      {assignment.course_code || 'COURSE'}
                    </span>
                    <span className="text-xs text-slate-500 font-medium">{assignment.course_name}</span>
                    {assignmentPast && (
                      <span className="text-[10px] font-semibold text-amber-700 bg-amber-50 border border-amber-200/60 px-2 py-0.5 rounded-full">
                        Past / Expired
                      </span>
                    )}
                  </div>
                  <h3 className="text-base font-semibold text-slate-900">{assignment.title}</h3>
                  <p className="text-xs text-slate-500 line-clamp-2">
                    {assignment.description_text || 'No description available.'}
                  </p>
                  {assignment.deadline ? (
                    <div className="flex items-center text-xs text-slate-500 pt-1">
                      <Calendar className="w-3.5 h-3.5 mr-1 text-slate-400" />
                      <span className={assignmentPast ? 'text-slate-400 line-through' : 'text-slate-700 font-medium'}>
                        Deadline: {new Date(assignment.deadline).toLocaleString()}
                      </span>
                    </div>
                  ) : (
                    <div className="flex items-center text-xs text-emerald-600 pt-1">
                      <Calendar className="w-3.5 h-3.5 mr-1" />
                      <span>Active / Ongoing Submission</span>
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
            );
          })
        ) : (
          <div className="p-12 text-center">
            <BookOpen className="w-12 h-12 text-slate-300 mx-auto mb-3" />
            <h3 className="text-sm font-medium text-slate-900">
              {activeTab === 'UPCOMING'
                ? 'No Upcoming Assignments Found'
                : 'No Assignments Match Criteria'}
            </h3>
            <p className="text-xs text-slate-500 mt-1">
              {activeTab === 'UPCOMING' && counts.past > 0 ? (
                <>
                  All detected coursework deadlines have passed. You can view previous items in the{' '}
                  <button
                    onClick={() => setActiveTab('PAST')}
                    className="text-brand-600 font-semibold underline hover:text-brand-700"
                  >
                    Past / Expired ({counts.past})
                  </button>{' '}
                  tab.
                </>
              ) : (
                'Try adjusting your search filters or connect an LMS source.'
              )}
            </p>
          </div>
        )}
      </div>

      {/* Manual Assignment Creation Modal */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-sm animate-fadeIn">
          <div className="bg-white rounded-2xl max-w-xl w-full p-6 shadow-2xl border border-slate-200 space-y-5">
            <div className="flex items-center justify-between border-b border-slate-100 pb-4">
              <div>
                <h3 className="text-base font-semibold text-slate-900">Create / Add Assignment Brief</h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Input coursework instructions directly without requiring an active Moodle LMS token.
                </p>
              </div>
              <button
                onClick={() => setIsModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {errorMsg && (
              <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-800">
                {errorMsg}
              </div>
            )}

            <form onSubmit={handleCreateAssignment} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Assignment Title *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Distributed Cache & Fibonacci Matrix Solver"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="w-full p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-brand-500"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Course Name *</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. Software Engineering & Architecture"
                    value={courseName}
                    onChange={(e) => setCourseName(e.target.value)}
                    className="w-full p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-brand-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Course Code (Optional)</label>
                  <input
                    type="text"
                    placeholder="e.g. CS302"
                    value={courseCode}
                    onChange={(e) => setCourseCode(e.target.value)}
                    className="w-full p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-brand-500 font-mono"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Assignment Instructions / Brief Requirements *
                </label>
                <textarea
                  required
                  rows={6}
                  placeholder="Paste your assignment prompt, specification, deliverables required, test constraints, and grading criteria here..."
                  value={descriptionText}
                  onChange={(e) => setDescriptionText(e.target.value)}
                  className="w-full p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-brand-500 font-sans"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Submission Deadline (Optional)</label>
                <input
                  type="datetime-local"
                  value={deadline}
                  onChange={(e) => setDeadline(e.target.value)}
                  className="w-full p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-brand-500"
                />
              </div>

              <div className="pt-3 border-t border-slate-100 flex items-center justify-end space-x-3">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="px-4 py-2 border border-slate-200 text-slate-600 rounded-xl text-xs font-semibold hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-5 py-2 bg-brand-600 hover:bg-brand-700 text-white rounded-xl text-xs font-semibold shadow-sm transition flex items-center space-x-1.5"
                >
                  {submitting && <RefreshCw className="w-3.5 h-3.5 animate-spin" />}
                  <span>{submitting ? 'Creating...' : 'Create & Open Assignment'}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
