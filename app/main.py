# ============================================================
# Copyright (c) 2026 Leonel Olimpio Silima
# PhD Research Proposal — Predictive Maintenance CPS Demonstrator
# All rights reserved.
# ============================================================

from __future__ import annotations

import asyncio
import json
import os

import httpx
import sqlite3
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from groq import Groq

from app.event_logger import EventLogger
from app.schemas import (
    ChatRequest,
    ChatResponse,
    FeedbackRequest,
    InjectRequest,
    TransferRequest,
    TTSRequest,
)
from app.simulator import MACHINES, SimulationEngine


# ============================================================
# ENVIRONMENT
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"

load_dotenv(dotenv_path=ENV_PATH)

DB_PATH = BASE_DIR / "data" / "demo.db"
LOG_DIR = BASE_DIR / "logs"

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "").strip() or "qwen/qwen3.6-27b"

ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "").strip()
ELEVENLABS_MODEL = (
    os.getenv("ELEVENLABS_MODEL", "").strip()
    or "eleven_multilingual_v2"
)
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "").strip()

# Optional per-language voices. If a language-specific voice is not configured,
# ELEVENLABS_VOICE_ID is used as the fallback.
ELEVENLABS_VOICE_BY_LANGUAGE = {
    "pt": os.getenv("ELEVENLABS_VOICE_PT", "").strip(),
    "en": os.getenv("ELEVENLABS_VOICE_EN", "").strip(),
    "es": os.getenv("ELEVENLABS_VOICE_ES", "").strip(),
    "fr": os.getenv("ELEVENLABS_VOICE_FR", "").strip(),
    "de": os.getenv("ELEVENLABS_VOICE_DE", "").strip(),
    "it": os.getenv("ELEVENLABS_VOICE_IT", "").strip(),
    "ar": os.getenv("ELEVENLABS_VOICE_AR", "").strip(),
    "ja": os.getenv("ELEVENLABS_VOICE_JA", "").strip(),
    "zh": os.getenv("ELEVENLABS_VOICE_ZH", "").strip(),
}

LANGUAGE_LABELS = {
    "pt-PT": "European Portuguese",
    "pt-BR": "Brazilian Portuguese",
    "en-GB": "British English",
    "en-US": "American English",
    "es-ES": "Spanish",
    "fr-FR": "French",
    "de-DE": "German",
    "it-IT": "Italian",
    "ar-SA": "Arabic",
    "ja-JP": "Japanese",
    "zh-CN": "Mandarin Chinese",
}

ENGINE = SimulationEngine(DB_PATH)
EVENT_LOGGER = EventLogger(
    LOG_DIR,
    health_interval_seconds=30.0,
)
WEBSOCKET_CLIENTS: list[WebSocket] = []


# ============================================================
# DATABASE
# ============================================================

def _table_columns(
    connection: sqlite3.Connection,
    table_name: str,
) -> set[str]:
    rows = connection.execute(f"PRAGMA table_info({table_name})").fetchall()
    return {str(row[1]) for row in rows}


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS samples(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                asset_id TEXT NOT NULL,
                vibration REAL,
                temperature REAL,
                current REAL,
                voltage REAL,
                speed REAL,
                pressure REAL,
                anomaly_score REAL,
                degradation_index REAL,
                drift_score REAL,
                health REAL,
                reconstruction_error REAL,
                reconstruction_threshold REAL,
                reconstruction_anomaly INTEGER
            );

            CREATE TABLE IF NOT EXISTS alarms(
                id TEXT PRIMARY KEY,
                asset_id TEXT NOT NULL,
                component TEXT,
                code TEXT NOT NULL,
                severity TEXT NOT NULL,
                title TEXT NOT NULL,
                recommendation TEXT NOT NULL,
                created_at REAL NOT NULL,
                acknowledged INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS feedback(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                asset_id TEXT NOT NULL,
                alarm_id TEXT,
                action TEXT NOT NULL,
                note TEXT
            );

            CREATE TABLE IF NOT EXISTS model_events(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                event_type TEXT NOT NULL,
                asset_id TEXT NOT NULL,
                source_asset TEXT,
                target_asset TEXT,
                status TEXT NOT NULL,
                details_json TEXT
            );

            CREATE TABLE IF NOT EXISTS model_versions(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                asset_id TEXT NOT NULL,
                version TEXT NOT NULL,
                source TEXT NOT NULL,
                metrics_json TEXT
            );

            CREATE TABLE IF NOT EXISTS sensor_snapshots(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                asset_id TEXT NOT NULL,
                sensor_id TEXT NOT NULL,
                component TEXT,
                signal TEXT NOT NULL,
                value REAL,
                unit TEXT,
                online INTEGER NOT NULL,
                latency_ms REAL,
                signal_quality REAL,
                sync_error_ms REAL
            );
            """
        )

        alarm_columns = _table_columns(connection, "alarms")
        if "component" not in alarm_columns:
            connection.execute("ALTER TABLE alarms ADD COLUMN component TEXT")

        sample_columns = _table_columns(connection, "samples")
        sample_migrations = {
            "reconstruction_error": "REAL",
            "reconstruction_threshold": "REAL",
            "reconstruction_anomaly": "INTEGER",
        }

        for column_name, column_type in sample_migrations.items():
            if column_name not in sample_columns:
                connection.execute(
                    f"ALTER TABLE samples ADD COLUMN {column_name} {column_type}"
                )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_samples_asset_ts
            ON samples(asset_id, ts)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_sensor_asset_ts
            ON sensor_snapshots(asset_id, ts)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_alarm_asset_ts
            ON alarms(asset_id, created_at)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_model_events_asset_ts
            ON model_events(asset_id, ts)
            """
        )
        connection.commit()


# ============================================================
# TIME
# ============================================================

def timestamp_iso(timestamp: float) -> str:
    return (
        datetime.fromtimestamp(float(timestamp))
        .astimezone()
        .isoformat(timespec="milliseconds")
    )


# ============================================================
# SIMULATION LOOP
# ============================================================

async def simulation_loop() -> None:
    while True:
        try:
            states = ENGINE.step()

            EVENT_LOGGER.observe_states(
                states
            )

            dead_clients: list[WebSocket] = []

            for websocket in list(WEBSOCKET_CLIENTS):
                try:
                    await websocket.send_json(
                        {
                            "type": "state",
                            "assets": states,
                        }
                    )
                except Exception:
                    dead_clients.append(websocket)

            for websocket in dead_clients:
                if websocket in WEBSOCKET_CLIENTS:
                    WEBSOCKET_CLIENTS.remove(websocket)

        except asyncio.CancelledError:
            raise

        except Exception as exc:
            EVENT_LOGGER.emit(
                "ERROR",
                "SIMULATION",
                (
                    f"{type(exc).__name__}: "
                    f"{exc}"
                ),
                event_type="SIMULATION_ENGINE_ERROR",
            )

            print()
            print("=" * 72)
            print("[SIMULATION ENGINE ERROR]")
            print(f"Type: {type(exc).__name__}")
            print(f"Message: {exc}")
            print("=" * 72)
            print()

        await asyncio.sleep(1.0)


