import http from 'k6/http';
import { check } from 'k6';

export const options = { vus: 1, iterations: 15 };

export default function () {
  const res = http.post('http://localhost:8000/api/v1/auth/login', JSON.stringify({
    email: 'anurag@example.com',
    password: 'password123',
  }), { headers: { 'Content-Type': 'application/json' } });

  console.log(`status=${res.status} remaining=${res.headers['X-Ratelimit-Remaining']}`);
}