// backend/loadtest/workspace_bench.js
import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE_URL = 'http://localhost:8000/api/v1';
const WORKSPACE_SLUG = 'acme-corp';
const WORKSPACE_ID = 'c409e80e-345a-4a17-9946-7d903e7a8966';

export const options = {
  vus: 10,        // 10 virtual users
  duration: '30s',
};

export function setup() {
  // Log in once during setup, share the token across all VUs
  const res = http.post(`${BASE_URL}/auth/login`, JSON.stringify({
    email: 'anurag@example.com',
    password: 'password123',
  }), { headers: { 'Content-Type': 'application/json' } });

  check(res, { 'login succeeded': (r) => r.status === 200 });
  return { token: res.json('access_token') };
}

export default function (data) {
  const headers = { Authorization: `Bearer ${data.token}` };

  const workspaceRes = http.get(`${BASE_URL}/workspaces/${WORKSPACE_SLUG}`, { headers });
  check(workspaceRes, { 'workspace 200': (r) => r.status === 200 });

  const projectsRes = http.get(`${BASE_URL}/workspaces/${WORKSPACE_ID}/projects`, { headers });
  check(projectsRes, { 'projects 200': (r) => r.status === 200 });

  sleep(0.1); // small pause between iterations per VU
}