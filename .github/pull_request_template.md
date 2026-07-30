## Summary

## Security and state impact

- [ ] Preserves one canonical writable profile.
- [ ] Does not publish credentials, identity material, profile state, logs, backups, app-support data, or host paths.
- [ ] Keeps native gateway and standalone same-identity transport mutually exclusive.
- [ ] Keeps blocked/not-run manual gates qualified.

## Verification

- [ ] Added a failing test before behavior changes.
- [ ] `python3 -m pytest tests/skills/test_hermes_buzz_shared_profile_skill.py -q`
- [ ] `python3 -m py_compile hermes-buzz-shared-profile/scripts/shared_profile.py`
- [ ] Updated evidence IDs, versions, and platform scope where applicable.
- [ ] Commit includes a DCO `Signed-off-by` trailer.
