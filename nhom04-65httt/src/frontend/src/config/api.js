// Mọi đường dẫn API của backend cổng quản trị (src/backend/admin)
export const API_ENDPOINTS = {
  AUTH: {
    LOGIN: '/api/auth/login',
    LOGOUT: '/api/auth/logout',
    ME: '/api/auth/me',
  },
  OVERVIEW: '/api/overview',
  BI: {
    DASHBOARDS: '/api/bi/dashboards',
    GUEST_TOKEN: '/api/bi/guest-token',
  },
  AI: {
    EXTRACT: '/api/ai/extract',
    SCORE: '/api/ai/score',
  },
  JOBS: {
    LIST: '/api/jobs',
    RUN: (name) => `/api/jobs/${name}/runs`,
  },
  JOB_RUNS: {
    LIST: '/api/job-runs',
    DETAIL: (id) => `/api/job-runs/${id}`,
    CANCEL: (id) => `/api/job-runs/${id}/cancel`,
  },
  DATA: {
    CRAWL_RUNS: '/api/crawl-runs',
    QUALITY: '/api/quality',
  },
  PROTECTION: {
    DELETE_REQUESTS: '/api/data-protection/delete-requests',
    PURGE: '/api/data-protection/purge',
  },
  SCHEDULE: '/api/schedule',
}
