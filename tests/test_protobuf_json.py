"""Exercise the code paths the protobuf / Gson upgrade touches: Substrait plan -> JSON (protobuf-java-util +
Gson), JSON -> plan round trip, and the native plan string (protobuf bytes parsed by Velox C++)."""
import json, sys
from pyspark.sql import SparkSession, functions as F
spark = SparkSession.builder.appName("pb-json").getOrCreate(); spark.sparkContext.setLogLevel("ERROR")
df = (spark.range(0, 10000, 1, 4).select((F.col("id") % 7).alias("k"), F.col("id").alias("v"), F.lit(None).alias("n"))
      .groupBy("k").agg(F.sum("v").alias("s"), F.first("n").alias("f")))
df.collect()
plan = df._jdf.queryExecution().executedPlan()
jvm = spark._jvm
found, seen = [], set()
def walk(p, depth=0):
    if p is None or depth > 60: return
    h = jvm.System.identityHashCode(p)
    if h in seen: return
    seen.add(h)
    name = p.getClass().getSimpleName()
    if name == "WholeStageTransformer": found.append(p)
    kids = []
    if name == "AdaptiveSparkPlanExec": kids.append(p.executedPlan())
    if name.endswith("QueryStageExec"): kids.append(p.plan())
    it = p.children().iterator()
    while it.hasNext(): kids.append(it.next())
    for c in kids: walk(c, depth + 1)
walk(plan)
ok = bool(found)
print("WholeStageTransformers:", len(found))
for w in found[:3]:
    js = w.substraitPlanJson()
    doc = json.loads(js)                                   # protobuf-java-util printer + Gson output
    back = jvm.org.apache.gluten.utils.SubstraitPlanPrinterUtil.jsonToSubstraitPlan(js)   # JsonFormat parser (Gson)
    same = back.toByteArray() == w.substraitPlan().toProtobuf().toByteArray()
    native = w.nativePlanString(True)                      # protobuf bytes -> Velox
    print(f"json_chars={len(js)} top_keys={sorted(doc)[:3]} roundtrip_identical={same} native_plan_lines={len(native.splitlines())}")
    ok &= same and len(native) > 0
print("RESULT:", "PASS" if ok else "FAIL"); spark.stop(); sys.exit(0 if ok else 1)
