import os

import cdsapi
import numpy as np
import pandas as pd
import xarray as xr

# hourly ERA5 10 m winds for the full CYGNSS v3.2 record: one CDS request per year, saved as one file per month.
# Up to N_PARALLEL requests sit in the CDS queue at once.
DATES = ("2018-08-01", "2026-11-30")
AREA = [20, 120, -20, 210]   # North, West, South, East (East past 180 to reach 150W)

STRESS_CACHE = "/maloney-scratch/ntrivedi/stress_cache"
ERA5_DIR = f"{STRESS_CACHE}/era5_monthly"   # new directory: the old daily files in era5/ stop at 180

dataset = "reanalysis-era5-single-levels"
months = pd.period_range(*DATES, freq="M")
missing = months[np.array([not os.path.exists(f"{ERA5_DIR}/era5_uv10_hourly_{m.year}{m.month:02d}.nc") for m in months])]
print(f"{len(missing)} ERA5 months to download")
os.makedirs(ERA5_DIR, exist_ok=True)


def download_year(year):
    """One CDS request for all missing months of one year, split into one file per month"""
    year_months = missing[missing.year == year]

    request = {
        "product_type": ["reanalysis"],
        "variable": [
            "10m_u_component_of_wind",
            "10m_v_component_of_wind"
        ],
        "year": [str(year)],
        "month": [f"{m.month:02d}" for m in year_months],
        "day": [f"{d:02d}" for d in range(1, 32)],   # CDS skips dates that don't exist (e.g. Feb 30)
        "time": [f"{h:02d}:00" for h in range(24)],
        "data_format": "netcdf",
        "download_format": "unarchived",
        "area": AREA
    }
    year_file = cdsapi.Client().retrieve(dataset, request).download(f"{ERA5_DIR}/temp_{year}.nc")

    # 0-360 longitudes, split into compressed monthly files, then delete the yearly file
    ds = xr.open_dataset(year_file)
    ds = ds.assign_coords(longitude=ds.longitude % 360).sortby("longitude")
    for m in year_months:
        ds.sel(valid_time=f"{m.year}-{m.month:02d}").to_netcdf(
            f"{ERA5_DIR}/era5_uv10_hourly_{m.year}{m.month:02d}.nc",
            encoding={"u10": {"zlib": True}, "v10": {"zlib": True}})
    ds.close()
    os.remove(year_file)
    print(f"{year} done: {len(year_months)} months")


for year in sorted(set(missing.year)):
    download_year(year)

print("all done")