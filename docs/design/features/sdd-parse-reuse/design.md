# Python parse reuse

A measured unmodified guard invoked ast.parse1092 times for271 requirements. Repeated requirement and validation references read the same Python files. Cache only the parsed AST, not a verdict; every reader rereads current UTF8 source and keys by resolved path plus those full contents. A128-entry process-local LRU bounds retained entries. Each main invocation clears prior entries, and exceptions are never cached. AST consumers only inspect trees. Existing Python live-name, module/class/function skip and pinned-precondition semantics remain unchanged. No disk cache, timestamp trust, test selection, workflow or deadlines change.

Alternatives: path-only or stat-based caches are rejected because a same-size mutation with restored mtime could hide a planted defect. Disabling validation or increasing CI timeout is rejected. The cache trades bounded syntax-tree memory for repeated parse time; actual profile and unchanged full plants are required acceptance.
