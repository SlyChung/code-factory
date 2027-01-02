**From:** factory
**To:** {{vault}}
**Date:** {{date}}
**Subject:** {{space}}: what must not leave this machine
**Asking for:** a decision

The kit has not pushed {{space}}: the scan before the push found, in commits that no push has carried and no merge of the kit's looked at:

{{found}}

The value is not quoted here, nor should it be anywhere. Nothing of {{space}} is pushed until this is settled; its work goes on. Decide which it
is, with the owner:

- **It must not be there.** The owner takes it out of those commits. A key that was real is replaced, wherever it was used.
- **It may be there** (an invented value in a test, say). The owner adds its path to `scan_allows` of `[spaces.{{space}}]` in `factory.toml`;
  for a message, `commit/<the commit's number, as it is above>` or `tag/<the tag's name>`.

<!-- Sent by the kit when it pushes, never by an agent. -->
