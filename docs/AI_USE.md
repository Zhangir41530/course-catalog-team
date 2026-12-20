# Use of AI assistants

The specification allows AI assistants, on two conditions: their use is described here, and
every team member can explain the code they submit (section 7.2).

| Where | Assistant | What it did | What we did ourselves |
| --- | --- | --- | --- |
| Stage 1: first version of `api/`, `web/`, `check_all.py`, Docker files and docs | Claude (Anthropic) | generated the code from the specification on our request | ran the project, checked it with check_all.py and CI, reviewed the code in pull requests #1–#3; no manual changes yet |
| Stage 2: lessons, video upload, admin pages, `docs/PROPOSAL.md`, checks for VID and SEC-14 | Claude (Anthropic) | generated the code from the specification on our request | ran the project, checked it with check_all.py and CI, reviewed the code in pull requests #1–#3; no manual changes yet |

Rules we follow:

- AI output is a draft: whoever opens the pull request reads every line and can explain it;
- no secrets, keys or personal data are pasted into an assistant;
- each later use is added to the table above (date, files, what was changed by hand).
