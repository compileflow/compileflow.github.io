# CompileFlow website deployment

This repository publishes the CompileFlow project website at https://compileflow.github.io/.
All website content, documentation and Workbench source are maintained in alibaba/compileflow.
The source lock selects the exact source commit. The current channel is preview.
The workflow audits, validates and builds that revision before publishing it. Update the lock through a reviewed commit to publish a different revision.
A stable deployment requires a published non-prerelease GitHub release with an exact matching tag and source commit.

Keep the preview source branch synchronized with the reviewed upstream mainline before advancing the lock. Do not label an unreleased SNAPSHOT as stable. Rollback is a deliberate reviewed change to the exact source lock, not a floating branch reference.

## Preview updates

From a clean checkout of this site's main branch, use Python 3, Git and the GitHub CLI with your existing maintainer account.

1. Run `python3 preview.py` to compare the local preview lock with the current CompileFlow master. This command makes no changes.
2. Review the linked source diff. Use `python3 preview.py --publish <full-commit-sha>` only for the revision you approved. It signs off and pushes a commit containing just the source lock.
3. Check the [deployment](https://github.com/compileflow/compileflow.github.io/actions/workflows/pages.yml) and the [public revision](https://compileflow.github.io/release.json). A lock change by itself does not prove that deployment succeeded.

The helper requires passing Website CI, repository hygiene and CodeQL runs on the selected master commit. It also checks Workbench CI when triggered. If a documentation or site build did not run, dispatch Website CI on master before trying again. A newer master revision requires a fresh review.

For a rollback or a stable release, review and commit the exact lock separately. A rejected push leaves the local commit for inspection. Fetch the latest main branch and reconcile it before publishing again. Deploy from the latest site revision to avoid overwriting a newer lock.
