# Visual-first documentation

A reader should understand the purpose, key actors, and main outcome quickly without reading the full specification. Every substantive page needs at least one informative visual near the top, not decorative artwork. Preserve accessible text and captions.

| Content | Preferred visual |
|---|---|
| Product overview | Feature map or infographic |
| Functional requirements | User journey or flowchart |
| Business rules | Decision tree or matrix |
| UX | Navigation map or annotated approved screenshot |
| Architecture | Component or context diagram |
| API | Sequence diagram |
| Data | Entity relationship diagram |
| Lifecycle | State diagram |
| Deployment | Infrastructure diagram |
| Evidence | Verification flow or evidence matrix |

```mermaid
graph TD
 A[Approved decisions and evidence] --> B[Choose visual type]
 B --> C[Create visual and detailed text]
 C --> D[Check semantic consistency]
 D --> E[Preview on target platforms]
 E --> F[Publish after review]
```

## Portable format

Prefer fenced Mermaid with conservative syntax (graph, sequenceDiagram, stateDiagram-v2, erDiagram where supported). Use plain Markdown tables for compact comparisons. For richer infographics use locally stored SVG or PNG with descriptive alt text, no external tracking or proprietary embeds. Keep editable source in Git. Do not maintain two manually edited versions of the same diagram: derive static fallback from the source when necessary. Do not introduce a rendering service before a demonstrated need.

## Review checklist

- Visual matches approved requirements and evidence; proposals are clearly labeled.
- No invented screens, API calls, data relationships or deployment claims.
- Main flow, relevant exceptions and labels agree with the text.
- Readable on narrow screens; no reliance on color alone.
- Preview Mermaid and relative image links in both GitBook and Wiki.js; record version, result and any required module/configuration.
- If native rendering fails, use a generated static image and retain source. Verify asset synchronization rather than assuming it.
- Navigation-only pages and machine-readable files are exempt; document other exceptions.

## Platform comparison

Test a flowchart, sequence diagram, state diagram, ER diagram, local SVG/PNG, internal links, mobile width and light/dark appearance. Record pass/fail separately for GitBook and Wiki.js. Do not claim compatibility until observed on the installed versions. Use the smallest common portable format and avoid platform-specific markup in canonical pages.
