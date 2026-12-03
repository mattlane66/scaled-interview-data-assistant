import unittest

from simulation.ssr_benchmark import benchmark


def fixture():
    design={k:True for k in ("human_collection_and_use_permitted","holdout_isolated",
                             "anchors_and_model_frozen","independent_units_attested",
                             "same_construct_and_stimulus_per_concept")}
    design.update(construct="intent",anchor_version="fixture",model_version="fixture",
                  population="synthetic arithmetic",provenance="unit fixture")
    concepts=[]
    for i in (1,3,5):
        pmf=[float(j==i) for j in range(1,6)]
        concepts.append({"concept_id":str(i),
                         "human":[{"unit_id":f"h{i}-{j}","rating":i} for j in range(4)],
                         "synthetic":[{"unit_id":f"s{i}-{j}","rating_probabilities":pmf}
                                      for j in range(2)]})
    return {"design":design,"concepts":concepts,"split_size":2,"draws":10,"seed":123}


class SSRBenchmarkTests(unittest.TestCase):
    def test_exact_agreement(self):
        r=benchmark(fixture())
        self.assertAlmostEqual(r["mean_ks_similarity"],1)
        self.assertAlmostEqual(r["mean_tvd"],0)
        self.assertAlmostEqual(r["concept_mean_pearson"],1)
        self.assertAlmostEqual(r["split_half_attainment"],1)
        self.assertEqual(r["undefined_draws"],0)
        self.assertFalse(r["grade_promotion"])
        self.assertEqual(r,benchmark(fixture()))

    def test_constant_concepts(self):
        req=fixture()
        for c in req["concepts"]:
            for row in c["human"]:
                row["rating"]=3
        r=benchmark(req)
        self.assertIsNone(r["split_half_attainment"])
        self.assertEqual(r["undefined_draws"],10)

    def test_repeated_unit_rejected(self):
        req=fixture()
        req["concepts"][1]["human"][0]["unit_id"]=req["concepts"][0]["human"][0]["unit_id"]
        with self.assertRaises(ValueError):
            benchmark(req)

    def test_small_cohort_rejected(self):
        req=fixture()
        req["split_size"]=3
        with self.assertRaises(ValueError):
            benchmark(req)
