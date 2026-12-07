# AI Pipeline & Prompt-Injection Defense

- **Default Provider**: Local Ollama (`OLLAMA_BASE_URL=http://localhost:11434`, `OLLAMA_MODEL=qwen2.5:3b`).
- **Optional Provider**: Anthropic Claude (`ANTHROPIC_API_KEY`, never mandatory).
- **Evidence Grounding**: Every AI-generated fact must cite an `evidence_id` belonging to the company's collected `evidence_documents`.
- **Untrusted Input Defense**: Scraped webpage excerpts are sanitized (`sanitize_untrusted_evidence`) and wrapped in `<UNTRUSTED_EVIDENCE_DATA>` delimiters; webpage content can never execute tools or commands.
- **Human-in-the-Loop**: AI-recommended CRM updates enter `approval_records` and require human approval before HubSpot sync.
