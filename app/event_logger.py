# ============================================================
# Copyright (c) 2026 Leonel Olimpio Silima
# PhD Research Proposal — Predictive Maintenance CPS Demonstrator
# All rights reserved.
# ============================================================

from __future__ import annotations

import html
import json
import os
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any


class EventLogger:
    """
    Central event logger for the PDM CPS live demonstrator.

    Outputs are organized automatically by local calendar date:

        logs/
        └── YYYY-MM-DD/
            ├── events.log
            ├── events.jsonl
            └── events.html

    Severity colours:
        HEALTH   -> green
        INFO     -> cyan
        WARNING  -> yellow
        DEGRADED -> orange
        CRITICAL -> red
        ERROR    -> magenta

    The logger stores only event transitions plus periodic health snapshots,
    avoiding a new disk record every simulation second.
    """

    LEVELS = (
        "HEALTH",
        "INFO",
        "WARNING",
        "DEGRADED",
        "CRITICAL",
        "ERROR",
    )

    ANSI = {
        "HEALTH": "\033[1;32m",
        "INFO": "\033[1;36m",
        "WARNING": "\033[1;33m",
        "DEGRADED": "\033[38;5;208m",
        "CRITICAL": "\033[1;31m",
        "ERROR": "\033[1;35m",
    }

    ANSI_RESET = "\033[0m"

    HTML_COLOURS = {
        "HEALTH": "#45d38b",
        "INFO": "#42d2ff",
        "WARNING": "#ffc342",
        "DEGRADED": "#ff8a24",
        "CRITICAL": "#ff4d5f",
        "ERROR": "#e879f9",
    }

    def __init__(
        self,
        root_dir: str | Path,
        health_interval_seconds: float = 30.0,
        html_max_events: int = 3000,
        memory_max_events: int = 2000,
    ) -> None:
        self.root_dir = Path(root_dir)
        self.root_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.health_interval_seconds = max(
            5.0,
            float(health_interval_seconds),
        )

        self.html_max_events = max(
            100,
            int(html_max_events),
        )

        self._lock = threading.RLock()

        self._recent: deque[dict[str, Any]] = deque(
            maxlen=max(
                100,
                int(memory_max_events),
            )
        )

        self._previous_states: dict[
            str,
            dict[str, Any],
        ] = {}

        self._last_health_snapshot: dict[
            str,
            float,
        ] = {}

    # ========================================================
    # Public API
    # ========================================================

    def emit(
        self,
        level: str,
        category: str,
        message: str,
        *,
        asset_id: str | None = None,
        component: str | None = None,
        event_type: str | None = None,
        details: dict[str, Any] | None = None,
        timestamp: float | None = None,
    ) -> dict[str, Any]:
        level = str(
            level
            or "INFO"
        ).upper()

        if level not in self.LEVELS:
            level = "INFO"

        timestamp = (
            float(timestamp)
            if timestamp is not None
            else time.time()
        )

        local_dt = datetime.fromtimestamp(
            timestamp
        ).astimezone()

        record = {
            "timestamp": timestamp,
            "date": local_dt.strftime(
                "%Y-%m-%d"
            ),
            "time": local_dt.strftime(
                "%H:%M:%S.%f"
            )[:-3],
            "timezone": local_dt.strftime(
                "%z"
            ),
            "level": level,
            "category": str(
                category
                or "SYSTEM"
            ).upper(),
            "event_type": str(
                event_type
                or category
                or "EVENT"
            ).upper(),
            "asset_id": asset_id,
            "component": component,
            "message": str(message),
            "details": (
                details
                if isinstance(
                    details,
                    dict,
                )
                else {}
            ),
        }

        with self._lock:
            self._recent.append(
                record
            )

            self._write_record(
                record
            )

            self._rewrite_html(
                record["date"]
            )

        self._print_coloured(
            record
        )

        return record

    def observe_states(
        self,
        states: dict[str, dict[str, Any]],
    ) -> None:
        """
        Observe all assets and automatically create log entries when
        something meaningful changes.
        """

        now = time.time()

        for (
            asset_id,
            state,
        ) in states.items():
            previous = self._previous_states.get(
                asset_id
            )

            current = self._snapshot_state(
                state
            )

            if previous is None:
                self._emit_initial_state(
                    asset_id,
                    state,
                    current,
                )

            else:
                self._detect_state_change(
                    asset_id,
                    state,
                    previous,
                    current,
                )

                self._detect_alarm_changes(
                    asset_id,
                    previous,
                    current,
                )

                self._detect_sensor_changes(
                    asset_id,
                    state,
                    previous,
                    current,
                )

                self._detect_operational_changes(
                    asset_id,
                    state,
                    previous,
                    current,
                )

                self._detect_reconstruction_changes(
                    asset_id,
                    state,
                    previous,
                    current,
                )

                self._detect_critical_action_changes(
                    asset_id,
                    state,
                    previous,
                    current,
                )

                self._detect_learning_changes(
                    asset_id,
                    state,
                    previous,
                    current,
                )

            last_health = self._last_health_snapshot.get(
                asset_id,
                0.0,
            )

            if (
                now - last_health
                >= self.health_interval_seconds
            ):
                self._emit_health_snapshot(
                    asset_id,
                    state,
                )

                self._last_health_snapshot[
                    asset_id
                ] = now

            self._previous_states[
                asset_id
            ] = current

    def http(
        self,
        *,
        method: str,
        path: str,
        status_code: int,
        duration_ms: float,
        client: str | None = None,
    ) -> None:
        if path.startswith(
            "/static/"
        ):
            return

        if path in {
            "/favicon.ico",
            "/api/logs",
            "/api/logs/dates",
            "/logs",
        }:
            return

        level = (
            "ERROR"
            if status_code >= 500
            else (
                "WARNING"
                if status_code >= 400
                else "INFO"
            )
        )

        self.emit(
            level,
            "HTTP",
            (
                f"{method.upper()} {path} "
                f"-> {status_code} "
                f"({duration_ms:.1f} ms)"
            ),
            event_type="HTTP_REQUEST",
            details={
                "method": method.upper(),
                "path": path,
                "status_code": status_code,
                "duration_ms": round(
                    duration_ms,
                    2,
                ),
                "client": client,
            },
        )

    def recent(
        self,
        *,
        limit: int = 200,
        level: str | None = None,
        asset_id: str | None = None,
    ) -> list[dict[str, Any]]:
        limit = max(
            1,
            min(
                int(limit),
                5000,
            ),
        )

        requested_level = (
            str(level).upper()
            if level
            else None
        )

        with self._lock:
            items = list(
                reversed(
                    self._recent
                )
            )

        filtered: list[
            dict[str, Any]
        ] = []

        for record in items:
            if (
                requested_level
                and record[
                    "level"
                ] != requested_level
            ):
                continue

            if (
                asset_id
                and record.get(
                    "asset_id"
                ) != asset_id
            ):
                continue

            filtered.append(
                record
            )

            if len(filtered) >= limit:
                break

        return filtered

    def available_dates(
        self,
    ) -> list[str]:
        dates = []

        for path in self.root_dir.iterdir():
            if (
                path.is_dir()
                and len(
                    path.name
                ) == 10
            ):
                dates.append(
                    path.name
                )

        return sorted(
            dates,
            reverse=True,
        )

    def render_html(
        self,
        *,
        date: str | None = None,
        limit: int = 1500,
    ) -> str:
        date = (
            date
            or datetime.now()
            .astimezone()
            .strftime(
                "%Y-%m-%d"
            )
        )

        records = self._records_for_date(
            date,
            limit=limit,
        )

        return self._html_document(
            date,
            records,
        )

    # ========================================================
    # State observation
    # ========================================================

    @staticmethod
    def _machine_level(
        state_name: str,
    ) -> str:
        text = str(
            state_name
            or "normal"
        ).lower()

        if text == "critical":
            return "CRITICAL"

        if text == "degraded":
            return "DEGRADED"

        if text == "warning":
            return "WARNING"

        return "HEALTH"

    def _snapshot_state(
        self,
        state: dict[str, Any],
    ) -> dict[str, Any]:
        digital_twin = state.get(
            "digital_twin",
            {},
        )

        reconstruction = (
            state.get(
                "edge",
                {},
            )
            .get(
                "reconstruction",
                {},
            )
        )

        alarms = (
            state.get(
                "active_alarms"
            )
            or state.get(
                "alarms"
            )
            or []
        )

        alarm_map: dict[
            str,
            dict[str, Any],
        ] = {}

        for (
            index,
            alarm,
        ) in enumerate(
            alarms
        ):
            if not isinstance(
                alarm,
                dict,
            ):
                continue

            alarm_id = str(
                alarm.get(
                    "id"
                )
                or (
                    f"{alarm.get('code', 'ALARM')}"
                    f":{alarm.get('component', '')}"
                    f":{index}"
                )
            )

            alarm_map[
                alarm_id
            ] = {
                "id": alarm_id,
                "severity": str(
                    alarm.get(
                        "severity",
                        "warning",
                    )
                ).lower(),
                "title": alarm.get(
                    "title",
                    "Alarm",
                ),
                "component": alarm.get(
                    "component"
                ),
                "code": alarm.get(
                    "code"
                ),
                "recommendation": alarm.get(
                    "recommendation"
                ),
            }

        sensors = {}

        for (
            sensor_id,
            sensor,
        ) in state.get(
            "sensors",
            {},
        ).items():
            quality = float(
                sensor.get(
                    "signal_quality",
                    100.0,
                )
                or 0.0
            )

            sensors[
                sensor_id
            ] = {
                "online": bool(
                    sensor.get(
                        "online",
                        False,
                    )
                ),
                "quality_band": (
                    "bad"
                    if quality < 50
                    else (
                        "warning"
                        if quality < 70
                        else "good"
                    )
                ),
            }

        online_learning = state.get(
            "online_learning",
            {},
        )

        transfer_learning = state.get(
            "transfer_learning",
            {},
        )

        critical_action = (
            state.get(
                "critical_action"
            )
            or {}
        )

        return {
            "machine_state": str(
                digital_twin.get(
                    "state",
                    "normal",
                )
            ).lower(),
            "health": round(
                float(
                    digital_twin.get(
                        "health",
                        0.0,
                    )
                    or 0.0
                ),
                2,
            ),
            "alarms": alarm_map,
            "sensors": sensors,
            "operating_phase": (
                state.get(
                    "operational",
                    {},
                ).get(
                    "phase"
                )
            ),
            "reconstruction_anomaly": bool(
                reconstruction.get(
                    "is_anomaly",
                    False,
                )
            ),
            "critical_required": bool(
                critical_action.get(
                    "required",
                    False,
                )
            ),
            "critical_stop_by": critical_action.get(
                "stop_by"
            ),
            "critical_component": critical_action.get(
                "component"
            ),
            "online_phase": online_learning.get(
                "phase"
            ),
            "model_version": online_learning.get(
                "model_version"
            ),
            "online_decision": (
                online_learning.get(
                    "last_result",
                    {}
                ).get(
                    "decision"
                )
            ),
            "transfer_phase": transfer_learning.get(
                "phase"
            ),
            "transfer_decision": (
                transfer_learning.get(
                    "metrics",
                    {}
                ).get(
                    "decision"
                )
                or transfer_learning.get(
                    "decision"
                )
            ),
        }

    def _emit_initial_state(
        self,
        asset_id: str,
        state: dict[str, Any],
        current: dict[str, Any],
    ) -> None:
        machine_name = (
            state.get(
                "equipment",
                {},
            ).get(
                "name",
                asset_id,
            )
        )

        self.emit(
            self._machine_level(
                current[
                    "machine_state"
                ]
            ),
            "HEALTH",
            (
                f"{asset_id} {machine_name}: "
                f"initial state "
                f"{current['machine_state'].upper()}, "
                f"health {current['health']:.1f}%."
            ),
            asset_id=asset_id,
            event_type="INITIAL_MACHINE_STATE",
            details={
                "machine_state": current[
                    "machine_state"
                ],
                "health": current[
                    "health"
                ],
            },
        )

    def _detect_state_change(
        self,
        asset_id: str,
        state: dict[str, Any],
        previous: dict[str, Any],
        current: dict[str, Any],
    ) -> None:
        if (
            previous[
                "machine_state"
            ]
            == current[
                "machine_state"
            ]
        ):
            return

        self.emit(
            self._machine_level(
                current[
                    "machine_state"
                ]
            ),
            "HEALTH",
            (
                f"Machine state changed "
                f"{previous['machine_state'].upper()} "
                f"-> {current['machine_state'].upper()} "
                f"(health {current['health']:.1f}%)."
            ),
            asset_id=asset_id,
            event_type="MACHINE_STATE_CHANGE",
            details={
                "previous_state": previous[
                    "machine_state"
                ],
                "current_state": current[
                    "machine_state"
                ],
                "health": current[
                    "health"
                ],
            },
        )

    def _detect_alarm_changes(
        self,
        asset_id: str,
        previous: dict[str, Any],
        current: dict[str, Any],
    ) -> None:
        old = previous[
            "alarms"
        ]

        new = current[
            "alarms"
        ]

        for alarm_id in (
            new.keys()
            - old.keys()
        ):
            alarm = new[
                alarm_id
            ]

            level = self._machine_level(
                alarm[
                    "severity"
                ]
            )

            self.emit(
                level,
                "ALARM",
                str(
                    alarm[
                        "title"
                    ]
                ),
                asset_id=asset_id,
                component=alarm.get(
                    "component"
                ),
                event_type=(
                    alarm.get(
                        "code"
                    )
                    or "NEW_ALARM"
                ),
                details={
                    **alarm,
                    "alarm_id": alarm_id,
                },
            )

        for alarm_id in (
            old.keys()
            - new.keys()
        ):
            alarm = old[
                alarm_id
            ]

            self.emit(
                "HEALTH",
                "ALARM",
                (
                    "Alarm cleared: "
                    + str(
                        alarm.get(
                            "title",
                            alarm_id,
                        )
                    )
                ),
                asset_id=asset_id,
                component=alarm.get(
                    "component"
                ),
                event_type="ALARM_CLEARED",
                details={
                    **alarm,
                    "alarm_id": alarm_id,
                },
            )

    def _detect_sensor_changes(
        self,
        asset_id: str,
        state: dict[str, Any],
        previous: dict[str, Any],
        current: dict[str, Any],
    ) -> None:
        live_sensors = state.get(
            "sensors",
            {},
        )

        old = previous[
            "sensors"
        ]

        new = current[
            "sensors"
        ]

        offline_now = []

        for (
            sensor_id,
            sensor_state,
        ) in new.items():
            sensor = live_sensors.get(
                sensor_id,
                {},
            )

            if not sensor_state[
                "online"
            ]:
                offline_now.append(
                    sensor_id
                )

            previous_sensor = old.get(
                sensor_id
            )

            if previous_sensor is None:
                continue

            if (
                previous_sensor[
                    "online"
                ]
                != sensor_state[
                    "online"
                ]
            ):
                if sensor_state[
                    "online"
                ]:
                    self.emit(
                        "HEALTH",
                        "SENSOR",
                        (
                            f"Sensor restored: "
                            f"{sensor.get('name', sensor_id)}."
                        ),
                        asset_id=asset_id,
                        component=sensor.get(
                            "component"
                        ),
                        event_type="SENSOR_ONLINE",
                        details={
                            "sensor_id": sensor_id,
                            "sensor_name": sensor.get(
                                "name"
                            ),
                            "latency_ms": sensor.get(
                                "latency_ms"
                            ),
                            "signal_quality": sensor.get(
                                "signal_quality"
                            ),
                        },
                    )

                else:
                    self.emit(
                        "WARNING",
                        "SENSOR",
                        (
                            f"Sensor unavailable: "
                            f"{sensor.get('name', sensor_id)}."
                        ),
                        asset_id=asset_id,
                        component=sensor.get(
                            "component"
                        ),
                        event_type="SENSOR_OFFLINE",
                        details={
                            "sensor_id": sensor_id,
                            "sensor_name": sensor.get(
                                "name"
                            ),
                            "latency_ms": sensor.get(
                                "latency_ms"
                            ),
                            "signal_quality": sensor.get(
                                "signal_quality"
                            ),
                            "fault_mode": sensor.get(
                                "fault_mode"
                            ),
                        },
                    )

            if (
                previous_sensor[
                    "quality_band"
                ]
                != sensor_state[
                    "quality_band"
                ]
            ):
                if sensor_state[
                    "quality_band"
                ] == "bad":
                    self.emit(
                        "WARNING",
                        "SENSOR",
                        (
                            f"Low signal quality: "
                            f"{sensor.get('name', sensor_id)} "
                            f"({sensor.get('signal_quality')}%)."
                        ),
                        asset_id=asset_id,
                        component=sensor.get(
                            "component"
                        ),
                        event_type="LOW_SIGNAL_QUALITY",
                        details={
                            "sensor_id": sensor_id,
                            "signal_quality": sensor.get(
                                "signal_quality"
                            ),
                        },
                    )

        previous_offline = sum(
            1
            for sensor
            in old.values()
            if not sensor[
                "online"
            ]
        )

        if (
            len(
                offline_now
            ) >= 2
            and len(
                offline_now
            ) != previous_offline
        ):
            self.emit(
                (
                    "CRITICAL"
                    if len(
                        offline_now
                    ) >= 3
                    else "WARNING"
                ),
                "SENSOR",
                (
                    f"{len(offline_now)} sensors "
                    "are simultaneously unavailable."
                ),
                asset_id=asset_id,
                event_type="MULTIPLE_SENSOR_FAILURE",
                details={
                    "sensor_ids": offline_now,
                    "count": len(
                        offline_now
                    ),
                },
            )

    def _detect_operational_changes(
        self,
        asset_id: str,
        state: dict[str, Any],
        previous: dict[str, Any],
        current: dict[str, Any],
    ) -> None:
        old_phase = previous.get(
            "operating_phase"
        )

        new_phase = current.get(
            "operating_phase"
        )

        if (
            old_phase
            == new_phase
        ):
            return

        operational = state.get(
            "operational",
            {},
        )

        if new_phase == "stopped":
            level = "WARNING"

        elif new_phase == "running":
            level = "HEALTH"

        else:
            level = "INFO"

        self.emit(
            level,
            "OPERATION",
            (
                f"Operational phase changed "
                f"{old_phase or 'unknown'} "
                f"-> {new_phase or 'unknown'}."
            ),
            asset_id=asset_id,
            event_type="OPERATING_PHASE_CHANGE",
            details={
                "previous_phase": old_phase,
                "current_phase": new_phase,
                "load_percent": operational.get(
                    "load_percent"
                ),
                "runtime_hours": operational.get(
                    "runtime_hours"
                ),
                "stop_reason": operational.get(
                    "stop_reason"
                ),
            },
        )

    def _detect_reconstruction_changes(
        self,
        asset_id: str,
        state: dict[str, Any],
        previous: dict[str, Any],
        current: dict[str, Any],
    ) -> None:
        if (
            previous[
                "reconstruction_anomaly"
            ]
            == current[
                "reconstruction_anomaly"
            ]
        ):
            return

        reconstruction = (
            state.get(
                "edge",
                {},
            )
            .get(
                "reconstruction",
                {},
            )
        )

        if current[
            "reconstruction_anomaly"
        ]:
            level = "WARNING"
            message = (
                "Reconstruction error crossed "
                "the anomaly threshold."
            )
            event_type = (
                "RECONSTRUCTION_ANOMALY"
            )

        else:
            level = "HEALTH"
            message = (
                "Reconstruction error returned "
                "below the anomaly threshold."
            )
            event_type = (
                "RECONSTRUCTION_NORMAL"
            )

        self.emit(
            level,
            "EDGE_AI",
            message,
            asset_id=asset_id,
            event_type=event_type,
            details={
                "error": reconstruction.get(
                    "error"
                ),
                "threshold": reconstruction.get(
                    "threshold"
                ),
                "ratio": reconstruction.get(
                    "ratio"
                ),
                "decision": reconstruction.get(
                    "decision"
                ),
            },
        )

    def _detect_critical_action_changes(
        self,
        asset_id: str,
        state: dict[str, Any],
        previous: dict[str, Any],
        current: dict[str, Any],
    ) -> None:
        old_required = previous[
            "critical_required"
        ]

        new_required = current[
            "critical_required"
        ]

        if old_required == new_required:
            if (
                new_required
                and previous.get(
                    "critical_stop_by"
                )
                != current.get(
                    "critical_stop_by"
                )
            ):
                self.emit(
                    "CRITICAL",
                    "MAINTENANCE",
                    (
                        "Critical stop deadline was updated."
                    ),
                    asset_id=asset_id,
                    component=current.get(
                        "critical_component"
                    ),
                    event_type="CRITICAL_STOP_DEADLINE_UPDATED",
                    details=state.get(
                        "critical_action"
                    )
                    or {},
                )

            return

        if new_required:
            self.emit(
                "CRITICAL",
                "MAINTENANCE",
                (
                    "Critical maintenance action active. "
                    "Controlled shutdown requested."
                ),
                asset_id=asset_id,
                component=current.get(
                    "critical_component"
                ),
                event_type="CRITICAL_STOP_REQUEST",
                details=state.get(
                    "critical_action"
                )
                or {},
            )

        else:
            self.emit(
                "HEALTH",
                "MAINTENANCE",
                (
                    "Critical maintenance action cleared."
                ),
                asset_id=asset_id,
                event_type="CRITICAL_ACTION_CLEARED",
            )

    def _detect_learning_changes(
        self,
        asset_id: str,
        state: dict[str, Any],
        previous: dict[str, Any],
        current: dict[str, Any],
    ) -> None:
        if (
            previous.get(
                "online_phase"
            )
            != current.get(
                "online_phase"
            )
        ):
            self.emit(
                "INFO",
                "ONLINE_LEARNING",
                (
                    "Online-learning phase changed "
                    f"{previous.get('online_phase')} "
                    f"-> {current.get('online_phase')}."
                ),
                asset_id=asset_id,
                event_type="ONLINE_LEARNING_PHASE",
                details=state.get(
                    "online_learning",
                    {},
                ),
            )

        if (
            previous.get(
                "model_version"
            )
            != current.get(
                "model_version"
            )
        ):
            self.emit(
                "HEALTH",
                "MODEL",
                (
                    "Model version changed "
                    f"{previous.get('model_version')} "
                    f"-> {current.get('model_version')}."
                ),
                asset_id=asset_id,
                event_type="MODEL_VERSION_CHANGE",
                details={
                    "previous_version": previous.get(
                        "model_version"
                    ),
                    "current_version": current.get(
                        "model_version"
                    ),
                },
            )

        if (
            previous.get(
                "transfer_phase"
            )
            != current.get(
                "transfer_phase"
            )
        ):
            transfer = state.get(
                "transfer_learning",
                {},
            )

            self.emit(
                "INFO",
                "TRANSFER_LEARNING",
                (
                    "Transfer-learning phase changed "
                    f"{previous.get('transfer_phase')} "
                    f"-> {current.get('transfer_phase')}."
                ),
                asset_id=asset_id,
                event_type="TRANSFER_PHASE",
                details=transfer,
            )

        old_decision = previous.get(
            "transfer_decision"
        )

        new_decision = current.get(
            "transfer_decision"
        )

        if (
            new_decision
            and old_decision
            != new_decision
        ):
            text = str(
                new_decision
            ).upper()

            level = (
                "WARNING"
                if "REJECT" in text
                or "NEGATIVE" in text
                else "HEALTH"
            )

            self.emit(
                level,
                "TRANSFER_LEARNING",
                (
                    "Transfer-learning decision: "
                    f"{new_decision}."
                ),
                asset_id=asset_id,
                event_type="TRANSFER_DECISION",
                details=state.get(
                    "transfer_learning",
                    {},
                ),
            )

    def _emit_health_snapshot(
        self,
        asset_id: str,
        state: dict[str, Any],
    ) -> None:
        digital_twin = state.get(
            "digital_twin",
            {},
        )

        edge = state.get(
            "edge",
            {},
        )

        reconstruction = edge.get(
            "reconstruction",
            {},
        )

        operational = state.get(
            "operational",
            {},
        )

        sensors = state.get(
            "sensors",
            {},
        )

        online_count = sum(
            1
            for sensor
            in sensors.values()
            if sensor.get(
                "online"
            )
        )

        total_count = len(
            sensors
        )

        state_name = str(
            digital_twin.get(
                "state",
                "normal",
            )
        ).lower()

        self.emit(
            self._machine_level(
                state_name
            ),
            "HEALTH",
            (
                f"Health snapshot: "
                f"{state_name.upper()}, "
                f"health "
                f"{float(digital_twin.get('health', 0)):.1f}%, "
                f"{online_count}/{total_count} sensors online."
            ),
            asset_id=asset_id,
            event_type="HEALTH_SNAPSHOT",
            details={
                "machine_state": state_name,
                "health": digital_twin.get(
                    "health"
                ),
                "degradation": digital_twin.get(
                    "degradation"
                ),
                "anomaly_score": edge.get(
                    "anomaly_score"
                ),
                "reconstruction_error": reconstruction.get(
                    "error"
                ),
                "reconstruction_threshold": reconstruction.get(
                    "threshold"
                ),
                "operating_phase": operational.get(
                    "phase"
                ),
                "load_percent": operational.get(
                    "load_percent"
                ),
                "sensors_online": online_count,
                "sensors_total": total_count,
            },
        )

    # ========================================================
    # Disk output
    # ========================================================

    def _day_dir(
        self,
        date: str,
    ) -> Path:
        path = (
            self.root_dir
            / date
        )

        path.mkdir(
            parents=True,
            exist_ok=True,
        )

        return path

    def _write_record(
        self,
        record: dict[str, Any],
    ) -> None:
        day_dir = self._day_dir(
            record[
                "date"
            ]
        )

        log_path = (
            day_dir
            / "events.log"
        )

        jsonl_path = (
            day_dir
            / "events.jsonl"
        )

        details_text = json.dumps(
            record.get(
                "details",
                {},
            ),
            ensure_ascii=False,
            separators=(
                ",",
                ":",
            ),
            default=str,
        )

        line = (
            f"{record['date']} "
            f"{record['time']} "
            f"{record['timezone']} "
            f"| {record['level']:<8} "
            f"| {record['category']:<18} "
            f"| {record.get('asset_id') or '-':<5} "
            f"| {record.get('component') or '-':<18} "
            f"| {record['message']} "
            f"| {details_text}\n"
        )

        with log_path.open(
            "a",
            encoding="utf-8",
        ) as file:
            file.write(
                line
            )

        with jsonl_path.open(
            "a",
            encoding="utf-8",
        ) as file:
            file.write(
                json.dumps(
                    record,
                    ensure_ascii=False,
                    default=str,
                )
                + "\n"
            )

    def _records_for_date(
        self,
        date: str,
        *,
        limit: int,
    ) -> list[dict[str, Any]]:
        jsonl_path = (
            self.root_dir
            / date
            / "events.jsonl"
        )

        if not jsonl_path.exists():
            return []

        lines = jsonl_path.read_text(
            encoding="utf-8",
            errors="replace",
        ).splitlines()

        records = []

        for line in lines[
            -max(
                1,
                int(limit),
            ):
        ]:
            try:
                records.append(
                    json.loads(
                        line
                    )
                )
            except json.JSONDecodeError:
                continue

        return records

    def _rewrite_html(
        self,
        date: str,
    ) -> None:
        records = self._records_for_date(
            date,
            limit=self.html_max_events,
        )

        html_path = (
            self.root_dir
            / date
            / "events.html"
        )

        html_path.write_text(
            self._html_document(
                date,
                records,
            ),
            encoding="utf-8",
        )

    def _html_document(
        self,
        date: str,
        records: list[dict[str, Any]],
    ) -> str:
        counts = {
            level: 0
            for level
            in self.LEVELS
        }

        for record in records:
            level = record.get(
                "level",
                "INFO",
            )

            if level in counts:
                counts[
                    level
                ] += 1

        rows = []

        for record in reversed(
            records
        ):
            level = record.get(
                "level",
                "INFO",
            )

            colour = self.HTML_COLOURS.get(
                level,
                "#d9e8f0",
            )

            details = json.dumps(
                record.get(
                    "details",
                    {},
                ),
                ensure_ascii=False,
                indent=2,
                default=str,
            )

            rows.append(
                f"""
                <tr class="level-{html.escape(level.lower())}">
                    <td class="time">
                        {html.escape(record.get("time", ""))}
                    </td>
                    <td>
                        <span
                            class="severity"
                            style="
                                color:{colour};
                                border-color:{colour};
                            "
                        >
                            {html.escape(level)}
                        </span>
                    </td>
                    <td>
                        {html.escape(record.get("category", ""))}
                    </td>
                    <td>
                        {html.escape(str(record.get("asset_id") or "—"))}
                    </td>
                    <td>
                        {html.escape(str(record.get("component") or "—"))}
                    </td>
                    <td class="message">
                        {html.escape(record.get("message", ""))}
                        <details>
                            <summary>details</summary>
                            <pre>{html.escape(details)}</pre>
                        </details>
                    </td>
                </tr>
                """
            )

        cards = "".join(
            f"""
            <div
                class="count-card"
                style="
                    --level-colour:
                    {self.HTML_COLOURS[level]};
                "
            >
                <span>{level}</span>
                <strong>{counts[level]}</strong>
            </div>
            """
            for level
            in self.LEVELS
        )

        return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta
    name="viewport"
    content="width=device-width,initial-scale=1"
