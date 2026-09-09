# ============================================================
# Copyright (c) 2026 Leonel Olimpio Silima
# PhD Research Proposal — Predictive Maintenance CPS Demonstrator
# All rights reserved.
# ============================================================

from __future__ import annotations

import json
import math
import random
import sqlite3
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Deque

CRITICAL_STOP_MAX_HOURS = 3.0

BASE_SIGNALS = {
    # Core process / condition-monitoring signals.
    "vibration": {
        "unit": "mm/s",
        "base": 1.35,
        "std": 0.18,
        "modelled": True,
    },
    "temperature": {
        "unit": "°C",
        "base": 52.0,
        "std": 2.2,
        "modelled": True,
    },
    "current": {
        "unit": "A",
        "base": 44.0,
        "std": 3.0,
        "modelled": True,
    },
    "voltage": {
        "unit": "V",
        "base": 398.5,
        "std": 2.8,
        "modelled": True,
    },
    "speed": {
        "unit": "rpm",
        "base": 1500.0,
        "std": 110.0,
        "modelled": True,
    },
    "pressure": {
        "unit": "bar",
        "base": 5.2,
        "std": 0.22,
        "modelled": True,
    },

    # Additional machine-specific process signals.
    "flow": {
        "unit": "m³/h",
        "base": 42.0,
        "std": 4.0,
        "modelled": True,
    },
    "leakage": {
        "unit": "mL/min",
        "base": 0.18,
        "std": 0.08,
        "modelled": True,
    },
    "power": {
        "unit": "kW",
        "base": 15.0,
        "std": 2.2,
        "modelled": True,
    },
    "thermal_stress": {
        "unit": "%",
        "base": 18.0,
        "std": 4.5,
        "modelled": True,
    },
    "torque": {
        "unit": "N·m",
        "base": 255.0,
        "std": 32.0,
        "modelled": True,
    },
    "lubrication_condition": {
        "unit": "%",
        "base": 94.0,
        "std": 3.5,
        "modelled": True,
    },
    "gear_mesh_anomaly": {
        "unit": "index",
        "base": 0.08,
        "std": 0.035,
        "modelled": True,
    },
    "wear_particles": {
        "unit": "ppm",
        "base": 18.0,
        "std": 5.0,
        "modelled": True,
    },

    # Binary / categorical instrumentation.
    # Kept out of Autoencoder reconstruction calculations.
    "fan_status": {
        "unit": "",
        "base": 1.0,
        "std": 0.10,
        "modelled": False,
    },
}


MACHINES = {
    "M-01": {
        "name": "Centrifugal Pump",
        "short_name": "Pump",
        "location": "Process Line A",
        "type": "pump",
        "components": {
            "motor": {
                "name": "Electric Motor",
                "signals": [
                    "current",
                    "temperature",
                    "speed",
                    "power",
                ],
            },
            "bearing": {
                "name": "Bearing Assembly",
                "signals": [
                    "vibration",
                    "temperature",
                ],
            },
            "seal": {
                "name": "Mechanical Seal",
                "signals": [
                    "leakage",
                    "pressure",
                ],
            },
            "impeller": {
                "name": "Impeller",
                "signals": [
                    "speed",
                    "pressure",
                    "flow",
                    "vibration",
                ],
            },
            "cooling": {
                "name": "Cooling System",
                "signals": [
                    "temperature",
                ],
            },
        },
    },

    "M-02": {
        "name": "Electric Motor",
        "short_name": "Motor",
        "location": "Drive Station B",
        "type": "motor",
        "components": {
            "stator": {
                "name": "Stator",
                "signals": [
                    "temperature",
                    "current",
                    "voltage",
                    "power",
                    "thermal_stress",
                ],
            },
            "rotor": {
                "name": "Rotor",
                "signals": [
                    "temperature",
                    "speed",
                    "vibration",
                ],
            },
            "bearing": {
                "name": "Bearing",
                "signals": [
                    "vibration",
                    "temperature",
                ],
            },
            "inverter": {
                "name": "Power Inverter",
                "signals": [
                    "voltage",
                    "current",
                    "power",
                ],
            },
            "cooling": {
                "name": "Cooling System",
                "signals": [
                    "temperature",
                    "fan_status",
                ],
            },
        },
    },

    "M-03": {
        "name": "Industrial Gearbox",
        "short_name": "Gearbox",
        "location": "Conveyor Cell C",
        "type": "gearbox",
        "components": {
            "input_shaft": {
                "name": "Input Shaft",
                "signals": [
                    "speed",
                    "vibration",
                    "torque",
                ],
            },
            "gears": {
                "name": "Gear Set",
                "signals": [
                    "vibration",
                    "temperature",
                    "gear_mesh_anomaly",
                    "wear_particles",
                ],
            },
            "bearing": {
                "name": "Bearing",
                "signals": [
                    "vibration",
                    "temperature",
                ],
            },
            "lubrication": {
                "name": "Lubrication System",
                "signals": [
                    "temperature",
                    "pressure",
                    "lubrication_condition",
                ],
            },
            "output_shaft": {
                "name": "Output Shaft",
                "signals": [
                    "speed",
                    "vibration",
                ],
            },
        },
    },

    "M-04": {
        "name": "Air Compressor",
        "short_name": "Compressor",
        "location": "Utility Area D",
        "type": "compressor",
        "components": {
            "motor": {
                "name": "Drive Motor",
                "signals": [
                    "current",
                    "temperature",
                    "speed",
                    "power",
                ],
            },
            "bearing": {
                "name": "Bearing",
                "signals": [
                    "vibration",
                    "temperature",
                ],
            },
            "compression_stage": {
                "name": "Compression Stage",
                "signals": [
                    "pressure",
                    "temperature",
                    "flow",
                ],
            },
            "cooling": {
                "name": "Cooling System",
                "signals": [
                    "temperature",
                ],
            },
            "air_circuit": {
                "name": "Air Circuit",
                "signals": [
                    "pressure",
                    "flow",
                ],
            },
        },
    },
}


