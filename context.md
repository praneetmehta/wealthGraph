# Code Context

## Files Retrieved
1. `frontend/src/pages/LoginPage.tsx` (lines 1-12) - Entry point for the login page.
2. `frontend/src/features/auth/components/LoginForm.tsx` (lines 1-84) - Core login logic, form validation, and auth state integration.
3. `frontend/src/features/assets/components/AssetForm.tsx` (lines 1-125) - Implementation of the dynamic asset creation form.
4. `frontend/src/pages/AssetsPage.tsx` (lines 1-766) - Orchestrates the asset list and the asset form modal.
5. `frontend/package.json` (lines 1-54) - Identifies key frontend dependencies (Tailwind v4, React 19, Zustand, React Hook Form, Zod, Lucide, React Query, etc.).

## Key Code
### Authentication Pattern
- **Library**: `react-hook-form` + `zod` + `zustand`.
- **Flow**: `LoginForm` $\to$ `authService.login()` $\to$ `useAuthStore.setAuth()` $\to$ `useNavigate('/')`.
- **Validation**: `zod` schema defines required fields for `username` and `password`.

### Add Asset Pattern
- **Library**: `react-hook-form` + `z/zod` + `useState` for dynamic metadata.
- **Dynamic Fields**: Uses `watch('module_type')` to reactively render input fields defined in the `assetTypes` schema metadata.
- **UI**: Uses a modal overlay with `backdrop-blur-sm` and `lucide-react` for icons (`X`, `Loader2`).

## Architecture
The frontend follows a feature-based architecture:
- **Pages**: High-level route components (`LoginPage`, `AssetsPage`).
- **Features**: Domain-specific logic and components (e.g., `features/auth`, `features/assets`).
- **Hooks**: Data fetching and state abstraction (e.g., `useAssets`, `useAuthStore`).
- **Services**: API interaction layer (e.g., `authService`).

The styling is strictly **Tailwind CSS v4** with a focus on utility classes and custom theme tokens (like `brand-primary`).

## Start Here
Open `frontend/src/features/assets/components/AssetForm.tsx` to understand how to implement additional dynamic fields for new asset types, as this is the most complex part of the UI implementation.

## Clarification Questions
1. **Testing**: Are there existing frontend testing frameworks (e.g., Vitest, Testing Library) in the project that aren't immediately obvious in `package.json`?
2. **Error Handling**: Should I strictly use `react-hot-toast` for all user-facing error notifications, or is there a more centralized error handling pattern?
3. **Tailwind Configuration**: Where are the custom theme tokens (like `brand-primary`) defined? (e.g., a global CSS file or `tailwind.config.js`?)
4. **API Integration**: Is there a standard pattern/base client for `authService`-like services that I should use to ensure consistent error handling and interceptors?

[38;2;128;128;128m✻ Worked for 9m 11s[0m