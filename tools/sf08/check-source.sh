#!/bin/sh
# Keep frozen evidence bound to the approved source until SF-08 transitions.
set -eu
source_repo=$(jq -er '.properties.source.properties.repository.const | strings | select(length > 0)' docs/bootstrap/sf-08/release-manifest.schema.json)
test "${GITHUB_REPOSITORY:?}" = "$source_repo" || {
  echo "SF-08 source identity needs review" >&2
  exit 1
}
