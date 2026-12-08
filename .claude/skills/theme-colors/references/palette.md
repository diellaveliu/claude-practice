# Palette reference

Source of truth is `client/src/styles.css`; keep this table in sync with it.

| Token | Light | Dark | Used for |
|---|---|---|---|
| `--bg` | `#f4f6fb` | `#0f172a` | page background |
| `--surface` | `#ffffff` | `#1e293b` | header, cards, inputs |
| `--border` | `#dbe1ec` | `#334155` | borders |
| `--text` | `#1f2937` | `#e5e7eb` | body text |
| `--text-muted` | `#5b6678` | `#a3b0c2` | secondary text, placeholders |
| `--accent` | `#2563eb` | `#60a5fa` | buttons, checked switch, checkbox |
| `--accent-hover` | `#1d4ed8` | `#93c5fd` | button hover |
| `--accent-contrast` | `#ffffff` | `#0f172a` | text on top of `--accent` |
| `--danger` | `#b91c1c` | `#fca5a5` | delete button text |
| `--danger-bg` | `#fee2e2` | `#450a0a` | delete button hover |
| `--warning` | `#92400e` | `#fcd34d` | warning text/icons (amber) |
| `--warning-bg` | `#fef3c7` | `#451a03` | warning banner background |
| `--switch-off` | `#94a3b8` | `#475569` | toggle track when off |

## Design intent
- Light theme: blue accent on cool neutrals.
- Dark theme: same blue hue family. Deep slate surfaces, and a *lighter* accent so it
  stays readable on dark backgrounds. Text on the accent flips to dark.
