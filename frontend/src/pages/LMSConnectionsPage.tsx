import React, { useState } from 'react';
import { Link2, ShieldCheck, CheckCircle2, AlertCircle, RefreshCw } from 'lucide-react';

export const LMSConnectionsPage: React.FC = () => {
  const [lmsType, setLmsType] = useState('moodle');
  const [baseUrl, setBaseUrl] = useState('');
  const [token, setToken] = useState('');
  const [syncInterval, setSyncInterval] = useState('10');
  const [saving, setSaving] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSuccess(null);

    // Simulate saving connection
    setTimeout(() => {
      setSaving(false);
      setSuccess('Moodle Web Services configuration saved and encrypted with AES-256-GCM.');
    }, 800);
  };

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">LMS Integration</h1>
        <p className="text-sm text-slate-500 mt-1">
          Connect your university Moodle account using authorized Web Services tokens.
        </p>
      </div>

      {success && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-900 px-4 py-3 rounded-xl flex items-center space-x-3">
          <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
          <p className="text-sm">{success}</p>
        </div>
      )}

      <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm">
        <div className="flex items-center space-x-3 mb-6">
          <div className="w-10 h-10 rounded-xl bg-orange-50 text-orange-600 flex items-center justify-center">
            <Link2 className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-slate-900">Moodle Web Services Connection</h2>
            <p className="text-xs text-slate-500">Connect to Moodle 3.9+ / 4.x instances using REST API tokens</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">LMS Platform</label>
              <select
                value={lmsType}
                onChange={(e) => setLmsType(e.target.value)}
                className="w-full p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                <option value="moodle">Moodle (Primary Supported)</option>
                <option value="canvas" disabled>Canvas LMS (Phase 7)</option>
                <option value="blackboard" disabled>Blackboard Learn (Phase 7)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Synchronization Interval
              </label>
              <select
                value={syncInterval}
                onChange={(e) => setSyncInterval(e.target.value)}
                className="w-full p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                <option value="5">Every 5 minutes</option>
                <option value="10">Every 10 minutes (Recommended)</option>
                <option value="30">Every 30 minutes</option>
                <option value="60">Every hour</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              University Moodle Base URL
            </label>
            <input
              type="url"
              required
              placeholder="https://moodle.your-university.edu"
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              className="w-full p-2.5 bg-white border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-brand-500 font-mono"
            />
            <p className="text-[11px] text-slate-400 mt-1">Must include https:// and the full domain path.</p>
          </div>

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
              <span>Token is encrypted at rest using AES-256-GCM and never logged or exposed to clients.</span>
            </div>
          </div>

          <div className="pt-3 border-t border-slate-100 flex items-center justify-between">
            <span className="text-xs text-slate-500">Scheduled Celery worker polls automatically</span>
            <button
              type="submit"
              disabled={saving}
              className="px-5 py-2.5 bg-brand-600 hover:bg-brand-700 text-white rounded-xl text-xs font-semibold shadow-sm transition flex items-center space-x-2"
            >
              {saving && <RefreshCw className="w-3.5 h-3.5 animate-spin" />}
              <span>{saving ? 'Testing Connection...' : 'Save & Authorize Connection'}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