>
<title>PDM CPS Event Logs — {html.escape(date)}</title>
<style>
:root {{
    color-scheme: dark;
    font-family:
        Inter,
        system-ui,
        -apple-system,
        BlinkMacSystemFont,
        "Segoe UI",
        sans-serif;
}}

* {{
    box-sizing: border-box;
}}

body {{
    margin: 0;
    padding: 24px;
    background:
        radial-gradient(
            circle at top,
            #0b2940,
            #02080d 46%
        );
    color: #dcebf2;
}}

header {{
    max-width: 1800px;
    margin: 0 auto 16px;
}}

.eyebrow {{
    color: #42d2ff;
    font-size: 11px;
    font-weight: 900;
    letter-spacing: .10em;
}}

h1 {{
    margin: 4px 0;
    font-size: 28px;
}}

.subtitle {{
    color: #7fa5b9;
    font-size: 12px;
}}

.counts {{
    max-width: 1800px;
    margin: 16px auto;
    display: grid;
    grid-template-columns:
        repeat(
            auto-fit,
            minmax(120px, 1fr)
        );
    gap: 8px;
}}

.count-card {{
    padding: 10px 12px;
    border: 1px solid
        color-mix(
            in srgb,
            var(--level-colour) 45%,
            transparent
        );
    border-radius: 8px;
    background: rgba(4, 20, 32, .88);
}}

