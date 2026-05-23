```markdown
# Research: Dark Finance UI/UX Patterns for Asset Management & Auth

## Summary
To achieve a premium "Dark Finance" aesthetic (similar to Neters or high-end fintech like Revolut/Angel One), the design should avoid pure black in favor of deep charcoals/navies, use "elevation through luminance" (lighter layers for cards/modals) instead of shadows, and employ monospace typography for numerical precision. Implementation should leverage `shadcn/ui` with `Zod` for schema-driven dynamic forms and robust error handling.

## Findings

### 1. The "Dark Finance" Aesthetic (Visual Identity)
*   **Avoid Pure Black**: Using `#000000` causes "halation" (text bleeding) and eye strain. Instead, use deep grom/charcoal/navy (e.g., `#121212`, `#0c0f1a`, or `#1e1e1e`) for the base background [Source 1, 2].
*   **Elevation via Luminance**: In dark mode, shadows are often invisible. Create depth by making "elevated" elements (cards, modals) slightly lighter than the base layer. 
    *   *Pattern*: Base (`#121212`) $\rightarrow$ Card (`#1e1e1e`) $\rightarrow$ Modal (`#2c2c2c`) [Source 4].
*   **Typography & Precision**: 
    *   **Monospace for Data**: Use monospace fonts (e.g., `JetBrains Mono`, `IBM Plex Mono`) for financial figures, balances, and transaction amounts. This ensures digits align vertically, communicating precision and stability [Source 3].
    *   **Legible Contrast**: Use off-white or light gray for body text to prevent harsh contrast issues [Source 1].
*   **Strategic Color Accents**: Use vibrant, saturated semantic colors (Emerald for gains, Crimson for losses, Electric Blue for CTAs) sparingly to guide the eye without overwhelming the dark canvas [Source 1, 4].

### 2. UI/UX Patterns for "Add Asset" (Dynamic Forms)
*   **Schema-Driven Rendering**: Since the system uses JSON schemas for asset modules, the UI should dynamically map schema types (string, number, boolean) to `shadcn/ui` components (`Input`, `Slider`, `Switch`) [Project Context].
*   **Form Validation Pattern**: Utilize `react-hook-form` paired with `Zod`. This allows for real-time, schema-based validation that reflects error states directly in the UI (e.utf8, red borders/error text) [Source 5].
*   **Progressive Disclosure**: For complex assets with deep metadata, use accordion or step-based patterns to avoid "form fatigue" [Source 4].

### 3. UI/UX Patterns for "LoginPage" (Authentication)
*   **Trust-Centric Layout**: Use a centered, high-clarity "Card" pattern. The authentication container should feel "grounded" and stable [Source 3].
*   **Reduced Friction**: Implement "Remember me" and clear error messaging for failed attempts. Use subtle loading states (skeletons or spinners) on the login button to provide immediate feedback during auth processing [Source 2].
*   **Security Visuals**: Incorporate subtle security indicators (e.g., "Secure Login" badges or high-quality icons) to reinforce the "safe place for money" sentiment [Source 3].

### 4. Technical Implementation Stack
*   **Styling**: `Tailwind CSS` for utility-first implementation of the dark color palette and responsive layouts.
*   **Components**: `shadcn/ui` for accessible, unstyled primitives (Input, Button, Card, Dialog).
*   **State/Validation**: `React Hook Form` + `Zod` for handling the dynamic nature of the asset metadata schemas.

## Sources
- Kept: JPN Fintech (discusses dark mode Do's/Don'ts in fintech) (https://www.jpnfintech.com/designing-for-dark-mode-in-fintech-dos-and-donts/)
- Kept: Angel One (case study on implementing dark mode in a major fintech app) (https://building.theatlantic.com/going-dark-how-we-implemented-the-angel-broking-mobile-app-f15f105ad7d4)
- Kept: OneMinuteBranding (guides on fintech branding, trust, and typography) (https://www.oneminutebranding.com/blog/fintech-branding-guide)
- Kept: OWL&GOATS (details on deep UI secrets like elevation via luminance) (https://owlandgoats.com/dark-fintech-design-stunning-best-ui-secrets/)
- Dropped: ACI Worldwide (Too specific to a single enterprise design system/Sketch workflow).

## Gaps
*   **Neters Specificity**: I could not find explicit documentation for a design system named "Neters" (it may be a proprietary brand or a typo for a different service). I focused on the broader "Dark Finance" industry standard.
*   **Mobile-Specifics**: The research focuses heavily on web/desktop; mobile-specific gesture patterns for "Add Asset" (like bottom sheets) were not deeply explored.

## Implementation Questions
1.  **Dynamic Schema Mapping**: How much complexity is expected in the `get_input_schema()` return values? (e.g., Will we need to support custom regex patterns or file uploads?)
2.  **Authentication Flow**: Should the `LoginPage` redesign include Social Auth (Google/Apple) or strictly Email/Password?
3.  **Asset Complexity**: Are "Add Asset" forms expected to be single-page or multi-step/wizard-based?
```

[38;2;128;128;128m✻ Worked for 4m 20s[0m