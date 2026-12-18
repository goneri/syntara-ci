# v2-workflow-migration.spec.ts: V2 Workflow Schema Migration > creates and saves all v2 control flow node types

Action: quarantine
Created: 2026-09-09
Issue: AAP-92193
Source: https://konflux-ui.apps.kflux-prd-rh03.nnv1.p1.openshiftapps.com/ns/nexus-tenant/applications/ansible-automation-orchestrator-devel/pipelineruns/automation-orchestrator-ui-tests-devel-pull-request-tpht4/logs?task=run-ao-ui-tests

# workflow-import-export.spec.ts

Action: quarantine
Re-quarantine of the whole spec (previously quarantined for 11-31% flake rate; loginAs fixture race / insufficient waitForUIReady guards). Auto-dropped by the 10-day-window cleanup, failed again in CI.
Created: 2026-09-09
Issue: AAP-92036
Source: https://github.com/syntara-orchestration/syntara/actions/runs/34364593064/job/102512411003

# group-membership.spec.ts: Group Detail — Member add/remove (typeahead) > add and remove a member from the group detail

Action: quarantine
Created: 2026-09-09
Issue: AAP-92194
Source: https://konflux-ui.apps.kflux-prd-rh03.nnv1.p1.openshiftapps.com/ns/nexus-tenant/applications/ansible-automation-orchestrator-devel/pipelineruns/automation-orchestrator-ui-tests-devel-pull-request-k29nj/logs?task=run-ao-ui-tests

# service-accounts-assignments.spec.ts: UI-10: Cross-Project Role Assignment > assigns a project-scoped role from a different project

Action: quarantine
Created: 2026-09-10
Issue: AAP-92371

# workflows/approval-pending-badge.spec.ts: Approval Pending Badge > shows "Pending approval" badge in all three locations when execution has pending approval

Action: quarantine
Created: 2026-09-10
Issue: AAP-92372

# workflows/approval-workflow-e2e.spec.ts: Approval Workflow E2E > view pending approval with previous step output

Action: quarantine
Created: 2026-09-10
Issue: AAP-92373

# workflows/approvals.spec.ts: Approval Workflow Operations > UI-29: self-contained approve flow via approvals queue

Action: quarantine
Created: 2026-09-10
Issue: AAP-92374

# ai-agent-node.spec.ts: AI Agent Node @pr-check > AI Agent node persists prompt after save/reload

Action: quarantine
Created: 2026-09-01
Issue: AAP-90922
Source: https://github.com/syntara-orchestration/syntara/actions/runs/35767752526/job/106883922434

# converge-node.spec.ts: Converge Node - E2E Tests > Timeout configuration > Enable timeout and configure units

Action: quarantine
Created: 2026-09-22
Issue: AAP-93987
Source: https://github.com/syntara-orchestration/syntara/actions/runs/35774737188/job/106907244077

# workflows/approval-multi-navigation.spec.ts: multi-approval navigation: Previous/Next buttons and deep-link counter

Action: quarantine
Created: 2026-09-22
Issue: AAP-93988
Source: https://github.com/syntara-orchestration/syntara/actions/runs/35774737188/job/106907244077

# workflows/retry-execution.spec.ts: Retry Execution > Execution detail page > retry button is visible for a completed execution

Action: quarantine
Created: 2026-09-22
Issue: AAP-93989
Source: https://github.com/syntara-orchestration/syntara/actions/runs/35774737188/job/106907244077

# configuration-navigation.spec.ts: Configuration Navigation & Tabs > opens an Integrations sub-navigation link in a new tab on modified click

