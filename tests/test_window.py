"""first()/last() window functions and other aggregates on NullType columns: Gluten vs plain Spark.
Exit code 0 = every query matches plain Spark."""
import re, sys
from pyspark.sql import SparkSession, functions as F
spark = SparkSession.builder.appName("w").getOrCreate(); spark.sparkContext.setLogLevel("ERROR")
W = "over (partition by k order by v)"
R = "rows between unbounded preceding and unbounded following"
Q = {"w_first": f"select k, v, first(n1) {W} a from t", "w_last_rows": f"select k, v, last(n1) over (partition by k order by v {R}) a from t",
     "w_first_ignore": f"select k, v, first(n1, true) {W} a from t", "w_first_value": f"select k, v, first_value(n1) {W} a from t",
     "w_lead_lag": f"select k, v, lead(n1) {W} a, lag(n1) {W} b from t", "w_typed": f"select k, v, first(s) {W} a, last(s) {W} b from t",
     "min_max_null": "select k, min(n1) a, max(n1) b from t group by k", "collect_null": "select k, size(collect_list(n1)) a from t group by k",
     "count_null": "select k, count(n1) a from t group by k", "group_by_null": "select n1, count(1) c from t group by n1"}
def run(sql, g):
    spark.conf.set("spark.gluten.enabled", g)
    spark.range(0, 5000, 1, 4).select((F.col("id") % 50).alias("k"), F.lit(None).alias("n1"), F.col("id").alias("v")).withColumn("s", F.col("v").cast("string")).repartition(4, "v").createOrReplaceTempView("t")
    d = spark.sql(sql); r = sorted(map(tuple, d.collect()), key=repr)
    return r, d._jdf.queryExecution().executedPlan().toString().split("== Initial Plan ==")[0]
bad = 0
for n, q in Q.items():
    try:
        (a, p), (b, _) = run(q, "true"), run(q, "false")
        nat = sorted(set(re.findall(r"\w*(?:Window|Aggregate)\w*Transformer", p))); van = sorted(set(re.findall(r"(?<!\w)(?:Window|HashAggregate|ObjectHashAggregate|SortAggregate)(?=[ (])", p)))
        print(f"{'OK' if a == b else 'MISMATCH'} {n}: native={nat} spark={van}", flush=True)
        bad += a != b
    except Exception as e:
        m = re.search(r"Reason: .*", str(e)); print(f"ERROR {n}: {m.group(0) if m else str(e)[:200]}", flush=True); bad += 1
print("RESULT:", "PASS" if bad == 0 else "FAIL", flush=True)
spark.stop()
sys.exit(1 if bad else 0)
