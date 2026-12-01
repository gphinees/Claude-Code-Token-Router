#!/bin/sh
# Fetch the real-repo fixture (psf/requests, Apache-2.0) outside the repository.
set -e
DEST="${1:-/tmp/trbench-requests}"
rm -rf "$DEST" && git clone -q --depth 1 https://github.com/psf/requests "$DEST" && rm -rf "$DEST/.git"
echo "$DEST"
