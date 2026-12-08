# 0001 - Python for intermediate artifacts

[↑ Decisions](index.md)

**Status:** accepted

## Context

Generators produce intermediate files that later feed the MCP. We need a language that makes prototyping map generation algorithms fast.

## Decision

Use Python for the generators and the map reader.

## Consequences

- Fast prototyping, good libraries (numpy, noise, etc.).
- DCSS C++/Lua code is rewritten, not reused.
