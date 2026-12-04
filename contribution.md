# Team Contributions

ClaimBack MCP was built collaboratively by Team Diet Code. This page groups related work by the author names and GitHub identities recorded in the repository's available commit and pull-request history. It does not assign percentages or infer work that the history does not attribute.

## Armit (@armit26)

- Established the project and built its initial claim-auditing foundation: the IRDAI rule data, deterministic audit engine, duplicate-bill matching, FastMCP server, and command-line demo with a human-approval step.
- Created the FastAPI bridge and the first interactive audit interface, then expanded the UI and API for claim uploads and audit workflows.
- Connected the MCP server to Google Drive policy retrieval, Gmail draft creation, and Calendar SLA reminders, with human approval required before escalation.
- Integrated PDF uploads with the local SQLite audit vault and connected these flows to the web interface.
- Added the visual bill X-Ray and evidence-pack workflow, then developed interface and backend improvements, AI/NLP interaction logic, and observability dashboard components with tests.
- Built project tooling for wHACKiest commit-message classification and README generation, including the related GitHub Actions workflow; also maintained project setup and event documentation.

## Ayush Singh (@VoidxAyush)

- Added local privacy masking and ElevenLabs voice-generation support, including configuration guidance and multilingual sample audio briefs.
- Added a safer Presidio masking wrapper for environments where spaCy or its English model is unavailable, together with focused tests. This work was merged through [PR #16](https://github.com/armit26/DietCode-ClaimBack-MCP/pull/16).
- Implemented light/dark theme transitions in the frontend.
- Developed a guided, browser-based insurance help chatbot with curated claim and policy topics, local matching for typed questions, IRDAI references, and escalation links. The chat is designed not to send messages to an AI provider or save chat history on the server.
- Prepared Vercel preview configuration and dependency setup for the chatbot work, while keeping optional privacy-masking dependencies resilient.
- Added or revised project security and privacy documentation and the MIT license.

**Branch status:** The chatbot and Vercel preview work was submitted in [PR #23](https://github.com/armit26/DietCode-ClaimBack-MCP/pull/23). GitHub currently marks that PR closed without a merge, so this work should be credited as a proposed feature from that branch, not described as part of the upstream `main` branch.

## Neha Reddy (@nehareddies)

- Implemented the hospital-bill PDF parser that extracts dated, auditor-ready line items, with tests and sample bills.
- Implemented policy-PDF metadata extraction for policy number, sum insured, room-rent limit, and co-pay information, with tests and synthetic sample documents.
- Added the deterministic insurer-rejection decoder and rebuttal support, integrating the feature into the API and frontend and covering it with tests.
- Added supporting sample data and a repository ignore-rule adjustment for uploaded files.

## Ankit Kumar (@gautam24jun)

- Added frontend controls for the claim-audit workflow, extending the interface so users can work with audit inputs and results.

## Attribution notes

- Credits above are based on commit authorship, changed files, tests, and available pull-request records. Related commits are grouped by feature rather than listed as a tally.
- Merge commits, generated README refreshes, and automated checkpoint commits are not presented as separate feature contributions.
- A commit or pull request records an attributable change; it does not by itself describe all collaboration, design discussions, testing, or event work done by the team.