# Sensor definitions are intentionally machine-specific.
# scale/offset allow sensors of the same physical family to have
# distinct but correlated live values.
MACHINE_SENSORS = {
    "M-01": {
        "P01-SUCTION-P": {
            "name": "Suction pressure",
            "signal": "pressure",
            "component": "impeller",
            "sensor_type": "pressure",
            "scale": 0.20,
            "offset": 0.02,
        },
        "P01-DISCH-P": {
            "name": "Discharge pressure",
            "signal": "pressure",
            "component": "impeller",
            "sensor_type": "pressure",
        },
        "P01-FLOW": {
            "name": "Flow rate",
            "signal": "flow",
            "component": "impeller",
            "sensor_type": "flow",
        },
        "P01-BRG-TEMP": {
            "name": "Bearing temperature",
            "signal": "temperature",
            "component": "bearing",
            "sensor_type": "temperature",
            "offset": 2.0,
        },
        "P01-BRG-VIB": {
            "name": "Bearing vibration",
            "signal": "vibration",
            "component": "bearing",
            "sensor_type": "vibration",
        },
        "P01-MTR-CURR": {
            "name": "Motor current",
            "signal": "current",
            "component": "motor",
            "sensor_type": "current",
        },
        "P01-SHAFT-RPM": {
            "name": "Pump shaft speed",
            "signal": "speed",
            "component": "impeller",
            "sensor_type": "speed",
        },
        "P01-SEAL-LEAK": {
            "name": "Seal leakage / seal condition",
            "signal": "leakage",
            "component": "seal",
            "sensor_type": "leakage",
        },
        "P01-COOL-TEMP": {
            "name": "Cooling temperature",
            "signal": "temperature",
            "component": "cooling",
            "sensor_type": "temperature",
            "offset": -10.0,
        },
    },

    "M-02": {
        "M02-STAT-TEMP": {
            "name": "Stator temperature",
            "signal": "temperature",
            "component": "stator",
            "sensor_type": "temperature",
            "offset": 7.0,
        },
        "M02-ROTOR-TEMP": {
            "name": "Rotor temperature",
            "signal": "temperature",
            "component": "rotor",
            "sensor_type": "temperature",
            "offset": 4.0,
        },
        "M02-BRG-TEMP": {
            "name": "Bearing temperature",
            "signal": "temperature",
            "component": "bearing",
            "sensor_type": "temperature",
            "offset": 2.0,
        },
        "M02-LINE-CURR": {
            "name": "Motor current",
            "signal": "current",
            "component": "stator",
            "sensor_type": "current",
        },
        "M02-LINE-VOLT": {
            "name": "Line voltage",
            "signal": "voltage",
            "component": "stator",
            "sensor_type": "voltage",
        },
        "M02-ACTIVE-PWR": {
            "name": "Active power",
            "signal": "power",
            "component": "stator",
            "sensor_type": "power",
        },
        "M02-ROTOR-RPM": {
            "name": "Rotor speed",
            "signal": "speed",
            "component": "rotor",
            "sensor_type": "speed",
        },
        "M02-BRG-VIB": {
            "name": "Motor / bearing vibration",
            "signal": "vibration",
            "component": "bearing",
            "sensor_type": "vibration",
        },
        "M02-FAN-STATUS": {
            "name": "Cooling fan status",
            "signal": "fan_status",
            "component": "cooling",
            "sensor_type": "status",
        },
        "M02-INS-STRESS": {
            "name": "Insulation / thermal stress indicator",
            "signal": "thermal_stress",
            "component": "stator",
            "sensor_type": "indicator",
        },
    },

    "M-03": {
        "G03-IN-RPM": {
            "name": "Input speed",
            "signal": "speed",
            "component": "input_shaft",
            "sensor_type": "speed",
        },
        "G03-OUT-RPM": {
            "name": "Output speed",
            "signal": "speed",
            "component": "output_shaft",
            "sensor_type": "speed",
            "scale": 0.36,
        },
        "G03-OIL-TEMP": {
            "name": "Oil temperature",
            "signal": "temperature",
            "component": "lubrication",
            "sensor_type": "temperature",
            "offset": -5.0,
        },
        "G03-OIL-P": {
            "name": "Oil pressure",
            "signal": "pressure",
            "component": "lubrication",
            "sensor_type": "pressure",
            "scale": 0.62,
        },
        "G03-GEAR-VIB": {
            "name": "Gear vibration",
            "signal": "vibration",
            "component": "gears",
            "sensor_type": "vibration",
            "scale": 1.18,
        },
        "G03-BRG-VIB": {
            "name": "Bearing vibration",
            "signal": "vibration",
            "component": "bearing",
            "sensor_type": "vibration",
        },
        "G03-TORQUE": {
            "name": "Torque estimate",
            "signal": "torque",
            "component": "input_shaft",
            "sensor_type": "torque",
        },
        "G03-LUBE-COND": {
            "name": "Lubrication condition",
            "signal": "lubrication_condition",
            "component": "lubrication",
            "sensor_type": "condition",
        },
        "G03-MESH-IDX": {
            "name": "Gear mesh anomaly indicator",
            "signal": "gear_mesh_anomaly",
            "component": "gears",
            "sensor_type": "indicator",
        },
        "G03-WEAR-PPM": {
            "name": "Metal particle / wear indicator",
            "signal": "wear_particles",
            "component": "gears",
            "sensor_type": "particle",
        },
    },

    "M-04": {
        "C04-STAGE-P": {
            "name": "Compression pressure",
            "signal": "pressure",
            "component": "compression_stage",
            "sensor_type": "pressure",
        },
        "C04-OUTLET-P": {
            "name": "Air outlet pressure",
            "signal": "pressure",
            "component": "air_circuit",
            "sensor_type": "pressure",
            "scale": 0.94,
        },
        "C04-AIR-TEMP": {
            "name": "Air temperature",
            "signal": "temperature",
            "component": "air_circuit",
            "sensor_type": "temperature",
            "offset": 13.0,
        },
        "C04-MTR-TEMP": {
            "name": "Drive motor temperature",
            "signal": "temperature",
            "component": "motor",
            "sensor_type": "temperature",
            "offset": 4.0,
        },
        "C04-BRG-TEMP": {
            "name": "Bearing temperature",
            "signal": "temperature",
            "component": "bearing",
            "sensor_type": "temperature",
            "offset": 2.0,
        },
        "C04-MTR-CURR": {
            "name": "Motor current",
            "signal": "current",
            "component": "motor",
            "sensor_type": "current",
        },
        "C04-SHAFT-RPM": {
            "name": "Shaft speed",
            "signal": "speed",
            "component": "motor",
            "sensor_type": "speed",
        },
        "C04-BRG-VIB": {
            "name": "Vibration",
            "signal": "vibration",
            "component": "bearing",
            "sensor_type": "vibration",
        },
        "C04-COOL-TEMP": {
            "name": "Cooler outlet temperature",
            "signal": "temperature",
            "component": "cooling",
            "sensor_type": "temperature",
            "offset": -9.0,
        },
        "C04-TANK-P": {
            "name": "Tank / air circuit pressure",
            "signal": "pressure",
            "component": "air_circuit",
            "sensor_type": "pressure",
            "scale": 0.88,
        },
    },
}


ALARM_THRESHOLDS = {"warning": 0.48, "critical": 0.72}

RULES = [
    {
        "code": "BEARING_DEGRADATION",
        "condition": lambda z: z["vibration"] > 2.2 and z["temperature"] > 1.4,
        "component": "bearing", "severity": "critical",
        "title": "Possible bearing degradation",
        "recommendation": "Inspect bearing condition, lubrication and alignment.",
    },
    {
        "code": "MOTOR_OVERLOAD",
        "condition": lambda z: z["current"] > 2.0 and z["temperature"] > 1.2,
        "component": "motor", "severity": "warning",
        "title": "Possible motor overload",
        "recommendation": "Check mechanical load and cooling conditions.",
    },
    {
        "code": "SUPPLY_VARIATION",
        "condition": lambda z: abs(z["voltage"]) > 2.4,
        "component": "inverter", "severity": "warning",
        "title": "Electrical supply deviation",
        "recommendation": "Check power quality, supply stability and electrical connections.",
    },
    {
        "code": "PRESSURE_LOSS",
        "condition": lambda z: z["pressure"] < -2.2,
        "component": "air_circuit", "severity": "warning",
        "title": "Pressure loss detected",
        "recommendation": "Inspect the pressure circuit for leakage or abnormal demand.",
    },
]


@dataclass
class Asset:
    asset_id: str
    phase: float
    degradation: float = 6.0
    health: float = 96.0
    scenario: str = "normal"
    scenario_strength: float = 0.0
    comm_fault: bool = False

    # IDs of sensors currently affected by a communication fault.
    # The selection is randomized whenever "Sensor fault" is injected.
    comm_fault_sensors: set[str] = field(default_factory=set)

    sync_fault: bool = False

    # Operational-state tracking.
    # These values allow the live frontend to expose starts/stops,
    # movement, load, runtime and recent operating events.
    operating_phase: str = "running"
    previous_operating_phase: str = "running"
    runtime_hours: float = 420.0
    start_stop_count: int = 18
    last_start: float = field(
        default_factory=lambda: time.time() - 2 * 3600
    )
    last_stop: float = field(
        default_factory=lambda: time.time() - 5 * 3600
    )
    stop_reason: str = "Previous scheduled inspection"
    operational_events: Deque[dict] = field(
        default_factory=lambda: deque(maxlen=8)
    )

    recent: dict[str, Deque[float]] = field(
        default_factory=lambda: {key: deque(maxlen=90) for key in BASE_SIGNALS}
    )
    last_alarm_by_code: dict[str, float] = field(default_factory=dict)
    learning_phase: str = "monitoring"
    learning_ticks: int = 0
    model_major: int = 2
    model_minor: int = 1
    drift_cooldown: int = 0
    online_baseline: dict = field(default_factory=dict)
    last_online_result: dict = field(default_factory=dict)
    reconstruction_threshold: float = 0.22
    reference_reconstruction_errors: Deque[float] = field(
        default_factory=lambda: deque(maxlen=300)
    )
    reconstruction_history: Deque[dict] = field(
        default_factory=lambda: deque(maxlen=120)
    )

    # Persistent critical episode. The stop deadline is created once
    # and can become earlier, but it is never extended every tick.
    critical_started_at: float | None = None
    critical_stop_by: float | None = None
    critical_component_id: str | None = None
    critical_episode_id: str | None = None


