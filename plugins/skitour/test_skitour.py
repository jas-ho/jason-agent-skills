"""Self-contained offline fixtures for snow measurements and forecast selection."""

import datetime
import json
import os
import re
import subprocess
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("skitour.sh")
SOURCE = SCRIPT.read_text().rsplit('main "$@"', 1)[0]


def run_shell(body, **env):
    return subprocess.run(
        ["bash", "-c", SOURCE + "\n" + body],
        env=dict(os.environ, **env),
        text=True,
        capture_output=True,
        check=False,
    )


class SnowDepthTests(unittest.TestCase):
    def measurement(self, depth):
        return run_shell(
            'curl() { printf "time,snow_depth\\n2026-01-01,%s\\n" "$DEPTH"; }; '
            "get_snow_depth 47 15",
            DEPTH=depth,
        )

    def test_invalid_measurements_are_unavailable(self):
        for depth in (
            "NaN",
            "nan",
            "Inf",
            "-Inf",
            "null",
            "",
            "snow_depth",
            "oops",
            "-1",
        ):
            with self.subTest(depth=depth):
                result = self.measurement(depth)
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertEqual(result.stdout.strip(), "N/A")

    def test_valid_measurements_include_real_zero(self):
        for depth, expected in (
            ("0", "0"),
            ("0.42", "42"),
            ("1.25", "125"),
            (".5", "50"),
        ):
            with self.subTest(depth=depth):
                result = self.measurement(depth)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), expected)

    def test_network_failure_is_unavailable(self):
        result = run_shell("curl() { return 22; }; get_snow_depth 47 15")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "N/A")


class AvalancheTests(unittest.TestCase):
    def output(self, region="AT-03", afternoon=None, validity=None, **forenoon):
        bulletin = {
            "regions": ["AT-03-04", "AT-07-10"],
            "hasDaytimeDependency": afternoon is not None,
            "forenoon": forenoon,
            "afternoon": afternoon,
            "tendency": "steady",
            "validity": validity
            or {"from": "2020-01-01T16:00:00Z", "until": "2099-01-01T16:00:00Z"},
        }
        return self.show(json.dumps([bulletin]), region)

    def show(self, response, region="AT-03", micro="AT-03-04"):
        result = run_shell(
            """
curl() {
    case "${@: -1}" in
        https://static.at-03.lawinen-warnung.eu/bulletins/latest/AT-03.json) ;;
        https://avalanche.report/bulletins/latest/AT-07.json) ;;
        *) return 22 ;;
    esac
    printf '%s' "$RESPONSE"
}
get_snow_depth() { return 1; }
get_weather() { return 1; }
show_location fixture 47 15 "$REGION" "$MICRO"
""",
            RESPONSE=response,
            REGION=region,
            MICRO=micro,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout + result.stderr

    def test_rating_split_at_treeline_or_elevation(self):
        ratings = {"dangerRatingAbove": "low", "dangerRatingBelow": "considerable"}
        out = self.output(**ratings, treeline=True)
        self.assertIn("Above treeline: 1 - Low", out)
        self.assertIn("Below treeline: 3 - Considerable", out)
        out = self.output(**ratings, elevation=2000)
        self.assertIn("Above 2000 m: 1 - Low", out)
        self.assertIn("Below 2000 m: 3 - Considerable", out)

    def test_single_rating(self):
        self.assertIn(
            "Danger level: 2 - Mod", self.output(dangerRatingAbove="moderate")
        )

    def test_higher_afternoon_rating_is_shown(self):
        out = self.output(
            dangerRatingAbove="low", afternoon={"dangerRatingAbove": "considerable"}
        )
        self.assertRegex(
            out,
            r"Morning:\n\s+Danger level: 1 - Low\n\s+Afternoon:\n\s+Danger level: 3",
        )

    def test_validity_is_shown_and_checked(self):
        past, future = "2020-01-01T16:00:00Z", "2099-01-01T16:00:00Z"
        out = self.output(dangerRatingAbove="low")
        self.assertIn("Valid: 2020-01-01 17:00 to 2099-01-01 17:00", out)
        self.assertNotIn("This bulletin", out)
        for start, end, warning in (
            (past, past, "has expired"),
            (future, future, "is not in force yet"),
        ):
            out = self.output(
                dangerRatingAbove="low", validity={"from": start, "until": end}
            )
            self.assertIn(f"This bulletin {warning}", out)

    def test_missing_data_is_unavailable(self):
        outputs = [
            self.output(),
            self.output(dangerRatingAbove=""),
            self.output(dangerRatingAbove="no_rating"),
            self.output(dangerRatingAbove="low", treeline=True),
            self.output(dangerRatingAbove="low", afternoon={}),
            self.output(dangerRatingAbove="low", validity={"from": None}),
            self.show(""),
            self.show("<html>moved</html>"),
            self.show("[]"),
        ]
        for out in outputs:
            self.assertIn("Avalanche data unavailable", out)
            self.assertNotIn("Danger level", out)
            self.assertNotIn("Above", out)

    def test_each_region_uses_its_own_host(self):
        for region in ("AT-03", "AT-07"):
            out = self.output(region, dangerRatingAbove="high")
            self.assertIn("Danger level: 4 - High", out)


class ForecastTests(unittest.TestCase):
    def forecast(self, now, count=48):
        start = datetime.datetime(2026, 1, 1)
        times = [
            (start + datetime.timedelta(hours=i)).isoformat(timespec="minutes")
            for i in range(count)
        ]
        hourly = {"time": times}
        for key in (
            "temperature_2m",
            "windspeed_10m",
            "cloudcover",
            "precipitation_probability",
        ):
            hourly[key] = list(range(count))
        result = run_shell(
            """
curl() { echo "unexpected network" >&2; exit 99; }
get_avalanche_data() { return 1; }
get_snow_depth() { return 1; }
get_weather() { printf '%s' "$WEATHER"; }
date() {
    if [[ "${TZ:-}" != Europe/Vienna ]]; then
        echo "wrong forecast timezone" >&2
        return 1
    fi
    printf '%s\\n' "$NOW"
}
show_location fixture 47 15 AT-03 AT-03-04
""",
            NOW=now,
            WEATHER=json.dumps({"hourly": hourly}),
            TZ="UTC",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = re.findall(r"^\s+(\d\d):00\s+([\d.]+)°C", result.stdout, re.MULTILINE)
        return [(int(hour), float(temp)) for hour, temp in rows]

    def test_afternoon_and_midnight_crossing(self):
        self.assertEqual(
            self.forecast("2026-01-01T15:30"),
            [(i % 24, float(i)) for i in range(16, 28)],
        )

    def test_exact_hour_included(self):
        self.assertEqual(
            self.forecast("2026-01-01T15:00"),
            [(i % 24, float(i)) for i in range(15, 27)],
        )

    def test_short_and_exhausted_responses(self):
        self.assertEqual(self.forecast("2026-01-01T22:30", 24), [(23, 23.0)])
        self.assertEqual(self.forecast("2026-01-02T00:00", 24), [])


if __name__ == "__main__":
    unittest.main()
