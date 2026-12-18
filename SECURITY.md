# Security policy

Personal portfolio project. The public demo stores no personal data; questions are discarded
after the response unless the user explicitly submits one as an evaluation case.

**Reporting.** Open a private security advisory on GitHub for this repository or email
ahmedghliss25@gmail.com with "SECURITY" in the subject. Answer within 72 hours.

**Scope.** Application code, prompts, crawler, CI workflows, container image.

**Threats considered.** Prompt injection through crawled pages (sources are delimited as data;
injection cases are in the evaluation set), off-allow-list crawling (host check before every
request), secret leakage (gitleaks in pre-commit and CI), vulnerable dependencies (pip-audit,
trivy, Dependabot), unsafe code patterns (bandit, CodeQL).
