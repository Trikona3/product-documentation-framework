# Product Documentation Framework

A portable skill for maintaining a traceable product specification and a separate record of what the implementation does. Start with [the skill](skills/product-documentation/SKILL.md), [the architecture](research/architecture.md) and [the candidate review](research/upstream-implementation.md).

## Install

Copy the complete `skills/product-documentation` directory, including its references and templates. Keep one repository copy per target client. For example, from the framework checkout:

```sh
mkdir -p /path/to/project/.agents/skills
cp -R skills/product-documentation /path/to/project/.agents/skills/
```

| Host | Adapter |
|---|---|
| Codex | Install under project `.agents/skills/`. Invoke `$product-documentation` with the task and the docs path. |
| Cursor | Install under project `.cursor/skills/`. Use product-documentation in Agent or provide the skill file explicitly if discovery is unavailable. |
| OpenCode | Install under project `.opencode/skills/`. Ask the agent to load product-documentation via its skill tool. |
| ChatGPT | In a workspace that supports skill creation, import the complete directory. Otherwise attach SKILL.md plus the applicable reference files and templates and explicitly instruct ChatGPT to apply them. |

Check discovery in the intended client with a read-only review request. Use the manual prompt adapter if the installed version does not load project skills. Client loader compatibility is documented, with local execution smoke tests pending.

## Validate

Run `python3 scripts/validate.py path/to/product-docs` with Python 3.10 or later. The validator checks duplicate requirement definitions and broken explicit references. External source accuracy and approval require review.

## Benchmark

See [controlled benchmark instructions](benchmarks/README.md), [execution status](benchmarks/results.md) and [pilot evaluation](research/pilot-evaluation.md).

For an implementation drift review, keep a private JSON map such as `{"SHARE-002":["relative/path/to/authorization-test"]}`. Run `python3 scripts/check_drift.py /path/to/app BASE_SHA TARGET_SHA evidence-map.json` to list missing or changed watched evidence paths. Investigate the surfaced changes before marking any requirement as drift.
