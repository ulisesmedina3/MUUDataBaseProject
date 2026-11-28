import os

import requests


API_BASE_URL = os.getenv(
    "API_BASE_URL",
    "https://muudatabaseproject.onrender.com",
)


def get_road_segments(bbox=None):
    """Retrieve road segments from the REST API."""

    url = f"{API_BASE_URL}/api/v1/road-segment/geojson"

    # Query parameters sent to the REST API.
    params = {"limit": 15000}

    # Only send a bounding box if one was provided.
    if bbox is not None:
        params["bbox"] = bbox

    # Send an HTTP GET request to FastAPI.
    response = requests.get(
        url,
        params=params,
        timeout=60,
    )

    # Raise an exception if the request failed.
    response.raise_for_status()

    # Convert the JSON response into a Python dictionary.
    return response.json()