class SimulationEngine:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.assets = {
            asset_id: Asset(asset_id=asset_id, phase=index * 0.7)
            for index, asset_id in enumerate(MACHINES, start=1)
        }
        self.seq = 0
        self.last_states: dict[str, dict] = {}
        self.transfer_job: dict | None = None

    def step(self) -> dict[str, dict]:
        self.seq += 1
        self._advance_transfer_job()
        states = {asset.asset_id: self._simulate(asset) for asset in self.assets.values()}
        self.last_states = states
        return states

    def start_transfer(self, source_asset: str, target_asset: str) -> dict:
        if source_asset == target_asset:
            raise ValueError("Source and target assets must differ.")
        if source_asset not in self.assets or target_asset not in self.assets:
            raise ValueError("Unknown source or target asset.")

        self.transfer_job = {
            "id": str(uuid.uuid4())[:8],
            "source": source_asset,
            "target": target_asset,
            "phase": "extracting_knowledge",
            "ticks": 0,
            "progress": 5,
            "metrics": {},
            "started_at": time.time(),
        }
        self._persist_model_event(
            "transfer_learning",
            target_asset,
            source_asset,
            target_asset,
            "extracting_knowledge",
            {"progress": 5},
        )
        return dict(self.transfer_job)

    def _simulate(self, asset: Asset) -> dict:
        asset.phase += 0.13

        operating_phase = self._operating_phase(
            asset
        )

        if operating_phase == "stopped":
            load = 0.0

        elif operating_phase == "idle":
            load = 0.16 + 0.04 * math.sin(
                asset.phase
            )

        else:
            load = 0.62 + 0.26 * math.sin(
                asset.phase / 2
            )

        values = self._generate_process_values(
            asset=asset,
            load=load,
            operating_phase=operating_phase,
        )

        self._apply_scenario(
            asset,
            values,
        )
        z = self._standardize(asset, values)
        reconstruction = self._reconstruction_monitor(asset, z)
        anomaly = reconstruction["anomaly_score"]
        drift = self._drift_score(asset)

        asset.degradation = min(99.0, max(2.0, asset.degradation + anomaly * 0.065 - 0.020))
        asset.health = max(1.0, min(100.0, 100 - asset.degradation * 0.55 - anomaly * 13))

        severity = self._severity(anomaly)
        sensors = self._sensor_state(asset, values, z)
        components = self._component_states(asset, sensors, z)
        recommendations = self._recommendations(asset, z, severity)
        xai = self._xai(z)

        local_alert = "None"

        affected_sensor_names = [
            sensors[sensor_id]["name"]
            for sensor_id in sorted(
                asset.comm_fault_sensors
            )
            if sensor_id in sensors
        ]

        if asset.comm_fault:
            fault_count = len(
                affected_sensor_names
            )

            if fault_count <= 1:
                local_alert = (
                    "Sensor communication problem detected."
                )

            else:
                local_alert = (
                    f"{fault_count} sensor communication "
                    "problems detected."
                )

        elif asset.sync_fault:
            local_alert = (
                "Sensor synchronization problem detected."
            )

        new_alarms: list[dict] = []
        active_alarms: list[dict] = []

        if local_alert != "None":
            affected_text = (
                ", ".join(
                    affected_sensor_names
                )
                if affected_sensor_names
                else "selected sensor channels"
            )

            condition = {
                "code": "SENSOR_CONNECTIVITY",
                "component": None,
                "severity": "warning",
                "title": local_alert,
                "recommendation": (
                    "Check connectivity and synchronization for: "
                    f"{affected_text}."
                ),
            }
            active_alarms.append(condition)
            event = self._raise_alarm(asset=asset, **condition)
            if event:
                new_alarms.append(event)

        for recommendation in recommendations:
            active_alarms.append(recommendation)
            event = self._raise_alarm(
                asset=asset,
                code=recommendation["code"],
                severity=recommendation["severity"],
                title=recommendation["title"],
                recommendation=recommendation["recommendation"],
                component=recommendation["component"],
            )
            if event:
                new_alarms.append(event)

        for component_id, component in components.items():
            if component["status"] != "critical":
                continue
            condition = {
                "code": f"COMPONENT_{component_id.upper()}_CRITICAL",
                "component": component_id,
                "severity": "critical",
                "title": f"{component['name']} critical condition",
                "recommendation": component["recommended_action"],
            }
            active_alarms.append(condition)
            event = self._raise_alarm(asset=asset, **condition)
            if event:
                new_alarms.append(event)

        online_learning = self._advance_online_learning(
            asset, drift, anomaly, reconstruction
        )

        machine = MACHINES[asset.asset_id]
        now = time.time()

        machine_state = self._machine_state(
            health=asset.health,
            edge_severity=severity,
            components=components,
            active_alarms=active_alarms,
        )

        critical_action = self._critical_action(
            asset=asset,
            components=components,
            active_alarms=active_alarms,
            now=now,
        )

        operational = self._operational_state(
            asset=asset,
            values=values,
            load=load,
            machine_state=machine_state,
            critical_action=critical_action,
            now=now,
        )

        state = {
            "seq": self.seq,
            "timestamp": now,
            "asset_id": asset.asset_id,
            "equipment": {
                "id": asset.asset_id,
                "name": machine["name"],
                "short_name": machine["short_name"],
                "location": machine["location"],
                "type": machine["type"],
            },
            "sensors": sensors,
            "components": components,
            "operational": operational,
            "local": {
                "ingestion": "DEGRADED" if asset.comm_fault else "OK",
                "synchronization": "DRIFT" if asset.sync_fault else "OK",
                "preprocessing": "ACTIVE",
                "latency_ms": round(random.uniform(7, 21), 1),
                "alert": local_alert,
            },
            "edge": {
                "model_version": self._model_version(asset),
                "anomaly_score": round(anomaly, 3),
                "degradation_index": round(asset.degradation, 1),
                "drift_score": round(drift, 3),
                "status": severity,
                "xai": xai,
                "confidence": round(min(0.99, 0.82 + anomaly * 0.12), 3),
                "uncertainty": round(max(0.03, 0.18 - anomaly * 0.08), 3),
                "recommendations": recommendations,
                "reconstruction": reconstruction,
            },
            "digital_twin": {
                "state": machine_state,
                "health": round(asset.health, 1),
                "degradation": round(asset.degradation, 1),
                "sync_age_ms": round(random.uniform(25, 120)),
                "operating_mode": operational["activity_state"],
                "components": components,
            },
            "critical_action": critical_action,
            "pipeline": {
                "physical": "streaming",
                "ingestion": "degraded" if asset.comm_fault else "active",
                "synchronization": "drift" if asset.sync_fault else "active",
                "preprocessing": "active",
                "edge_inference": "active",
                "xai": "active",
                "digital_twin": "synchronized",
                "human_interface": "connected",
                "data_rate_hz": round(random.uniform(7.5, 12.5), 1),
            },
            "online_learning": online_learning,
            "transfer_learning": self._transfer_state_for(asset.asset_id),
            "alarms": new_alarms,
            "active_alarms": active_alarms,
        }

        self._persist_sample(state)
        if self.seq % 3 == 0:
            self._persist_sensor_snapshot(state)
        return state

    def _operating_phase(
        self,
        asset: Asset,
    ) -> str:
        """
        Simulate normal industrial duty cycles.

        The asset normally runs, periodically enters idle,
        and occasionally performs a short planned stop.
        Active injected degradation scenarios force operation so
        the failure demonstration remains visible to the operator.
        """

        if (
            asset.scenario != "normal"
            and asset.scenario_strength > 0.03
        ):
            return "running"

        asset_number = int(
            asset.asset_id.split("-")[-1]
        )

        cycle = (
            self.seq
            + asset_number * 29
        ) % 150

        if cycle < 7:
            return "stopped"

        if cycle < 19:
            return "idle"

        return "running"

    def _generate_process_values(
        self,
        asset: Asset,
        load: float,
        operating_phase: str,
    ) -> dict[str, float]:
        """
        Generate coherent process values for all four machine types.

        Derived variables are included so the demonstrator can expose
        not only temperature but also flow, power, torque, seal leakage,
        lubrication condition, gear-mesh condition and wear indicators.
        """

        if operating_phase == "stopped":
            vibration = (
                0.10
                + random.gauss(
                    0,
                    0.015,
                )
            )

            temperature = (
                31.0
                + random.gauss(
                    0,
                    0.25,
                )
            )

            current = max(
                0.0,
                1.2
                + random.gauss(
                    0,
                    0.15,
                ),
            )

            voltage = (
                400.0
                + random.gauss(
                    0,
                    0.5,
                )
            )

            speed = max(
                0.0,
                random.gauss(
                    0.0,
                    1.2,
                ),
            )

            pressure = (
                0.45
                + random.gauss(
                    0,
                    0.03,
                )
            )

        else:
            vibration = (
                0.65
                + 1.05 * load
                + 0.18
                * math.sin(
                    asset.phase * 1.7
                )
                + random.gauss(
                    0,
                    0.05,
                )
            )

            temperature = (
                44.0
                + 13.0 * load
                + random.gauss(
                    0,
                    0.40,
                )
            )

            current = (
                8.0
                + 47.0 * load
                + random.gauss(
                    0,
                    0.75,
                )
            )

            voltage = (
                400.0
                - 2.2 * load
                + random.gauss(
                    0,
                    0.65,
                )
            )

            if operating_phase == "idle":
                speed = (
                    420.0
                    + 60.0
                    * math.sin(
                        asset.phase
                    )
                    + random.gauss(
                        0,
                        8,
                    )
                )

            else:
                speed = (
                    1500.0
                    + 310.0
                    * math.sin(
                        asset.phase / 3.2
                    )
                    + random.gauss(
                        0,
                        18,
                    )
                )

            pressure = (
                1.0
                + 4.8 * load
                + 0.18
                * math.sin(
                    asset.phase / 2.4
                )
                + random.gauss(
                    0,
                    0.05,
                )
            )

        # Additional physical variables.
        flow = max(
            0.0,
            4.0
            + 55.0 * load
            + random.gauss(
                0,
                0.8,
            ),
        )

        leakage = max(
            0.01,
            0.08
            + asset.degradation * 0.010
            + vibration * 0.025
            + random.gauss(
                0,
                0.02,
            ),
        )

        power = max(
            0.0,
            current
            * voltage
            * 0.86
            / 1000.0,
        )

        thermal_stress = max(
            0.0,
            min(
                100.0,
                (
                    temperature - 32.0
                ) * 1.15
                + load * 18.0
                + asset.degradation * 0.12,
            ),
        )

        torque = max(
            0.0,
            70.0
            + 340.0 * load
            + random.gauss(
                0,
                7.0,
            ),
        )

        lubrication_condition = max(
            0.0,
            min(
                100.0,
                98.0
                - asset.degradation * 0.28
                - max(
                    0.0,
                    temperature - 60.0,
                ) * 0.35
                + random.gauss(
                    0,
                    0.7,
                ),
            ),
        )

        gear_mesh_anomaly = max(
            0.01,
            min(
                1.0,
                0.025
                + vibration * 0.045
                + asset.degradation * 0.0022
                + random.gauss(
                    0,
                    0.008,
                ),
            ),
        )

        wear_particles = max(
            2.0,
            8.0
            + asset.degradation * 0.55
            + vibration * 2.0
            + random.gauss(
                0,
                1.4,
            ),
        )

        fan_status = (
            1.0
            if (
                operating_phase != "stopped"
                and temperature > 43.0
            )
            else 0.0
        )

        return {
            "vibration": vibration,
            "temperature": temperature,
            "current": current,
            "voltage": voltage,
            "speed": speed,
            "pressure": pressure,
            "flow": flow,
            "leakage": leakage,
            "power": power,
            "fan_status": fan_status,
            "thermal_stress": thermal_stress,
            "torque": torque,
            "lubrication_condition": lubrication_condition,
            "gear_mesh_anomaly": gear_mesh_anomaly,
            "wear_particles": wear_particles,
        }

    def _operational_state(
        self,
        asset: Asset,
        values: dict[str, float],
        load: float,
        machine_state: str,
        critical_action: dict | None,
        now: float,
    ) -> dict:
        """
        Build the operational-state layer shown in the frontend.

        This complements condition-monitoring sensors with:
        starts/stops, movement, load, runtime, efficiency and
        machine-specific operational indicators.
        """

        phase = self._operating_phase(
            asset
        )

        # If a critical stop deadline has expired, the simulated asset
        # is considered stopped because of the active condition.
        critical_stop_reached = bool(
            critical_action
            and critical_action.get(
                "required"
            )
            and float(
                critical_action.get(
                    "stop_by",
                    now + 1,
                )
            ) <= now
        )

        if critical_stop_reached:
            phase = "stopped"

        previous = (
            asset.operating_phase
        )

        if phase != previous:
            if phase == "stopped":
                asset.last_stop = now
                asset.start_stop_count += 1

                asset.stop_reason = (
                    "Critical-condition stop"
                    if critical_stop_reached
                    else "Scheduled short stop"
                )

                asset.operational_events.appendleft(
                    {
                        "timestamp": now,
                        "type": "STOP",
                        "reason": asset.stop_reason,
                    }
                )

            elif (
                previous == "stopped"
                and phase
                in {
                    "idle",
                    "running",
                }
            ):
                asset.last_start = now

                asset.operational_events.appendleft(
                    {
                        "timestamp": now,
                        "type": "START",
                        "reason": "Production restart",
                    }
                )

            elif phase == "idle":
                asset.operational_events.appendleft(
                    {
                        "timestamp": now,
                        "type": "IDLE",
                        "reason": "Low process demand",
                    }
                )

            elif phase == "running":
                asset.operational_events.appendleft(
                    {
                        "timestamp": now,
                        "type": "RUN",
                        "reason": "Normal production demand",
                    }
                )

        asset.previous_operating_phase = previous
        asset.operating_phase = phase

        if phase != "stopped":
            # Simulation step is approximately one second in the live demo.
            asset.runtime_hours += (
                1.0 / 3600.0
            )

        load_percent = max(
            0.0,
            min(
                100.0,
                load * 100.0,
            ),
        )

        base = {
            "run_state": (
                "Stopped"
                if phase == "stopped"
                else "Running"
            ),
            "phase": phase,
            "load_percent": round(
                load_percent,
                1,
            ),
            "last_start": asset.last_start,
            "last_stop": asset.last_stop,
            "runtime_hours": round(
                asset.runtime_hours,
                2,
            ),
            "start_stop_count": asset.start_stop_count,
            "stop_reason": (
                asset.stop_reason
                if phase == "stopped"
                else "None"
            ),
            "events": list(
                asset.operational_events
            ),
        }

        if asset.asset_id == "M-01":
            suction_pressure = max(
                0.0,
                values["pressure"] * 0.20,
            )

            cavitation_risk_value = max(
                0.0,
                min(
                    100.0,
                    (
                        max(
                            0.0,
                            1.10
                            - suction_pressure,
                        )
                        * 70.0
                    )
                    + max(
                        0.0,
                        values["flow"] - 52.0,
                    )
                    * 1.4,
                ),
            )

            efficiency = max(
                50.0,
                min(
                    94.0,
                    90.0
                    - asset.degradation * 0.10
                    - cavitation_risk_value * 0.08
                    - abs(
                        load_percent - 72.0
                    )
                    * 0.05,
                ),
            )

            return {
                **base,
                "activity_state": (
                    "Idle"
                    if phase != "running"
                    else "In operation"
                ),
                "motion_state": (
                    "Stopped"
                    if phase == "stopped"
                    else "Rotating"
                ),
                "pump_efficiency_percent": round(
                    efficiency,
                    1,
                ),
                "cavitation_risk": (
                    "High"
                    if cavitation_risk_value >= 65
                    else (
                        "Medium"
                        if cavitation_risk_value >= 30
                        else "Low"
                    )
                ),
                "cavitation_risk_percent": round(
                    cavitation_risk_value,
                    1,
                ),
                "process_flow_m3h": round(
                    values["flow"],
                    2,
                ),
            }

        if asset.asset_id == "M-02":
            overload = (
                "Overload"
                if (
                    values["current"] > 56.0
                    or load_percent > 90.0
                )
                else "Normal"
            )

            thermal = (
                "High"
                if values["thermal_stress"] >= 70
                else (
                    "Elevated"
                    if values["thermal_stress"] >= 45
                    else "Normal"
                )
            )

            return {
                **base,
                "activity_state": (
                    "Stopped"
                    if phase == "stopped"
                    else (
                        "Low-speed idle"
                        if phase == "idle"
                        else "In motion"
                    )
                ),
                "motion_state": (
                    "Stopped"
                    if phase == "stopped"
                    else "In motion"
                ),
                "overload_state": overload,
                "thermal_condition": thermal,
                "thermal_stress_percent": round(
                    values["thermal_stress"],
                    1,
                ),
                "active_power_kw": round(
                    values["power"],
                    2,
                ),
                "cooling_fan": (
                    "ON"
                    if values["fan_status"] >= 0.5
                    else "OFF"
                ),
            }

        if asset.asset_id == "M-03":
            lubrication_state = (
                "Low"
                if values["lubrication_condition"] < 78
                else "OK"
            )

            wear_level = (
                "High"
                if values["wear_particles"] >= 55
                else (
                    "Moderate"
                    if values["wear_particles"] >= 30
                    else "Low"
                )
            )

            shock_state = (
                "Abnormal behaviour"
                if values["vibration"] > 3.2
                else "Normal"
            )

            efficiency_loss = max(
                0.0,
                min(
                    35.0,
                    asset.degradation * 0.14
                    + values["gear_mesh_anomaly"] * 10.0,
                ),
            )

            return {
                **base,
                "activity_state": (
                    "Stopped"
                    if phase == "stopped"
                    else (
                        "Idle transmission"
                        if phase == "idle"
                        else "Transmitting load"
                    )
                ),
                "motion_state": (
                    "Stopped"
                    if phase == "stopped"
                    else "Shafts rotating"
                ),
                "load_transmission_state": (
                    "Stopped"
                    if phase == "stopped"
                    else (
                        "Low load"
                        if phase == "idle"
                        else "Transmitting load"
                    )
                ),
                "lubrication_state": lubrication_state,
                "mechanical_wear_level": wear_level,
                "efficiency_loss_percent": round(
                    efficiency_loss,
                    1,
                ),
                "shock_state": shock_state,
                "torque_nm": round(
                    values["torque"],
                    1,
                ),
            }

        pressure_delta = abs(
            values["pressure"]
            - BASE_SIGNALS["pressure"]["base"]
        )

        return {
            **base,
            "activity_state": (
                "Stopped"
                if phase == "stopped"
                else (
                    "Idle"
                    if phase == "idle"
                    else "Compressing"
                )
            ),
            "motion_state": (
                "Stopped"
                if phase == "stopped"
                else "In motion"
            ),
            "air_demand_level": (
                "High"
                if load_percent >= 75
                else (
                    "Medium"
                    if load_percent >= 35
                    else "Low"
                )
            ),
            "pressure_stability": (
                "Unstable"
                if (
                    asset.scenario == "pressure"
                    or pressure_delta > 1.0
                )
                else "Stable"
            ),
            "overheating_risk": (
                "High"
                if values["temperature"] >= 72
                else (
                    "Medium"
                    if values["temperature"] >= 62
                    else "Low"
                )
            ),
            "air_flow_m3h": round(
                values["flow"],
                2,
            ),
            "stop_classification": (
                asset.stop_reason
                if phase == "stopped"
                else "None"
            ),
        }


    def inject_random_sensor_fault(
        self,
        asset_id: str,
    ) -> list[str]:
        """
        Inject a randomized communication failure.

        Behaviour:
        - every injection selects a new random subset;
        - normally one sensor is affected;
        - sometimes two or three sensors are affected;
        - the previous communication-fault selection is replaced;
        - an immediate repeated selection is avoided where possible.

        The current distribution is:
        - 55% -> 1 sensor
        - 30% -> 2 sensors
        - 15% -> 3 sensors
        """

        if asset_id not in self.assets:
            raise KeyError(
                f"Unknown asset: {asset_id}"
            )

        asset = self.assets[asset_id]

        sensor_ids = list(
            MACHINE_SENSORS[
                asset_id
            ].keys()
        )

        if not sensor_ids:
            asset.comm_fault = False
            asset.comm_fault_sensors.clear()
            return []

        maximum = min(
            3,
            len(sensor_ids),
        )

        roll = random.random()

        if maximum == 1:
            affected_count = 1

        elif maximum == 2:
            affected_count = (
                1
                if roll < 0.65
                else 2
            )

        else:
            if roll < 0.55:
                affected_count = 1

            elif roll < 0.85:
                affected_count = 2

            else:
                affected_count = 3

        previous = set(
            asset.comm_fault_sensors
        )

        selected: set[str] = set()

        # Avoid returning exactly the same selection on consecutive clicks
        # whenever another valid selection exists.
        for _ in range(8):
            selected = set(
                random.sample(
                    sensor_ids,
                    affected_count,
                )
            )

            if (
                selected != previous
                or len(sensor_ids) == affected_count
            ):
                break

        asset.comm_fault = True
        asset.comm_fault_sensors = selected

        return sorted(
            selected
        )

    def clear_sensor_faults(
        self,
        asset_id: str,
    ) -> None:
        """Return all communication-faulted sensors to normal operation."""

        if asset_id not in self.assets:
            raise KeyError(
                f"Unknown asset: {asset_id}"
            )

        asset = self.assets[asset_id]

        asset.comm_fault = False
        asset.comm_fault_sensors.clear()

    def _apply_scenario(
        self,
        asset: Asset,
        values: dict[str, float],
    ) -> None:
        if asset.scenario_strength <= 0.01:
            asset.scenario = "normal"
            asset.scenario_strength = 0.0
            return

        k = asset.scenario_strength

        if asset.scenario == "bearing":
            values["vibration"] += 5.0 * k
            values["temperature"] += 16.0 * k
            values["thermal_stress"] += 18.0 * k
            values["wear_particles"] += 20.0 * k
            values["gear_mesh_anomaly"] += 0.20 * k

        elif asset.scenario == "overload":
            values["current"] += 24.0 * k
            values["temperature"] += 12.0 * k
            values["power"] += 8.0 * k
            values["torque"] += 95.0 * k
            values["thermal_stress"] += 28.0 * k

        elif asset.scenario == "voltage":
            values["voltage"] -= 18.0 * k

        elif asset.scenario == "pressure":
            values["pressure"] -= 1.7 * k
            values["flow"] -= 15.0 * k

        asset.scenario_strength *= 0.985

    def _standardize(self, asset: Asset, values: dict[str, float]) -> dict[str, float]:
        z: dict[str, float] = {}
        for signal, value in values.items():
            asset.recent[signal].append(value)
            config = BASE_SIGNALS[signal]
            observations = list(asset.recent[signal])
            mean = sum(observations) / len(observations)
            if len(observations) > 1:
                variance = sum((item - mean) ** 2 for item in observations) / (len(observations) - 1)
            else:
                variance = config["std"] ** 2
            std = max(config["std"], math.sqrt(variance))
            z[signal] = (value - config["base"]) / std
        return z

    @staticmethod
    def _percentile(values: list[float], percentile: float) -> float:
        if not values:
            return 0.0
        ordered = sorted(values)
        index = percentile / 100.0 * (len(ordered) - 1)
        lower, upper = int(math.floor(index)), int(math.ceil(index))
        if lower == upper:
            return ordered[lower]
        weight = index - lower
        return ordered[lower] * (1.0 - weight) + ordered[upper] * weight

    def _reconstruction_monitor(self, asset: Asset, z: dict[str, float]) -> dict:
        weights = {
            "vibration": 1.40, "temperature": 1.20, "current": 1.05,
            "voltage": 0.75, "pressure": 0.90, "speed": 0.70,
        }
        residuals, reconstructed_z = {}, {}
        for signal, value in z.items():
            if not BASE_SIGNALS.get(
                signal,
                {},
            ).get(
                "modelled",
                True,
            ):
                continue

            reconstructed = value * 0.92

            residual = (
                abs(
                    value - reconstructed
                )
                * weights.get(
                    signal,
                    0.85,
                )
            )

            residual += random.uniform(
                0.002,
                0.012,
            )

            reconstructed_z[signal] = round(
                reconstructed,
                4,
            )

            residuals[signal] = round(
                residual,
                4,
            )

        reconstruction_error = math.sqrt(
            sum(residual ** 2 for residual in residuals.values())
            / max(len(residuals), 1)
        )
        threshold = asset.reconstruction_threshold
        is_anomaly = reconstruction_error > threshold
        ratio = reconstruction_error / max(threshold, 0.001)
        anomaly_score = max(0.01, min(0.99, ratio / 1.45))

        if (
            not is_anomaly
            and asset.scenario == "normal"
            and not asset.comm_fault
            and not asset.sync_fault
        ):
            asset.reference_reconstruction_errors.append(reconstruction_error)

        point = {
            "timestamp": time.time(),
            "error": round(reconstruction_error, 4),
            "threshold": round(threshold, 4),
            "is_anomaly": is_anomaly,
        }
        asset.reconstruction_history.append(point)

        return {
            "mode": "synthetic-ae-style",
            "error": round(reconstruction_error, 4),
            "threshold": round(threshold, 4),
            "margin": round(reconstruction_error - threshold, 4),
            "ratio": round(ratio, 3),
            "is_anomaly": is_anomaly,
            "decision": "ANOMALY" if is_anomaly else "NORMAL",
            "anomaly_score": round(anomaly_score, 3),
            "residuals": residuals,
            "reconstructed_z": reconstructed_z,
            "history": list(asset.reconstruction_history),
        }

    def _recalibrate_reconstruction_threshold(self, asset: Asset) -> float:
        values = list(asset.reference_reconstruction_errors)
        if len(values) < 20:
            return asset.reconstruction_threshold
        q995 = self._percentile(values, 99.5)
        new_threshold = max(0.10, min(0.45, q995 * 1.25))
        asset.reconstruction_threshold = new_threshold
        return new_threshold

    def _sensor_state(
        self,
        asset: Asset,
        values: dict[str, float],
        z: dict[str, float],
    ) -> dict[str, dict]:
        channels = MACHINE_SENSORS[
            asset.asset_id
        ]

        now = time.time()

        result: dict[
            str,
            dict,
        ] = {}

        for (
            sensor_id,
            config,
        ) in channels.items():
            signal = config[
                "signal"
            ]

            unit = BASE_SIGNALS[
                signal
            ][
                "unit"
            ]

            online = True

            latency = random.uniform(
                7,
                42,
            )

            signal_quality = random.uniform(
                92,
                99.9,
            )

            sync_error = random.uniform(
                0.4,
                7,
            )

            last_seen = now

            if (
                asset.comm_fault
                and sensor_id
                in asset.comm_fault_sensors
            ):
                online = False

                latency = random.uniform(
                    700,
                    1400,
                )

                signal_quality = random.uniform(
                    3,
                    20,
                )

                sync_error = random.uniform(
                    40,
                    180,
                )

                last_seen = (
                    now
                    - random.uniform(
                        2,
                        8,
                    )
                )

            if asset.sync_fault:
                sync_error = random.uniform(
                    180,
                    600,
                )

            scale = float(
                config.get(
                    "scale",
                    1.0,
                )
            )

            offset = float(
                config.get(
                    "offset",
                    0.0,
                )
            )

            noise_scale = float(
                config.get(
                    "noise_scale",
                    0.03,
                )
            )

            sensor_value = (
                values[signal]
                * scale
                + offset
                + random.gauss(
                    0,
                    BASE_SIGNALS[
                        signal
                    ][
                        "std"
                    ]
                    * noise_scale,
                )
            )

            if signal == "fan_status":
                numeric_value = (
                    1.0
                    if sensor_value >= 0.5
                    else 0.0
                )

                display_value = (
                    "ON"
                    if numeric_value >= 0.5
                    else "OFF"
                )

                sensor_value = numeric_value

            else:
                display_value = None

            result[
                sensor_id
            ] = {
                "id": sensor_id,
                "name": config[
                    "name"
                ],
                "signal": signal,
                "sensor_type": config.get(
                    "sensor_type",
                    signal,
                ),
                "component": config[
                    "component"
                ],
                "online": online,
                "value": (
                    round(
                        sensor_value,
                        3,
                    )
                    if online
                    else None
                ),
                "display_value": (
                    display_value
                    if online
                    else "No data"
                ),
                "unit": unit,
                "z": round(
                    z.get(
                        signal,
                        0.0,
                    ),
                    2,
                ),
                "latency_ms": round(
                    latency,
                    1,
                ),
                "signal_quality": round(
                    signal_quality,
                    1,
                ),
                "sync_error_ms": round(
                    sync_error,
                    1,
                ),
                "last_seen": last_seen,
                "fault_mode": (
                    "communication_offline"
                    if (
                        asset.comm_fault
                        and sensor_id
                        in asset.comm_fault_sensors
                    )
                    else None
                ),
            }

        return result

    def _component_states(self, asset: Asset, sensors: dict, z: dict[str, float]) -> dict[str, dict]:
        machine = MACHINES[asset.asset_id]
        result: dict[str, dict] = {}
        for component_id, component in machine["components"].items():
            signals = component["signals"]
            deviation = max((abs(z[signal]) for signal in signals), default=0)
            degradation = min(100.0, asset.degradation + deviation * 12)
            health = max(1.0, 100 - degradation)

            if health < 35:
                status = "critical"
            elif health < 65:
                status = "degraded"
            elif health < 82:
                status = "warning"
            else:
                status = "normal"

            associated_sensors = [
                sensor_id for sensor_id, sensor in sensors.items()
                if sensor["component"] == component_id
            ]
            readings = {
                sensor_id: {
                    "name": sensors[sensor_id]["name"],
                    "value": sensors[sensor_id]["value"],
                    "unit": sensors[sensor_id]["unit"],
                    "online": sensors[sensor_id]["online"],
                }
                for sensor_id in associated_sensors
            }
            rul_hours = self._estimate_rul(health, deviation, status)
            result[component_id] = {
                "id": component_id,
                "name": component["name"],
                "status": status,
                "health": round(health, 1),
                "degradation": round(degradation, 1),
                "rul_hours": round(rul_hours, 1),
                "rul_label": self._format_rul(rul_hours),
                "sensors": associated_sensors,
                "readings": readings,
                "recommended_action": self._component_action(component["name"], status),
            }
        return result

    @staticmethod
    def _estimate_rul(health: float, deviation: float, status: str) -> float:
        if status == "critical":
            return max(4, 8 + health * 0.8 - deviation * 2)
        if status == "degraded":
            return max(48, (4 + health / 10) * 24)
        if status == "warning":
            return (20 + health / 2) * 24
        return (120 + health * 2.5) * 24

    @staticmethod
    def _format_rul(hours: float) -> str:
        if hours < 48:
            return f"{hours:.0f} h"
        days = hours / 24
        if days < 60:
            return f"{days:.0f} days"
        return f"{days / 30:.1f} months"

    @staticmethod
    def _component_action(name: str, status: str) -> str:
        if status == "critical":
            return f"Prioritize inspection of {name} before continued normal operation."
        if status == "degraded":
            return f"Schedule targeted inspection of {name} and monitor its trend closely."
        if status == "warning":
            return f"Increase monitoring frequency for {name}."
        return f"No immediate action required for {name}."

    @staticmethod
    def _machine_state(
        health: float,
        edge_severity: str,
        components: dict,
        active_alarms: list[dict],
    ) -> str:
        alarm_severities = {
            alarm.get("severity", "normal")
            for alarm in active_alarms
        }
        component_states = {
            component.get("status", "normal")
            for component in components.values()
        }

        if (
            edge_severity == "critical"
            or "critical" in alarm_severities
            or "critical" in component_states
        ):
            return "Critical"

        if "degraded" in component_states or health < 70:
            return "Degraded"

        if (
            edge_severity == "warning"
            or "warning" in alarm_severities
            or "warning" in component_states
            or health < 86
        ):
            return "Warning"

        return "Healthy"

    def _critical_action(
        self,
        asset: Asset,
        components: dict,
        active_alarms: list[dict],
        now: float,
    ) -> dict | None:
        """
        Persist one critical episode and its stop deadline.

        Demonstrator policy:
        - a CRITICAL condition requests a controlled shutdown;
        - the requested stop window never exceeds 3 hours;
        - the deadline is created once for the episode;
        - later updates may tighten it but never extend it;
        - clearing the critical condition resets the episode.
        """

        has_critical_alarm = any(
            alarm.get("severity") == "critical"
            for alarm in active_alarms
        )

        critical_components = [
            component
            for component in components.values()
            if component.get("status") == "critical"
        ]

        if (
            not has_critical_alarm
            and not critical_components
        ):
            asset.critical_started_at = None
            asset.critical_stop_by = None
            asset.critical_component_id = None
            asset.critical_episode_id = None
            return None

        candidates = (
            critical_components
            if critical_components
            else list(components.values())
        )

        limiting_component = min(
            candidates,
            key=lambda component: float(
                component.get(
                    "rul_hours",
                    float("inf"),
                )
            ),
        )

        component_id = str(
            limiting_component.get("id")
            or "machine"
        )

        rul_hours = float(
            limiting_component.get(
                "rul_hours",
                CRITICAL_STOP_MAX_HOURS,
            )
        )

        stop_window_hours = min(
            CRITICAL_STOP_MAX_HOURS,
            max(
                0.10,
                rul_hours,
            ),
        )

        candidate_stop_by = (
            now
            + stop_window_hours
            * 3600
        )

        # New episode only if none exists or the limiting component changed.
        if (
            asset.critical_started_at is None
            or asset.critical_stop_by is None
            or asset.critical_component_id != component_id
        ):
            asset.critical_started_at = now
            asset.critical_stop_by = candidate_stop_by
            asset.critical_component_id = component_id
            asset.critical_episode_id = (
                f"{asset.asset_id}:"
                f"{component_id}:"
                f"{int(now * 1000)}"
            )

        else:
            # Never slide the deadline forward.
            asset.critical_stop_by = min(
                asset.critical_stop_by,
                candidate_stop_by,
            )

        remaining_seconds = max(
            0.0,
            asset.critical_stop_by - now,
        )

        remaining_hours = (
            remaining_seconds / 3600
        )

        effective_stop_hours = min(
            stop_window_hours,
            remaining_hours,
        )

        return {
            "required": True,
            "episode_id": asset.critical_episode_id,
            "started_at": asset.critical_started_at,
            "policy": "critical-maintenance-stop-policy",
            "policy_max_hours": CRITICAL_STOP_MAX_HOURS,
            "component_id": component_id,
            "component_name": limiting_component.get("name"),
            "component_status": limiting_component.get("status"),
            "machine_limiting_rul_hours": round(
                rul_hours,
                2,
            ),
            "machine_limiting_rul_label": limiting_component.get(
                "rul_label"
            ),
            "stop_within_hours": round(
                effective_stop_hours,
                2,
            ),
            "remaining_hours": round(
                remaining_hours,
                3,
            ),
            "stop_by": asset.critical_stop_by,
            "maintenance_priority": "IMMEDIATE",
            "instruction": (
                "Request a controlled shutdown for inspection "
                f"within {effective_stop_hours:.2f} hours."
            ),
        }


    @staticmethod
    def _drift_score(asset: Asset) -> float:
        terms = []
        for signal, config in BASE_SIGNALS.items():
            if not config.get(
                "modelled",
                True,
            ):
                continue

            values = list(
                asset.recent[
                    signal
                ]
            )
            if len(values) < 20:
                continue
            recent_mean = sum(values[-20:]) / 20
            terms.append(abs(recent_mean - config["base"]) / config["std"])
        if not terms:
            return 0.0
        return min(1.0, (sum(terms) / len(terms)) / 4)

    @staticmethod
    def _xai(
        z: dict[str, float],
    ) -> dict[str, float]:
        modelled = {
            signal: value
            for signal, value
            in z.items()
            if BASE_SIGNALS.get(
                signal,
                {},
            ).get(
                "modelled",
                True,
            )
        }

        absolute = {
            signal: abs(
                value
            )
            for signal, value
            in modelled.items()
        }

        total = (
            sum(
                absolute.values()
            )
            or 1.0
        )

        return {
            signal: round(
                score / total,
                3,
            )
            for signal, score
            in sorted(
                absolute.items(),
                key=lambda item: item[1],
                reverse=True,
            )[:8]
        }

    def _advance_online_learning(self, asset: Asset, drift: float, anomaly: float, reconstruction: dict) -> dict:
            if asset.drift_cooldown > 0:
                asset.drift_cooldown -= 1

            if asset.learning_phase == "monitoring":
                should_adapt = (
                    asset.drift_cooldown == 0
                    and (
                        drift >= 0.30
                        or (anomaly >= 0.72 and self.seq % 8 == 0)
                    )
                )
                if should_adapt:
                    asset.learning_phase = "drift_detected"
                    asset.learning_ticks = 0
                    asset.online_baseline = {
                        "model_version": self._model_version(asset),
                        "reconstruction_error": reconstruction["error"],
                        "threshold": reconstruction["threshold"],
                        "auc": 0.87,
                        "f1": 0.83,
                        "false_alarm_rate": 0.094,
                        "detection_delay_s": 18.0,
                    }
                    self._persist_model_event(
                        "online_learning",
                        asset.asset_id,
                        None,
                        asset.asset_id,
                        "drift_detected",
                        {
                            "drift": round(drift, 3),
                            "anomaly": round(anomaly, 3),
                            "reconstruction_error": reconstruction["error"],
                            "threshold": reconstruction["threshold"],
                        },
                    )
            else:
                asset.learning_ticks += 1
                if asset.learning_ticks < 3:
                    asset.learning_phase = "drift_detected"
                elif asset.learning_ticks < 6:
                    asset.learning_phase = "candidate_update"
                elif asset.learning_ticks < 9:
                    asset.learning_phase = "validation"
                elif asset.learning_ticks < 12:
                    asset.learning_phase = "deployment"
                else:
                    before = asset.online_baseline or {
                        "model_version": self._model_version(asset),
                        "reconstruction_error": reconstruction["error"],
                        "threshold": reconstruction["threshold"],
                        "auc": 0.87,
                        "f1": 0.83,
                        "false_alarm_rate": 0.094,
                        "detection_delay_s": 18.0,
                    }
                    previous_threshold = asset.reconstruction_threshold
                    new_threshold = self._recalibrate_reconstruction_threshold(asset)
                    after = {
                        "model_version": f"v{asset.model_major}.{asset.model_minor + 1}",
                        "reconstruction_error": round(max(0.01, reconstruction["error"] * 0.72), 4),
                        "threshold": round(new_threshold, 4),
                        "auc": 0.92,
                        "f1": 0.89,
                        "false_alarm_rate": 0.058,
                        "detection_delay_s": 12.0,
                    }
                    accepted = (
                        after["auc"] >= before["auc"]
                        and after["f1"] >= before["f1"]
                        and after["false_alarm_rate"] <= before["false_alarm_rate"]
                    )
                    asset.last_online_result = {
                        "before": before,
                        "after": after,
                        "threshold_before": round(previous_threshold, 4),
                        "threshold_after": round(new_threshold, 4),
                        "accepted": accepted,
                        "decision": "ACCEPTED" if accepted else "REJECTED",
                    }
                    if accepted:
                        asset.model_minor += 1
                    asset.learning_phase = "monitoring"
                    asset.learning_ticks = 0
                    asset.drift_cooldown = 30
                    self._persist_model_event(
                        "online_learning",
                        asset.asset_id,
                        None,
                        asset.asset_id,
                        "deployed" if accepted else "rejected",
                        asset.last_online_result,
                    )
                    if accepted:
                        self._persist_model_version(
                            asset.asset_id,
                            self._model_version(asset),
                            "online_learning",
                            after,
                        )

            progress = {
                "monitoring": 10,
                "drift_detected": 30,
                "candidate_update": 55,
                "validation": 78,
                "deployment": 94,
            }.get(asset.learning_phase, 0)

            return {
                "phase": asset.learning_phase,
                "progress": progress,
                "drift_score": round(drift, 3),
                "model_version": self._model_version(asset),
                "candidate_version": f"v{asset.model_major}.{asset.model_minor + 1}",
                "validation_metrics": {
                    "auc": 0.92 if asset.learning_phase in {"validation", "deployment"} else None,
                    "f1": 0.89 if asset.learning_phase in {"validation", "deployment"} else None,
                },
                "last_result": asset.last_online_result,
            }

    def _advance_transfer_job(self) -> None:
            if not self.transfer_job:
                return
            job = self.transfer_job
            if job["phase"] == "completed":
                return
            job["ticks"] += 1

            if job["ticks"] < 4:
                job["phase"], job["progress"] = "extracting_knowledge", 20
            elif job["ticks"] < 8:
                job["phase"], job["progress"] = "adapting_target", 48
            elif job["ticks"] < 12:
                job["phase"], job["progress"] = "validating_transfer", 76
                target_asset = self.assets[job["target"]]
                target_history = list(target_asset.reconstruction_history)
                baseline_error = target_history[-1]["error"] if target_history else 0.30
                negative_transfer = job["source"] == "M-01" and job["target"] == "M-03"

                if negative_transfer:
                    metrics = {
                        "auc_before": 0.88, "auc_after": 0.82,
                        "f1_before": 0.84, "f1_after": 0.78,
                        "false_alarm_rate_before": 0.080,
                        "false_alarm_rate_after": 0.123,
                        "reconstruction_error_before": round(baseline_error, 4),
                        "reconstruction_error_after": round(baseline_error * 1.16, 4),
                        "threshold_before": round(target_asset.reconstruction_threshold, 4),
                        "threshold_after": round(target_asset.reconstruction_threshold, 4),
                        "auc_gain_pp": -6.0,
                        "negative_transfer": True,
                        "decision": "REJECTED",
                    }
                else:
                    metrics = {
                        "auc_before": 0.81, "auc_after": 0.90,
                        "f1_before": 0.76, "f1_after": 0.86,
                        "false_alarm_rate_before": 0.121,
                        "false_alarm_rate_after": 0.069,
                        "reconstruction_error_before": round(baseline_error, 4),
                        "reconstruction_error_after": round(baseline_error * 0.76, 4),
                        "threshold_before": round(target_asset.reconstruction_threshold, 4),
                        "threshold_after": round(target_asset.reconstruction_threshold * 0.97, 4),
                        "auc_gain_pp": 9.0,
                        "negative_transfer": False,
                        "decision": "ACCEPTED",
                    }
                job["metrics"] = metrics
            elif job["ticks"] < 15:
                job["phase"], job["progress"] = "deploying_transfer", 94
            else:
                job["phase"], job["progress"] = "completed", 100
                target = self.assets[job["target"]]
                metrics = job.get("metrics", {})
                if metrics.get("decision") == "ACCEPTED":
                    target.model_minor += 1
                    target.reconstruction_threshold = metrics.get(
                        "threshold_after",
                        target.reconstruction_threshold,
                    )
                    self._persist_model_version(
                        job["target"],
                        self._model_version(target),
                        f"transfer:{job['source']}",
                        metrics,
                    )
                self._persist_model_event(
                    "transfer_learning",
                    job["target"],
                    job["source"],
                    job["target"],
                    metrics.get("decision", "COMPLETED"),
                    metrics,
                )

    def _transfer_state_for(self, asset_id: str) -> dict:
            if not self.transfer_job:
                return {"role": "idle", "phase": "idle", "progress": 0, "metrics": {}}
            job = self.transfer_job
            if asset_id not in {job["source"], job["target"]}:
                return {"role": "idle", "phase": "idle", "progress": 0, "metrics": {}}
            return {
                "role": "source" if asset_id == job["source"] else "target",
                "phase": job["phase"],
                "progress": job["progress"],
                "source": job["source"],
                "target": job["target"],
                "metrics": job["metrics"],
            }

    def _recommendations(self, asset: Asset, z: dict[str, float], severity: str) -> list[dict]:
            result = []
            available = MACHINES[asset.asset_id]["components"]
            for rule in RULES:
                if not rule["condition"](z):
                    continue
                component = rule["component"]
                if component not in available:
                    component = self._compatible_component(available, component)
                result.append({
                    "code": rule["code"],
                    "component": component,
                    "severity": rule["severity"],
                    "title": rule["title"],
                    "recommendation": rule["recommendation"],
                })
            if severity != "normal" and not result:
                result.append({
                    "code": "GENERAL_ANOMALY",
                    "component": None,
                    "severity": severity,
                    "title": "Unusual machine behaviour detected",
                    "recommendation": "Inspect components associated with the largest sensor changes.",
                })
            return result

    @staticmethod
    def _compatible_component(components: dict, requested: str) -> str | None:
            mapping = {
                "motor": ["motor", "stator", "rotor"],
                "inverter": ["inverter", "stator", "motor"],
                "air_circuit": ["air_circuit", "compression_stage", "impeller", "seal"],
                "bearing": ["bearing", "gears"],
            }
            for candidate in mapping.get(requested, []):
                if candidate in components:
                    return candidate
            return None

    @staticmethod
    def _severity(anomaly: float) -> str:
        if anomaly >= ALARM_THRESHOLDS["critical"]:
            return "critical"
        if anomaly >= ALARM_THRESHOLDS["warning"]:
            return "warning"
        return "normal"

    @staticmethod
    def _model_version(asset: Asset) -> str:
        return f"v{asset.model_major}.{asset.model_minor}"

    def _raise_alarm(
        self,
        asset: Asset,
        code: str,
        severity: str,
        title: str,
        recommendation: str,
        component: str | None,
    ) -> dict | None:
        now = time.time()
        last = asset.last_alarm_by_code.get(code, 0)
        if now - last < 15:
            return None

        asset.last_alarm_by_code[code] = now
        alarm = {
            "id": str(uuid.uuid4())[:8],
            "asset_id": asset.asset_id,
            "component": component,
            "code": code,
            "severity": severity,
            "title": title,
            "recommendation": recommendation,
            "created_at": now,
            "acknowledged": False,
        }

        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                """
                INSERT INTO alarms(
                    id, asset_id, component, code, severity,
                    title, recommendation, created_at, acknowledged
                )
                VALUES(?,?,?,?,?,?,?,?,0)
                """,
                (
                    alarm["id"], alarm["asset_id"], component, code,
                    severity, title, recommendation, now,
                ),
            )
        return alarm

    def _persist_sample(self, state: dict) -> None:
        values: dict[str, float | None] = {}
        for signal in BASE_SIGNALS:
            matching = [
                sensor for sensor in state["sensors"].values()
                if sensor["signal"] == signal and sensor["value"] is not None
            ]
            values[signal] = matching[0]["value"] if matching else None

        reconstruction = state["edge"]["reconstruction"]
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                """
                INSERT INTO samples(
                    ts, asset_id, vibration, temperature, current, voltage,
                    speed, pressure, anomaly_score, degradation_index,
                    drift_score, health, reconstruction_error,
                    reconstruction_threshold, reconstruction_anomaly
                )
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    state["timestamp"], state["asset_id"],
                    values["vibration"], values["temperature"],
                    values["current"], values["voltage"],
                    values["speed"], values["pressure"],
                    state["edge"]["anomaly_score"],
                    state["edge"]["degradation_index"],
                    state["edge"]["drift_score"],
                    state["digital_twin"]["health"],
                    reconstruction["error"],
                    reconstruction["threshold"],
                    int(reconstruction["is_anomaly"]),
                ),
            )

    def _persist_sensor_snapshot(self, state: dict) -> None:
        with sqlite3.connect(self.db_path) as connection:
            for sensor_id, sensor in state["sensors"].items():
                connection.execute(
                    """
                    INSERT INTO sensor_snapshots(
                        ts, asset_id, sensor_id, component, signal,
                        value, unit, online, latency_ms,
                        signal_quality, sync_error_ms
                    )
                    VALUES(?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        state["timestamp"], state["asset_id"], sensor_id,
                        sensor["component"], sensor["signal"], sensor["value"],
                        sensor["unit"], int(sensor["online"]),
                        sensor["latency_ms"], sensor["signal_quality"],
                        sensor["sync_error_ms"],
                    ),
                )

    def _persist_model_event(
        self,
        event_type: str,
        asset_id: str,
        source_asset: str | None,
        target_asset: str | None,
        status: str,
        details: dict,
    ) -> None:
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                """
                INSERT INTO model_events(
                    ts, event_type, asset_id, source_asset,
                    target_asset, status, details_json
                )
                VALUES(?,?,?,?,?,?,?)
                """,
                (
                    time.time(), event_type, asset_id, source_asset,
                    target_asset, status, json.dumps(details),
                ),
            )

    def _persist_model_version(
        self,
        asset_id: str,
        version: str,
        source: str,
        metrics: dict,
    ) -> None:
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                """
                INSERT INTO model_versions(
                    ts, asset_id, version, source, metrics_json
                )
                VALUES(?,?,?,?,?)
                """,
                (
                    time.time(), asset_id, version,
                    source, json.dumps(metrics),
                ),
            )
