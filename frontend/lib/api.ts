import axios from 'axios';

const LOOPBACK_BASE_URL = 'http://127.0.0.1:8000';

const normalizeBaseURL = (value: string) => value.trim().replace(/\/+$/, '');

const parseList = (rawValue: string | undefined) => {
  const unique: string[] = [];
  for (const item of (rawValue || '').split(',')) {
    const normalized = normalizeBaseURL(item);
    if (normalized && !unique.includes(normalized)) {
      unique.push(normalized);
    }
  }
  return unique;
};

const isLoopbackHost = (hostname: string) => ['localhost', '127.0.0.1', '0.0.0.0', '::1'].includes(hostname);

const buildBrowserCandidates = () => {
  if (typeof window === 'undefined') {
    return [LOOPBACK_BASE_URL];
  }

  const candidates: string[] = [];
  const addCandidate = (value: string) => {
    const normalized = normalizeBaseURL(value);
    if (normalized && !candidates.includes(normalized)) {
      candidates.push(normalized);
    }
  };

  const { origin, protocol, hostname, port } = window.location;
  addCandidate(origin);

  for (const apiPort of parseList(process.env.NEXT_PUBLIC_API_DISCOVERY_PORTS || '8000,8001')) {
    if (apiPort !== port) {
      addCandidate(`${protocol}//${hostname}:${apiPort}`);
    }
  }

  if (isLoopbackHost(hostname)) {
    addCandidate('http://127.0.0.1:8000');
    addCandidate('http://localhost:8000');
    addCandidate('http://127.0.0.1:8001');
    addCandidate('http://localhost:8001');
  }

  return candidates.length ? candidates : [LOOPBACK_BASE_URL];
};

const envBase = normalizeBaseURL(process.env.NEXT_PUBLIC_API_BASE_URL || '');
const envCandidates = parseList(process.env.NEXT_PUBLIC_API_CANDIDATES);
const discoveryEnabled = process.env.NEXT_PUBLIC_API_DISCOVERY !== 'false';

const getBaseCandidates = () => {
  if (envBase) {
    return [envBase];
  }
  const candidates = [...envCandidates, ...buildBrowserCandidates()];
  return candidates.length ? candidates : [LOOPBACK_BASE_URL];
};

let resolvedBaseURL: string | null = envBase || null;
let discoveryPromise: Promise<string> | null = null;

const hasNovelsPath = (data: unknown) => {
  if (!data || typeof data !== 'object' || !('paths' in data)) return false;
  const paths = (data as { paths?: Record<string, unknown> }).paths;
  return Boolean(paths && '/novels' in paths);
};

const tryOpenApi = async (base: string): Promise<boolean> => {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 1200);
  try {
    const res = await fetch(`${base}/openapi.json`, { signal: controller.signal });
    if (!res.ok) return false;
    const data = await res.json();
    return hasNovelsPath(data);
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
};

const discoverBaseURL = async (): Promise<string> => {
  if (resolvedBaseURL) return resolvedBaseURL;
  if (discoveryPromise) return discoveryPromise;
  const baseCandidates = getBaseCandidates();
  discoveryPromise = (async () => {
    if (!discoveryEnabled) {
      resolvedBaseURL = baseCandidates[0];
      return resolvedBaseURL;
    }
    for (const base of baseCandidates) {
      const ok = await tryOpenApi(base);
      if (ok) {
        resolvedBaseURL = base;
        return base;
      }
    }
    resolvedBaseURL = baseCandidates[0];
    return resolvedBaseURL;
  })();
  const picked = await discoveryPromise;
  discoveryPromise = null;
  return picked;
};

const initialBaseURL = envBase || envCandidates[0] || (typeof window !== 'undefined' ? window.location.origin : LOOPBACK_BASE_URL);

const api = axios.create({
  baseURL: resolvedBaseURL || initialBaseURL,
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use(async (config) => {
  const baseURL = await discoverBaseURL();
  return {
    ...config,
    baseURL
  };
});

export default api;
