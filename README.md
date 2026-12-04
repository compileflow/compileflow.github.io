# CompileFlow website deployment

This repository publishes the CompileFlow project website at https://compileflow.github.io/.
All website content, documentation and Workbench source are maintained in alibaba/compileflow.
The source lock selects the exact source commit. The current channel is preview.
The workflow audits, validates and builds that revision before publishing it. Update the lock through a reviewed commit to publish a different revision.
A stable deployment requires a published non-prerelease GitHub release with an exact matching tag and source commit.

Keep the preview source branch synchronized with the reviewed upstream mainline before advancing the lock. Do not label an unreleased SNAPSHOT as stable. Rollback is a deliberate reviewed change to the exact source lock, not a floating branch reference.
