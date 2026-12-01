"""Spark first()/last() on NullType (Velox UNKNOWN) columns under Gluten + Velox.

Each query runs twice in one session: Gluten on, then spark.gluten.enabled=false (vanilla Spark).
A query passes only if the results are equal AND the final Gluten plan has native aggregates and no
vanilla Spark aggregate. Values are constant per group, so first()/last() are deterministic.
Exit code 0 = pass, 1 = fail.
"""
import re
import sys
import traceback

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import NullType

spark = SparkSession.builder.appName("gluten-nulltype-first-test").getOrCreate()
spark.sparkContext.setLogLevel("ERROR")


def src(n=100000, keys=1000):
    df = (spark.range(0, n, 1, 8)
          .select((F.col("id") % keys).alias("k"), F.lit(None).alias("n1"), F.lit(None).alias("n2"),
                  F.col("id").alias("v"))
          .withColumn("s", F.concat(F.lit("name_"), F.col("k").cast("string")))
          .withColumn("d", F.col("k").cast("decimal(20,2)"))
          .withColumn("half", F.when(F.col("k") % 2 == 0, F.col("k")))
          .repartition(8, "v"))
    assert isinstance(df.schema["n1"].dataType, NullType), df.schema
    df.createOrReplaceTempView("t")


SQL = {
    "grouped_first_last": "select k, first(n1) a, last(n2) b from t group by k",
    "grouped_ignore_nulls": "select k, first(n1, true) a, last(n2, true) b from t group by k",
    "global_first_last": "select first(n1) a, last(n1) b, first(n2, true) c, last(n2, true) d from t",
    "scd2_mixed": "select k, first(n1) end_date, last(n2, true) flag, first(s) s, last(d) d, "
                  "first(half) h, last(half, true) h2, max(v) mx, count(1) c, sum(v) sm from t group by k",
    "only_nulltype_empty_input": "select k, first(n1) a from t where v < 0 group by k",
    "global_empty_input": "select first(n1) a, last(n2, true) b from t where v < 0",
    "with_distinct": "select k, first(n1) a, count(distinct v) c from t group by k",
    "with_filter": "select k, first(n1) filter (where v > 50) a, count(1) c from t group by k",
    # regression: types that already worked
    "typed_regression": "select k, first(s) a, last(s) b, first(d) c, last(d, true) e, first(half, true) f from t group by k",
}
VANILLA = re.compile(r"(?<![A-Za-z])(?:Object)?(?:Hash|Sort)?(?:HashAggregate|SortAggregate)\(")
NATIVE = re.compile(r"\w*HashAggregate\w*Transformer")


def run(sql, gluten):
    spark.conf.set("spark.gluten.enabled", str(gluten).lower())
    src()
    df = spark.sql(sql)
    rows = sorted([tuple(r) for r in df.collect()], key=repr)
    plan = df._jdf.queryExecution().executedPlan().toString().split("== Initial Plan ==")[0]
    return rows, plan


ok = True
for aqe in ("true", "false"):
    spark.conf.set("spark.sql.adaptive.enabled", aqe)
    for name, sql in SQL.items():
        try:
            g, gp = run(sql, True)
            v, vp = run(sql, False)
            nat, van = NATIVE.findall(gp), VANILLA.findall(gp)
            ctrl = bool(VANILLA.findall(vp)) and not NATIVE.findall(vp)  # proves the detector works
            same = g == v
            passed = same and bool(nat) and not van and ctrl
            print(f"{'PASS' if passed else 'FAIL'} aqe={aqe} {name}: rows={len(g)} same_as_spark={same} "
                  f"native_aggs={len(nat)} vanilla_aggs={len(van)} vanilla_control_ok={ctrl}", flush=True)
            if not passed or (name == "scd2_mixed"):
                print(gp, flush=True)
        except Exception as e:  # noqa
            passed = False
            m = re.search(r"Reason: .*|Caused by: .*", str(e))
            print(f"FAIL aqe={aqe} {name}: {m.group(0) if m else str(e)[:300]}", flush=True)
        ok &= passed
print("RESULT:", "PASS" if ok else "FAIL", flush=True)
spark.stop()
sys.exit(0 if ok else 1)
