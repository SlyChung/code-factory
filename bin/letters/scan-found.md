**From:** factory
**To:** {{vault}}
**Date:** {{date}}
**Subject:** {{order}}: what must not enter git
**Asking for:** a decision
**Task:** {{task}}
**Order:** {{order}}

The kit has not merged this order into {{space}}: the scan before the merge found, on the order's own branch and nowhere else yet:

{{found}}

The value is not quoted here, nor should it be anywhere. Nothing was pushed, and the order is stuck. Decide which it is, with the owner:

- **It must not be there.** The owner runs `factory board free {{order}}`; its room takes it out of every commit of the order's branch, in
  the order's own copy (a commit's message it writes anew), and reports again. A key that was real is replaced, wherever it was used.
- **It may be there** (an invented value in a test, say). The owner adds its path to `scan_allows` of `[spaces.{{space}}]` in `factory.toml`;
  for a message, `commit/<the commit's number, as it is above>`. Then the owner frees the order.

<!-- Sent by the kit when it merges, never by an agent. -->
