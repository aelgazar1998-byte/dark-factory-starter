from factorylib import autonomy
from tests.common import Base


def fresh_state(target_pct=10):
    return {"levels": autonomy.build_levels(target_pct), "level_index": 0,
            "streak": 0, "review_pct": 100, "accepted": 0, "overturned": 0}


class TestLevels(Base):
    def test_ladder_shape(self):
        self.assertEqual([100, 50, 20, 10], autonomy.build_levels(10))
        self.assertEqual([100], autonomy.build_levels(100))
        self.assertEqual([100, 50], autonomy.build_levels(50),
                         "a 50% target stops the ladder at 50")
        self.assertEqual([100, 50, 20, 5], autonomy.build_levels(3),
                         "target below the floor is clamped to 5")
        self.assertEqual([100, 50, 20, 5], autonomy.build_levels(5))

    def test_twenty_clean_accepts_step_down(self):
        state = fresh_state()
        for _ in range(20):
            state = autonomy.on_accepted(state)
        self.assertEqual(50, state["review_pct"])
        self.assertEqual(0, state["streak"])

    def test_full_ladder_down_to_target(self):
        state = fresh_state(10)
        for _ in range(60):
            state = autonomy.on_accepted(state)
        self.assertEqual(10, state["review_pct"])
        self.assertEqual(3, state["level_index"])
        for _ in range(20):
            state = autonomy.on_accepted(state)
        self.assertEqual(10, state["review_pct"], "stays at target, never below")

    def test_one_overturn_moves_back_a_level(self):
        state = fresh_state()
        for _ in range(20):
            state = autonomy.on_accepted(state)
        self.assertEqual(50, state["review_pct"])
        state = autonomy.on_overturned(state)
        self.assertEqual(100, state["review_pct"])
        self.assertEqual(0, state["streak"])
        state = autonomy.on_overturned(state)
        self.assertEqual(100, state["review_pct"], "cannot go above 100")


class TestSampling(Base):
    def test_100_percent_reviews_everything(self):
        state = fresh_state()
        self.assertTrue(all(autonomy.needs_review(state, n) for n in range(1, 6)))

    def test_50_percent_reviews_every_second(self):
        state = fresh_state()
        state["level_index"] = 1
        self.assertFalse(autonomy.needs_review(state, 1))
        self.assertTrue(autonomy.needs_review(state, 2))
        self.assertFalse(autonomy.needs_review(state, 3))
        self.assertTrue(autonomy.needs_review(state, 4))

    def test_20_and_5_percent(self):
        state = fresh_state()
        state["level_index"] = 2
        self.assertTrue(autonomy.needs_review(state, 5))
        self.assertFalse(autonomy.needs_review(state, 4))
        state["level_index"] = 3  # 5%
        self.assertTrue(autonomy.needs_review(state, 20))
        self.assertFalse(autonomy.needs_review(state, 19))


class TestRedLineCategories(Base):
    def test_all_five_are_red_lines(self):
        for cat in ("money", "publish", "send", "delete", "contract"):
            self.assertTrue(autonomy.is_red_line([cat]), cat)
            self.assertTrue(autonomy.is_red_line(["report", cat.upper()]))

    def test_normal_categories_pass(self):
        self.assertFalse(autonomy.is_red_line(["report", "draft"]))
        self.assertFalse(autonomy.is_red_line([]))
        self.assertFalse(autonomy.is_red_line(None))
