# Phase 11 — acceptance test and cleanup

Goal: show the platform works from a cold start across all three stacks, prove
the template's own update mechanism (`copier update`) works, and remove every
demo/acceptance artefact left over from Phases 6–9.

## Scope decisions (vs. the original runbook)

The original plan's Phase 11 "template update drill" assumed a tagged
`v0.1.0`/`v0.1.1` release and a `devkit new` default source switched to
`gh:negrodario/devkit`. Neither exists yet: `docs/scaffold.md` explicitly
defers that switch as a follow-up, and `devkit new` still always renders from
the local checkout (`--vcs-ref=HEAD`), which `copier update` already works
against using the recorded `_commit` SHA — no tag is required for a real
`copier update` test. Phase 11 therefore runs a **local-only drill**: it
clones the factory into a disposable `/tmp/opencode` directory, adds one
harmless shared `just` recipe there, commits locally (never pushed, never
part of `main`), repoints one acceptance project's `_src_path` at that clone,
and runs the real `copier update` against it. This proves the mechanism
without touching `~/Coding/dev/template`, which matters because every other
phase (5–9) fingerprints the whole `template/` tree: a permanent template
edit would invalidate their saved evidence and force redoing their expensive
live checks (signed commits, private repos, green CI, browser HMR) for no
reason connected to Phase 11 itself.

The reboot test (runbook step 11.1) already happened manually before this
phase was implemented; `devkit doctor` confirmed Phases 0–10 still PASS
afterward. Phase 11's own checkpoint additionally re-runs the live Phase 4
Quadlet/Postgres checkpoint (`devkit-pgtest check`) once, post-reboot, as
direct, repeatable evidence that the pod/DB persistence mechanism survived —
not just an inference from unrelated receipts predating the reboot.

## What `just check-acceptance` does

1. **Reboot re-check:** runs the live Phase 4 disposable pod/DB checkpoint
   again (`bin/devkit-pgtest check`) and records its timestamp.
2. **Cold scaffold timing:** `devkit new <stack> acc-<suffix> --no-github`,
   then `just up && just migrate && just test`, timed, for `react-django`
   (`acc-dj`), `next-node` (`acc-nn`), and `react-rust` (`acc-rs`). Each
   elapsed time is recorded against a 10-minute target (printed, not hard
   enforced — environment variance in a cold Rust compile is expected and
   informative, not a reason to fail the whole checkpoint). Pods are stopped
   (`just down`) after timing; the directories are kept for the drill and
   final cleanup.
3. **Template update drill:** against `acc-dj`, using the disposable clone
   described above. Before updating, a local marker line is appended to the
   project's `README.md` (simulating a real local edit). `copier update
   --defaults --skip-tasks --vcs-ref=HEAD` is run inside the project. The
   checkpoint requires: the new `just ports` recipe arrived, the local
   `README.md` marker survived, and no `<<<<<<<` conflict markers exist
   anywhere in the project.
4. Saves evidence (timings, drill result, reboot-recheck timestamp) and
   prints the cleanup commands for you to run.

## Cleanup (YOU)

`just check-acceptance`'s own evidence is not enough for the gate: `devkit
doctor` additionally requires, live, that no `projects/demo-*` or
`projects/acc-*` directory remains locally, that no `demo-*`/`acc-*`
repository remains under `github.com/negrodario`, and that the `gh` token no
longer carries `delete_repo`. None of that is automatable — deleting a
repository and granting/dropping an OAuth scope both need your explicit
browser/CLI confirmation:

```sh
cd ~/Coding/dev
for p in $(ls projects | grep -E '^(demo|acc)-'); do devkit rm "$p" --volumes; done
gh auth refresh -h github.com -s delete_repo        # browser
gh repo list negrodario --json name -q '.[].name' | grep -E '^(demo|acc)-'   # review first!
gh repo delete negrodario/<name> --yes               # one by one, after review
gh auth refresh -h github.com --remove-scopes delete_repo
podman volume prune                                  # review the list first
devkit doctor
```

`devkit rm` never deletes the GitHub repository itself — only `gh repo
delete` does, and only after you've reviewed the exact list. Volumes named
for a specific project are already removed by `devkit rm <name> --volumes`;
`podman volume prune` is for any other dangling, unnamed volumes and is a
judgment call, not something the gate verifies.

## Daily commands

```sh
just check-acceptance    # live: reboot re-check, three timed cold scaffolds, update drill
devkit doctor             # Phase 11 row: read-only re-check of the saved evidence + cleanup state
```
