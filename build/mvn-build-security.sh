#!/usr/bin/env bash
# Rebuild Gluten 1.5.0 Java/Scala for Spark 3.2.1 with the security dependency upgrades.
set -eo pipefail
cd /src
if ! grep -q "<protobuf.version>3.25.9</protobuf.version>" pom.xml; then
  command -v patch >/dev/null || (apt-get -qq update && apt-get -qq install -y patch >/dev/null)
  patch -p1 < /sec/security-dependency-upgrades.patch
fi
mvn -B -T 2 clean package \
  -Pbackends-velox -Pspark-3.2 -Dspark.version=3.2.1 -Darrow-gluten.version=15.0.0 \
  -DskipTests -Dspotless.check.skip=true -Dspotless.apply.skip=true -Dscalastyle.skip=true -Dcheckstyle.skip=true \
  -Daether.connector.http.retryHandler.count=10 -Daether.connector.requestTimeout=300000
mvn -B -q org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree -pl package -Pbackends-velox -Pspark-3.2 \
  -Dspark.version=3.2.1 -Darrow-gluten.version=15.0.0 \
  -Dincludes=com.google.guava:guava,com.google.protobuf,com.google.code.gson -DoutputFile=/tmp/t.txt && cat /tmp/t.txt
ls -la package/target/*.jar