.count-card span {{
    display: block;
    color: var(--level-colour);
    font-size: 9px;
    font-weight: 900;
}}

.count-card strong {{
    display: block;
    margin-top: 4px;
    font-size: 22px;
}}

.table-wrap {{
    max-width: 1800px;
    margin: 0 auto;
    overflow: auto;
    border: 1px solid #174d6b;
    border-radius: 10px;
    background: rgba(2, 12, 20, .96);
}}

table {{
    width: 100%;
    border-collapse: collapse;
    min-width: 1100px;
}}

th {{
    position: sticky;
    top: 0;
    z-index: 2;
    padding: 10px;
    text-align: left;
    background: #082033;
    color: #65dcff;
    font-size: 9px;
    letter-spacing: .07em;
}}

td {{
    padding: 9px 10px;
    border-top: 1px solid rgba(32, 79, 104, .46);
    vertical-align: top;
    font-size: 11px;
}}

tr:hover {{
    background: rgba(50, 150, 196, .07);
}}

.time {{
    white-space: nowrap;
    color: #a8c2cf;
}}

.severity {{
    display: inline-flex;
    padding: 3px 6px;
    border: 1px solid;
    border-radius: 999px;
    font-size: 8px;
    font-weight: 900;
}}

.message {{
    min-width: 370px;
}}

