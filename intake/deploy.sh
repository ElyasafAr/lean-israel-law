#!/usr/bin/env bash
# Called only in the GitHub environment restricted to pushes on protected main.
set -euo pipefail
: "${RAILWAY_TOKEN:?Missing production secret}" "${BUNDLE:?Missing release bundle}"
test "$GITHUB_REF" = refs/heads/main
test "$GITHUB_EVENT_NAME" = push
test "$GITHUB_REPOSITORY" = matanpaul/lean-israel-law
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
main=$(git ls-remote --exit-code https://github.com/matanpaul/lean-israel-law.git refs/heads/main | cut -f1)
if [[ "$GITHUB_SHA" != "$main" ]]; then
    echo "A newer main revision has its own checks. Skipping this outdated release."
    exit 0
fi
target=(--service volunteer --environment production)
releases() {
    railway deployment list "${target[@]}" --limit 5 --json
}
# A busy queue can merge hundreds of drafts without changing the running app.
digest=$(cd "$BUNDLE" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -d' ' -f1)
active=$(releases | jq -r '[.[] | select(.status == "SUCCESS")][0].meta.cliMessage // ""')
if [[ "$active" == "workspace $digest "* ]]; then
    echo "The running workspace already has these inputs."
else
    label="workspace $digest $GITHUB_SHA $GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
    railway up "$BUNDLE" --path-as-root "${target[@]}" --detach --message "$label"
    for ((i=0; i<90; i++)); do
        state=$(releases | jq -r --arg label "$label" '[.[] | select(.meta.cliMessage == $label)][0].status // "PENDING"')
        case "$state" in
            SUCCESS) break ;;
            FAILED|CRASHED|REMOVED|SKIPPED|CANCELED) echo "Deployment $state"; exit 1 ;;
        esac
        sleep 8
    done
    [[ "$state" == SUCCESS ]] || { echo "Timed out waiting for release"; exit 1; }
fi
curl --fail --silent --show-error --max-time 20 --retry 3 https://volunteer-production-9d45eae4.up.railway.app/mode |
    jq -e '.preview == false' >/dev/null
echo "Workspace ready for $GITHUB_SHA"
