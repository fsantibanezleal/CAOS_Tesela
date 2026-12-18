# Notebook contract catalog task dependencies

This is the current dependency and status map for issue #194. It records the implementation and tests after the pre-code requirement, rather than inferring an earlier review from current results.

| task | requirements | depends on | current status |
| --- | --- | --- | --- |
| Register the secondary-catalog coverage gap and reproduce it against the old guard | NCC-005 | Default catalog and a fixture with an unmapped second-catalog ID | Issue and red run recorded |
| Admit explicit catalog paths and a visible schema-backed inventory | NCC-001 through NCC-004 | Existing static root/path and Markdown readers | Implemented and source-tested |
| Require the union in both mirrored language trees | NCC-005, NCC-006 | Admitted catalog IDs and existing notebook path checks | Implemented and source-tested |
| Verify the management counterpart and actual two-catalog product | NCC-001 through NCC-006 | Shared key, canonical learning inventory and curriculum contract mappings | Verified against SoftQP's 50 IDs |
| Review, promote and release the template, then adopt the exact published guard | NCC-001 through NCC-006 | Independent source review, source-scoped tests and normal template release flow | Pending |
