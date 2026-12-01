# Security report: Gluten 1.5.0 + Velox bundle for Spark 3.2.1

This report covers the Checkmarx scan (SAST, SCA, IaC, container and API) of `gluten-velox-bundle-spark3.2.1_2.12-linux_amd64-1.5.0-rhel8-nulltype-fix.jar`, run on 30 Nov 2026. It shows what the new jar fixes and what it does not.

| | |
|---|---|
| Jar scanned | `gluten-velox-bundle-spark3.2.1_2.12-linux_amd64-1.5.0-rhel8-nulltype-fix.jar` |
| New jar | `gluten-velox-bundle-spark3.2.1_2.12-linux_amd64-1.5.0-rhel8-nulltype-fix-security.jar` |
| Source change | [`build/security-dependency-upgrades.patch`](build/security-dependency-upgrades.patch): two `pom.xml` files, no Java/Scala/C++ code |
| Functional changes | None intended. The one behaviour change is described under [Behaviour change](#behaviour-change) |

## Summary

Checkmarx reported **121 findings** (13 critical, 54 high, 54 medium). All of them are SCA (third-party library) findings, across 37 library versions. SAST and IaC found nothing.

| Result | Findings | Meaning |
|---|---|---|
| **Fixed** | 2 | The vulnerable library really was in the jar. It has been upgraded |
| **Not fixed: not in the jar** | 119 | No code from the library is in the jar. Checkmarx found it only in a dependency list inside an embedded `pom.xml`, so the jar has nothing to upgrade |
| **Fixed, not in the report** | 1 CVE | The jar bundled protobuf-java **3.23.4**, which is affected by CVE-2024-7254. Checkmarx reported that CVE only against protobuf **2.5.0**, which is not in the jar |

> **A rescan of the new jar will still show most of these findings.** The embedded `pom.xml` files were kept unchanged, so Checkmarx will read the same dependency lists again. This includes `gson 2.2.4` (from Arrow's test dependencies) and `guava 32.1.1-jre` (from the `jimfs` pom), even though the jar now bundles gson 2.8.9 and guava 33.8.0-jre. Each finding below comes with the evidence needed to mark it *Not Exploitable*.

## How each finding was checked

1. **Is the library's code in the jar?** All 13,940 jar entries were listed and searched for each library's Java packages, both in their original location and shaded (`org/apache/gluten/shaded/...`). Only 3 of the 37 reported libraries have any code in the jar: **protobuf-java, Guava and Gson**, all shaded by Gluten.
2. **Which version is bundled?** Checkmarx cannot see the version of a shaded copy. The version was taken from Maven's dependency resolution of the `gluten-package` module and confirmed from the classes. For example, the shaded Gson has exactly the 153 classes of Gson 2.2.4 and none of the classes added in 2.8.x.
3. **Where did the other findings come from?** The jar contains 25 `META-INF/maven/*/pom.xml` files. Resolving each one with Maven (all scopes) reproduces the reported versions. Nearly all of them come from **Apache Arrow 15.0.0's `arrow-dataset` pom, in test scope**: Hadoop 2.7.1, Parquet 1.11.0, Avro 1.11.3 and what they pull in (ZooKeeper, Jetty 6, Netty 3, commons-*, Jackson 1.x and so on). Test dependencies are only used to build and test Arrow. They are never shipped.

## Fixed

| Library (bundled, shaded) | Was | Now | CVE | Severity | Notes |
|---|---|---|---|---|---|
| com.google.code.gson:gson | 2.2.4 | **2.8.9** | CVE-2022-25647 | High | Gson 2.2.4 came in through Spark's `hive-exec` and got shaded. 2.8.9 is the version protobuf-java-util 3.25.9 is built against |
| com.google.guava:guava | 32.1.1-jre | **33.8.0-jre** | CVE-2026-102554 | High | Fixed upstream in 33.7.2 ([GHSA-xxph-c9ww-hj94](https://github.com/google/guava/security/advisories/GHSA-xxph-c9ww-hj94)). 33.8.0 also fixes CVE-2026-118042 ([GHSA-v5x9-67m3-7m56](https://github.com/google/guava/security/advisories/GHSA-v5x9-67m3-7m56)), which is not in the report |
| com.google.protobuf:protobuf-java (+ protobuf-java-util, protoc) | 3.23.4 | **3.25.9** | CVE-2024-7254 | High | Fixed upstream in 3.25.5. Same 3.x major version, so the wire format and generated code stay compatible with the native (C++) side. The other 5 protobuf CVEs in the report only affect versions before 3.21.7, so 3.23.4 was not exposed to them |

All three upgraded jars target Java 8 (class file version 52; Gson's only Java 9 file is an optional `module-info`). Each download was checked against Maven Central's SHA-1.

## Not fixed: library not in the jar

No code from any of these libraries is in the jar, in original or shaded form. They cannot be exploited through this jar, and the jar has nothing to upgrade. "Declared by" names the embedded `pom.xml` whose resolved dependency tree contains that exact version.

At runtime Spark uses the cluster's own Hadoop, Jackson, ZooKeeper and so on. CDP 7.1.7 SP1 ships Hadoop 3.1.1, not 2.7.1. Those cluster libraries are not shipped or changed by this jar, so assess them with a separate scan of CDP.

| Library | Version | Findings | Critical | High | Medium | Declared by (embedded pom) | CVEs |
|---|---|---|---|---|---|---|---|
| com.jamesmurty.utils:java-xmlbuilder | 0.4 | 1 | 1 |  |  | `arrow-dataset`, scope: test | CVE-2014-125087 |
| commons-collections:commons-collections | 3.2.1 | 5 | 4 | 1 |  | `arrow-dataset`, scope: test | CVE-2015-4852, CVE-2015-6420, CVE-2015-7501, CVE-2016-2170, Cx78f40514-81ff |
| org.apache.avro:avro | 1.11.3 | 1 | 1 |  |  | `arrow-dataset`, scope: test | CVE-2024-47561 |
| org.apache.hadoop:hadoop-client-api | 3.3.2 | 2 | 1 |  | 1 | `arrow-dataset`, scope: test | CVE-2022-26612, CVE-2024-23454 |
| org.apache.hadoop:hadoop-common | 2.7.1 | 10 | 3 | 4 | 3 | `arrow-dataset`, scope: test | CVE-2016-3086, CVE-2016-5001, CVE-2016-5393, CVE-2016-6811, CVE-2017-15713, CVE-2018-1296, CVE-2018-8009, CVE-2022-25168, CVE-2022-26612, CVE-2024-23454 |
| org.apache.parquet:parquet-avro | 1.11.0 | 2 | 1 | 1 |  | `arrow-dataset`, scope: test | CVE-2025-30065, CVE-2025-46762 |
| org.apache.zookeeper:zookeeper | 3.4.6 | 6 | 1 | 3 | 2 | `arrow-dataset`, scope: test | CVE-2017-5637, CVE-2018-8012, CVE-2019-0201, CVE-2023-44981, CVE-2026-100235, CVE-2026-24281 |
| org.codehaus.jackson:jackson-mapper-asl | 1.9.13 | 3 | 1 | 2 |  | `arrow-dataset`, scope: test | CVE-2019-10172, CVE-2019-10202, CVE-2026-95155 |
| ch.qos.logback:logback-core | 1.3.14 | 3 |  | 2 | 1 | `arrow-*` (6 modules), scope: test | CVE-2024-12798, CVE-2025-11226, CVE-2026-13006 |
| com.fasterxml.jackson.core:jackson-core | 2.14.2 | 3 |  | 3 |  | not traced to a specific embedded pom.xml | CVE-2025-52999, CVE-2026-18401, CVE-2026-68494 |
| com.google.guava:guava | 30.1.1-android | 2 |  | 2 |  | `flatbuffers-java`, scope: test | CVE-2023-2976, CVE-2026-102554 |
| com.google.protobuf:protobuf-java | 2.5.0 | 6 |  | 5 | 1 | `arrow-dataset` (property `protobuf.version=2.5.0`, test build) | CVE-2015-5237, CVE-2021-22569, CVE-2022-3171, CVE-2022-3509, CVE-2022-3510, CVE-2024-7254 |
| com.sun.jersey:jersey-core | 1.9 | 1 |  | 1 |  | `arrow-dataset`, scope: test | CVE-2014-3643 |
| commons-beanutils:commons-beanutils | 1.7.0 | 2 |  | 2 |  | `arrow-dataset`, scope: test | CVE-2014-0114, CVE-2025-48734 |
| commons-io:commons-io | 2.7 | 1 |  | 1 |  | `arrow-dataset`, scope: test | CVE-2024-47554 |
| io.airlift:aircompressor | 0.21 | 2 |  | 1 | 1 | `arrow-dataset`, scope: test | CVE-2024-36114, CVE-2025-67721 |
| io.netty:netty | 3.6.2.Final | 9 |  | 3 | 6 | not traced to a specific embedded pom.xml | CVE-2014-0193, CVE-2014-3488, CVE-2015-2156, CVE-2019-16869, CVE-2020-11612, CVE-2021-21290, CVE-2021-43797, CVE-2024-47535, CVE-2025-58057 |
| org.apache.commons:commons-compress | 1.4.1 | 6 |  | 4 | 2 | `arrow-dataset`, scope: test (version later overridden by Maven) | CVE-2018-11771, CVE-2021-35515, CVE-2021-35516, CVE-2021-35517, CVE-2021-36090, CVE-2024-25710 |
| org.apache.parquet:parquet-format-structures | 1.11.0 | 1 |  | 1 |  | `arrow-dataset`, scope: test | CVE-2021-41561 |
| org.assertj:assertj-core | 3.24.2 | 1 |  | 1 |  | `arrow-c-data`, scope: test | CVE-2026-24400 |
| org.codehaus.jettison:jettison | 1.1 | 5 |  | 5 |  | `arrow-dataset`, scope: test | CVE-2022-40149, CVE-2022-40150, CVE-2022-45685, CVE-2022-45693, CVE-2023-1436 |
| org.mortbay.jetty:jetty | 6.1.26 | 8 |  | 2 | 6 | `arrow-dataset`, scope: test | CVE-2009-4609, CVE-2009-4610, CVE-2009-4611, CVE-2009-5045, CVE-2009-5046, CVE-2011-4461, CVE-2019-10247, CVE-2021-28169 |
| org.mortbay.jetty:jetty-util | 6.1.26 | 5 |  | 1 | 4 | `arrow-dataset`, scope: test | CVE-2009-1523, CVE-2009-4609, CVE-2009-4610, CVE-2009-4611, CVE-2021-28169 |
| org.xerial.snappy:snappy-java | 1.1.7.3 | 10 |  | 7 | 3 | `arrow-dataset`, scope: test | CVE-2023-34453, CVE-2023-34454, CVE-2023-34455, CVE-2023-43642, CVE-2026-108104, CVE-2026-108106, CVE-2026-116590, CVE-2026-90559, CVE-2026-93451, CVE-2026-93452 |
| ch.qos.logback:logback-classic | 1.3.14 | 3 |  |  | 3 | `arrow-*` (6 modules), scope: test | CVE-2024-12798, CVE-2026-104721, CVE-2026-19880 |
| com.jcraft:jsch | 0.1.42 | 1 |  |  | 1 | `arrow-dataset`, scope: test | CVE-2016-5725 |
| commons-configuration:commons-configuration | 1.6 | 1 |  |  | 1 | `arrow-dataset`, scope: test | CVE-2025-46392 |
| commons-httpclient:commons-httpclient | 3.1 | 3 |  |  | 3 | `arrow-dataset`, scope: test | CVE-2012-5783, CVE-2012-6153, CVE-2020-13956 |
| commons-lang:commons-lang | 2.6 | 1 |  |  | 1 | `arrow-dataset`, scope: test | CVE-2025-48924 |
| commons-net:commons-net | 3.1 | 1 |  |  | 1 | `arrow-dataset`, scope: test | CVE-2021-37533 |
| junit:junit | 4.12 | 1 |  |  | 1 | `slf4j-api`, scope: test | CVE-2020-15250 |
| org.apache.commons:commons-lang3 | 3.12.0 | 1 |  |  | 1 | `arrow-dataset`, scope: test | CVE-2025-48924 |
| org.apache.httpcomponents:httpclient | 4.2.5 | 2 |  |  | 2 | `arrow-dataset`, scope: test (version later overridden by Maven) | CVE-2014-3577, CVE-2020-13956 |
| org.ow2.asm:asm | 9.1 | 5 |  |  | 5 | `flatbuffers-java`, scope: test | CVE-2026-110257, CVE-2026-110258, CVE-2026-110260, CVE-2026-110261, CVE-2026-110263 |
| org.ow2.asm:asm | 9.5 | 5 |  |  | 5 | `jimfs`, scope: test | CVE-2026-110257, CVE-2026-110258, CVE-2026-110260, CVE-2026-110261, CVE-2026-110263 |

The `gson 2.2.4` and `guava 32.1.1-jre` findings counted as fixed above may still be reported after a rescan, for the reason given in the Summary.

## Behaviour change

Gluten converts Substrait plans to and from JSON with protobuf-java-util (`SubstraitPlanPrinterUtil`), which uses Gson. protobuf-java-util 3.23.4 needs Gson 2.8.6 or newer, but the old jar bundled Gson 2.2.4, so turning JSON back into a plan failed:

```
java.lang.NoSuchMethodError: org.apache.gluten.shaded.com.google.gson.JsonParser.parseReader(...)
```

With Gson 2.8.9 this works. Query execution does not use this path; it is a debugging helper. No other behaviour changed in testing (see [Validation](#validation)).

## Other changes in the jar

- **Annotations:** Guava 33 no longer depends on the Checker Framework, so its annotation classes (`org/checkerframework/**`) are no longer bundled, and JSpecify annotations (`org/jspecify/**`) are added. Only 37 bundled classes (in Jimfs) still reference the Checker Framework. `javap` confirms they are type annotations only, which the JVM ignores when the annotation class is missing.
- **Generated code:** the protobuf-generated classes (`io/substrait/proto/**`, `org/apache/gluten/proto/**`) were regenerated with protoc 3.25.9.
- **Unchanged:** all `org/apache/gluten/**` and `org/apache/spark/**` classes, the Arrow classes and native libraries, and the native libraries `libvelox.so` and `libgluten.so` (with the NullType fix). A jar-to-jar comparison found no other differences.

## Not assessed

- **Native code.** `libvelox.so` and `libgluten.so` statically link many C/C++ libraries: folly, boost, Arrow C++, protobuf C++, gRPC, the AWS/Google Cloud/Azure SDKs, curl, OpenSSL and others. Checkmarx reported nothing on them and they were not scanned here. Checking them needs a scanner that reads native binaries or the vcpkg manifest.
- **Libraries Checkmarx did not flag:** Arrow Java 15.0.0, flatbuffers-java 23.5.26, eclipse-collections 11.1.0, jimfs 1.3.0, slf4j-api 1.7.30, error_prone_annotations, j2objc-annotations, failureaccess and jspecify. No separate CVE check was run on them.
- **Cluster testing.** All validation ran in local mode (see below), not on CDP, YARN, HDFS or Kerberos.

## Validation

All tests ran on Apache Spark 3.2.1 in local mode (`local[4]`) on a RHEL 8.10 image with OpenJDK 8, with the jar loaded as the Gluten plugin. Each result was compared with plain Spark (Gluten disabled) in the same session.

| Test | Previous jar | New jar |
|---|---|---|
| `first()`/`last()` on NullType columns: 9 queries, with AQE on and off ([`tests/test_nulltype_first.py`](tests/test_nulltype_first.py)) | 18/18 pass | **18/18 pass**: results match Spark, and the aggregates run in Velox |
| Window functions and other NullType aggregates: 10 queries ([`tests/test_window.py`](tests/test_window.py)) | 10/10 match | **10/10 match**, with the same operators running natively as before |
| Substrait plan to JSON and back, plus native plan parsing ([`tests/test_protobuf_json.py`](tests/test_protobuf_json.py)) | **fails** (`NoSuchMethodError`) | **pass**: the round trip is byte-identical |
| Parquet/ORC benchmark: 5 queries (join, aggregate, window, string functions), 5M rows ([`docker/bench.py`](docker/bench.py)) | 5/5 match Spark | **5/5 match Spark**, with the same native operator counts (9, 16, 6, 8, 8) |

Also verified:
- the jar opens with no CRC errors
- the native libraries are byte-identical to the previous release
- the bundled versions match what Maven resolved (`guava 33.8.0-jre`, `gson 2.8.9`) and the generated sources (`Protobuf Java Version: 3.25.9`)

## Reproduce

See [docs/BUILD-NULLTYPE-SECURITY.md](docs/BUILD-NULLTYPE-SECURITY.md).
