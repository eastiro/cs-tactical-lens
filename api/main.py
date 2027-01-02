"""FastAPI HTTP server for CS Tactical Lens."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from api import dust2_service, service

app = FastAPI(
    title="CS Tactical Lens API",
    version="6.0.0",
    description="CS2 de_dust2 execute utility fingerprinting and early-tell verification API.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/dust2/summary")
def dust2_summary() -> dict:
    try:
        return dust2_service.get_summary()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/dust2/packages")
def dust2_packages(
    team: str = Query("__ALL__"),
    family: str = Query("all"),
    site: str = Query("all"),
) -> dict:
    try:
        return dust2_service.query_packages(team=team, family=family, site=site)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/dust2/tells")
def dust2_tells(target: str = Query("SITE_A"), team: str = Query("__ALL__")) -> dict:
    try:
        return dust2_service.query_tells(target=target, team=team)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/dust2/tell-visual")
def dust2_tell_visual(
    target: str = Query("SITE_B"),
    feature: str = Query(...),
    team: str = Query("__ALL__"),
) -> dict:
    try:
        return dust2_service.get_tell_visual(target=target, feature=feature, team=team)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/dust2/replay/{match_key}/{round_num}")
def dust2_replay(match_key: str, round_num: int, lang: str = Query("zh")) -> dict:
    try:
        return dust2_service.get_round_replay(match_key, round_num, lang=lang)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/meta")
def meta() -> dict:
    return service.get_meta()


@app.get("/api/matrix")
def team_matrix() -> dict:
    return service.get_team_matrix()


@app.get("/api/playbook")
def playbook(
    map_name: str = Query(..., alias="map"),
    team: str = Query(...),
    side: str = Query("T"),
    economy: str = Query("all"),
    compare: str | None = Query(None),
) -> dict:
    try:
        return service.get_playbook(
            map_name=map_name,
            team=team,
            side=side,
            economy=economy,
            compare_team=compare or None,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/matches")
def matches(
    q: str = Query(""),
    map_name: str = Query("all", alias="map"),
    team: str = Query("all"),
    playable_only: bool = Query(True),
) -> dict:
    items = service.list_matches(query=q, map_name=map_name, team=team, playable_only=playable_only)
    return {"total": len(items), "items": items}


@app.get("/api/matches/{match_key:path}/summary")
def match_summary(match_key: str) -> dict:
    try:
        return service.get_match_summary(match_key)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/matches/{match_key:path}/rounds/{round_num}")
def round_replay(match_key: str, round_num: int, lang: str = Query("zh")) -> dict:
    try:
        return service.get_round_replay(match_key, round_num, lang=lang)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/maps/{map_name}.png")
def radar_png(map_name: str) -> FileResponse:
    try:
        path = service.get_radar_path(map_name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


# Serve built React SPA in production if `web/dist` exists.
_DIST_DIR = service.ROOT_DIR / "web" / "dist"
if _DIST_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(_DIST_DIR), html=True), name="spa")
