#!/bin/bash
set -euo pipefail

# Default to current directory if GITHUB_WORKSPACE not set
BASE=${GITHUB_WORKSPACE:-$(pwd)}/addon-hyperhdr
FILE="${BASE}/config.yaml"

# Check if config.yaml exists
if [[ ! -f "$FILE" ]]; then
    echo "ERROR: config.yaml not found at: $FILE" >&2
    echo "Please run from repository root or set GITHUB_WORKSPACE" >&2
    exit 1
fi

# Read the one expected top-level YAML version line.
version_line_count=$(grep -cE '^version: "[^"]+"$' "$FILE" || true)
if [[ "$version_line_count" -ne 1 ]]; then
    echo "ERROR: Expected exactly one top-level version line in: $FILE" >&2
    exit 1
fi

version_line=$(grep -E '^version: "[^"]+"$' "$FILE")
CURRENT="${version_line#version: \"}"
CURRENT="${CURRENT%\"}"
echo "Current version: ${CURRENT}"

# Only write to GITHUB_ENV if it exists (GitHub Actions environment)
if [[ -n "${GITHUB_ENV:-}" ]]; then
    echo "VERSION=${CURRENT}" >> "$GITHUB_ENV"
else
    echo "Local mode: GITHUB_ENV not set, skipping environment export"
    export VERSION="$CURRENT"
fi

# HyperHDR tags stable releases as vX.Y.Z.0; betas carry a suffix and are
# sometimes not marked as prereleases, so match the tag pattern explicitly.
STABLE_TAG_PATTERN='^v[0-9]+\.[0-9]+\.[0-9]+\.0$'

# Function to get latest stable release using GitHub API with fallback
get_latest_release() {
    local api_url="https://api.github.com/repos/awawa-dev/HyperHDR/releases?per_page=30"
    local git_repo="https://github.com/awawa-dev/HyperHDR.git"
    local tag_name=""

    echo "Fetching latest stable release from GitHub API..." >&2

    # Try GitHub API first (more reliable)
    local releases_json
    if releases_json=$(curl -s --fail --connect-timeout 10 --max-time 30 "$api_url"); then
        tag_name=$(jq -r --arg pattern "$STABLE_TAG_PATTERN" \
            '[.[] | select(.draft == false and .prerelease == false and (.tag_name | test($pattern)))][0].tag_name // empty' \
            <<< "$releases_json")
        if [[ -n "$tag_name" ]]; then
            echo "Found release via API: ${tag_name}" >&2
        fi
    fi

    if [[ -z "$tag_name" ]]; then
        echo "API failed, falling back to git ls-remote..." >&2
        tag_name=$(git ls-remote --tags --refs "$git_repo" | \
            sed 's#.*refs/tags/##' | \
            grep -E "$STABLE_TAG_PATTERN" | \
            sort -t. -k1.2,1n -k2,2n -k3,3n | \
            tail -n1)
        if [[ -n "$tag_name" ]]; then
            echo "Found release via git: ${tag_name}" >&2
        fi
    fi

    if [[ -z "$tag_name" ]]; then
        echo "ERROR: Failed to fetch latest stable release" >&2
        return 1
    fi

    # Strip the leading v and trailing .0 to get the add-on version (X.Y.Z)
    tag_name="${tag_name#v}"
    echo "${tag_name%.0}"
}

# Function to validate release exists and has required assets
validate_release() {
    local release="$1"
    local required_archs=("x86_64" "aarch64")
    local base_url="https://github.com/awawa-dev/HyperHDR/releases/download/v${release}.0"

    echo "Validating release ${release} has required assets..." >&2

    for arch in "${required_archs[@]}"; do
        local asset_url="${base_url}/HyperHDR-${release}.bookworm-${arch}.tar.gz"
        echo "Checking: ${asset_url}" >&2

        if ! curl --silent --show-error --location --head --fail \
            --connect-timeout 10 --max-time 15 "$asset_url" >/dev/null; then
            echo "ERROR: Required asset not found for ${arch}: ${asset_url}" >&2
            return 1
        fi

        echo "Asset found for ${arch}" >&2
    done
}

# Get latest release
if ! RELEASE=$(get_latest_release); then
    echo "ERROR: Could not determine latest release" >&2
    exit 1
fi

# Export release version
if [[ -n "${GITHUB_ENV:-}" ]]; then
    echo "RELEASE=${RELEASE}" >> "$GITHUB_ENV"
else
    echo "Local mode: Would set RELEASE=${RELEASE}"
    export RELEASE="$RELEASE"
fi

# Validate the release has the required assets
validate_release "$RELEASE"

# Update version if changed
if [[ "$CURRENT" != "$RELEASE" ]]; then
    echo "Updating version from ${CURRENT} to ${RELEASE}"
    
    # In local mode, ask for confirmation before updating
    if [[ -z "${GITHUB_ENV:-}" ]]; then
        echo "Local mode: Would update config.yaml from ${CURRENT} to ${RELEASE}"
        read -p "Continue with update? (y/n): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            echo "Update cancelled by user"
            exit 0
        fi
    fi
    
    # Replace the validated top-level version line in an atomic update.
    temp_file=$(mktemp "${FILE}.tmp.XXXXXX")
    
    if while IFS= read -r line || [[ -n "$line" ]]; do
        if [[ "$line" == "$version_line" ]]; then
            printf 'version: "%s"\n' "$RELEASE"
        else
            printf '%s\n' "$line"
        fi
    done < "$FILE" > "$temp_file"; then
        if mv "$temp_file" "$FILE"; then
            echo "Version updated successfully"
        else
            rm -f "$temp_file"
            echo "ERROR: Failed to update version in config.yaml" >&2
            exit 1
        fi
    else
        rm -f "$temp_file"
        echo "ERROR: Failed to update version in config.yaml" >&2
        exit 1
    fi
else
    echo "Version unchanged: ${CURRENT}"
fi
