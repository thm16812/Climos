"""
Wind trend analysis using ASOS data from Iowa Environmental Mesonet.
Station: KBWG — Bowling Green Warren County Regional Airport, KY
"""

from __future__ import annotations

import csv
import io
import urllib.request
import urllib.error
from collections import defaultdict, Counter
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

STATION = "BWG"
IEM_ASOS_URL = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
KNOTS_TO_MPH = 1.15078

CARDINAL_DIRS = [
    "N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
    "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW",
]

MONTH_NAMES = [
    "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]


def _degs_to_cardinal(degrees: float) -> str:
    return CARDINAL_DIRS[round(degrees / 22.5) % 16]


@dataclass
class MonthStats:
    year: int
    month: int
    speeds_kts: list[float] = field(default_factory=list)
    directions_deg: list[float] = field(default_factory=list)

    @property
    def avg_speed_mph(self) -> Optional[float]:
        if not self.speeds_kts:
            return None
        return (sum(self.speeds_kts) / len(self.speeds_kts)) * KNOTS_TO_MPH

    @property
    def max_speed_mph(self) -> Optional[float]:
        return max(self.speeds_kts) * KNOTS_TO_MPH if self.speeds_kts else None

    @property
    def calm_pct(self) -> Optional[float]:
        if not self.speeds_kts:
            return None
        calm = sum(1 for s in self.speeds_kts if s < 3)
        return 100.0 * calm / len(self.speeds_kts)

    @property
    def prevailing_dir(self) -> Optional[str]:
        if not self.directions_deg:
            return None
        counts: dict[str, int] = defaultdict(int)
        for d in self.directions_deg:
            counts[_degs_to_cardinal(d)] += 1
        return max(counts, key=counts.__getitem__)

    @property
    def obs_count(self) -> int:
        return len(self.speeds_kts)


def fetch_wind_data(
    start_year: int = 2021,
    end_year: int = 2026,
    end_month: int = 4,
    end_day: int = 27,
) -> list[MonthStats]:
    """Download hourly ASOS wind obs from IEM and return per-month stats."""
    params = (
        f"station={STATION}"
        f"&data=sknt&data=drct"
        f"&year1={start_year}&month1=1&day1=1"
        f"&year2={end_year}&month2={end_month}&day2={end_day}"
        f"&tz=Etc/UTC&format=comma&latlon=no&missing=M&trace=T&direct=no&report_type=3"
    )
    url = f"{IEM_ASOS_URL}?{params}"

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Climos-WindAnalysis/1.0"})
        with urllib.request.urlopen(req, timeout=90) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Failed to fetch IEM data: {exc}") from exc

    month_map: dict[tuple[int, int], MonthStats] = {}

    reader = csv.reader(io.StringIO(raw))
    for row in reader:
        if not row or row[0].startswith("#") or row[0].strip() == "station":
            continue
        if len(row) < 4:
            continue

        valid_str = row[1].strip()
        sknt_str = row[2].strip()
        drct_str = row[3].strip()

        # Parse timestamp — IEM returns "YYYY-MM-DD HH:MM"
        try:
            year = int(valid_str[:4])
            month = int(valid_str[5:7])
        except (ValueError, IndexError):
            continue

        key = (year, month)
        if key not in month_map:
            month_map[key] = MonthStats(year=year, month=month)

        ms = month_map[key]

        if sknt_str not in ("M", "T", ""):
            try:
                ms.speeds_kts.append(float(sknt_str))
            except ValueError:
                pass

        if drct_str not in ("M", "T", ""):
            try:
                ms.directions_deg.append(float(drct_str))
            except ValueError:
                pass

    return sorted(month_map.values(), key=lambda s: (s.year, s.month))


def build_trend_report(stats: list[MonthStats], current_year: int = 2026) -> dict:
    """
    Aggregate per-month stats into a structured comparison report.
    Historical = all complete years before current_year; Current = current_year YTD.
    """
    hist_years = sorted({s.year for s in stats if s.year < current_year})
    by_ym = {(s.year, s.month): s for s in stats}

    current_months = sorted({s.month for s in stats if s.year == current_year})

    # Per-month historical averages across hist_years
    monthly_hist: dict[int, dict] = {}
    for month in range(1, 13):
        hist_samples = [by_ym[(y, month)] for y in hist_years if (y, month) in by_ym]
        if not hist_samples:
            continue

        speeds = [s.avg_speed_mph for s in hist_samples if s.avg_speed_mph is not None]
        calms = [s.calm_pct for s in hist_samples if s.calm_pct is not None]
        dirs = [s.prevailing_dir for s in hist_samples if s.prevailing_dir]

        dir_tally = Counter(dirs)
        top_dir = dir_tally.most_common(1)[0][0] if dir_tally else "N/A"

        monthly_hist[month] = {
            "avg_speed_mph": sum(speeds) / len(speeds) if speeds else None,
            "calm_pct": sum(calms) / len(calms) if calms else None,
            "prevailing_dir": top_dir,
            "sample_count": len(hist_samples),
        }

    # Current-year monthly detail
    monthly_current: dict[int, dict] = {}
    for month in current_months:
        ms = by_ym.get((current_year, month))
        if ms:
            monthly_current[month] = {
                "avg_speed_mph": ms.avg_speed_mph,
                "max_speed_mph": ms.max_speed_mph,
                "calm_pct": ms.calm_pct,
                "prevailing_dir": ms.prevailing_dir,
                "obs_count": ms.obs_count,
            }

    # Per-year annual summary (all obs combined)
    annual: dict[int, dict] = {}
    for year in hist_years + [current_year]:
        year_samples = [s for s in stats if s.year == year]
        if not year_samples:
            continue

        all_speeds: list[float] = []
        for s in year_samples:
            all_speeds.extend(s.speeds_kts)

        if all_speeds:
            avg_mph = (sum(all_speeds) / len(all_speeds)) * KNOTS_TO_MPH
            max_mph = max(all_speeds) * KNOTS_TO_MPH
            calm_p = 100.0 * sum(1 for sp in all_speeds if sp < 3) / len(all_speeds)
        else:
            avg_mph = max_mph = calm_p = None

        all_dirs: list[float] = []
        for s in year_samples:
            all_dirs.extend(s.directions_deg)
        if all_dirs:
            dir_tally = Counter(_degs_to_cardinal(d) for d in all_dirs)
            prev_dir = dir_tally.most_common(1)[0][0]
        else:
            prev_dir = None

        annual[year] = {
            "avg_speed_mph": avg_mph,
            "max_speed_mph": max_mph,
            "calm_pct": calm_p,
            "prevailing_dir": prev_dir,
            "obs_count": len(all_speeds),
            "partial": year == current_year,
        }

    # Overall historical 5-year average (Jan–Apr only, to match YTD comparison)
    ytd_months = set(current_months)
    ytd_hist_speeds: list[float] = []
    for year in hist_years:
        for month in ytd_months:
            ms = by_ym.get((year, month))
            if ms:
                ytd_hist_speeds.extend(ms.speeds_kts)

    curr_speeds: list[float] = []
    for month in current_months:
        ms = by_ym.get((current_year, month))
        if ms:
            curr_speeds.extend(ms.speeds_kts)

    ytd_summary = {
        "hist_avg_mph": (sum(ytd_hist_speeds) / len(ytd_hist_speeds)) * KNOTS_TO_MPH
        if ytd_hist_speeds else None,
        "curr_avg_mph": (sum(curr_speeds) / len(curr_speeds)) * KNOTS_TO_MPH
        if curr_speeds else None,
        "hist_calm_pct": 100.0 * sum(1 for s in ytd_hist_speeds if s < 3) / len(ytd_hist_speeds)
        if ytd_hist_speeds else None,
        "curr_calm_pct": 100.0 * sum(1 for s in curr_speeds if s < 3) / len(curr_speeds)
        if curr_speeds else None,
        "months": sorted(ytd_months),
    }

    return {
        "station": STATION,
        "current_year": current_year,
        "hist_years": hist_years,
        "current_months": current_months,
        "monthly_hist": monthly_hist,
        "monthly_current": monthly_current,
        "annual": annual,
        "ytd_summary": ytd_summary,
    }
