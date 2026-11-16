# Development and maintenance

This candidate was implemented, tested and documented with autonomous AI coding assistance. Human-provided requirements and review authorization guided scope. Do not describe this as unaided human implementation. Do not copy confidential development records into the public source tree.

Runtime dependencies are Python's standard library. Optional evaluation tools are pinned separately. Run `python -m unittest discover -s tests -v` after installing the package. Do not mistake intentionally failing reporter samples under examples for failing product tests.

Preserve the version 1 JSON contract. Fix a reported issue by observing it, reproducing it, diagnosing the cause, making a focused patch, testing, measuring where relevant, and reviewing the diff. Keep regression fixtures with provenance. Do not broaden XML acceptance without tests from the producer involved. Failing-test-only reruns require a separate design.

For an eventual public project, maintainers should triage correctness and false-complete reports first, document affected versions, add regression tests, and issue a patch candidate. Verify Python/Expat support regularly and run platform compatibility before advertising it. No maintainer staffing, response SLA or published issue tracker is promised yet.

Publication, package-name availability, registry namespace ownership, action pin review and public release distribution remain pending owner decisions.
