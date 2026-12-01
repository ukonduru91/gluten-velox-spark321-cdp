#!/usr/bin/env bash
# Rebuild Gluten 1.5.0 native libs (libvelox.so, libgluten.so) with the Velox UNKNOWN first/last fix.
# Runs inside apache/gluten:vcpkg-centos-7 (same image the official 1.5.0 release used, glibc 2.17).
# /src  = Gluten 1.5.0 source release (docker volume), /build = this folder (read-only)
set -eo pipefail
source /opt/rh/devtoolset-11/enable
source /opt/rh/rh-git227/enable
export NUM_THREADS=${NUM_THREADS:-3}
cd /src
V=/src/ep/build-velox/build/velox_ep
if [ ! -d $V/.git ]; then
  # oap-project/velox tag gluten-1.5.0 = 657a00386d35c53a7828544f9d35af35b1aa42c7 (the Velox of official Gluten 1.5.0)
  git clone https://github.com/oap-project/velox.git -b gluten-1.5.0 $V
  cd $V
  test "$(git rev-parse HEAD)" = 657a00386d35c53a7828544f9d35af35b1aa42c7
  git submodule update --init --recursive
  # facebookincubator/velox 2cd961b5b22998e8c8d3cdfd9ca0c9a5ffbee81d (PR #19524), code + tests only
  git apply --include='velox/functions/*' /build/velox-19524.patch
  git -c user.name=build -c user.email=build@local commit -qam "Backport velox#19524: UNKNOWN in Spark first/last"
  cd /src
fi
grep -q "case TypeKind::UNKNOWN" $V/velox/functions/sparksql/aggregates/FirstLastAggregate.cpp
# Low-memory resume: aggregate files need up to ~5 GB each, so compile what is left of them one at a time.
B=$V/_build/release
if [ -f $B/build.ninja ]; then
  OBJS=$(cd $B && ninja -t targets all | cut -d: -f1 | grep -E '(sparksql|prestosql)/aggregates/[^/]*[.]cpp[.]o$')
  echo "== low-memory pass: $(echo "$OBJS" | wc -w) aggregate objects (finished ones are skipped)"
  [ -z "$OBJS" ] || (cd $B && ninja -j1 $OBJS)
  echo "== low-memory pass done"
fi
# --velox_branch that doesn't exist upstream => get_velox.sh keeps our prepared source (no reset/checkout)
./dev/builddeps-veloxbe.sh --enable_vcpkg=ON --build_arrow=OFF --build_tests=OFF --build_benchmarks=OFF \
  --build_examples=OFF --enable_s3=ON --enable_gcs=ON --enable_hdfs=ON --enable_abfs=ON \
  --num_threads=$NUM_THREADS --velox_branch=local-unknown-firstlast-backport
ls -la /src/cpp/build/releases/
