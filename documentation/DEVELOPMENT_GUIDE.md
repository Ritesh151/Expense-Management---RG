# Development Guide

## Code Standards

### Frontend
- **Strict TypeScript:** `strict: true`, `noUncheckedIndexedAccess: true`, `noImplicitOverride: true`.
- **Imports:** Always use `@/*` path alias mapped to `./src/*`.
- **Design System & Tokens:** Centralized CSS variables in `src/styles/tokens.css`, typography scale in `src/styles/typography.css`, and keyframes in `src/styles/animations.css`, mapped into Tailwind v4 in `src/app/globals.css`. Never scatter raw hex values across components.
- **Motion Engine:** Centralized variants and spring configs live in `src/lib/motion.ts`. Wrap application roots in `MotionProvider` (`reducedMotion="user"`) so `prefers-reduced-motion` is respected everywhere.
- **Charts:** Use `FinancialChartCard` with lazy-loaded Recharts primitives (`src/components/charts/chart-primitives.tsx`) and always provide a screen-reader `srSummary`.
- **Testing:** Run `npm run test` (Vitest + React Testing Library), `npx tsc --noEmit`, `npm run lint`, and `npm run build` in `frontend/`.

### Backend
- **Layering:** `api/v1/routers` -> `services` -> `repositories` -> `database`. Keep HTTP handlers thin.
- **Formatting & Linting:** `ruff check .` and `ruff format .` (line length 100, Python 3.12 target).
- **Type Checking:** `mypy app` with `strict = true`.
- **Testing:** `pytest` with `asyncio_mode = "auto"`.
