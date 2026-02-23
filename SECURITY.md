# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability, please report it responsibly:

1. **Do NOT** open a public GitHub issue
2. Email the maintainer directly or use [GitHub's private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability)
3. Include a description of the vulnerability, steps to reproduce, and potential impact

We will acknowledge receipt within 48 hours and provide a fix timeline.

## Security Considerations

### Credential Handling

- **Never commit** OAuth credentials (`credentials.json`, `token.json`) to version control
- These files are already in `.gitignore`
- Rotate credentials immediately if accidentally exposed

### OAuth Scopes

This server requests full Google Drive access (`https://www.googleapis.com/auth/drive` scope). Only authorize accounts that need full Drive management capabilities.

### Download Size Limits

Configure `GOOGLE_DRIVE_MAX_DOWNLOAD_MB` to limit file download sizes and prevent excessive memory usage (default: 10 MB).

## Supported Versions

| Version | Supported |
|---------|-----------|
| 0.1.x   | Yes       |
