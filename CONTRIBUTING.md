# Contributing

Contributions must preserve the single-profile invariant, fail-closed lifecycle behavior, credential redaction, and macOS-only support claim unless equivalent real-device evidence is added.

Before opening a pull request:

```bash
python3 -m pytest tests/skills/test_hermes_buzz_shared_profile_skill.py -q
python3 -m py_compile hermes-buzz-shared-profile/scripts/shared_profile.py
```

Requirements:

- no live network calls in tests;
- no new runtime dependencies without a documented security rationale;
- no credentials, identity material, profile state, logs, backups, or host-specific paths;
- subprocesses use argument arrays and never `shell=True`;
- new public behavior starts with a failing test;
- manual gates remain qualified until actually exercised.

Use Conventional Commits and add a DCO `Signed-off-by` trailer (`git commit -s`). By submitting a contribution, you agree that it is licensed under this repository's MIT License. Security findings belong in private advisories, not public pull requests.
