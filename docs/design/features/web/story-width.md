# Story container composition and measured drawing width

## Prospective design (2026-12-15, Template245)

The single-child template-story-card is a Template-owned flex container. Its previous row axis combined with the shared phone PlotCard flex:none constraint let intrinsic inline width survive. A local .caos-plot selector repaired geometry but violates the reserved-class contract; the actual develop web-baseline failure rejects that implementation.

The selected design changes only this container to flex-direction:column and min-width:0. The shared PlotCard is naturally stretched across the cross axis instead of relying on horizontal flex shrink. The existing direct-child rule, Shell SHW075 vertical flex:none constraint, all labels/fonts/controls, responsive SVG width branches and numerical data remain unchanged. The reserved selector is removed, with no new Shell API, alias selector or private-part styling. Existing overflow declarations do not constitute acceptance; actual plot/Stage/SVG rectangles, label geometry and control reach must fit.

## Acceptance

Run the complete web baseline, unchanged SDD and relevant cheap guards; normal build includes codegen currency, types, Vite and materialized routes using the actual published source commit. The existing installed-browser probe measures all34 EN/ES/theme/390/768/wide-font contexts and470 pointer reach checks with installed G10/G5 logic. Root owns the complete1226-state five-size Focus/Story/wide-font gate before release acceptance. Previous820-failure and1226-pass scopes remain exact; a focused pass does not supersede the full gate. Source pin0.26.4 and local packed0.26.5 unpublished runtime are reported separately.

The installed 0.26.7 release is checked separately against the public registry and the full consumer gate.

## Published shell acceptance

On 2026-12-16, source `a50c6cfb98f8ead577bdab279d5f18090fc4d3c9` ran the complete local `npm --prefix frontend run gate` against the installed published 0.26.7 package. The gate passed 1,226 measured states, 257 captures, zero failures and zero skips. The capture manifest SHA256 was `9875e28de8be2fbd9fe5197a06274c581aaced9410ef8abcf212e6ea8d2c5882`. The full report and captures are local gate outputs; they are not shipped as template source. Desktop and mobile captures in both languages and themes were inspected. This evidence covers the template, not any consumer product.

After the 0.15.019 release bake refreshed engine metadata and readiness, source `87bdd6c48f06e645233c40e2713ef9d2f1366753` passed the full local gate again on the final build: 1,226 states, 257 captures, zero failures or skips. Its capture manifest SHA256 is `dc93ceb1897500e6ffff2859dfe647c732d9238bf48f813f208a795ef0741ec6`. The final desktop application capture was inspected.
