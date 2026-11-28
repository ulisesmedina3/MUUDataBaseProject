import os

import requests


# Remove any trailing slash from the base URL.
API_BASE_URL = os.getenv(
    "API_BASE_URL",
    "https://muudatabaseproject.onrender.com",
).rstrip("/")


def get_road_segments(bbox=None):
    """Retrieve road segments from the REST API."""

    url = f"{API_BASE_URL}/api/v1/road-segment/geojson"

    params = {"limit": 15000}

    # Include the bounding box when a filter is active.
    if bbox is not None:
        params["bbox"] = bbox

    # Request road segment data from FastAPI.
    response = requests.get(
        url,
        params=params,
        timeout=60,
    )

    response.raise_for_status()

    return response.json()