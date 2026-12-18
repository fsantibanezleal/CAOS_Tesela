# Contract-generation compatibility

OpenAPI TypeScript 7.13.0 uses Redocly 1.34.22, whose CommonJS consumer expects a callable minimatch default export. The published minimatch 11 package exposes a named function. The existing preparation changes that one binding only when the complete vendor bytes match the reviewed original SHA256, and recognizes the exact adapted SHA256 for idempotence.

The previous override 11.0.1 falls within the affected ranges of GHSA-cf2h-pxjq-68xw and GHSA-c859-jr93-m5j4. The reviewed replacement is 11.0.10. Both vendor source hashes remain unchanged; the exact dependency-version gate and fixtures move together. The superseded pin is an explicit negative control. No general loader hook, forced peer resolution or arbitrary vendor mutation is introduced.

Sources: https://registry.npmjs.org/minimatch/11.0.10, https://github.com/advisories/GHSA-cf2h-pxjq-68xw, https://github.com/advisories/GHSA-c859-jr93-m5j4.
