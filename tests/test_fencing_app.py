"""Unit tests for geospatial math, SQLite ingestion/queries, and proximity search."""

import tempfile
import unittest
from pathlib import Path

from src.db import get_stats, query_clubs, upsert_clubs
from src.geo import haversine_miles, is_valid_lat_lon, parse_coordinate, resolve_location
from src.ingest import SEED_RECORDS, ingest


class TestGeoHelpers(unittest.TestCase):
    def test_haversine_chapel_hill_to_raleigh(self) -> None:
        # Chapel Hill (35.9132, -79.0558) to Raleigh (35.7796, -78.6382) is ~25 miles
        dist = haversine_miles(35.9132, -79.0558, 35.7796, -78.6382)
        self.assertGreater(dist, 22.0)
        self.assertLess(dist, 28.0)

    def test_coordinate_validation_edge_cases(self) -> None:
        self.assertIsNone(parse_coordinate(""))
        self.assertIsNone(parse_coordinate("not_a_number"))
        self.assertIsNone(parse_coordinate("nan"))
        self.assertFalse(is_valid_lat_lon(95.0, -79.0))
        self.assertFalse(is_valid_lat_lon(35.0, -181.0))
        self.assertTrue(is_valid_lat_lon(35.9132, -79.0558))

    def test_resolve_location(self) -> None:
        self.assertIsNotNone(resolve_location("27514"))
        self.assertIsNotNone(resolve_location("Raleigh"))
        self.assertIsNone(resolve_location("NonexistentCityXYZ"))


class TestDatabaseAndProximitySearch(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_clubs.db"
        ingest(self.db_path, use_seed_only=True)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_upsert_skips_invalid_coordinates_and_deduplicates(self) -> None:
        bad_and_dup = [
            {"name": "Bad Club", "category": "nc_club", "sub_category": "Piedmont", "latitude": "bad", "longitude": -79.0},
            {"name": "Out of Bounds", "category": "nc_club", "sub_category": "Piedmont", "latitude": 120.0, "longitude": -79.0},
            SEED_RECORDS[0],  # duplicate UNC entry should upsert cleanly
        ]
        res = upsert_clubs(self.db_path, bad_and_dup)
        self.assertEqual(res["skipped"], 2)
        self.assertEqual(res["upserted"], 1)

        stats = get_stats(self.db_path)
        self.assertEqual(stats["total_clubs"], len(SEED_RECORDS))

    def test_category_and_subcategory_filtering(self) -> None:
        d1 = query_clubs(self.db_path, category="ncaa", sub_category="Division 1")
        self.assertTrue(len(d1) >= 3)
        self.assertTrue(all(c["category"] == "ncaa" and c["sub_category"] == "Division 1" for c in d1))

        piedmont = query_clubs(self.db_path, category="nc_club", sub_category="piedmont")
        self.assertTrue(len(piedmont) >= 2)
        self.assertTrue(all(c["sub_category"] == "Piedmont" for c in piedmont))

    def test_proximity_search_sorts_by_distance_and_respects_radius(self) -> None:
        # Search within 30 miles of Chapel Hill (27514)
        lat, lon = resolve_location("27514")
        nearby = query_clubs(self.db_path, lat=lat, lon=lon, radius_miles=30.0)
        names = [c["name"] for c in nearby]

        self.assertIn("University of North Carolina at Chapel Hill", names)
        self.assertIn("Duke University", names)
        self.assertNotIn("Columbia University", names)
        self.assertNotIn("Cape Fear Fencing Association", names)

        # Verify ascending distance order
        distances = [c["distance_miles"] for c in nearby]
        self.assertEqual(distances, sorted(distances))


if __name__ == "__main__":
    unittest.main()