# ============================================================
# LIFESPAN
# ============================================================

@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    initial_states = ENGINE.step()

    EVENT_LOGGER.emit(
        "INFO",
        "SYSTEM",
        "PDM CPS demonstrator starting.",
        event_type="APPLICATION_STARTUP",
        details={
            "assets": list(
                initial_states.keys()
            ),
            "groq_model": GROQ_MODEL,
            "elevenlabs_model": ELEVENLABS_MODEL,
        },
    )

    EVENT_LOGGER.observe_states(
        initial_states
    )

    print()
    print("[SIMULATION] Initial state ready:")
    for asset_id in initial_states:
        print(f"  - {asset_id}")

    print()
    print(f"[GROQ] API key loaded: {bool(GROQ_API_KEY)}")
    print(f"[GROQ] Model: {GROQ_MODEL}")
    print()
    print(f"[ELEVENLABS] API key loaded: {bool(ELEVENLABS_API_KEY)}")
    print(f"[ELEVENLABS] Model: {ELEVENLABS_MODEL}")
    print(f"[ELEVENLABS] Default voice configured: {bool(ELEVENLABS_VOICE_ID)}")
    print()

    task = asyncio.create_task(simulation_loop())

    try:
        yield
    finally:
        EVENT_LOGGER.emit(
            "INFO",
            "SYSTEM",
            "PDM CPS demonstrator shutting down.",
            event_type="APPLICATION_SHUTDOWN",
        )

        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


# ============================================================
# APP
# ============================================================

app = FastAPI(
    title="Industry 4.0 / Industry 5.0 Predictive Maintenance CPS Demonstrator",
    version="6.12.0",
    lifespan=lifespan,
)

app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "app" / "static")),
    name="static",
)


@app.middleware("http")
async def request_audit_and_static_cache(
    request,
    call_next,
):
    started = time.perf_counter()

    try:
        response = await call_next(
            request
        )

    except Exception as exc:
        duration_ms = (
            time.perf_counter()
            - started
        ) * 1000.0

        EVENT_LOGGER.emit(
            "ERROR",
            "HTTP",
            (
                f"{request.method} "
                f"{request.url.path} failed: "
                f"{type(exc).__name__}: {exc}"
            ),
            event_type="HTTP_EXCEPTION",
            details={
                "method": request.method,
                "path": request.url.path,
                "duration_ms": round(
                    duration_ms,
                    2,
                ),
            },
        )

        raise

    duration_ms = (
        time.perf_counter()
        - started
    ) * 1000.0

    EVENT_LOGGER.http(
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        duration_ms=duration_ms,
        client=(
            request.client.host
            if request.client
            else None
        ),
    )

    if request.url.path.startswith(
        "/static/"
    ):
        response.headers[
            "Cache-Control"
        ] = (
            "no-store, no-cache, "
            "must-revalidate, max-age=0"
        )

        response.headers[
            "Pragma"
        ] = "no-cache"

        response.headers[
            "Expires"
        ] = "0"

    return response


# ============================================================
# FRONTEND
# ============================================================

@app.get("/", response_class=HTMLResponse)
async def index():
    return (
        BASE_DIR / "app" / "templates" / "index.html"
    ).read_text(encoding="utf-8")


@app.get("/logs", response_class=HTMLResponse)
async def event_log_dashboard(
    date: str | None = None,
):
    return EVENT_LOGGER.render_html(
        date=date,
        limit=2000,
    )


@app.get("/api/logs")
async def recent_event_logs(
    limit: int = 200,
    level: str | None = None,
    asset_id: str | None = None,
):
    return {
        "events": EVENT_LOGGER.recent(
            limit=limit,
            level=level,
            asset_id=asset_id,
        )
    }


@app.get("/api/logs/dates")
async def event_log_dates():
    return {
        "dates": EVENT_LOGGER.available_dates()
    }


# ============================================================
# ASSETS
# ============================================================

@app.get("/api/assets")
async def get_assets():
    return {
        "assets": [
            {"id": asset_id, **machine}
            for asset_id, machine in MACHINES.items()
        ]
    }


@app.get("/api/state/{asset_id}")
async def get_state(asset_id: str):
    if asset_id not in ENGINE.assets:
        raise HTTPException(status_code=404, detail="Unknown asset")

    state = ENGINE.last_states.get(asset_id)

    if state is None:
        ENGINE.step()
        state = ENGINE.last_states.get(asset_id)

    if state is None:
        raise HTTPException(status_code=503, detail="Machine state unavailable.")

    return state


# ============================================================
# ALARMS
# ============================================================

