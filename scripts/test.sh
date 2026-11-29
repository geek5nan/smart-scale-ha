#!/bin/sh
# Run the tests against Home Assistant Core in a throwaway uv environment.
#   scripts/test.sh                                   all tests
#   scripts/test.sh tests.test_afu_session            one module
#   scripts/test.sh tests.test_core.CoreTest.test_x   one test
set -eu
cd "$(dirname "$0")/.."
[ $# -eq 0 ] && set -- discover -s tests
export PYTHONPATH="tests${PYTHONPATH:+:$PYTHONPATH}"   # shared helpers such as afu_frames
exec uv run --quiet --managed-python --python 3.14 --with-requirements requirements_test.txt python -m unittest "$@"
