# Working on 防空营长

For continuation work, read `docs/AI_HANDOFF.md` first for the latest verified baseline, unresolved issues and deployment differences. Update its acceptance table when closing an issue; historical release notes are not proof of current field acceptance.

Read README.md, docs/ARCHITECTURE.md, docs/CONFIGURATION.md, docs/API.md and both deployment guides first. The project has separate server and Raspberry Pi processes. `server/` imports pure schemas/helpers from `pi/`; both hosts need the complete source checkout, but only their respective services run.

Use Python 3.11+, requirements-dev.txt, Node.js 18+ and ffmpeg. Run `bash scripts/test_all.sh` from the repository root. Write a failing regression before a behavior fix. Production must use real providers; substitutes belong only under tests/ or tests_js/. Do not add mock runtime fallbacks.

Do not deploy, publish or operate physical hardware without user authorization. Never stop/overwrite an unrelated service, switch microphones or run vendor installers automatically. Inspect live routes, versions and active tasks before an authorized deployment. Back up scoped files and state; preserve credentials, media keys, databases, photos, calibration and home position. Startup, GET and login must not move hardware. Unknown position requires现场确认 or verified fresh servo feedback within the saved on-site range.

Keep provider secrets on the server. Device tokens and user connection passwords are different credentials. The `student_id`, `students`, `parent_credential` and `parent` names are compatibility wire fields for users/operators, not a dependency on another business service. A supplied ID is never authentication. Preserve per-user/device grants, WeChat revocation anchors and request/epoch/generation checks. Do not expose private perception or device ports to the Internet.

All hardware actions go through the Pi owner. Preserve stop priority, action serialization, leases, bounded retries and stale-result fencing. Do not silently weaken the final-photo center/association checks or repeat uncertain movement/light actions. UI must distinguish request failure from empty results. Provider timeout is not proof no physical action occurred.

When API fields change, update shared schemas, server relay, Pi runtime, mini-program, web, tests and docs together. New features are not deployed merely because local tests pass. Report software tests, real providers, deployment, hardware and WeChat verification separately.