Action: quarantine
Reason: Modified click timed out waiting for the new page.
Created: 2026-12-09
Issue: [AAP-105522](https://redhat.atlassian.net/browse/AAP-105522)
Source: https://app.currents.dev/run/bfaff6bd4f561401

# identity-provider-cancel-navigation.spec.ts: Add OIDC provider Cancel navigation > modified click opens authentication in a new tab and preserves the form

Action: quarantine
Reason: Modified click timed out waiting for the authentication page.
Created: 2026-12-09
Issue: [AAP-105522](https://redhat.atlassian.net/browse/AAP-105522)
Source: https://app.currents.dev/run/dcf609080b3a1d4

# pagination.spec.ts: Pagination Navigation — Workflows > next/previous page buttons navigate between pages

Action: quarantine
Reason: Setup failed because no workflows were available.
Created: 2026-12-09
Issue: [AAP-105523](https://redhat.atlassian.net/browse/AAP-105523)
Source: https://app.currents.dev/run/7b39a701abd8c6db

# pagination.spec.ts: Pagination Footer — Integrations > pagination footer is visible

Action: quarantine
Reason: Integration seeding returned a retryable HTTP 500.
Created: 2026-12-09
Issue: [AAP-105525](https://redhat.atlassian.net/browse/AAP-105525)
Source: https://app.currents.dev/run/7b39a701abd8c6db

# pagination.spec.ts: Pagination Footer — Integrations > per-page dropdown shows page size options

Action: quarantine
beforeEach failed: the Integrations page heading never appeared within its 10s budget — the browser session issued no GET /api/v1/integrations at all, so the route did not render rather than the API erroring (sibling AAP-105525 is the seeding failure). The Users Tab equivalent of this test passed in the same run.
Created: 2026-12-10
Issue: [AAP-105726](https://redhat.atlassian.net/browse/AAP-105726)
Source: https://github.com/syntara-orchestration/syntara/actions/runs/48593509598/job/149325657380

# task-agent-structured-output.spec.ts: Task Agent Structured Output > empty schema is valid (optional field)

Action: quarantine
Reason: Setup could not determine the builder project.
Created: 2026-12-09
Issue: [AAP-105524](https://redhat.atlassian.net/browse/AAP-105524)
Source: https://app.currents.dev/run/7b39a701abd8c6db

# workflows/retry-from-failure-live.spec.ts: Retry from failure — real backend > retry override changes the failed run only and the real retry reuses upstream output @pr-check

Action: quarantine
Reason: Retried execution remained running past the 90-second wait.
Created: 2026-12-09
Issue: [AAP-105527](https://redhat.atlassian.net/browse/AAP-105527)
Source: https://app.currents.dev/run/5923dc474e249535

# workflows/retry-from-failure-live.spec.ts: Retry from failure — real backend > real failed run shows the backend retry plan and cancel preserves the source run

Action: quarantine
Reason: CI failure reported; underlying cause not yet determined.
Created: 2026-12-09
Issue: [AAP-105565](https://redhat.atlassian.net/browse/AAP-105565)

# group-membership.spec.ts: User Detail — Group Membership > add to group button is available on user groups tab

Action: quarantine
Reason: CI failure reported; underlying cause not yet determined.
Created: 2026-12-09
Issue: [AAP-105566](https://redhat.atlassian.net/browse/AAP-105566)

# workflows/approvals.spec.ts: Approval Workflow Operations > user selects all filtered approvals using the header checkbox

Action: quarantine
Reason: CI failure reported; underlying cause not yet determined.
Created: 2026-12-09
Issue: [AAP-105567](https://redhat.atlassian.net/browse/AAP-105567)

# workflows/retry-from-failure-live.spec.ts: Retry from failure — real backend > canvas selection does not narrow real failed points

Action: quarantine
Reason: CI failure reported; underlying cause not yet determined.
Created: 2026-12-10
Issue: [AAP-105702](https://redhat.atlassian.net/browse/AAP-105702)

# credential-dynamic-forms.spec.ts: Dynamic Credential Form Rendering > HTTP Basic Auth: validation shows errors for required fields

Action: quarantine
The check never reached its named assertions: the credential-type dropdown option matching /^HTTP Basic Auth/ never became clickable and the test burned its full 120s budget in the selector helper. Both siblings using the same dropdown and locator passed in the same run.
Created: 2026-12-10
Issue: [AAP-105733](https://redhat.atlassian.net/browse/AAP-105733)
Source: https://github.com/syntara-orchestration/syntara/actions/runs/48610381293/job/149386540558

# workflows.spec.ts: user searches, views, and deletes a workflow

Action: quarantine
The 6-char name-filter suffix can look like scientific notation (e.g. 7e4986), which TanStack Router parses as a number, so the filter matches no rows. Workaround in progress in syntara#1801 (filter by the full generated workflow name).
Created: 2026-12-18
Issue: [AAP-106630](https://redhat.atlassian.net/browse/AAP-106630)
Source: https://github.com/syntara-orchestration/syntara/actions/runs/50317368596/job/155216498245

# workflows/approvals.spec.ts: user filters approvals by name and status

Action: quarantine
Reason: CI failure reported (Konflux UI test pipeline failed with an error, not an assertion failure); underlying cause not yet determined.
Created: 2026-12-16
Source: https://github.com/syntara-orchestration/syntara/pull/1768
