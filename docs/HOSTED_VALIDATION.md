# Hosted validation

On 9 December 2026, ten controlled GitHub Actions runs produced fourteen verified attempts on hosted Ubuntu. ShardCheck and the shell preflight matched the expected validator result in every attempt. The workflows generated JUnit reports with Node using test fixtures. Repository links require access while the repository is private.

| Scenario | Attempt | Required shard attempts | Both validators | Workflow |
|---|---:|---|---:|---|
| [pass](https://github.com/bl4zeh3x/shardcheck/actions/runs/48275047402/attempts/1) | 1 | 1, 1, 1 | 0 | success |
| [pass](https://github.com/bl4zeh3x/shardcheck/actions/runs/48275047402/attempts/2) | 2 | 2, 2, 2 | 0 | success |
| [failing](https://github.com/bl4zeh3x/shardcheck/actions/runs/48275047008/attempts/1) | 1 | 1, 1, 1 | 1 | failure |
| [missing](https://github.com/bl4zeh3x/shardcheck/actions/runs/48275047375/attempts/1) | 1 | 1, 1, 1 | 2 | failure |
| [repair](https://github.com/bl4zeh3x/shardcheck/actions/runs/48275047437/attempts/1) | 1 | 1, 1, 1 | 1 | failure |
| [repair](https://github.com/bl4zeh3x/shardcheck/actions/runs/48275047437/attempts/2) | 2 | 1, 1, 2 | 0 | success |
| [stale](https://github.com/bl4zeh3x/shardcheck/actions/runs/48275047197/attempts/1) | 1 | 1, 1, 1 | 1 | failure |
| [stale](https://github.com/bl4zeh3x/shardcheck/actions/runs/48275047197/attempts/2) | 2 | 1, 1, 2 | 2 | failure |
| [stale-passing](https://github.com/bl4zeh3x/shardcheck/actions/runs/48275426561/attempts/1) | 1 | 1, 1, 1 | 0 | failure |
| [stale-passing](https://github.com/bl4zeh3x/shardcheck/actions/runs/48275426561/attempts/2) | 2 | 1, 1, 2 | 2 | failure |
| [wrong-run](https://github.com/bl4zeh3x/shardcheck/actions/runs/48275047271/attempts/1) | 1 | 1, 1, 1 | 2 | failure |
| [wrong-commit](https://github.com/bl4zeh3x/shardcheck/actions/runs/48275047550/attempts/1) | 1 | 1, 1, 1 | 2 | failure |
| [producer-failed](https://github.com/bl4zeh3x/shardcheck/actions/runs/48275047202/attempts/1) | 1 | 1, 1, 1 | 2 | failure |
| [cancel](https://github.com/bl4zeh3x/shardcheck/actions/runs/48275047183/attempts/1) | 1 | Manifest refused | 3 | cancelled |

The repaired run used the original artifacts for shards one and two and the new artifact for shard three. The collector selected attempts `[1, 1, 2]` and staged three reports. The full rerun selected attempts `[2, 2, 2]`.

In the stale-passing run, shard three first uploaded a passing report and then failed in a separate step. When the failed job ran again, it produced no new artifact. The earlier passing report was still available. ShardCheck ignored that report and returned exit 2 for the missing attempt-two shard.

In the partial reruns, the GitHub jobs endpoint listed retained shards under the second attempt with different job IDs. Their start timestamps were unchanged and preceded the second attempt. The collector used the original producer attempt outputs and the artifact identities it selected. The verifier does not derive shard attempts from job IDs.

The wrong-run and wrong-commit cases use deliberately mislabeled receipts uploaded by the hosted workflow. The cancellation case used GitHub cancellation during a running producer. Its collector rejected the cancelled producer and the workflow concluded cancelled.

These are controlled integration results. The shell check matched the CLI on correctness in this matrix. ShardCheck packages manifest creation, structured diagnostics, and publisher staging in one CLI. Usage in production and adoption by independent teams remain unmeasured. See the [trust boundary](SECURITY.md) and the [workflow and reproduction steps](PRIVATE_VALIDATION.md).

The first nine runs used commit `1e49053`. The stale-passing run used commit `c00732a`, which added that scenario without changing the validator implementation.
