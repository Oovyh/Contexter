# Contributing

Start with a small issue describing the expected result, observed behavior and Windows version. Use synthetic paths and examples. Report security issues [privately](SECURITY.md).

1. Fork the repository, branch from main and follow [BUILD.md](BUILD.md).
2. Keep parsing local and deterministic. Preserve explicit outside-file approval and separate Report and Changes selections. Keep scans, Git and packing off the UI thread.
3. Add a regression test with a temporary synthetic project. Run the full suite and the checks in the [workflow](.github/workflows/release.yml). Inspect UI changes in light and dark themes at compact and normal sizes.
4. Describe scope, validation and remaining limitations in the pull request. Include sanitized screenshots for UI changes.

Keep settings, reports, media you cannot redistribute, build outputs and credentials out of commits. Contributions are under the [MIT license](LICENSE).
