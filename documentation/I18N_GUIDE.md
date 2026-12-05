# English + Gujarati Internationalization (i18n) Guide

## Supported Locales
- `en` (English — default for all new users)
- `gu` (Gujarati / ગુજરાતી)

## Architecture
- **Frontend Dictionaries:** [types.ts](file:///c:/Users/rites/OneDrive/Desktop/Projects%20Data/Expense%20Manager/frontend/src/i18n/types.ts), [en.ts](file:///c:/Users/rites/OneDrive/Desktop/Projects%20Data/Expense%20Manager/frontend/src/i18n/en.ts), [gu.ts](file:///c:/Users/rites/OneDrive/Desktop/Projects%20Data/Expense%20Manager/frontend/src/i18n/gu.ts), and [index.ts](file:///c:/Users/rites/OneDrive/Desktop/Projects%20Data/Expense%20Manager/frontend/src/i18n/index.ts).
- **In-Place Switching:** [I18nProvider](file:///c:/Users/rites/OneDrive/Desktop/Projects%20Data/Expense%20Manager/frontend/src/providers/i18n-provider.tsx) uses `useSyncExternalStore` so switching languages via [LanguageSelector](file:///c:/Users/rites/OneDrive/Desktop/Projects%20Data/Expense%20Manager/frontend/src/components/ui/language-selector.tsx) in the navbar updates all UI strings, `document.documentElement.lang`, and `Intl` formatting (`en-US` / `gu-IN`) immediately without reloading or losing unsaved form data.
- **Fonts:** `Noto_Sans_Gujarati` (`--font-noto-gujarati`) is loaded in [layout.tsx](file:///c:/Users/rites/OneDrive/Desktop/Projects%20Data/Expense%20Manager/frontend/src/app/layout.tsx) and configured in [globals.css](file:///c:/Users/rites/OneDrive/Desktop/Projects%20Data/Expense%20Manager/frontend/src/app/globals.css).
- **Persistence:**
  - Unauthenticated users persist to `localStorage` (`expense_manager_locale`).
  - Authenticated users persist `preferred_locale` via `GET/PATCH /api/v1/users/preferences` and receive it on `GET /api/v1/users/me`.
- **Error Code Separation:** `mapApiErrorCode(code, locale)` translates backend error codes cleanly on the client without coupling backend error codes to UI prose.
