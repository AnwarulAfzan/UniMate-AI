import React, { useEffect, useState } from 'react';
import { aiService, AIProviderConfig, AIUsageMetrics, AITestResponse } from '../services/aiService';
import {
  Cpu,
  ShieldCheck,
  Zap,
  DollarSign,
  Clock,
  CheckCircle2,
  AlertCircle,
  Plus,
  Trash2,
  Star,
  Play,
  RefreshCw,
} from 'lucide-react';

export const SettingsPage: React.FC = () => {
  const [providers, setProviders] = useState<AIProviderConfig[]>([]);
  const [metrics, setMetrics] = useState<AIUsageMetrics | null>(null);
  const [loading, setLoading] = useState(true);

  // Form State
  const [providerName, setProviderName] = useState('openai');
  const [modelName, setModelName] = useState('gpt-4o-mini');
  const [apiKey, setApiKey] = useState('');
  const [apiBaseUrl, setApiBaseUrl] = useState('');
  const [maxTokens, setMaxTokens] = useState('4096');
  const [temperature, setTemperature] = useState('0.20');
  const [inputCost, setInputCost] = useState('0.000150');
  const [outputCost, setOutputCost] = useState('0.000600');
  const [isDefault, setIsDefault] = useState(false);
  const [saving, setSaving] = useState(false);

  // Test State
  const [testingId, setTestingId] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<AITestResponse | null>(null);
  const [statusMessage, setStatusMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const loadData = async () => {
    setLoading(true);
    try {
      const [provs, mets] = await Promise.all([
        aiService.getProviders(),
        aiService.getUsageMetrics(),
      ]);
      setProviders(provs);
      setMetrics(mets);
    } catch (err: any) {
      console.error('Failed to load AI configuration', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleProviderPreset = (type: string) => {
    setProviderName(type);
    if (type === 'openai') {
      setModelName('gpt-4o-mini');
      setApiBaseUrl('https://api.openai.com/v1');
      setInputCost('0.000150');
      setOutputCost('0.000600');
    } else if (type === 'anthropic') {
      setModelName('claude-3-5-sonnet-20241022');
      setApiBaseUrl('https://api.anthropic.com/v1');
      setInputCost('0.003000');
      setOutputCost('0.015000');
    } else if (type === 'gemini') {
      setModelName('gemini-3.1-flash-lite');
      setApiBaseUrl('https://generativelanguage.googleapis.com/v1beta');
      setInputCost('0.000075');
      setOutputCost('0.000300');
    } else if (type === 'ollama') {
      setModelName('llama3.2:latest');
      setApiBaseUrl('http://localhost:11434');
      setInputCost('0.000000');
      setOutputCost('0.000000');
    } else if (type === 'mock') {
      setModelName('mock-deterministic-v1');
      setApiBaseUrl('');
      setInputCost('0.000000');
      setOutputCost('0.000000');
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setStatusMessage(null);
    try {
      await aiService.createProvider({
        provider_name: providerName.toLowerCase().trim(),
        model_name: modelName.trim(),
        api_key: apiKey ? apiKey.trim() : undefined,
        api_base_url: apiBaseUrl ? apiBaseUrl.trim() : undefined,
        max_tokens: parseInt(maxTokens, 10) || 4096,
        temperature: parseFloat(temperature) || 0.2,
        cost_per_1k_input_tokens: parseFloat(inputCost) || 0.0,
        cost_per_1k_output_tokens: parseFloat(outputCost) || 0.0,
        is_default: isDefault,
      });

      setStatusMessage({ type: 'success', text: `AI Model "${modelName}" registered and encrypted successfully.` });
      setApiKey('');
      await loadData();
    } catch (err: any) {
      let errorMessage = 'Failed to register AI model configuration.';
      const detail = err?.response?.data?.detail;
      if (typeof detail === 'string') {
        errorMessage = detail;
      } else if (Array.isArray(detail)) {
        errorMessage = detail.map((d: any) => d.msg || JSON.stringify(d)).join('; ');
      } else if (err?.message) {
        errorMessage = err.message;
      }
      setStatusMessage({
        type: 'error',
        text: errorMessage,
      });
    } finally {
      setSaving(false);
    }
  };

  const handleSetDefault = async (configId: string) => {
    try {
      await aiService.setDefaultProvider(configId);
      setStatusMessage({ type: 'success', text: 'Default AI provider updated successfully.' });
      await loadData();
    } catch (err: any) {
      alert(err?.response?.data?.detail || 'Failed to set default provider.');
    }
  };

  const handleDelete = async (configId: string) => {
    if (!window.confirm('Delete this AI provider configuration?')) return;
    try {
      await aiService.deleteProvider(configId);
      setStatusMessage({ type: 'success', text: 'AI provider removed successfully.' });
      await loadData();
    } catch (err: any) {
      alert(err?.response?.data?.detail || 'Failed to delete provider.');
    }
  };

  const handleTest = async (configId: string) => {
    setTestingId(configId);
    setTestResult(null);
    try {
      const res = await aiService.testProvider(configId);
      setTestResult(res);
    } catch (err: any) {
      alert(err?.response?.data?.detail || 'Provider probe failed.');
    } finally {
      setTestingId(null);
    }
  };

  return (
    <div className="space-y-8 max-w-5xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">AI Provider Abstraction</h1>
        <p className="text-sm text-slate-500 mt-1">
          Decoupled AI service layer supporting multiple model providers, task-based routing, and real-time token tracking.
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

      {/* AI Token & Cost Usage Metrics Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Total Model Runs</span>
            <div className="w-8 h-8 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center">
              <Zap className="w-4 h-4" />
            </div>
          </div>
          <p className="text-3xl font-bold text-slate-900 mt-3">{metrics?.total_runs ?? 0}</p>
          <p className="text-xs text-slate-500 mt-1">Across all autonomous agents</p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Total Tokens</span>
            <div className="w-8 h-8 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center">
              <Cpu className="w-4 h-4" />
            </div>
          </div>
          <p className="text-3xl font-bold text-purple-600 mt-3">{metrics?.total_tokens.toLocaleString() ?? 0}</p>
          <p className="text-xs text-slate-500 mt-1">Prompt: {metrics?.total_prompt_tokens ?? 0} • Output: {metrics?.total_completion_tokens ?? 0}</p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Cumulative Cost</span>
            <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <DollarSign className="w-4 h-4" />
            </div>
          </div>
          <p className="text-3xl font-bold text-emerald-600 mt-3">${metrics?.total_cost_usd.toFixed(4) ?? '0.0000'}</p>
          <p className="text-xs text-slate-500 mt-1">Budget tracking enforced</p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Avg Latency</span>
            <div className="w-8 h-8 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center">
              <Clock className="w-4 h-4" />
            </div>
          </div>
          <p className="text-3xl font-bold text-slate-900 mt-3">{metrics?.avg_latency_ms ?? 0} ms</p>
          <p className="text-xs text-slate-500 mt-1">Real-time model response time</p>
        </div>
      </div>

      {/* Live Probe Test Result Box */}
      {testResult && (
        <div className="bg-slate-900 text-white rounded-2xl p-6 shadow-md border border-slate-800 space-y-3">
          <div className="flex items-center justify-between border-b border-slate-800 pb-2">
            <div className="flex items-center space-x-2">
              <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse"></span>
              <span className="text-xs font-bold uppercase tracking-wider text-emerald-400">Model Probe Success</span>
            </div>
            <div className="text-xs text-slate-400">
              {testResult.model_name} • {testResult.latency_ms}ms • {testResult.tokens_used} tokens • ${testResult.estimated_cost_usd.toFixed(6)}
            </div>
          </div>
          <p className="text-sm font-mono text-slate-200 leading-relaxed bg-slate-950 p-4 rounded-xl border border-slate-800">
            {testResult.content}
          </p>
        </div>
      )}

      {/* Configured Models Table */}
      <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900 flex items-center">
              <Cpu className="w-4 h-4 mr-2 text-brand-600" />
              Configured AI Providers ({providers.length})
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">Zero hardcoding: switch models without modifying assignment workflows.</p>
          </div>
          <span className="text-xs text-slate-400">Fallback Cascade Enabled</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-100 text-slate-400 uppercase tracking-wider">
                <th className="py-2.5 px-3">Provider</th>
                <th className="py-2.5 px-3">Model</th>
                <th className="py-2.5 px-3">Status</th>
                <th className="py-2.5 px-3">Token Rates ($/1K)</th>
                <th className="py-2.5 px-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {providers.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50/70 transition">
                  <td className="py-3 px-3 font-semibold text-brand-700 uppercase">{p.provider_name}</td>
                  <td className="py-3 px-3 font-medium text-slate-900 flex items-center space-x-2">
                    <span>{p.model_name}</span>
                    {p.is_default && (
                      <span className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-bold bg-brand-100 text-brand-800">
                        Default
                      </span>
                    )}
                  </td>
                  <td className="py-3 px-3">
                    <span className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-medium bg-emerald-50 text-emerald-700">
                      Active
                    </span>
                  </td>
                  <td className="py-3 px-3 text-slate-500 font-mono text-[11px]">
                    In: ${p.cost_per_1k_input_tokens} | Out: ${p.cost_per_1k_output_tokens}
                  </td>
                  <td className="py-3 px-3 text-right space-x-2">
                    {!p.is_default && (
                      <button
                        onClick={() => handleSetDefault(p.id)}
                        className="px-2.5 py-1 text-[11px] font-medium text-brand-700 bg-brand-50 hover:bg-brand-100 rounded-lg transition"
                      >
                        Set Default
                      </button>
                    )}
                    <button
                      onClick={() => handleTest(p.id)}
                      disabled={testingId === p.id}
                      className="px-2.5 py-1 text-[11px] font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition inline-flex items-center"
                    >
                      <Play className={`w-3 h-3 mr-1 ${testingId === p.id ? 'animate-spin' : ''}`} />
                      {testingId === p.id ? 'Testing...' : 'Probe'}
                    </button>
                    <button
                      onClick={() => handleDelete(p.id)}
                      className="p-1 text-slate-400 hover:text-rose-600 rounded-lg hover:bg-rose-50 transition"
                      title="Delete Provider"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add New Provider Configuration Form */}
      <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm space-y-6">
        <div className="flex items-center space-x-3 border-b border-slate-100 pb-4">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-brand-600 to-indigo-500 text-white flex items-center justify-center">
            <Plus className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-slate-900">Add AI Provider Configuration</h2>
            <p className="text-xs text-slate-500">Add cloud or local AI models. Keys are encrypted with AES-256-GCM.</p>
          </div>
        </div>

        {/* Presets */}
        <div className="flex flex-wrap gap-2">
          {['openai', 'anthropic', 'gemini', 'ollama', 'mock'].map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => handleProviderPreset(t)}
              className={`px-3 py-1.5 rounded-xl text-xs font-semibold capitalize transition ${
                providerName === t ? 'bg-slate-900 text-white shadow-sm' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              {t}
            </button>
          ))}
        </div>

        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Model Name</label>
              <input
                type="text"
                required
                value={modelName}
                onChange={(e) => setModelName(e.target.value)}
                className="w-full p-2.5 bg-white border border-slate-200 rounded-xl text-xs focus:ring-2 focus:ring-brand-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">API Base URL</label>
              <input
                type="text"
                value={apiBaseUrl}
                onChange={(e) => setApiBaseUrl(e.target.value)}
                className="w-full p-2.5 bg-white border border-slate-200 rounded-xl text-xs focus:ring-2 focus:ring-brand-500 font-mono"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">API Key</label>
            <input
              type="password"
              placeholder={providerName === 'ollama' || providerName === 'mock' ? 'Not required' : 'sk-...'}
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              className="w-full p-2.5 bg-white border border-slate-200 rounded-xl text-xs focus:ring-2 focus:ring-brand-500 font-mono"
            />
            <p className="text-[11px] text-slate-400 mt-1 flex items-center">
              <ShieldCheck className="w-3.5 h-3.5 mr-1 text-emerald-600" />
              Encrypted at rest using AES-256-GCM. Never exposed in API responses or logs.
            </p>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Max Tokens</label>
              <input
                type="number"
                value={maxTokens}
                onChange={(e) => setMaxTokens(e.target.value)}
                className="w-full p-2 bg-white border border-slate-200 rounded-xl text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Temperature</label>
              <input
                type="number"
                step="0.05"
                min="0"
                max="1"
                value={temperature}
                onChange={(e) => setTemperature(e.target.value)}
                className="w-full p-2 bg-white border border-slate-200 rounded-xl text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Input $/1K Tok</label>
              <input
                type="number"
                step="0.00001"
                value={inputCost}
                onChange={(e) => setInputCost(e.target.value)}
                className="w-full p-2 bg-white border border-slate-200 rounded-xl text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Output $/1K Tok</label>
              <input
                type="number"
                step="0.00001"
                value={outputCost}
                onChange={(e) => setOutputCost(e.target.value)}
                className="w-full p-2 bg-white border border-slate-200 rounded-xl text-xs"
              />
            </div>
          </div>

          <div className="flex items-center space-x-2 pt-2">
            <input
              type="checkbox"
              id="isDefault"
              checked={isDefault}
              onChange={(e) => setIsDefault(e.target.checked)}
              className="rounded text-brand-600 focus:ring-brand-500"
            />
            <label htmlFor="isDefault" className="text-xs text-slate-700 font-medium">
              Set as primary default model for autonomous assignment workflows
            </label>
          </div>

          <div className="pt-3 border-t border-slate-100 flex justify-end">
            <button
              type="submit"
              disabled={saving}
              className="px-5 py-2.5 bg-brand-600 hover:bg-brand-700 text-white rounded-xl text-xs font-semibold shadow-sm transition"
            >
              {saving ? 'Encrypting & Saving...' : 'Save AI Configuration'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
