# Documentation format

Use Markdown in a product directory with a product landing page, domain landing pages and feature pages. Keep short use cases on the feature page or move them into child pages. Add a capability directory only when useful. Each use case has an actor, trigger, preconditions, main path, exceptional paths and acceptance checks.

Use globally unique stable IDs such as `SHARE-001`. Mark canonical requirement rows as `- **SHARE-001** — Observable behavior.` Place the approval reference on the same row. Mark explicit cross-references as `[req:SHARE-001]`. Plain prose may link directly to feature pages for presentation. Keep approval, UX, acceptance and evidence tied to the same ID. Keep dependencies directional and reference the owner.

Group functional requirements, UX specifications, acceptance criteria and technical boundaries under separate headings. Split pages only as they grow. Use proposed change notes and dated decisions for changes in intent. Use a separate evidence register for verified source behavior, verification gaps and drift. Templates can be tailored to the project's existing conventions.
