// Phase 4 AI provider catalogue shared by the product server and Settings UI.
// This file contains NO credentials: keys are read only from server environment
// variables or the tab's memory header. URLs, models and limits are configurable;
// provider availability/pricing must be checked against each provider's docs.

export const PROVIDER_PROTOCOLS = ['openai', 'gemini', 'anthropic'];

export const KEYED_PROVIDERS = {
  openai: {
    id: 'openai', name: 'OpenAI', protocol: 'openai',
    baseUrl: 'https://api.openai.com/v1', keyEnv: 'OPENAI_API_KEY', fallbackKeyEnv: 'AI_API_KEY',
    defaultModel: 'gpt-4o-mini',
    docsUrl: 'https://platform.openai.com/docs/api-reference/chat', pricingUrl: 'https://openai.com/api/pricing/',
    dataPolicyUrl: 'https://openai.com/policies/api-data-usage-policies',
    note: 'OpenAI-compatible Chat Completions with JSON object mode. Paid account/key; usage and model availability depend on the account.',
  },
  gemini: {
    id: 'gemini', name: 'Google Gemini', protocol: 'gemini',
    baseUrl: 'https://generativelanguage.googleapis.com/v1beta', keyEnv: 'GEMINI_API_KEY',
    defaultModel: 'gemini-2.0-flash',
    docsUrl: 'https://ai.google.dev/gemini-api/docs/text-generation', pricingUrl: 'https://ai.google.dev/pricing',
    dataPolicyUrl: 'https://ai.google.dev/terms',
    note: 'Gemini generateContent with responseMimeType application/json and the key sent in the x-goog-api-key header. Free/paid limits depend on the Google AI account and region.',
  },
  anthropic: {
    id: 'anthropic', name: 'Anthropic', protocol: 'anthropic',
    baseUrl: 'https://api.anthropic.com/v1', keyEnv: 'ANTHROPIC_API_KEY',
    defaultModel: 'claude-3-5-haiku-latest',
    docsUrl: 'https://docs.anthropic.com/en/api/messages', pricingUrl: 'https://www.anthropic.com/pricing',
    dataPolicyUrl: 'https://www.anthropic.com/legal/privacy',
    note: 'Messages API with the key sent in x-api-key and anthropic-version 2023-06-01. JSON is requested in the prompt; paid account/limits depend on Anthropic.',
  },
  groq: {
    id: 'groq', name: 'Groq', protocol: 'openai',
    baseUrl: 'https://api.groq.com/openai/v1', keyEnv: 'GROQ_API_KEY',
    defaultModel: 'llama-3.3-70b-versatile',
    docsUrl: 'https://console.groq.com/docs/api', pricingUrl: 'https://groq.com/pricing',
    dataPolicyUrl: 'https://groq.com/privacy-policy',
    note: 'OpenAI-compatible Chat Completions. Free/paid rate limits depend on the Groq account; JSON object mode depends on the selected model.',
  },
  openrouter: {
    id: 'openrouter', name: 'OpenRouter', protocol: 'openai',
    baseUrl: 'https://openrouter.ai/api/v1', keyEnv: 'OPENROUTER_API_KEY',
    defaultModel: 'openai/gpt-4o-mini',
    docsUrl: 'https://openrouter.ai/docs/api-reference/overview', pricingUrl: 'https://openrouter.ai/models',
    dataPolicyUrl: 'https://openrouter.ai/privacy',
    note: 'OpenAI-compatible routing across model publishers. Model IDs/prices/availability and privacy terms depend on the chosen provider; keys are account-specific.',
  },
  custom: {
    id: 'custom', name: 'Custom OpenAI-compatible', protocol: 'openai',
    baseUrl: null, keyEnv: 'AI_API_KEY', defaultModel: '',
    docsUrl: null, pricingUrl: null, dataPolicyUrl: null,
    note: 'HTTPS OpenAI-compatible base URL. The server must allow its host with ALLOW_CUSTOM_AI_BASE=1 or AI_ALLOWED_HOSTS; the key is read from the header or AI_API_KEY.',
  },
};

export const KEYED_PROVIDER_IDS = ['openai', 'gemini', 'anthropic', 'groq', 'openrouter', 'custom'];

export const KEYED_PROVIDER_OPTIONS = KEYED_PROVIDER_IDS.map((id) => {
  const p = KEYED_PROVIDERS[id];
  return { id, name: p.name, protocol: p.protocol, defaultModel: p.defaultModel, keyEnv: p.keyEnv, docsUrl: p.docsUrl };
});

export function providerById(id) {
  const key = String(id || '').trim().toLowerCase();
  return KEYED_PROVIDERS[key] || null;
}

export function providerPriority(env = process.env) {
  const raw = String(env.AI_PROVIDER_PRIORITY || '').split(',').map((s) => s.trim().toLowerCase()).filter(Boolean);
  const list = raw.length ? raw : ['openai', 'gemini', 'anthropic', 'groq', 'openrouter'];
  return [...new Set(list.filter((id) => id !== 'custom' && KEYED_PROVIDERS[id]))];
}

export function providerKeyFor(provider, env = process.env, headerKey = '') {
  if (!provider) return '';
  if (headerKey) return String(headerKey).trim();
  const fromEnv = provider.keyEnv ? env[provider.keyEnv] : '';
  if (fromEnv) return String(fromEnv).trim();
  if (provider.fallbackKeyEnv && env[provider.fallbackKeyEnv]) return String(env[provider.fallbackKeyEnv]).trim();
  return '';
}

export function providerModelFor(provider, env = process.env, headerModel = '') {
  const envModel = provider.id === 'openai' ? env.AI_MODEL : env[provider.id.toUpperCase() + '_MODEL'];
  return String(headerModel || envModel || (provider.defaultModel || '')).trim();
}

export function providerConfigured(provider, env = process.env) {
  if (!provider) return false;
  if (provider.id === 'openai' && env.AI_BASE_URL && env.AI_API_KEY) return true;
  return Boolean(providerKeyFor(provider, env));
}

export function providerRegistry(env = process.env) {
  return KEYED_PROVIDER_IDS.map((id) => {
    const p = KEYED_PROVIDERS[id];
    return {
      id: p.id, name: p.name, protocol: p.protocol,
      baseUrl: p.baseUrl || (p.id === 'openai' ? (env.AI_BASE_URL || p.baseUrl) : null),
      host: (() => { try { return new URL(p.baseUrl || env.AI_BASE_URL || p.baseUrl || 'https://invalid').hostname; } catch (err) { return null; } })(),
      defaultModel: p.defaultModel,
      keyEnv: p.keyEnv,
      configured: providerConfigured(p, env),
      keyless: false,
      docsUrl: p.docsUrl, pricingUrl: p.pricingUrl, dataPolicyUrl: p.dataPolicyUrl,
      note: p.note,
    };
  });
}
