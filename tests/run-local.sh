#!/usr/bin/env bash
# Run the regression tests for a Gluten bundle on Spark 3.2.1 in local mode.
# usage: tests/run-local.sh <gluten-bundle.jar>
# Needs spark-submit (Spark 3.2.1) and JDK 8 on PATH. Exit code 0 = all tests passed.
set -uo pipefail
JAR=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
HERE=$(cd "$(dirname "$0")" && pwd)
rc=0
for t in test_nulltype_first.py test_window.py test_protobuf_json.py; do
  echo "=== $t"
  spark-submit --master 'local[4]' --driver-memory 2g \
    --conf spark.plugins=org.apache.gluten.GlutenPlugin \
    --conf spark.memory.offHeap.enabled=true --conf spark.memory.offHeap.size=2g \
    --conf spark.sql.shuffle.partitions=8 \
    --conf spark.shuffle.manager=org.apache.spark.shuffle.sort.ColumnarShuffleManager \
    --jars "$JAR" --conf spark.driver.extraClassPath="$JAR" \
    "$HERE/$t" 2>/dev/null | grep -E '^(PASS|FAIL|OK|MISMATCH|ERROR|RESULT|json_chars|WholeStage)'
  s=${PIPESTATUS[0]}
  [ "$s" -ne 0 ] && rc=1
done
echo "exit=$rc"
exit $rc
