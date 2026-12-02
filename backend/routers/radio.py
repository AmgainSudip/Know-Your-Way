from fastapi import APIRouter, HTTPException, Query, Response, status

from modules.radio_browser import report_station_click, search_stations


router = APIRouter(prefix="/api/radio", tags=["radio"])


@router.get("/stations")
def radio_stations(
    q: str | None = Query(default=None, min_length=2, max_length=100),
    tag: str | None = Query(default=None, min_length=2, max_length=50),
    limit: int = Query(default=20, ge=1, le=30),
):
    stations = search_stations(q, tag, limit)
    if stations is None:
        raise HTTPException(
            status_code=503,
            detail="Radio station search is temporarily unavailable.",
        )
    return {"stations": stations}


@router.post("/stations/{station_uuid}/click", status_code=status.HTTP_204_NO_CONTENT)
def radio_station_click(station_uuid: str):
    if not report_station_click(station_uuid):
        raise HTTPException(
            status_code=502,
            detail="Could not report this station selection to Radio Browser.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
