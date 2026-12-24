"""Unit tests for the content similarity score"""
import pytest

from app.services.content_similarity import ContentSimilarityService

SOURCE = dict(make="Hyundai", model="Creta", year=2020, price=1_000_000.0, mileage=40_000,
              body_type="SUV", fuel_type="PETROL", transmission="MANUAL")


def score(source=None, **candidate):
    source = {**SOURCE, **(source or {})}
    return ContentSimilarityService._score(source, {**source, **candidate})


def test_identical_vehicles_score_one():
    assert score() == 1.0


@pytest.mark.parametrize("candidate, expected", [
    ({"make": "Tata"}, 0.80),
    ({"body_type": "Sedan"}, 0.85),
    ({"fuel_type": "DIESEL"}, 0.90),
    ({"transmission": "DCT"}, 0.95),
    ({"price": 1_075_000.0}, 0.875),   # half of the 15 % price band
    ({"price": 1_150_000.0}, 0.75),
    ({"year": 2015}, 0.925),
    ({"year": 2005}, 0.85),            # 10 years or more: no similarity left
    ({"mileage": 90_000}, 0.95),
])
def test_each_attribute_costs_its_weight(candidate, expected):
    assert score(**candidate) == pytest.approx(expected)


def test_all_other_categories_are_equally_different():
    assert score(fuel_type="DIESEL") == score(fuel_type="ELECTRIC") == score(fuel_type="LPG")


def test_unmapped_body_types_are_distinguished():
    assert score({"body_type": "MUV"}) == 1.0
    assert score({"body_type": "MUV"}, body_type="Sedan") < 1.0


def test_case_and_spaces_do_not_matter():
    assert score(make=" HYUNDAI", body_type="suv") == 1.0


def test_attributes_unknown_for_the_source_are_ignored():
    unknown = dict(body_type=None, fuel_type=None, transmission=None, price=0.0, mileage=None)
    assert score(unknown, body_type="SUV", price=500_000.0, mileage=10) == 1.0


def test_attributes_unknown_for_the_candidate_count_as_different():
    assert score(body_type=None, mileage=None) == pytest.approx(0.75)


def test_nothing_in_common_scores_zero():
    assert score(make="Tata", year=2000, price=5_000_000.0, mileage=500_000, body_type="Sedan",
                 fuel_type="DIESEL", transmission="AMT") == 0.0
