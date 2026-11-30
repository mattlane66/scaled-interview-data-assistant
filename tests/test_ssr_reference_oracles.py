"""Analytical distribution and correlation fixtures, not a Maier empirical replication."""
import itertools
import unittest

from simulation.ssr_benchmark import benchmark


class SSRReferenceOracleTests(unittest.TestCase):
    def fixture(self):
        design=dict.fromkeys(("human_collection_and_use_permitted","holdout_isolated",
                  "anchors_and_model_frozen","independent_units_attested",
                  "same_construct_and_stimulus_per_concept"),True)
        design.update(construct="fixture",anchor_version="fixture",model_version="fixture",
                      population="synthetic arithmetic only",provenance="test")
        concepts=[]
        # Degenerate human cohorts permit analytic split-half correlations of exactly +1.
        # Model expected ratings are 4,3,2 for human mean 1,3,5: r = -1.
        for i,p in ((1,[0,0,.5,0,.5]),(3,[0,.5,0,.5,0]),(5,[.5,0,.5,0,0])):
            concepts.append({"concept_id":str(i),
                "human":[{"unit_id":f"h{i}-{j}","rating":i} for j in range(4)],
                "synthetic":[{"unit_id":f"s{i}-{j}","rating_probabilities":p} for j in range(2)]})
        return {"design":design,"concepts":concepts,"split_size":2,"draws":10,"seed":7}
    def test_analytic_pmf_and_attainment(self):
        out=benchmark(self.fixture())
        self.assertAlmostEqual(out["mean_human_human_split_correlation"],1)
        self.assertAlmostEqual(out["mean_human_synthetic_split_correlation"],-1)
        self.assertAlmostEqual(out["split_half_attainment"],-1)
        self.assertAlmostEqual(out["concept_mean_pearson"],-1)
        self.assertEqual(out["valid_draws"],10)
        self.assertFalse(out["grade_promotion"])
        for row in out["by_concept"]:
            hp=row["human_pmf"]
            mp=row["synthetic_pmf"]
            # Independent CDF and total-variation definitions.
            cdf_gaps=[abs(sum(hp[:i])-sum(mp[:i])) for i in range(1,6)]
            subsets=itertools.chain.from_iterable(
                itertools.combinations(range(5),k) for k in range(6))
            self.assertAlmostEqual(row["ks_similarity"],1-max(cdf_gaps))
            self.assertAlmostEqual(row["tvd"],
                                   max(abs(sum(hp[i]-mp[i] for i in s)) for s in subsets))
            self.assertAlmostEqual(row["distribution_cosine"],0)
        self.assertAlmostEqual(out["mean_ks_similarity"],1/6)
        self.assertAlmostEqual(out["mean_tvd"],1)
    def test_undefined_draws(self):
        req=self.fixture()
        for c in req["concepts"]:
            for row in c["human"]:
                row["rating"]=3
        out=benchmark(req)
        self.assertEqual(out["valid_draws"],0)
        self.assertEqual(out["undefined_draws"],10)
        self.assertIsNone(out["split_half_attainment"])

    def test_paper_style_variable_cohorts(self):
        req=self.fixture()
        req.pop("split_size")
        req["cohort_design"]="PER_CONCEPT_HALF"
        for c,n in zip(req["concepts"],(5,6,9),strict=True):
            i=int(c["concept_id"])
            p=c["synthetic"][0]["rating_probabilities"]
            c["human"]=[{"unit_id":f"h{i}-{j}","rating":i} for j in range(n)]
            c["synthetic"]=[{"unit_id":f"s{i}-{j}","rating_probabilities":p} for j in range(n)]
        out=benchmark(req)
        self.assertEqual([x["cohort_size"] for x in out["by_concept"]],[2,3,4])
        self.assertAlmostEqual(out["split_half_attainment"],-1)
        self.assertIsNone(out["split_size"])
        req["split_size"]=2
        with self.assertRaises(ValueError):
            benchmark(req)


def test_cosine_is_invariant_to_extreme_positive_rescaling():
    from simulation.ssr import cosine

    # (3,4) dot (4,-3) is exactly zero in real arithmetic.
    for a in (1e-300, 1e300):
        for b in (1e-300, 1e300):
            assert abs(cosine([3*a, 4*a], [4*b, -3*b])) < 1e-14
            assert abs(cosine([3*a, 4*a], [b, 0]) - 0.6) < 1e-14


def test_tiny_temperature_legacy_has_exact_tied_limit():
    from simulation.ssr import distribution

    # Cosines 1, 1, 0, -1, 0 imply weights 2, 2, 1, 0, 1.
    pmf = distribution([1, 0], [[1, 0], [4, 0], [0, 1], [-1, 0], [0, -1]],
                       epsilon=1., temperature=1e-300)
    assert pmf == [.5, .5, 0., 0., 0.]
