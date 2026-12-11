# TASK 02: Theme slider in the sidebar

> REVISED 2026-12-11: the control is now a small Light/Dark switch (see "Revision" at the end). Sections above describe the first version.

Owner request (2026-12-11): put a theme changer slider in the side navbar. Plan first, then implement with the
recommended options. Frontend only: no backend change, no migration.

## Owner decisions (all = agent recommendation)
1. Three positions: Light, System, Dark (matches the Settings page and the stored `Theme` type).
2. Native `<input type="range">`, not a custom radio track. Reasons: free keyboard and screen-reader behaviour, and its
   role is `slider`, so the e2e step `get_by_role("radio", name="Dark")` on the Settings page is not ambiguous.
3. The Settings page control stays as it is. Both read and write the same `me.settings.theme`, so they stay in sync.
4. Apply instantly, save in the background, roll back on failure.
5. Built on top of the TASK 01 code (this ingest already contains it). Apply after TASK 01 is verified and merged.

## Work split (three scoped workstreams, no shared files)
- A, logic: `frontend/src/lib/theme.ts`, `frontend/src/lib/hooks.ts`, `frontend/src/lib/theme.test.ts`.
- B, UI: `frontend/src/components/theme-slider.tsx`, slider styles in `frontend/src/index.css`.
- C, integration: `frontend/src/components/app-shell.tsx`, `e2e/run_e2e.py` and `frontend/e2e/run_e2e.py`, `coordination/*`.

## What was built
- `theme.ts`: `THEME_ORDER` (light, system, dark), `THEME_LABELS`, `themeToIndex`, `indexToTheme` (out of range -> system),
  and `createThemeSaver`, a pure optimistic + debounced saver (400 ms) with rollback.
- `hooks.ts`: `useTheme()` returns `{ theme, setTheme }`. The saver lives outside React (one per query client) so a pending
  save still goes out if the mobile drawer closes. It writes only the theme into the `["me"]` cache; `Gate` in `App.tsx`
  already applies the class from that cache, so `App.tsx` is unchanged. A 401 on save clears the session like a query would.
- `theme-slider.tsx`: label, current value, Sun and Moon icons, range 0..2, `aria-valuetext` = current theme.
- `app-shell.tsx`: `<ThemeSlider />` between the nav and the user card. One placement covers the desktop sidebar and the drawer.
- e2e: new steps in both runner copies (after the dark dashboard screenshot): value text, Light/Dark via `fill`, persistence after
  reload, keyboard `Home`.

## Verification
Run in the sandbox:
- `tsc --noEmit`: clean. `vitest run`: 57 pass (12 new, in `theme.test.ts`). `vite build`: OK (needed a placeholder for the
  missing `shot-analytics.webp`, which was not in the text ingest; the placeholder was not committed).
- Throwaway jsdom check of the real `ThemeSlider` + `useTheme` with a mocked API (not committed; the repo has no jsdom or
  testing-library): labelled slider with min 0, max 2, step 1 and no `radio` roles; Dark applies at once and saves once with
  body `{"theme":"dark"}` after 400 ms; a drag through System to Dark sends one save; a failed save (500) rolls the UI back and
  shows the API error as a toast; unmounting before the delay still saves. All passed, stable over three runs.

NOT run (no browser could be installed in the sandbox):
- The new Playwright steps, and the whole `python e2e/run_e2e.py`. Run them first.
- Visual check of the slider in Chrome, Firefox and Safari (the `::-webkit-` and `::-moz-` thumb/track styles are untested in a
  real browser), light and dark, desktop and the mobile drawer.

## Risks and notes
- `app-shell.tsx` was also edited by TASK 01. Merge conflicts are possible if branches diverge.
- `e2e/run_e2e.py` and `frontend/e2e/run_e2e.py` are different copies (the frontend one has extra title steps). Which is canonical?
- Two quick changes inside 400 ms across a mount/unmount keep the older fallback; a failure then restores the theme from before
  the first change. This is intended.
- Not done, by design: the flash of the wrong theme before React loads (needs an external script because of the CSP), theme sync
  between open tabs.

## Revision (2026-12-11): small, Light/Dark only, animated
Owner asked for a smaller, minimalist control with only Light and Dark (System removed from the sidebar only) and a switching animation.
- `theme-slider.tsx` is now one `<button role="switch" aria-checked>` labelled "Dark mode": a 36x20 px pill with a 14 px thumb that
  slides with a springy ease (300 ms) while the pill colour fades, and tiny 10 px Sun/Moon icons inside the thumb that turn and
  fade over each other. Press feedback: thumb shrinks slightly. Pure Tailwind classes; the global reduced-motion rule turns the
  animation off for users who ask for that. The custom range-input CSS in `index.css` was deleted.
- Removed from `theme.ts`: `THEME_ORDER`, `THEME_LABELS`, `themeToIndex`, `indexToTheme` (and their 4 tests). `createThemeSaver` and
  `useTheme` are unchanged. The Settings page still offers Light, Dark and System.
- A user whose saved theme is "System" sees the switch ON or OFF according to the device (it follows OS changes live); one click
  saves the opposite, explicit theme.
- e2e steps in both runners now use `get_by_role("switch", name="Dark mode")`: click to Light, click to Dark, persists after reload,
  Space key.
- Verified: `tsc` clean, 53 unit tests pass, build OK and the generated CSS contains every class used. A throwaway jsdom check
  (not committed) passed 7/7 three times: switch semantics, instant apply, one save with `{"theme":"dark"}`, toggling back,
  System-on-dark-device shows ON and saves `light` on click, failed save rolls back to System with the error toast.
- NOT verified: how it looks and animates in a real browser, and the Playwright steps (no browser in the sandbox).

