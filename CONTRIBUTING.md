# Contributing

1. Create a feature branch from `main`: `git checkout -b feat/short-description`.
2. Keep commits small and focused; use imperative messages (`Add RBAC check to project delete`).
3. Run the checks locally before opening a PR:
   - Backend: `cd backend && ruff check . && pytest --cov=app`
   - Frontend: `cd frontend && npm test && npm run build`
4. Open a pull request against `main`. CI must pass and at least one review is required before merging.
5. Never commit `.env`, databases, or `storage/` contents. Use `.env.example` for new settings.
