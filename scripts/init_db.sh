#!/usr/bin/env sh
set -eu
python -m saathi_db.init_db "$@"
