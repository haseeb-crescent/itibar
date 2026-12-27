# Vault Access Log

Vault rule: every theme (`group_id`) with `zlib.crc32(str(group_id).encode()) % 5 == 0` is locked (4,078 of 20,745 themes; 109,459 chains).

No vault openings yet. Each opening MUST be pre-registered here and committed to git BEFORE setting `HUNT_ALLOW_VAULT=1` and running the check once.
