import api from './api';

export interface AIProviderConfig {
  id: string;
  provider_name: string;
  model_name: string;
  is_active: boolean;
  is_default: boolean;
  api_base_url?: string;
  max_tokens: number;
  temperature: number;
  cost_per_1k_input_tokens: number;
  cost_per_1k_output_tokens: number;
  has_api_key: boolean;
  created_at: string;
  updated_at: string;
}

export interface AIUsageMetrics {
  total_runs: number;
  total_prompt_tokens: number;
  total_completion_tokens: number;
  total_tokens: number;
  total_cost_usd: number;
  avg_latency_ms: number;
}

export interface AITestResponse {
  success: boolean;
  content: string;
  model_name: string;
  provider_name: string;
  latency_ms: number;
  tokens_used: number;
  estimated_cost_usd: number;
}

export const aiService = {
  async getProviders(): Promise<AIProviderConfig[]> {
    const res = await api.get<AIProviderConfig[]>('/ai/providers');
    return res.data;
  },

  async createProvider(data: {
    provider_name: string;
    model_name: string;
    api_key?: string;
    api_base_url?: string;
    max_tokens?: number;
    temperature?: number;
    cost_per_1k_input_tokens?: number;
    cost_per_1k_output_tokens?: number;
    is_default?: boolean;
  }): Promise<AIProviderConfig> {
    const res = await api.post<AIProviderConfig>('/ai/providers', data);
    return res.data;
  },

  async setDefaultProvider(configId: string): Promise<AIProviderConfig> {
    const res = await api.patch<AIProviderConfig>(`/ai/providers/${configId}/set-default`);
    return res.data;
  },

  async deleteProvider(configId: string): Promise<void> {
    await api.delete(`/ai/providers/${configId}`);
  },

  async testProvider(configId: string, prompt?: string): Promise<AITestResponse> {
    const res = await api.post<AITestResponse>(`/ai/providers/${configId}/test`, {
      prompt: prompt || 'Explain Newton second law in one sentence.',
      temperature: 0.2,
    });
    return res.data;
  },

  async getUsageMetrics(): Promise<AIUsageMetrics> {
    const res = await api.get<AIUsageMetrics>('/ai/usage');
    return res.data;
  },

  async getAssignmentUsage(assignmentId: string): Promise<any> {
    const res = await api.get(`/ai/usage/assignment/${assignmentId}`);
    return res.data;
  },
};