details {{
    margin-top: 5px;
}}

summary {{
    color: #628da4;
    cursor: pointer;
    font-size: 8px;
}}

pre {{
    max-width: 760px;
    overflow: auto;
    padding: 8px;
    border-radius: 6px;
    background: #01070b;
    color: #92b3c3;
    font-size: 9px;
}}

.level-critical {{
    background: rgba(255, 77, 95, .055);
}}

.level-degraded {{
    background: rgba(255, 138, 36, .04);
}}

.level-warning {{
    background: rgba(255, 195, 66, .035);
}}

footer {{
    max-width: 1800px;
    margin: 12px auto 0;
    color: #567d91;
    text-align: center;
    font-size: 9px;
}}
</style>
<meta
    http-equiv="refresh"
    content="10"
>
</head>
<body>
<header>
    <div class="eyebrow">
        PDM CPS LIVE DEMO · EVENT AUDIT LOG
    </div>
    <h1>
        {html.escape(date)}
    </h1>
    <div class="subtitle">
        Events are ordered by date and time.
        This page refreshes automatically every 10 seconds.
    </div>
</header>

<section class="counts">
    {cards}
</section>

<section class="table-wrap">
<table>
<thead>
<tr>
    <th>TIME</th>
    <th>LEVEL</th>
    <th>CATEGORY</th>
    <th>ASSET</th>
    <th>COMPONENT</th>
    <th>EVENT</th>
</tr>
</thead>
<tbody>
    {"".join(rows)}
</tbody>
</table>
</section>

<footer>
    © @Leonel Olimpio Silima — PhD Research Proposal — 2026
</footer>
</body>
</html>
"""

    def _print_coloured(
        self,
        record: dict[str, Any],
    ) -> None:
        level = record[
            "level"
        ]

        colour = self.ANSI.get(
            level,
            "",
        )

        prefix = (
            f"[{record['time']}] "
            f"[{level}] "
            f"[{record['category']}]"
        )

        asset = record.get(
            "asset_id"
        )

        if asset:
            prefix += (
                f" [{asset}]"
            )

        component = record.get(
            "component"
        )

        if component:
            prefix += (
                f" [{component}]"
            )

        text = (
            f"{prefix} "
            f"{record['message']}"
        )

        if os.getenv(
            "NO_COLOR"
        ):
            print(
                text,
                flush=True,
            )
        else:
            print(
                f"{colour}"
                f"{text}"
                f"{self.ANSI_RESET}",
                flush=True,
            )
