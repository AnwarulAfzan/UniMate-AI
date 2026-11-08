import React, { useEffect, useState } from 'react';
import { lmsService, Course, SyncResponse } from '../services/lmsService';
import { LMSConnection } from '../types';
import {
  Link2,
  ShieldCheck,
  CheckCircle2,
  AlertCircle,
  RefreshCw,
  Trash2,
  BookOpen,
  Calendar,
  Layers,
  Sparkles,
} from 'lucide-react';

export const LMSConnectionsPage: React.FC = () => {
  const [connections, setConnections] = useState<LMSConnection[]>([]);
  const [courses, setCourses] = useState<Course[]>([]);
  const [loading, setLoading] = useState(true);

  // Form State
  const [authMode, setAuthMode] = useState<'token' | 'credentials'>('credentials');
  const [lmsType, setLmsType] = useState('moodle');
  const [baseUrl, setBaseUrl] = useState('');
  const [token, setToken] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [syncInterval, setSyncInterval] = useState('10');
  const [saving, setSaving] = useState(false);
  const [syncingId, setSyncingId] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const loadData = async () => {
    setLoading(true);
    try {
      const [conns, crs] = await Promise.all([
        lmsService.getConnections(),
        lmsService.getCourses(),
      ]);
      setConnections(conns);
      setCourses(crs);
    } catch (err: any) {
      console.error('Failed to load LMS data', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleConnect = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setStatusMessage(null);

    try {
      const payload: any = {
        lms_type: lmsType,
        base_url: baseUrl,
        sync_interval_minutes: parseInt(syncInterval, 10),
      };

      if (authMode === 'token') {
        payload.token = token;
      } else {
        payload.username = username;
        payload.password = password;
      }

      const newConn = await lmsService.connectLMS(payload);

      setStatusMessage({
        type: 'success',
        text: `Moodle connection established! Enrolled courses and assignments have been synchronized.`,
      });
      setBaseUrl('');
      setToken('');
      setUsername('');
      setPassword('');
      await loadData();
    } catch (err: any) {
      setStatusMessage({
        type: 'error',
        text: err?.response?.data?.detail || 'Failed to connect to Moodle. Please check your URL and WSToken.',
      });
    } finally {
      setSaving(false);
    }
  };

  const handleSyncNow = async (connectionId: string) => {
    setSyncingId(connectionId);
    setStatusMessage(null);
    try {
      const res: SyncResponse = await lmsService.syncConnection(connectionId);
      setStatusMessage({
        type: 'success',
        text: `Sync completed: ${res.summary.assignments_detected} new assignments detected, ${res.summary.files_downloaded} files downloaded.`,
      });
      await loadData();
    } catch (err: any) {
      setStatusMessage({
        type: 'error',
        text: err?.response?.data?.detail || 'Manual synchronization failed.',
      });
    } finally {
      setSyncingId(null);
    }
  };

  const handleDelete = async (connectionId: string) => {
    if (!window.confirm('Are you sure you want to disconnect this LMS account? Cached assignments will be removed.')) {
      return;
    }
    try {
      await lmsService.deleteConnection(connectionId);
      setStatusMessage({ type: 'success', text: 'LMS connection removed.' });
      await loadData();
    } catch (err: any) {
      setStatusMessage({
        type: 'error',
        text: err?.response?.data?.detail || 'Failed to remove connection.',
      });
    }
  };

  const handleToggleCourse = async (courseId: string, currentStatus: boolean) => {
    try {
      const updated = await lmsService.toggleCourseMonitoring(courseId, !currentStatus);
      setCourses((prev) =>
        prev.map((c) => (c.id === courseId ? { ...c, is_monitored: updated.is_monitored } : c))
      );
    } catch (err: any) {
      alert('Failed to update course monitoring status.');
    }
  };

  return (
    <div className="space-y-8 max-w-5xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Moodle LMS Integration</h1>
        <p className="text-sm text-slate-500 mt-1">
          Connect your university Moodle account using authorized Web Services tokens for autonomous coursework detection.
        </p>
      </div>

      {statusMessage && (
        <div
          className={`p-4 rounded-xl flex items-center space-x-3 text-sm ${
            statusMessage.type === 'success'
              ? 'bg-emerald-50 border border-emerald-200 text-emerald-900'
              : 'bg-rose-50 border border-rose-200 text-rose-900'
          }`}
        >
          {statusMessage.type === 'success' ? (
            <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
          ) : (
            <AlertCircle className="w-5 h-5 text-rose-600 shrink-0" />
          )}
          <span>{statusMessage.text}</span>
        </div>
      )}

      {/* Active Connections List */}
      {connections.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 className="text-base font-semibold text-slate-900 flex items-center">
              <Layers className="w-4 h-4 mr-2 text-brand-600" />
              Connected LMS Accounts ({connections.length})
            </h2>
            <span className="text-xs text-slate-400">AES-256-GCM Encrypted Tokens</span>
          </div>

          <div className="divide-y divide-slate-100">
            {connections.map((conn) => (
              <div key={conn.id} className="py-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center space-x-2">
                    <span className="text-xs font-bold uppercase tracking-wider text-orange-600 bg-orange-50 px-2 py-0.5 rounded">
                      {conn.lms_type}
                    </span>
                    <h3 className="text-sm font-semibold text-slate-900 font-mono">{conn.base_url}</h3>
                  </div>
                  <p className="text-xs text-slate-500">
                    Sync Frequency: Every {conn.sync_interval_minutes} minutes • Last synchronized:{' '}
                    {conn.last_synced_at ? new Date(conn.last_synced_at).toLocaleString() : 'Never'}
                  </p>
                </div>

                <div className="flex items-center space-x-3">
                  <button
                    onClick={() => handleSyncNow(conn.id)}
                    disabled={syncingId === conn.id}
                    className="inline-flex items-center px-3 py-1.5 bg-brand-50 hover:bg-brand-100 text-brand-700 text-xs font-semibold rounded-lg transition"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 mr-1.5 ${syncingId === conn.id ? 'animate-spin' : ''}`} />
                    {syncingId === conn.id ? 'Syncing...' : 'Sync Now'}
                  </button>
                  <button
                    onClick={() => handleDelete(conn.id)}
                    className="p-1.5 text-slate-400 hover:text-rose-600 rounded-lg hover:bg-rose-50 transition"
                    title="Disconnect LMS"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Monitored Courses Table */}
      {courses.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-base font-semibold text-slate-900 flex items-center">
                <BookOpen className="w-4 h-4 mr-2 text-brand-600" />
                Enrolled Courses & Monitoring
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">Toggle automated assignment detection per enrolled course.</p>
            </div>
            <span className="text-xs font-medium text-slate-600 bg-slate-100 px-2.5 py-1 rounded-full">
              {courses.filter((c) => c.is_monitored).length} of {courses.length} Monitored
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-100 text-slate-400 uppercase tracking-wider">
                  <th className="py-2.5 px-3">Course Code</th>
                  <th className="py-2.5 px-3">Course Name</th>
                  <th className="py-2.5 px-3 text-right">Autonomous Monitoring</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {courses.map((course) => (
                  <tr key={course.id} className="hover:bg-slate-50/70 transition">
                    <td className="py-3 px-3 font-semibold text-brand-700">{course.course_code || 'CODE'}</td>
                    <td className="py-3 px-3 font-medium text-slate-900">{course.course_name}</td>
                    <td className="py-3 px-3 text-right">
                      <button
                        onClick={() => handleToggleCourse(course.id, course.is_monitored)}
                        className={`px-3 py-1 rounded-full font-semibold transition ${
                          course.is_monitored
                            ? 'bg-emerald-100 text-emerald-800 hover:bg-emerald-200'
                            : 'bg-slate-100 text-slate-500 hover:bg-slate-200'
                        }`}
                      >
                        {course.is_monitored ? 'Active' : 'Disabled'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Connect New Account Form */}
      <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-orange-500 to-amber-500 text-white flex items-center justify-center shadow-md shadow-orange-500/20">
              <Link2 className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                {connections.length > 0 ? 'Add Another Moodle Connection' : 'Connect Your Moodle Account'}
              </h2>
              <p className="text-xs text-slate-500">Authorized REST Web Services integration with zero password storage</p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => {
              setBaseUrl('https://moodle.university.edu');
              setToken('demo-moodle-token');
            }}
            className="inline-flex items-center px-3.5 py-1.5 rounded-xl text-xs font-semibold bg-amber-50 text-amber-800 border border-amber-200 hover:bg-amber-100 transition shadow-sm"
          >
            <Sparkles className="w-3.5 h-3.5 mr-1.5 text-amber-600" />
            Fill Demo / Mock Moodle
          </button>
        </div>

        <div className="mb-6 p-4 bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-600 space-y-1.5">
          <p className="font-semibold text-slate-800">Don't have a Moodle Web Services token?</p>
          <ul className="list-disc list-inside space-y-1 text-slate-600">
            <li><strong>For Testing:</strong> Click the <strong>"Fill Demo / Mock Moodle"</strong> button above to test the full coursework pipeline with sample university courses.</li>
            <li><strong>For Real Moodle:</strong> Log into your university Moodle &rarr; click your profile icon &rarr; <strong>Preferences</strong> &rarr; <strong>Security keys</strong> (under User account) &rarr; copy your 32-character web service token.</li>
          </ul>
        </div>

        <form onSubmit={handleConnect} className="space-y-5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">LMS Platform</label>
              <select
                value={lmsType}
                onChange={(e) => setLmsType(e.target.value)}
                className="w-full p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                <option value="moodle">Moodle Web Services (Supported)</option>
                <option value="canvas" disabled>Canvas LMS (Planned Phase 7)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Background Sync Interval</label>
              <select
                value={syncInterval}
                onChange={(e) => setSyncInterval(e.target.value)}
                className="w-full p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                <option value="5">Every 5 minutes</option>
                <option value="10">Every 10 minutes (Recommended)</option>
                <option value="30">Every 30 minutes</option>
                <option value="60">Every 1 hour</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">University Moodle Base URL</label>
            <input
              type="url"
              required
              placeholder="https://moodle.your-university.edu"
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              className="w-full p-2.5 bg-white border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-brand-500 font-mono"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-2">Authentication Method</label>
            <div className="flex space-x-2 p-1 bg-slate-100 rounded-xl mb-4 max-w-md">
              <button
                type="button"
                onClick={() => setAuthMode('credentials')}
                className={`flex-1 py-1.5 px-3 rounded-lg text-xs font-semibold transition ${
                  authMode === 'credentials'
                    ? 'bg-white text-slate-900 shadow-sm'
                    : 'text-slate-500 hover:text-slate-800'
                }`}
              >
                Username & Password (No Token Needed)
              </button>
              <button
                type="button"
                onClick={() => setAuthMode('token')}
                className={`flex-1 py-1.5 px-3 rounded-lg text-xs font-semibold transition ${
                  authMode === 'token'
                    ? 'bg-white text-slate-900 shadow-sm'
                    : 'text-slate-500 hover:text-slate-800'
                }`}
              >
                Web Services Token (WSToken)
              </button>
            </div>

            {authMode === 'credentials' ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Moodle Username / Student ID</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. s123456 or anwarul"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    className="w-full p-2.5 bg-white border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-brand-500 font-mono"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Moodle Password</label>
                  <input
                    type="password"
                    required
                    placeholder="Your Moodle account password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="w-full p-2.5 bg-white border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-brand-500 font-mono"
                  />
                </div>
                <div className="sm:col-span-2 flex items-center space-x-1.5 text-[11px] text-emerald-700">
                  <ShieldCheck className="w-3.5 h-3.5 shrink-0" />
                  <span>UniMate connects directly to Moodle's standard mobile login service (/login/token.php). Passwords are never stored.</span>
                </div>
              </div>
            ) : (
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Moodle Web Services Token (WSToken)
                </label>
                <input
                  type="password"
                  required
                  placeholder="e.g. 9b7a4c1f8e2d3c4b5a6f7e8d9c0b1a2f"
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                  className="w-full p-2.5 bg-white border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-brand-500 font-mono"
                />
                <div className="flex items-center space-x-1.5 text-[11px] text-emerald-700 mt-1.5">
                  <ShieldCheck className="w-3.5 h-3.5" />
                  <span>Token is encrypted with AES-256-GCM. Passwords are never requested or stored.</span>
                </div>
              </div>
            )}
          </div>

          <div className="pt-3 border-t border-slate-100 flex items-center justify-between">
            <span className="text-xs text-slate-400">Validates credentials with Moodle before saving</span>
            <button
              type="submit"
              disabled={saving}
              className="px-5 py-2.5 bg-brand-600 hover:bg-brand-700 text-white rounded-xl text-xs font-semibold shadow-sm transition flex items-center space-x-2"
            >
              {saving && <RefreshCw className="w-3.5 h-3.5 animate-spin" />}
              <span>{saving ? 'Testing & Syncing...' : 'Connect & Ingest Coursework'}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
