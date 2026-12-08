---
name: theme-colors
description: Rules for the app's light/dark theme colors. Use when adding or changing colors, styling a new component, tweaking the dark mode palette, or checking text contrast / accessibility.
allowed-tools: Read, Grep, Bash(node *check-contrast.js *)
---

# Theme colors

All colors come from CSS variables defined in `client/src/styles.css` under
`:root[data-theme='light']` and `:root[data-theme='dark']`. Components use
`var(--name)` and never hard-coded colors, so they follow the theme automatically.

## When adding or changing a color
1. Read `references/palette.md` for the current tokens, their hex values, and what each is for.
2. If you need a new color, add the variable to **both** the light and dark blocks in `client/src/styles.css`.
3. Check contrast by **running** (not reading) the script:
   `node .claude/skills/theme-colors/scripts/check-contrast.js <foreground-hex> <background-hex>`
   Text must reach at least 4.5:1 (WCAG AA); large text and UI controls at least 3:1.
   The script prints the ratio and PASS/FAIL, and exits non-zero on FAIL.
4. Update the table in `references/palette.md` with the new token.

## Do not
- Hard-code hex values in component CSS.
- Add a color to only one theme.
