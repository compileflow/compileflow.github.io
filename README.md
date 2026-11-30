# CompileFlow website deployment

This repository publishes the CompileFlow project website at https://compileflow.github.io/.
All website content, documentation and Workbench source are maintained in alibaba/compileflow.
The source lock selects the exact source commit. The current channel is preview.
The workflow validates and builds that revision before publishing it. Update the lock through a reviewed commit to publish a different revision.
A stable deployment requires a published non-prerelease GitHub release with an exact matching tag and source commit.
