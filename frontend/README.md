# DoorKnock frontend

[Project guide](../README.md) · [Application workflow](../workflow.md)

The React and TypeScript app uses Vite and Tailwind. Run these commands from the repository root in a clean development checkout.

```powershell
uv sync --locked --extra dev
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend test
uv run pytest tests
```

On Windows, if uv or pytest reports a cache permission error, use a writable local cache and a fresh temporary directory.

```powershell
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
$testDir = ".pytest-tmp/qa-" + [guid]::NewGuid().ToString("N")
uv run pytest tests --basetemp=$testDir
```

## Where to look

| Task | Entry point |
| --- | --- |
| Navigation and application state | [App.tsx](src/App.tsx) |
| Daily priorities and analytics | [DashboardView](src/components/DashboardView.tsx) |
| Saved roles | [SavedJobsView](src/components/SavedJobsView.tsx) |
| Job details and timeline | [JobDetailModal](src/components/JobDetailModal.tsx) |
| Appearance | [Theme](src/appearance.css) and [Tailwind configuration](tailwind.config.js) |
| Verification | [Node tests](tests/) |

## Local preview

After checking data and schedule settings, run the backend as described in [Run it locally](../README.md#run-it-locally). FastAPI serves the production build from `frontend/dist/` on port 8000. For development, run `npm.cmd --prefix frontend run dev` in another terminal. The [Vite config](vite.config.ts) requests port 5173 and forwards `/api` to the local backend.

Use synthetic data and isolated browser profiles for QA. Verify 375 px and 1280 px. Keep the build unchanged while browser tests run because pages may request lazy-loaded assets later in the flow. Report missing browser support separately from application failures.