@app.get("/api/alarms")
async def get_alarms(
    asset_id: str | None = None,
    limit: int = 100,
):
    limit = max(1, min(limit, 500))

    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row

        if asset_id:
            rows = connection.execute(
                """
                SELECT *
                FROM alarms
                WHERE asset_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (asset_id, limit),
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT *
                FROM alarms
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

    return {"alarms": [dict(row) for row in rows]}


@app.post("/api/alarms/{alarm_id}/ack")
async def acknowledge_alarm(alarm_id: str):
    with sqlite3.connect(DB_PATH) as connection:
        cursor = connection.execute(
            "UPDATE alarms SET acknowledged = 1 WHERE id = ?",
            (alarm_id,),
        )

        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Alarm not found")

        connection.commit()

    EVENT_LOGGER.emit(
        "INFO",
        "ALARM",
        f"Alarm acknowledged: {alarm_id}.",
        event_type="ALARM_ACKNOWLEDGED",
        details={
            "alarm_id": alarm_id,
        },
    )

    return {"ok": True}


# ============================================================
# SCENARIOS
# ============================================================

@app.post("/api/inject")
async def inject_scenario(request: InjectRequest):
    if request.asset_id not in ENGINE.assets:
        raise HTTPException(
            status_code=404,
            detail="Unknown asset",
        )

    asset = ENGINE.assets[
        request.asset_id
    ]

    affected_sensors: list[str] = []

    if request.scenario == "comm":
        # Every click creates a new randomized sensor-fault episode.
        # The user no longer has to toggle the same sensor on/off.
        affected_sensors = (
            ENGINE.inject_random_sensor_fault(
                request.asset_id
            )
        )

    elif request.scenario == "sync":
        asset.sync_fault = (
            not asset.sync_fault
        )

    elif request.scenario == "normal":
        asset.scenario = "normal"
        asset.scenario_strength = 0.0

        ENGINE.clear_sensor_faults(
            request.asset_id
        )

        asset.sync_fault = False

    else:
        asset.scenario = (
            request.scenario
        )

        asset.scenario_strength = 1.0

    scenario_level = (
        "HEALTH"
        if request.scenario == "normal"
        else "WARNING"
    )

    EVENT_LOGGER.emit(
        scenario_level,
        "SCENARIO",
        (
            f"Scenario injected: "
            f"{request.scenario}."
        ),
        asset_id=request.asset_id,
        event_type="SCENARIO_INJECTION",
        details={
            "scenario": request.scenario,
            "affected_sensors": affected_sensors,
            "affected_sensor_count": len(
                affected_sensors
            ),
        },
    )

    return {
        "ok": True,
        "asset_id": request.asset_id,
        "scenario": request.scenario,
        "affected_sensors": affected_sensors,
        "affected_sensor_count": len(
            affected_sensors
        ),
    }


# ============================================================
# TRANSFER LEARNING
# ============================================================

@app.post("/api/transfer")
async def start_transfer(request: TransferRequest):
    try:
        job = ENGINE.start_transfer(
            request.source_asset,
            request.target_asset,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    EVENT_LOGGER.emit(
        "INFO",
        "TRANSFER_LEARNING",
        (
            f"Transfer started "
            f"{request.source_asset} "
            f"-> {request.target_asset}."
        ),
        asset_id=request.target_asset,
        event_type="TRANSFER_STARTED",
        details={
            "source_asset": request.source_asset,
            "target_asset": request.target_asset,
            "job": job,
        },
    )

    return {"ok": True, "job": job}


# ============================================================
# FEEDBACK
# ============================================================

@app.post("/api/feedback")
async def register_feedback(request: FeedbackRequest):
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            """
            INSERT INTO feedback(
                ts, asset_id, alarm_id, action, note
            )
            VALUES(?,?,?,?,?)
            """,
            (
                time.time(),
                request.asset_id,
                request.alarm_id,
                request.action,
                request.note,
            ),
        )
        connection.commit()

    EVENT_LOGGER.emit(
        "INFO",
        "HUMAN_FEEDBACK",
        (
            f"Operator feedback registered: "
            f"{request.action}."
        ),
        asset_id=request.asset_id,
        event_type="HUMAN_FEEDBACK",
        details={
            "alarm_id": request.alarm_id,
            "action": request.action,
            "note": request.note,
        },
    )

    return {"ok": True}


# ============================================================
# MACHINE CONTEXT
# ============================================================

def machine_context(asset_id: str) -> dict[str, Any]:
    state = ENGINE.last_states.get(asset_id)

    if state is None:
        ENGINE.step()
        state = ENGINE.last_states.get(asset_id)

    if state is None:
        raise HTTPException(status_code=503, detail="Machine state unavailable.")

    state_timestamp = float(state["timestamp"])
    sync_age_ms = float(state["digital_twin"]["sync_age_ms"])
    sync_timestamp = state_timestamp - sync_age_ms / 1000.0

    sensors = state.get("sensors", {})
    latest_sensor = None

    if sensors:
        latest_sensor = max(
            sensors.values(),
            key=lambda sensor: float(sensor.get("last_seen", 0)),
        )

    new_alarms = state.get("alarms", [])
    alarm_candidates = [
        alarm
        for alarm in new_alarms
        if isinstance(alarm, dict) and alarm.get("created_at")
    ]

    latest_alarm = (
        max(alarm_candidates, key=lambda alarm: float(alarm["created_at"]))
        if alarm_candidates
        else None
    )

    grounded_sensors: dict[str, dict[str, Any]] = {}

    for sensor_id, sensor in sensors.items():
        last_seen = float(sensor.get("last_seen", state_timestamp))
        grounded_sensors[sensor_id] = {
            **sensor,
            "last_seen_iso": timestamp_iso(last_seen),
        }

    return {
        "equipment": state["equipment"],
        "timestamps": {
            "current_machine_state": timestamp_iso(state_timestamp),
            "current_machine_state_unix": state_timestamp,
            "latest_sensor_update": (
                timestamp_iso(float(latest_sensor["last_seen"]))
                if latest_sensor
                else None
            ),
            "digital_twin_last_sync": timestamp_iso(sync_timestamp),
            "digital_twin_sync_age_ms": sync_age_ms,
            "latest_alarm": (
                timestamp_iso(float(latest_alarm["created_at"]))
                if latest_alarm
                else None
            ),
        },
        "components": state.get("components", {}),
        "sensors": grounded_sensors,
        "operational": state.get("operational", {}),
        "local_processing": state.get("local", {}),
        "machine_condition": {
            "status": str(state["digital_twin"]["state"]).lower(),
            "anomaly_score": state["edge"]["anomaly_score"],
            "degradation_index": state["edge"]["degradation_index"],
            "drift_score": state["edge"].get("drift_score"),
            "confidence": state["edge"]["confidence"],
            "uncertainty": state["edge"]["uncertainty"],
            "model_version": state["edge"].get("model_version"),
            "reconstruction": state["edge"].get("reconstruction", {}),
        },
        "digital_twin": state["digital_twin"],
        "online_learning": state.get("online_learning", {}),
        "transfer_learning": state.get("transfer_learning", {}),
        "explanation_evidence": state["edge"].get("xai", {}),
        "recommendations": state["edge"].get("recommendations", []),
        "active_alarms": state.get("active_alarms", state.get("alarms", [])),
        "critical_action": state.get("critical_action"),
    }


def compact_machine_context(context: dict[str, Any]) -> dict[str, Any]:
    """Create a compact grounding payload for Groq.

    The full state remains available to the frontend and SQLite. The LLM only
    receives current information needed to answer operator questions, avoiding
    reconstruction history and other high-volume payloads.
    """

    reconstruction = context.get("machine_condition", {}).get("reconstruction", {})
    residuals = reconstruction.get("residuals", {})
    top_residuals = dict(
        sorted(
            residuals.items(),
            key=lambda item: item[1],
            reverse=True,
        )[:4]
    )

    compact_components: dict[str, dict[str, Any]] = {}
    for component_id, component in context.get("components", {}).items():
        compact_components[component_id] = {
            "name": component.get("name"),
            "status": component.get("status"),
            "health": component.get("health"),
            "degradation": component.get("degradation"),
            "rul_label": component.get("rul_label"),
            "sensors": component.get("sensors", []),
            "recommended_action": component.get("recommended_action"),
        }

    compact_sensors: dict[str, dict[str, Any]] = {}
    for sensor_id, sensor in context.get("sensors", {}).items():
        compact_sensors[sensor_id] = {
            "name": sensor.get("name"),
            "component": sensor.get("component"),
            "signal": sensor.get("signal"),
            "online": sensor.get("online"),
            "value": sensor.get("value"),
            "unit": sensor.get("unit"),
            "signal_quality": sensor.get("signal_quality"),
            "latency_ms": sensor.get("latency_ms"),
            "sync_error_ms": sensor.get("sync_error_ms"),
            "last_seen_iso": sensor.get("last_seen_iso"),
        }

    online = context.get("online_learning", {})
    transfer = context.get("transfer_learning", {})
    digital_twin = context.get("digital_twin", {})
    machine_condition = context.get("machine_condition", {})

    return {
        "equipment": context.get("equipment", {}),
        "timestamps": context.get("timestamps", {}),
        "components": compact_components,
        "sensors": compact_sensors,
        "operational": context.get("operational", {}),
        "local_processing": context.get("local_processing", {}),
        "machine_condition": {
            "status": machine_condition.get("status"),
            "anomaly_score": machine_condition.get("anomaly_score"),
            "degradation_index": machine_condition.get("degradation_index"),
            "drift_score": machine_condition.get("drift_score"),
            "confidence": machine_condition.get("confidence"),
            "uncertainty": machine_condition.get("uncertainty"),
            "model_version": machine_condition.get("model_version"),
            "reconstruction": {
                "mode": reconstruction.get("mode"),
                "error": reconstruction.get("error"),
                "threshold": reconstruction.get("threshold"),
                "margin": reconstruction.get("margin"),
                "ratio": reconstruction.get("ratio"),
                "decision": reconstruction.get("decision"),
                "is_anomaly": reconstruction.get("is_anomaly"),
                "top_residuals": top_residuals,
            },
        },
        "digital_twin": {
            "state": digital_twin.get("state"),
            "health": digital_twin.get("health"),
            "degradation": digital_twin.get("degradation"),
            "sync_age_ms": digital_twin.get("sync_age_ms"),
            "operating_mode": digital_twin.get("operating_mode"),
        },
        "online_learning": {
            "phase": online.get("phase"),
            "progress": online.get("progress"),
            "drift_score": online.get("drift_score"),
            "model_version": online.get("model_version"),
            "candidate_version": online.get("candidate_version"),
            "validation_metrics": online.get("validation_metrics", {}),
            "last_result": online.get("last_result", {}),
        },
        "transfer_learning": {
            "role": transfer.get("role"),
            "phase": transfer.get("phase"),
            "progress": transfer.get("progress"),
            "source": transfer.get("source"),
            "target": transfer.get("target"),
            "metrics": transfer.get("metrics", {}),
        },
        "xai": context.get("explanation_evidence", {}),
        "recommendations": context.get("recommendations", [])[:4],
        "active_alarms": context.get("active_alarms", [])[:5],
        "critical_action": context.get("critical_action"),
    }



# ============================================================
# OPERATOR LANGUAGE
# ============================================================

def normalize_language_code(
    requested: str | None,
    question: str = "",
) -> str:
    """Resolve the operator-selected locale.

    "auto" means: infer the language from the current operator question.
    Explicit selections are treated as the source of truth.
    """

    raw = (requested or "auto").strip()

    if not raw or raw.lower() == "auto":
        return detect_fallback_language(question)

    normalized = raw.replace("_", "-")
    lower = normalized.lower()

    aliases = {
        "pt": "pt-PT",
        "pt-pt": "pt-PT",
        "pt-br": "pt-BR",
        "en": "en-US",
        "en-us": "en-US",
        "en-gb": "en-GB",
        "es": "es-ES",
        "es-es": "es-ES",
        "fr": "fr-FR",
        "fr-fr": "fr-FR",
        "de": "de-DE",
        "de-de": "de-DE",
        "it": "it-IT",
        "it-it": "it-IT",
        "ar": "ar-SA",
        "ar-sa": "ar-SA",
        "ja": "ja-JP",
        "ja-jp": "ja-JP",
        "zh": "zh-CN",
        "zh-cn": "zh-CN",
    }

    return aliases.get(lower, normalized)


def language_name(locale: str) -> str:
    return LANGUAGE_LABELS.get(locale, locale)


def elevenlabs_voice_for(locale: str) -> str:
    primary = locale.split("-", 1)[0].lower()

    return (
        ELEVENLABS_VOICE_BY_LANGUAGE.get(primary, "")
        or ELEVENLABS_VOICE_ID
    )


# ============================================================
# INTENT / COMPONENT DETECTION
# ============================================================

COMPONENT_ALIASES = {
    "motor": {
        "motor",
        "motor elétrico",
        "motor eletrico",
        "electric motor",
        "moteur",
        "motore",
    },
    "bearing": {
        "bearing",
        "rolamento",
        "roulement",
        "cojinete",
        "lager",
        "cuscinetto",
    },
    "cooling": {
        "cooling",
        "arrefecimento",
        "refrigeração",
        "refrigeracao",
        "refroidissement",
        "refrigeración",
    },
    "rotor": {"rotor"},
    "stator": {"stator", "estator"},
    "inverter": {"inverter", "inversor", "variador"},
    "impeller": {"impeller", "impulsor", "rotor da bomba"},
    "seal": {"seal", "vedação", "vedacao", "selo mecânico", "selo mecanico"},
    "gears": {"gear", "gears", "engrenagem", "engrenagens", "engrenaje"},
    "lubrication": {"lubrication", "lubrificação", "lubrificacao", "lubricación"},
    "compression_stage": {
        "compression stage",
        "compressor stage",
        "estágio de compressão",
        "estagio de compressao",
    },
    "air_circuit": {"air circuit", "circuito de ar", "pneumatic circuit"},
    "input_shaft": {"input shaft", "eixo de entrada"},
    "output_shaft": {"output shaft", "eixo de saída", "eixo de saida"},
}


def detect_component(question: str, context: dict[str, Any]) -> str | None:
    text = question.lower()
    available_components = context.get("components", {})

    for component_id, aliases in COMPONENT_ALIASES.items():
        if component_id not in available_components:
            continue
        if any(alias in text for alias in aliases):
            return component_id

    return None


def contains_any(text: str, expressions: tuple[str, ...]) -> bool:
    return any(expression in text for expression in expressions)


def detect_fallback_language(question: str) -> str:
    text = question.strip().lower()

    if contains_any(
        text,
        (
            "qual ",
            "como ",
            "estado ",
            "máquina",
            "maquina",
            "rolamento",
            "sensores",
            "vida útil",
            "vida util",
            "problema",
            "quando",
            "está",
            "esta ",
            "erro de reconstrução",
            "erro de reconstrucao",
            "aprendizagem",
        ),
    ):
        return "pt-PT"

    if contains_any(text, ("cuál ", "cual ", "cómo ", "cojinete", "sensores")):
        return "es-ES"

    if contains_any(text, ("quel ", "quelle ", "comment ", "roulement", "capteur")):
        return "fr-FR"

    return "en-US"


def asks_for_timestamp(question: str) -> bool:
    text = question.lower()
    return contains_any(
        text,
        (
            "timestamp",
            "time stamp",
            "what time",
            "current time",
            "when was",
            "quando",
            "hora",
            "horário",
            "horario",
            "momento",
            "cuándo",
            "quelle heure",
            "quand",
        ),
    )


def asks_for_rul(question: str) -> bool:
    text = question.lower()
    return contains_any(
        text,
        (
            "rul",
            "remaining useful life",
            "useful life",
            "vida útil",
            "vida util",
            "tempo restante",
            "durée de vie",
            "duree de vie",
        ),
    )


def asks_problem_component(question: str) -> bool:
    text = question.lower().strip()
    return contains_any(
        text,
        (
            "what component",
            "which component",
            "component has a problem",
            "component is failing",
            "what part",
            "which part",
            "qual componente",
            "que componente",
            "qual peça",
            "qual peca",
            "que peça",
            "que peca",
            "componente com problema",
            "peça com problema",
            "peca com problema",
            "qué componente",
            "quel composant",
        ),
    )


def asks_machine_condition(question: str) -> bool:
    text = question.lower().strip()
    return contains_any(
        text,
        (
            "how are you",
            "how are you doing",
            "how is the machine",
            "are you ok",
            "are you okay",
            "como estás",
            "como estas",
            "como está",
            "como esta",
            "estás bem",
            "estas bem",
            "qual é o teu estado",
            "qual e o teu estado",
        ),
    )


def asks_sensor_status(question: str) -> bool:
    text = question.lower().strip()
    return contains_any(
        text,
        (
            "sensor",
            "sensors",
            "sensores",
            "capteur",
            "capteurs",
            "connectivity",
            "conectividade",
            "communication",
            "comunicação",
            "comunicacao",
        ),
    )


def asks_reconstruction(question: str) -> bool:
    text = question.lower().strip()
    return contains_any(
        text,
        (
            "reconstruction",
            "autoencoder",
            "threshold",
            "limiar",
            "erro de reconstrução",
            "erro de reconstrucao",
            "anomaly score",
            "anomaly detection",
            "deteção de anomalia",
            "detecao de anomalia",
        ),
    )


def asks_online_learning(question: str) -> bool:
    text = question.lower().strip()
    return contains_any(
        text,
        (
            "online learning",
            "online adaptation",
            "concept drift",
            "drift",
            "candidate model",
            "model update",
            "aprendizagem online",
            "adaptação online",
            "adaptacao online",
            "deriva de conceito",
        ),
    )


def asks_transfer_learning(question: str) -> bool:
    text = question.lower().strip()
    return contains_any(
        text,
        (
            "transfer learning",
            "negative transfer",
            "source asset",
            "target asset",
            "transferência de aprendizagem",
            "transferencia de aprendizagem",
            "transferência entre",
            "transferencia entre",
        ),
    )


# ============================================================
# LOCAL GROUNDED FALLBACK
# ============================================================

def local_fallback(
    question: str,
    context: dict[str, Any],
    component: str | None,
    selected_language: str = "auto",
) -> ChatResponse:
    language = normalize_language_code(
        selected_language,
        question,
    )
    equipment = context["equipment"]

    if asks_for_timestamp(question):
        timestamp = context["timestamps"]["current_machine_state"]
        answer = (
            f"The current state of machine {equipment['id']} — {equipment['name']} — "
            f"was recorded at {timestamp}."
        )
        if language == "pt-PT":
            answer = (
                f"O estado atual da máquina {equipment['id']} — {equipment['name']} — "
                f"foi registado em {timestamp}."
            )

        return ChatResponse(
            mode="local-grounded-fallback",
            answer=answer,
            language=language,
            panel="general",
            severity="normal",
        )

    if component:
        component_state = context["components"][component]
        severity = component_state.get("status", "unknown")
        rul = component_state.get("rul_label", "unavailable")

        answer = (
            f"{component_state['name']} is currently {severity}. "
            f"Its health is {component_state.get('health')}% and its estimated "
            f"remaining useful life is {rul}."
        )
        if language == "pt-PT":
            answer = (
                f"O componente {component_state['name']} encontra-se atualmente "
                f"em estado {severity}. A saúde é de {component_state.get('health')}% "
                f"e a vida útil restante estimada é de {rul}."
            )

        return ChatResponse(
            mode="local-grounded-fallback",
            answer=answer,
            language=language,
            focus_component=component,
            focus_sensors=component_state.get("sensors", []),
            panel="digital_twin",
            severity=(
                severity
                if severity in {"normal", "warning", "degraded", "critical", "unknown"}
                else "unknown"
            ),
        )

    if asks_problem_component(question):
        components = context.get("components", {})
        abnormal = [
            item
            for item in components.values()
            if item.get("status") != "normal"
        ]

        if abnormal:
            worst = min(
                abnormal,
                key=lambda item: float(item.get("health", 100)),
            )
            answer = (
                f"The component requiring the most attention is {worst['name']}. "
                f"It is {worst['status']}, with health at {worst['health']}% and "
                f"an estimated remaining useful life of {worst['rul_label']}."
            )
            if language == "pt-PT":
                answer = (
                    f"O componente que neste momento requer mais atenção é "
                    f"{worst['name']}. Encontra-se em estado {worst['status']}, "
                    f"com saúde de {worst['health']}% e vida útil restante estimada "
                    f"de {worst['rul_label']}."
                )

            return ChatResponse(
                mode="local-grounded-fallback",
                answer=answer,
                language=language,
                focus_component=worst.get("id"),
                focus_sensors=worst.get("sensors", []),
                panel="digital_twin",
                severity=worst.get("status", "unknown"),
            )

        answer = "No component currently shows an abnormal condition."
        if language == "pt-PT":
            answer = "Neste momento nenhum componente apresenta uma condição anormal."

        return ChatResponse(
            mode="local-grounded-fallback",
            answer=answer,
            language=language,
            panel="digital_twin",
            severity="normal",
        )

    if asks_sensor_status(question):
        sensors = context.get("sensors", {})
        offline = [sensor for sensor in sensors.values() if not sensor.get("online")]

        if offline:
            names = ", ".join(sensor.get("name", "sensor") for sensor in offline[:3])
            answer = f"Not all sensors are online. The affected sensor(s) are: {names}."
            if language == "pt-PT":
                answer = f"Nem todos os sensores estão online. Os sensores afetados são: {names}."
            severity = "warning"
        else:
            answer = f"All {len(sensors)} sensors of this machine are currently online."
            if language == "pt-PT":
                answer = f"Os {len(sensors)} sensores desta máquina estão atualmente online."
            severity = "normal"

        return ChatResponse(
            mode="local-grounded-fallback",
            answer=answer,
            language=language,
            panel="sensors",
            severity=severity,
        )

    if asks_reconstruction(question):
        reconstruction = context.get("machine_condition", {}).get("reconstruction", {})
        error = reconstruction.get("error")
        threshold = reconstruction.get("threshold")
        decision = reconstruction.get("decision", "unknown")

        answer = (
            f"The current reconstruction error is {error}, the anomaly threshold is "
            f"{threshold}, and the current decision is {decision}."
        )
        if language == "pt-PT":
            answer = (
                f"O erro de reconstrução atual é {error}, o limiar de anomalia é "
                f"{threshold} e a decisão atual é {decision}."
            )

        return ChatResponse(
            mode="local-grounded-fallback",
            answer=answer,
            language=language,
            panel="learning",
            severity=("warning" if reconstruction.get("is_anomaly") else "normal"),
        )

    if asks_transfer_learning(question):
        transfer = context.get("transfer_learning", {})
        phase = transfer.get("phase", "idle")
        progress = transfer.get("progress", 0)
        metrics = transfer.get("metrics", {})
        decision = metrics.get("decision")

        if decision:
            answer = (
                f"Transfer learning is {phase} at {progress}%. The validation decision "
                f"is {decision}. Negative transfer is "
                f"{'present' if metrics.get('negative_transfer') else 'not detected'}."
            )
            if language == "pt-PT":
                answer = (
                    f"A transferência de aprendizagem está em {phase}, com {progress}% "
                    f"de progresso. A decisão de validação é {decision}. "
                    f"{'Foi detetada transferência negativa.' if metrics.get('negative_transfer') else 'Não foi detetada transferência negativa.'}"
                )
        else:
            answer = f"Transfer learning is currently in phase {phase}, at {progress}% progress."
            if language == "pt-PT":
                answer = f"A transferência de aprendizagem está atualmente na fase {phase}, com {progress}% de progresso."

        return ChatResponse(
            mode="local-grounded-fallback",
            answer=answer,
            language=language,
            panel="learning",
            severity="normal",
        )

    if asks_online_learning(question):
        online = context.get("online_learning", {})
        phase = online.get("phase", "monitoring")
        drift = online.get("drift_score")
        version = online.get("model_version")
        result = online.get("last_result", {})

        if result:
            decision = result.get("decision", "unknown")
            answer = (
                f"Online adaptation is currently in phase {phase}. Drift score is {drift}, "
                f"current model is {version}, and the last adaptation decision was {decision}."
            )
            if language == "pt-PT":
                answer = (
                    f"A adaptação online encontra-se na fase {phase}. O drift score é {drift}, "
                    f"o modelo atual é {version} e a última decisão de adaptação foi {decision}."
                )
        else:
            answer = (
                f"Online learning is currently in phase {phase}. Drift score is {drift} "
                f"and the active model is {version}."
            )
            if language == "pt-PT":
                answer = (
                    f"A aprendizagem online encontra-se na fase {phase}. O drift score é "
                    f"{drift} e o modelo ativo é {version}."
                )

        return ChatResponse(
            mode="local-grounded-fallback",
            answer=answer,
            language=language,
            panel="learning",
            severity="normal",
        )

    if asks_for_rul(question):
        components = context.get("components", {})

        if components:
            worst = min(
                components.values(),
                key=lambda item: float(item.get("health", 100)),
            )
            rul = worst.get("rul_label", "unavailable")
            answer = (
                f"The component currently limiting the machine condition most is "
                f"{worst['name']}. Its estimated remaining useful life is {rul}."
            )
            if language == "pt-PT":
                answer = (
                    f"O componente que atualmente mais limita a condição da máquina é "
                    f"{worst['name']}. A sua vida útil restante estimada é de {rul}."
                )

            return ChatResponse(
                mode="local-grounded-fallback",
                answer=answer,
                language=language,
                focus_component=worst.get("id"),
                focus_sensors=worst.get("sensors", []),
                panel="digital_twin",
                severity=worst.get("status", "unknown"),
            )

    if asks_machine_condition(question):
        machine_status = context.get("machine_condition", {}).get("status", "unknown")
        components = context.get("components", {})
        abnormal = [
            item
            for item in components.values()
            if item.get("status") != "normal"
        ]

        worst = None
        if abnormal:
            worst = min(
                abnormal,
                key=lambda item: float(item.get("health", 100)),
            )

            critical_action = context.get("critical_action")

            answer = (
                f"I am operating, but my current condition is {machine_status}. "
                f"The component requiring the most attention is {worst['name']}."
            )

            if critical_action and critical_action.get("required"):
                answer += (
                    f" A controlled stop is requested within "
                    f"{critical_action.get('stop_within_hours')} hours. "
                    f"The limiting estimated RUL is "
                    f"{critical_action.get('machine_limiting_rul_label')}."
                )

            if language == "pt-PT":
                answer = (
                    f"Estou operacional, mas a minha condição atual é {machine_status}. "
                    f"O componente que neste momento requer mais atenção é {worst['name']}."
                )

                if critical_action and critical_action.get("required"):
                    answer += (
                        f" Deve ser solicitada uma paragem controlada dentro de "
                        f"{critical_action.get('stop_within_hours')} horas. "
                        f"A vida útil restante estimada do componente limitante é "
                        f"{critical_action.get('machine_limiting_rul_label')}."
                    )
        else:
            answer = (
                "I am operating normally. No component currently requires maintenance attention."
            )
            if language == "pt-PT":
                answer = (
                    "Estou a funcionar normalmente. Neste momento nenhum componente "
                    "requer atenção de manutenção."
                )

        return ChatResponse(
            mode="local-grounded-fallback",
            answer=answer,
            language=language,
            focus_component=(worst.get("id") if worst else None),
            focus_sensors=(worst.get("sensors", []) if worst else []),
            panel="digital_twin",
            severity=(
                machine_status
                if machine_status in {"normal", "warning", "degraded", "critical"}
                else "unknown"
            ),
        )

    machine_status = context.get("machine_condition", {}).get("status", "unknown")
    answer = (
        f"Machine {equipment['id']} — {equipment['name']} — is currently {machine_status}."
    )
    if language == "pt-PT":
        answer = (
            f"A máquina {equipment['id']} — {equipment['name']} — encontra-se "
            f"atualmente em estado {machine_status}."
        )

    return ChatResponse(
        mode="local-grounded-fallback",
        answer=answer,
        language=language,
        panel="general",
        severity=(
            machine_status
            if machine_status in {"normal", "warning", "degraded", "critical"}
            else "unknown"
        ),
    )


# ============================================================
# GROQ JSON
# ============================================================

def parse_json_response(raw: str) -> dict[str, Any]:
    if raw is None:
        raise ValueError("Groq response is None.")

    text = raw.replace("\ufeff", "").strip()

    if not text:
        raise ValueError("Groq response is empty.")

    if text.startswith("```"):
        lines = [
            line
            for line in text.splitlines()
            if not line.strip().startswith("```")
        ]
        text = "\n".join(lines).strip()

    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")

        if start == -1 or end == -1 or end <= start:
            raise ValueError("Groq returned content without a JSON object.")

        result = json.loads(text[start : end + 1])

    if not isinstance(result, dict):
        raise ValueError("Groq response must be a JSON object.")

    return result


def call_groq_json(complete_prompt: str) -> dict[str, Any]:
    client = Groq(api_key=GROQ_API_KEY)

    completion = client.chat.completions.create(
        model=GROQ_MODEL,
        reasoning_effort="none",
        reasoning_format="hidden",
        response_format={"type": "json_object"},
        temperature=0.4,
        top_p=0.8,
        max_completion_tokens=350,
        stream=False,
        messages=[
            {
                "role": "user",
                "content": complete_prompt,
            }
        ],
    )

    choice = completion.choices[0]
    raw = (choice.message.content or "").strip()

    print()
    print("=" * 72)
    print("[GROQ RESPONSE DEBUG]")
    print(f"Model: {GROQ_MODEL}")
    print(f"Finish reason: {choice.finish_reason}")
    print(f"Content length: {len(raw)}")
    print("=" * 72)
    print()

    if not raw:
        raise ValueError("Groq returned an empty response.")

    return parse_json_response(raw)


# ============================================================
# CHAT
# ============================================================

@app.post("/api/chat", response_model=ChatResponse)
async def chat_with_machine(request: ChatRequest):
    EVENT_LOGGER.emit(
        "INFO",
        "HUMAN_MACHINE",
        "Operator question received.",
        asset_id=request.asset_id,
        event_type="CHAT_REQUEST",
        details={
            "language": request.language,
            "question": request.question[:500],
        },
    )

    if request.asset_id not in ENGINE.assets:
        raise HTTPException(status_code=404, detail="Unknown asset")

    context = machine_context(request.asset_id)
    llm_context = compact_machine_context(context)
    local_component = detect_component(request.question, context)

    selected_language = normalize_language_code(
        request.language,
        request.question,
    )
    explicit_language = (
        bool(request.language)
        and request.language.strip().lower() != "auto"
    )

    allowed_components = list(context.get("components", {}).keys())
    allowed_sensors = list(context.get("sensors", {}).keys())

    if not GROQ_API_KEY:
        return local_fallback(
            request.question,
            context,
            local_component,
            request.language,
        )

    language_instruction = (
        f"Answer ONLY in {language_name(selected_language)} "
        f"and return language='{selected_language}'."
        if explicit_language
        else (
            "Answer naturally in the language of the latest operator question "
            "and return its BCP-47 language code."
        )
    )

    instructions = f"""
You speak on behalf of the selected industrial machine.
{language_instruction}
Use natural, non-technical wording whenever possible while remaining exact.
Use ONLY MACHINE_CONTEXT. Never invent measurements, timestamps, alarms,
component states, RUL, reconstruction values, learning metrics or model versions.

For component questions, set focus_component to the exact component ID and
focus_sensors to that component's real sensor IDs.
For sensor/connectivity questions use panel="sensors".
For alarms use panel="alarms".
For reconstruction, anomaly, online learning or transfer learning use panel="learning".
For component condition/RUL use panel="digital_twin".

If asked about reconstruction, compare error and threshold exactly.
If asked about online learning, use online_learning only.
If asked about transfer learning, distinguish progress from validation result and
mention negative transfer when present.
RUL is an estimate, not a guaranteed failure time.

Allowed component IDs: {json.dumps(allowed_components, ensure_ascii=False)}
Allowed sensor IDs: {json.dumps(allowed_sensors, ensure_ascii=False)}

Return exactly one JSON object:
{{
  "answer": "natural language answer",
  "language": "BCP-47 language code",
  "focus_component": "component ID or null",
  "focus_sensors": ["sensor ID"],
  "panel": "digital_twin | sensors | alarms | learning | general",
  "severity": "normal | warning | degraded | critical | unknown"
}}
""".strip()

    complete_prompt = (
        instructions
        + "\n\nMACHINE_CONTEXT="
        + json.dumps(
            llm_context,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + "\n\nOPERATOR_QUESTION="
        + request.question
    )

    try:
        data = call_groq_json(complete_prompt)

        component = data.get("focus_component")
        if component not in allowed_components:
            component = (
                local_component
                if local_component in allowed_components
                else None
            )

        raw_sensors = data.get("focus_sensors", [])
        if not isinstance(raw_sensors, list):
            raw_sensors = []

        sensors = [
            sensor_id
            for sensor_id in raw_sensors
            if sensor_id in allowed_sensors
        ]

        if component and not sensors:
            sensors = context["components"][component].get("sensors", [])

        panel = data.get("panel", "general")
        if panel not in {
            "digital_twin",
            "sensors",
            "alarms",
            "learning",
            "general",
        }:
            panel = "general"

        severity = data.get("severity", "unknown")
        if severity not in {
            "normal",
            "warning",
            "degraded",
            "critical",
            "unknown",
        }:
            severity = "unknown"

        if explicit_language:
            language = selected_language
        else:
            language = str(data.get("language", "")).strip()
            if not language:
                language = detect_fallback_language(request.question)

        answer = str(data.get("answer", "")).strip()
        if not answer:
            raise ValueError("Groq returned an empty answer.")

        return ChatResponse(
            mode="groq-grounded-natural-language",
            answer=answer,
            language=language,
            focus_component=component,
            focus_sensors=sensors,
            panel=panel,
            severity=severity,
        )

    except Exception as exc:
        EVENT_LOGGER.emit(
            "ERROR",
            "HUMAN_MACHINE",
            (
                f"Groq chat failed: "
                f"{type(exc).__name__}: {exc}"
            ),
            asset_id=request.asset_id,
            event_type="GROQ_CHAT_ERROR",
            details={
                "model": GROQ_MODEL,
                "language": request.language,
            },
        )

        print()
        print("=" * 72)
        print("[GROQ CHAT ERROR]")
        print(f"Type: {type(exc).__name__}")
        print(f"Message: {exc}")
        print(f"Model: {GROQ_MODEL}")
        print(f"API key loaded: {bool(GROQ_API_KEY)}")
        print("=" * 72)
        print()

        return local_fallback(
            request.question,
            context,
            local_component,
            request.language,
        )



# ============================================================
# ELEVENLABS NEURAL TEXT-TO-SPEECH
# ============================================================

@app.post("/api/tts")
async def text_to_speech(request: TTSRequest):
    EVENT_LOGGER.emit(
        (
            "CRITICAL"
            if request.style == "critical"
            else "INFO"
        ),
        "VOICE",
        (
            "Critical voice alarm requested."
            if request.style == "critical"
            else "Voice response requested."
        ),
        event_type="TTS_REQUEST",
        details={
            "language": request.language,
            "style": request.style,
            "text_preview": request.text[:240],
        },
    )

    """Generate neural speech with ElevenLabs.

    The API key never leaves the backend. The frontend receives only audio.
    If ElevenLabs is unavailable or not configured, this endpoint returns 503
    and the browser falls back to Web Speech.
    """

    if not ELEVENLABS_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="ElevenLabs is not configured.",
        )

    locale = normalize_language_code(
        request.language,
    )

    voice_id = elevenlabs_voice_for(locale)

    if not voice_id:
        raise HTTPException(
            status_code=503,
            detail=(
                "No ElevenLabs voice is configured. Set "
                "ELEVENLABS_VOICE_ID or a language-specific voice variable."
            ),
        )

    text = request.text.strip()

    if not text:
        raise HTTPException(
            status_code=400,
            detail="Speech text is empty.",
        )

    is_critical = request.style == "critical"

    payload = {
        "text": text,
        "model_id": ELEVENLABS_MODEL,
        "voice_settings": {
            "stability": 0.52 if is_critical else 0.43,
            "similarity_boost": 0.84,
            "style": 0.32 if is_critical else 0.12,
            "use_speaker_boost": True,
        },
    }

    url = (
        "https://api.elevenlabs.io/v1/text-to-speech/"
        + voice_id
    )

    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(35.0),
        ) as client:
            response = await client.post(
                url,
                params={
                    "output_format": "mp3_44100_128",
                },
                headers={
                    "xi-api-key": ELEVENLABS_API_KEY,
                    "Content-Type": "application/json",
                    "Accept": "audio/mpeg",
                },
                json=payload,
            )

    except httpx.HTTPError as exc:
        EVENT_LOGGER.emit(
            "ERROR",
            "VOICE",
            (
                f"ElevenLabs request failed: "
                f"{type(exc).__name__}: {exc}"
            ),
            event_type="ELEVENLABS_TTS_ERROR",
            details={
                "language": locale,
                "model": ELEVENLABS_MODEL,
            },
        )

        print()
        print("=" * 72)
        print("[ELEVENLABS TTS ERROR]")
        print(f"Type: {type(exc).__name__}")
        print(f"Message: {exc}")
        print("=" * 72)
        print()

        raise HTTPException(
            status_code=503,
            detail="ElevenLabs TTS request failed.",
        ) from exc

    if response.status_code != 200:
        error_text = response.text[:800]

        EVENT_LOGGER.emit(
            "ERROR",
            "VOICE",
            (
                f"ElevenLabs returned "
                f"HTTP {response.status_code}."
            ),
            event_type="ELEVENLABS_TTS_HTTP_ERROR",
            details={
                "status_code": response.status_code,
                "language": locale,
                "model": ELEVENLABS_MODEL,
                "response": error_text,
            },
        )

        print()
        print("=" * 72)
        print("[ELEVENLABS TTS ERROR]")
        print(f"Status: {response.status_code}")
        print(f"Language: {locale}")
        print(f"Model: {ELEVENLABS_MODEL}")
        print(f"Response: {error_text}")
        print("=" * 72)
        print()

        raise HTTPException(
            status_code=503,
            detail="ElevenLabs TTS is currently unavailable.",
        )

    EVENT_LOGGER.emit(
        (
            "CRITICAL"
            if is_critical
            else "INFO"
        ),
        "VOICE",
        (
            "Critical voice alarm generated."
            if is_critical
            else "Voice response generated."
        ),
        event_type="TTS_SUCCESS",
        details={
            "provider": "elevenlabs",
            "language": locale,
            "model": ELEVENLABS_MODEL,
            "bytes": len(
                response.content
            ),
        },
    )

    return Response(
        content=response.content,
        media_type="audio/mpeg",
        headers={
            "Cache-Control": "no-store",
            "X-TTS-Provider": "elevenlabs",
            "X-TTS-Language": locale,
        },
    )


# ============================================================
# WEBSOCKET
# ============================================================

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    WEBSOCKET_CLIENTS.append(websocket)

    EVENT_LOGGER.emit(
        "INFO",
        "WEBSOCKET",
        "Frontend WebSocket connected.",
        event_type="WEBSOCKET_CONNECTED",
        details={
            "clients": len(
                WEBSOCKET_CLIENTS
            ),
        },
    )

    try:
        while True:
            await websocket.receive_text()

    except WebSocketDisconnect:
        if websocket in WEBSOCKET_CLIENTS:
            WEBSOCKET_CLIENTS.remove(websocket)

        EVENT_LOGGER.emit(
            "INFO",
            "WEBSOCKET",
            "Frontend WebSocket disconnected.",
            event_type="WEBSOCKET_DISCONNECTED",
            details={
                "clients": len(
                    WEBSOCKET_CLIENTS
                ),
            },
        )

    except Exception:
        if websocket in WEBSOCKET_CLIENTS:
            WEBSOCKET_CLIENTS.remove(websocket)
