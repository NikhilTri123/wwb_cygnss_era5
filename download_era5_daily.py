# download daily-mean ERA5 pressure-level fields, Apr 2025 onward, one file per day per variable
# Saved with the same folder layout and file names as /maloney-scratch2/C837159828/ERA5/<variable>
# One CDS request per variable per year (only the months not already downloaded), then split into daily files
import glob
import os

import cdsapi
import pandas as pd
import xarray as xr

dataset = "derived-era5-pressure-levels-daily-statistics"
months = pd.period_range("2025-04", "2026-11", freq="M")
OUT_ROOT = "/maloney-scratch/ntrivedi/era5"
VARIABLES = {   # variable: (pressure levels, area [North, West, South, East])
    "u_component_of_wind": (["850", "1000"], [30, -180, -30, 179.75]),
    "v_component_of_wind": (["1000"], [30, 90, -15, 180]),
    "geopotential": (["1000"], [30, 90, -15, 180]),
}

client = cdsapi.Client()
for var, (levels, area) in VARIABLES.items():
    for year in sorted(set(months.year)):
        # months of this year that aren't fully downloaded yet
        todo = [m for m in months[months.year == year]
                if len(glob.glob(f"{OUT_ROOT}/{var}/{var}_{m.year}{m.month:02d}/*.nc")) < m.days_in_month]
        if not todo:
            continue
        os.makedirs(f"{OUT_ROOT}/{var}", exist_ok=True)

        request = {
            "product_type": "reanalysis",
            "variable": [var],
            "year": str(year),
            "month": [f"{m.month:02d}" for m in todo],
            "day": [f"{d:02d}" for d in range(1, 32)],   # days that don't exist in a month (e.g. Nov 31) are skipped
            "pressure_level": levels,
            "daily_statistic": "daily_mean",
            "time_zone": "utc+00:00",   # daily mean over 00-23Z, like the existing files
            "frequency": "1_hourly",
            "area": area,
        }
        print(f"{var} {year}: requesting months {[m.month for m in todo]}", flush=True)
        year_file = client.retrieve(dataset, request).download(f"{OUT_ROOT}/{var}/temp_{year}.nc")

        # split the yearly file into daily files in the monthly folders, then delete the yearly file
        ds = xr.open_dataset(year_file)
        for t in ds.valid_time.values:
            day = pd.Timestamp(t)
            month_dir = f"{OUT_ROOT}/{var}/{var}_{day:%Y%m}"
            os.makedirs(month_dir, exist_ok=True)
            ds.sel(valid_time=t).to_netcdf(f"{month_dir}/{var}_{day:%Y%m%d}_daymean_0000.nc")
        ds.close()
        os.remove(year_file)
        print(f"{var} {year} done: {ds.valid_time.size} days", flush=True)