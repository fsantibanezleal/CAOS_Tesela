# Framework card, `@fasl-work/caos-app-shell`

## What and why

`@fasl-work/caos-app-shell` is the shared web application shell of the product family: the application frame, the workbench primitives, the content primitives (documentation pages, citations, equations, figures), the plot card and formatting helpers, the design system and the measured interface gate. It is developed in [CAOS_APP_SHELL](https://github.com/fsantibanezleal/CAOS_APP_SHELL). The product uses it instead of writing its own shell, so that the pages share behaviour (language selection, layout, citations) and a fix is made once.

## Install

Pinned exactly in `frontend/package.json`: `"@fasl-work/caos-app-shell": "0.26.8"`. Installed with the other web dependencies.

```bash
cd frontend
npm install
```

## Usage

The names the application imports (a TypeScript import, shown and not run here):

```typescript
import { AppShell, CitationsProvider, Landing, LinkedViewProvider, STANDARD_ROUTES, type ShellConfig } from '@fasl-work/caos-app-shell';
import { Cite, Equation, PlotCard, formatNumber, useShellLang, useWorkbenchState } from '@fasl-work/caos-app-shell';
```

## Applying it here

`frontend/src/App.tsx` builds the application on `AppShell` with the standard routes and the product name from `product.json`. The case write-ups in `frontend/src/content/cases/` use `Cite` and `Equation`, so their references and formulas render like the rest of the site; the workbench views use `PlotCard`, linked cursors and the workbench state; numbers are formatted with `formatNumber` in the reader's language. The content of each page is bilingual, English and Spanish, and the shell's language hook selects it. The pages the shell renders read the committed documents of the pipeline (the case manifests, the method matrix and the case bundles), whose schemas are in the [contract catalog](../../contracts/catalog.md).

The shell's styles come with it (`styles.css`, `chart.css`), and the site is checked with the measured gate that the package ships, run locally.

## Caveats and licence

- Licence: Apache-2.0.
- The version is pinned exactly, not by range: a shell release is adopted by a deliberate change and re-verified with the gate.
- It requires React 19 and the router versions pinned next to it in `frontend/package.json`.
- A shell defect that affects a view is overridden in the product only with its gate, and is better fixed in the shell.
