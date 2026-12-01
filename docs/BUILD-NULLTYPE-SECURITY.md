# Building the NullType-fix + security jar

These steps build `gluten-velox-bundle-spark3.2.1_2.12-linux_amd64-1.5.0-rhel8-nulltype-fix-security.jar`. They start from the official Apache Gluten 1.5.0 source release and apply three sets of changes:

| Change | File | What it does |
|---|---|---|
| Spark 3.2.1 compatibility | [`build/spark-3.2.1-compat.patch`](../build/spark-3.2.1-compat.patch) | Fixes the 3.2.1 / 3.2.2 API differences; see [BUILD.md](BUILD.md) |
| NullType in `first()`/`last()` | [`build/velox-unknown-first-last.patch`](../build/velox-unknown-first-last.patch) | Upstream Velox commit [2cd961b5](https://github.com/facebookincubator/velox/commit/2cd961b5b22998e8c8d3cdfd9ca0c9a5ffbee81d) (PR #19524) on top of Velox `gluten-1.5.0` (657a00386d35). Only the `velox/functions/` parts are applied |
| Security upgrades | [`build/security-dependency-upgrades.patch`](../build/security-dependency-upgrades.patch) | protobuf 3.23.4 → 3.25.9, shaded guava 32.1.1 → 33.8.0-jre, shaded gson 2.2.4 → 2.8.9. See [SECURITY-REPORT.md](../SECURITY-REPORT.md) |

The jar is made of:

- **Java/Scala classes:** Gluten 1.5.0 rebuilt against Spark 3.2.1, with the security upgrades
- **Native libraries** (`linux/amd64/libgluten.so`, `libvelox.so`): built from Gluten 1.5.0 plus the Velox patch, in `apache/gluten:vcpkg-centos-7` (GCC 11, glibc 2.17), the image the official release uses
- **Arrow classes and Arrow JNI libraries** (`org/apache/arrow/**`, `x86_64/*.so`): the unchanged files from the official 1.5.0 release, as in [BUILD.md](BUILD.md)

## 0. Source

```bash
curl -LO https://archive.apache.org/dist/incubator/gluten/1.5.0-incubating/apache-gluten-1.5.0-incubating-src.tar.gz
curl -LO https://archive.apache.org/dist/incubator/gluten/1.5.0-incubating/apache-gluten-1.5.0-incubating-src.tar.gz.sha512
sha512sum -c apache-gluten-1.5.0-incubating-src.tar.gz.sha512   # e17af963...619015d
curl -LO https://archive.apache.org/dist/incubator/gluten/1.5.0-incubating/apache-gluten-1.5.0-incubating-bin-spark-3.2.tar.gz
tar xzf apache-gluten-1.5.0-incubating-bin-spark-3.2.tar.gz      # official jar, needed for its Arrow files
```

## 1. Native libraries (C++, takes hours)

```bash
docker volume create gluten-native-vol
cat apache-gluten-1.5.0-incubating-src.tar.gz | docker run --rm -i -v gluten-native-vol:/src alpine \
  sh -c 'tar xzf - -C /src --strip-components=1'

docker run -d --name gluten-native-build -e NUM_THREADS=2 -e VCPKG_MAX_CONCURRENCY=2 \
  -e CCACHE_DIR=/src/.ccache -v gluten-native-vol:/src -v $PWD/build:/build:ro \
  apache/gluten:vcpkg-centos-7 bash /build/native-build.sh
```

[`build/native-build.sh`](../build/native-build.sh) clones Velox at tag `gluten-1.5.0` and checks the commit hash. It applies the Velox patch and runs Gluten's own `dev/builddeps-veloxbe.sh` with the release build's options (vcpkg, S3/GCS/HDFS/ABFS on). The results are `/src/cpp/build/releases/libgluten.so` and `libvelox.so`.

Practical notes from building on a 16 GB machine (Docker had 7.4 GB):

- Some Velox files need close to 5 GB each to compile. Use `NUM_THREADS=2` or less, and stop the machine sleeping during the build. The script compiles the aggregate-function files one at a time.
- vcpkg builds about 138 C++ dependencies from source first, unless the image's binary cache matches.
- If the build is interrupted, `docker start gluten-native-build` resumes it. Recreate the container with **the same settings**, or Velox may recompile from scratch.

## 2. Java/Scala (about 10 minutes)

Same as [BUILD.md](BUILD.md) steps 2–4, with the security patch applied as well:

```bash
tar xzf apache-gluten-1.5.0-incubating-src.tar.gz && mv incubator-gluten-1.5.0 gluten-src
cd gluten-src && git apply ../build/spark-3.2.1-compat.patch && cd ..
# copy gluten-src into a volume and build the patched arrow-dataset exactly as in BUILD.md, then:
docker run --rm -m 5g -e MAVEN_OPTS=-Xmx3g -v gluten-src-vol:/src -v gluten-m2:/root/.m2 \
  -v $PWD/build:/sec:ro maven:3.9-eclipse-temurin-8 bash /sec/mvn-build-security.sh
```

[`build/mvn-build-security.sh`](../build/mvn-build-security.sh) applies `security-dependency-upgrades.patch` and runs a clean Maven build. It then prints which versions of guava, gson and protobuf were resolved. Expected: `guava:33.8.0-jre`, `gson:2.8.9`, and generated sources marked `Protobuf Java Version: 3.25.9`.

## 3. Assemble

```bash
docker run --rm -v gluten-src-vol:/src:ro -v $PWD:/o alpine \
  cp /src/package/target/gluten-velox-bundle-spark3.2_2.12-linux_amd64-1.5.0.jar /o/rebuilt.jar
mkdir -p new-so && docker run --rm -v gluten-native-vol:/src:ro -v $PWD/new-so:/o alpine \
  cp /src/cpp/build/releases/libgluten.so /src/cpp/build/releases/libvelox.so /o/

# Java classes + official Arrow classes and JNI libraries
python3 build/assemble_jar.py rebuilt.jar gluten-velox-bundle-spark3.2_2.12-linux_amd64-1.5.0.jar step1.jar
# + the native libraries with the NullType fix
python3 build/assemble_fix_jar.py step1.jar new-so \
  gluten-velox-bundle-spark3.2.1_2.12-linux_amd64-1.5.0-rhel8-nulltype-fix-security.jar
```

## 4. Test

```bash
tests/run-local.sh /path/to/gluten-velox-bundle-spark3.2.1_2.12-linux_amd64-1.5.0-rhel8-nulltype-fix-security.jar
```

This runs the three test scripts in [`tests/`](../tests) with `spark-submit --master local[4]`. Each script exits 0 on success. Every query is compared with plain Spark (Gluten disabled) in the same session, and the aggregate tests also check that the work ran in Velox. Run it on a machine with Spark 3.2.1 and JDK 8, such as the image built from [`docker/Dockerfile`](../docker/Dockerfile).
