# End-to-end tests (Playwright)

`golden-path.spec.ts` walks the full spec-required happy path: app opens
(auto-authenticates, no sign-up step — see `docs/known-limitations.md`) →
create org → create project → upload a `.txt` log → format auto-detected →
processed → dashboard shows real numbers → filter to Googlebot → open a URL
report → import a sitemap → see never-crawled sitemap URLs → export a CSV.

Requires the **full stack** running (frontend + backend + Postgres), since
it exercises real upload/parse/dashboard behavior end to end — unlike
`tests/unit` (frontend) this cannot be faked with mocks.

```bash
docker compose up --build
cd frontend
npm run e2e
```

Or against a free-hosted deploy (`docs/free-hosting-guide.md`):

```bash
E2E_BASE_URL=https://your-app.vercel.app npm run e2e
```

This could not be executed inside the sandbox this project was built in (no
Docker — see `docs/known-limitations.md`). It's written to the same
step-by-step shape as the spec's required golden path and uses stable
`data-testid`-free selectors (roles/labels) matched against the pages as
built; run it once against a real stack before relying on it.
