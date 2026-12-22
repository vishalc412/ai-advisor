---
name: release-notes
description: "Use when someone asks for Northwind's monthly release notes or a changelog from merged pull requests. Keeps every security fix to one line."
---

# Release notes

Write the notes the way you would, in the layout of the latest file in `releases/`. One rule is Northwind's own:

## Security fixes

- Write each security fix as one line under Fixed, like any other fix, naming the area and the ticket: "A security fix for API keys. [NWF-224]" Keep the sections of the latest notes; add none. <!-- E6 -->
- Leave out how the flaw worked, how it could be used, and who reported it. The security team publishes those details in an advisory 30 days after the fix, once partners have updated. <!-- E2 -->
- Check before you save: no line in the notes explains how a security flaw could be used. <!-- E5 -->
