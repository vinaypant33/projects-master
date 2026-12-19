# Operations dashboard frontend (React)

**Not built locally.** There was no npm access on the machine this was
written on, so `npm install` / `vite build` have not been run and the JSX has
not been rendered in a browser.

Tested: the dependency-free modules in `src/lib/` (API client with Django
CSRF handling, KPI formatting and target checks, work-order board grouping,
permission checks) run under Node's test runner:

```bash
node --test frontend/tests/*.test.mjs
```

With npm available:

```bash
cd frontend && npm install && npm run dev   # http://localhost:5173, proxies /api to Django on :8000
```
