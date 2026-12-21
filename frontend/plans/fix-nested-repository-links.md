# Fix nested repository links

## Goal
Eliminate the React/HTML hydration warning caused by an anchor nested inside another anchor on the Repositories page, without changing the card’s appearance, destinations, or action behavior.

## Grounded findings
- The warning originates in `src/pages/Repos.tsx`, inside `Repositories`.
- Each repository card contains an outer React Router `Link` that wraps the card’s summary and navigates to `/app/repositories/${r.name}`.
- The repository name inside that outer link is rendered as a second `Link` to the same destination, producing invalid `<a><a>…</a></a>` markup.
- The `Analyze` and `Inspect health` controls are already outside the outer card link, so they do not contribute to the invalid nesting and should remain unchanged.
- `src/ui.tsx` confirms that both React Router `Link` and `Button` with a `to` prop render anchors.
- The working tree is clean at planning time.

## Implementation
1. Update the repository-name element in `src/pages/Repos.tsx` from the redundant inner `Link` to a non-interactive text element, preferably `span`.
2. Preserve the existing typography and truncation classes (`mono truncate text-[15px] font-semibold`) so layout and visual hierarchy remain stable.
3. Remove the link-only hover color class from the name, since the full summary area remains the actual link and should provide the interaction target.
4. Keep the outer summary `Link`, its destination, and all card action buttons unchanged. This retains one valid, keyboard-focusable link for opening repository details and separate focusable links for Analyze and Inspect health.
5. Do not modify shared `Card`, `Button`, or router components; the defect is local to this repository-card composition.

## Verification
- Inspect the resulting JSX to confirm no `Link` or anchor remains inside the outer repository summary `Link`.
- In the existing Vite preview, open `/app/repositories` and confirm repository cards render normally, the summary/card link opens the expected repository detail route, and the Analyze and Inspect health actions retain their existing destinations.
- Confirm the browser console no longer reports either nested-anchor message (`<a> cannot be a descendant of <a>` / hydration error) when the repository list renders.
- Because this is a localized markup-only change, do not start another dev server or run unrelated broad checks; use the already-running preview and hot reload for validation.

## Scope
- Expected code change: `src/pages/Repos.tsx` only.
- No data model, routing, styling-system, dependency, or API changes.
