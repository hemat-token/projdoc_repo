# Security

projdoc only reads files and writes the documents you ask for; it never executes analyzed code and sends no data
over the network. Values of secret-looking names (`password`, `token`, `api_key`, …) are masked as `***`, but
review generated documents before publishing them.

Please report vulnerabilities (e.g. path-traversal when extracting archives) privately to the maintainers rather
than in a public issue.
