# PDM CPS Live Demo

> **Intelligent and Explainable Cyber-Physical System for Predictive Maintenance**

[![Python](https://img.shields.io/badge/Python-3.12-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)](https://fastapi.tiangolo.com/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED)](https://www.docker.com/)
[![Groq](https://img.shields.io/badge/Groq-LLM-orange)](https://groq.com/)
[![ElevenLabs](https://img.shields.io/badge/ElevenLabs-Neural%20TTS-black)](https://elevenlabs.io/)
[![Research](https://img.shields.io/badge/Research-Prototype-purple)](#research-context)

A real-time research demonstrator of an **intelligent, explainable, and human-centred Cyber-Physical System (CPS)** for predictive maintenance in **Industry 4.0 and Industry 5.0** environments.

The prototype integrates industrial-asset simulation, machine-specific sensor acquisition, operational-state monitoring, local preprocessing, Edge AI, anomaly detection, reconstruction-error monitoring, degradation estimation, realistic Digital Twin representation, Explainable AI (XAI), online adaptation, transfer learning, Remaining Useful Life (RUL), human-in-the-loop interaction, multilingual natural-language communication, voice-based critical maintenance alerts, and persistent event logging.

---

## Table of Contents

- [Overview](#overview)
- [Research Context](#research-context)
- [System Architecture](#system-architecture)
- [Industrial Assets](#industrial-assets)
- [Machine-Specific Sensors & Operational States](#machine-specific-sensors--operational-states)
- [Random Sensor-Fault Injection](#random-sensor-fault-injection)
- [Anomaly Detection and Reconstruction Error](#anomaly-detection-and-reconstruction-error)
- [Digital Twin](#digital-twin)
- [Explainable AI](#explainable-ai)
- [Remaining Useful Life](#remaining-useful-life)
- [Critical Alarm and Shutdown Policy](#critical-alarm-and-shutdown-policy)
- [Human-Machine Interface](#human-machine-interface)
- [Multilingual Voice](#multilingual-voice)
- [Online Learning](#online-learning)
- [Transfer Learning](#transfer-learning)
- [Central Event Logging](#central-event-logging)
- [Real-Time Communication](#real-time-communication)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Environment Configuration](#environment-configuration)
- [Local Installation](#local-installation)
- [Docker Deployment](#docker-deployment)
- [API Endpoints](#api-endpoints)
- [Demonstration Workflow](#demonstration-workflow)
- [Current Prototype Status](#current-prototype-status)
- [Roadmap](#roadmap)
- [Security](#security)
- [Disclaimer](#disclaimer)
- [Author and Professional Links](#author-and-professional-links)

---

# Overview

The **PDM CPS Live Demo** demonstrates how heterogeneous industrial assets can be continuously monitored through a predictive-maintenance CPS workflow.

The system generates real-time synthetic industrial telemetry, performs local preprocessing and anomaly analysis, updates a component-level Digital Twin, estimates degradation and RUL, explains abnormal behaviour, manages adaptive-learning events, and enables the operator to communicate with the machine through natural language and voice.

The current implementation is an **integrated functional prototype**. Its software modules represent the intended physical, local, Edge, Cloud, Digital Twin, and human-interaction layers. A later research phase will physically distribute these layers across independent Edge and Cloud nodes.

---

# Research Context

This demonstrator supports doctoral research on:

> **Intelligent and Explainable Cyber-Physical Systems for Autonomous Predictive Maintenance in Distributed Industry 4.0 and Industry 5.0**

The research explores the integration of:

- Cyber-Physical Systems;
- Industrial IoT;
- predictive maintenance;
- unsupervised anomaly detection;
- degradation monitoring;
- Digital Twins;
- Explainable AI;
- adaptive and online learning;
- transfer learning;
- human-in-the-loop interaction;
- natural-language interfaces;
- Edge-Cloud computing;
- distributed intelligent systems.

The industrial-machine simulator is intended as a **functional proof of concept** for architecture, interaction, and methodology evaluation.

---

# System Architecture

The prototype represents the following predictive-maintenance CPS workflow:

```text
Physical Assets / Sensors
           ↓
      Data Ingestion
           ↓
     Synchronization
           ↓
      Preprocessing
           ↕
        Edge AI
           ↕
    Online Learning
           ↕
     Cloud Training
           ↕
      Digital Twin
           ↕
     Human Operator
```

The main information flows are:

```text
Real-time telemetry
        ↓
Local processing
        ↓
Edge inference
        ↓
Anomaly + degradation evidence
        ↓
Digital Twin
        ↓
XAI + RUL + alarms
        ↓
Human decision support
```

Model-related flows are represented separately:

```text
Edge evidence
     ↓
Cloud validation / training
     ↓
Model update
     ↓
Edge deployment
```

---

# Industrial Assets

The current demonstrator includes four heterogeneous industrial machines:

| Asset | Equipment | Example Components |
|---|---|---|
| **M-01** | Centrifugal Pump | Motor, Bearing Assembly, Mechanical Seal, Impeller, Cooling System |
| **M-02** | Electric Motor | Stator, Rotor, Bearing, Power Inverter, Cooling System |
| **M-03** | Industrial Gearbox | Input Shaft, Gear Set, Bearing, Lubrication System, Output Shaft |
| **M-04** | Air Compressor | Drive Motor, Bearing, Compression Stage, Cooling System, Air Circuit |

Each asset has dedicated sensor channels rather than a single generic sensor configuration.

Examples include:

- vibration;
- temperature;
- current;
- voltage;
- rotational speed;
- pressure;
- sensor connectivity;
- signal quality;
- communication latency;
- synchronization error.

---

# Machine-Specific Sensors & Operational States

The demonstrator now identifies the four industrial assets as distinct machine subsystems, each with its own physical instrumentation and operational state. The sensor layer is therefore no longer limited to temperature measurements.

## M-01 — Centrifugal Pump

### Main Sensors

- Suction pressure
- Discharge pressure
- Flow rate
- Bearing temperature
- Bearing vibration
- Motor current
- Pump shaft speed
- Seal leakage / seal condition
- Cooling temperature

### Operational State

- Running / Stopped
- In operation / Idle
- Rotating / Stopped
- Load %
- Pump efficiency %
- Cavitation risk
- Process flow
- Last start
- Last stop
- Runtime hours
- Start / stop count
- Stop reason
- Recent operational events

---

## M-02 — Electric Motor

### Main Sensors

- Stator temperature
- Rotor temperature
- Bearing temperature
- Motor current
- Line voltage
- Active power
- Rotor speed
- Motor / bearing vibration
- Cooling fan status
- Insulation / thermal stress indicator

### Operational State

- Running / Stopped
- In motion / Stopped
- Load %
- Overload state
- Thermal condition
- Active power
- Cooling-fan state
- Start / stop count
- Last start
- Last stop
- Runtime hours
- Recent operational events

---

## M-03 — Industrial Gearbox

### Main Sensors

- Input speed
- Output speed
- Oil temperature
- Oil pressure
- Gear vibration
- Bearing vibration
- Torque estimate
- Lubrication condition
- Gear-mesh anomaly indicator
- Metal-particle / wear indicator

### Operational State

- Running / Stopped
- Load-transmission state
- Lubrication OK / Low
- Mechanical-wear level
- Efficiency loss %
- Shock / abnormal behaviour
- Torque
- Last start
- Last stop
- Runtime hours
- Recent operational events

---

## M-04 — Air Compressor

### Main Sensors

- Compression pressure
- Air outlet pressure
- Air temperature
- Drive motor temperature
- Bearing temperature
- Motor current
- Shaft speed
- Vibration
- Cooler outlet temperature
- Tank / air-circuit pressure

### Operational State

- Running / Stopped
- Compressing / Idle
- In motion / Stopped
- Load %
- Air-demand level
- Pressure stability
- Overheating risk
- Air flow
- Runtime hours
- Stop classification
- Last start
- Last stop
- Recent operational events

---

## Realistic Sensor & Connectivity Monitoring

For the selected asset, the frontend renders machine-specific sensor devices rather than generic circular nodes. The live sensor monitor exposes:

- sensor ID and name;
- sensor type;
- associated component;
- live value and engineering unit;
- online / offline state;
- latency;
- signal quality;
- synchronization status;
- animated Sensor → Edge telemetry flow.

The current visual families include vibration sensors, temperature probes, pressure transducers, current and voltage transducers, RPM/proximity sensors, flow meters, leakage/seal-condition sensors, power and torque transducers, lubrication-condition sensors, and wear/particle indicators.

The **Operational State & Asset Events** panel complements the sensor view with variables that are not produced by a single physical sensor, such as machine running state, movement, load, runtime, start/stop count, last start, last stop, stop reason, and recent events.

---

# Random Sensor-Fault Injection

The **Sensor fault** scenario uses randomized multi-sensor failure injection instead of always disabling the same sensor.

Current demonstrator distribution:

```text
55% → 1 affected sensor
30% → 2 affected sensors
15% → 3 affected sensors
```

Affected sensors become unavailable, stop transmitting simulated packets, show increased latency and reduced signal quality, and are recorded in the event log. The system attempts to avoid repeating exactly the same sensor selection on consecutive injections whenever another valid selection exists.

The `Reset` scenario restores normal sensor operation.

---

# Anomaly Detection and Reconstruction Error

The Edge AI layer currently implements a **synthetic Autoencoder-style reconstruction-monitoring mechanism** suitable for the live demonstrator.

The interface provides:

- current reconstruction error;
- anomaly threshold;
- error-to-threshold ratio;
- reconstruction margin;
- anomaly decision;
- reconstruction-error history;
- signal-level residuals;
- anomaly score;
- degradation index.

Conceptually:

```text
Input telemetry
      ↓
Reconstruction model
      ↓
Reconstructed telemetry
      ↓
Reconstruction error
      ↓
Threshold comparison
      ↓
NORMAL / ANOMALY
```

The current synthetic reconstruction monitor is intentionally designed so that it can later be replaced by a trained Autoencoder without changing the surrounding API or frontend structure.

> **Research note:** the current reconstruction values are demonstrator-generated and must not be interpreted as validated industrial model performance.

---

# Digital Twin

Each asset has a synchronized component-level Digital Twin.

The Digital Twin stores and visualizes:

- current machine state;
- global health indicator;
- degradation level;
- operating mode;
- component health;
- component degradation;
- component-level RUL;
- associated sensors;
- live readings;
- synchronization age.

The frontend contains interactive internal representations for:

- centrifugal pump;
- electric motor;
- industrial gearbox;
- air compressor.

Machine and component condition is represented as:

```text
GREEN   → Normal
YELLOW  → Warning
ORANGE  → Degraded
RED     → Critical
```

Selecting a component highlights the corresponding sensor channels.

---

# Machine Condition Aggregation

The operational state is **not determined only by the global numerical health score**.

The framework aggregates evidence from:

- Edge AI severity;
- active alarms;
- component condition;
- degradation indicators;
- Digital Twin state.

The most severe current operational evidence determines the machine condition.

Example:

```text
Health = 86%
Bearing = Critical

Machine state = CRITICAL
```

This avoids displaying a misleading `Healthy` state while an active critical condition exists.

---

# Explainable AI

The XAI layer provides evidence explaining abnormal machine behaviour.

The current demonstrator estimates the relative contribution of monitored signals such as:

- vibration;
- temperature;
- current;
- voltage;
- pressure;
- speed.

This information helps the operator understand which measurements contribute most strongly to the detected anomaly.

---

# Remaining Useful Life

The demonstrator estimates **Remaining Useful Life (RUL)** at component level.

RUL can be presented in:

- hours;
- days;
- months.

The component with the shortest relevant estimated RUL can be treated as the limiting component for maintenance decision support.

---

# Critical Alarm and Shutdown Policy

When a critical condition is detected, the system creates a persistent critical-maintenance episode.

The demonstrator implements the following prototype policy:

```text
CRITICAL condition
       ↓
Identify limiting component
       ↓
Estimate RUL
       ↓
Create critical alarm
       ↓
Request controlled shutdown
       ↓
Maximum requested stop window ≤ 3 hours
```

The critical panel displays:

- limiting component;
- estimated RUL;
- maximum stop-request window;
- requested stop deadline;
- live countdown.

The stop deadline is created once for the critical episode. It may become earlier if the condition worsens, but it does not continuously move forward as new telemetry arrives.

> **Important:** the three-hour shutdown window is a demonstrator policy. It is not a universal industrial safety rule. In a real deployment, this value must be defined according to OEM specifications, maintenance procedures, operating context, risk assessment, and safety requirements.

---

# Automatic Critical Voice Alarm

A new critical episode triggers an automatic spoken warning.

The warning informs the operator about:

- machine ID;
- affected component;
- estimated RUL;
- maintenance priority;
- requested shutdown window;
- latest requested shutdown time.

Critical operational voice alerts are independent from the normal **Voice Replies** toggle.

```text
Voice Replies OFF
        +
CRITICAL condition
        ↓
Automatic critical voice alarm
```

---

# Human-Machine Interface

The demonstrator includes a natural-language interface through which the operator can communicate directly with the selected machine.

Example questions:

```text
How are you?

What component has a problem?

Are all sensors online?

What is your reconstruction error?

What is the current threshold?

What is the estimated RUL?

When should maintenance be performed?

What is the current machine-state timestamp?
```

The assistant receives a compact, grounded representation of the current machine state rather than the complete telemetry history.

The context can include:

- equipment identity;
- current machine timestamp;
- component condition;
- current sensors;
- anomaly score;
- degradation index;
- reconstruction error;
- reconstruction threshold;
- XAI evidence;
- active alarms;
- RUL;
- online-learning state;
- transfer-learning state;
- critical maintenance action.

The interface can focus the relevant component, sensors, alarm panel, Digital Twin, or learning panel according to the operator's question.

---

# Groq LLM Integration

Groq is responsible for grounded natural-language reasoning.

The LLM is instructed to:

- use only the supplied machine context;
- avoid inventing measurements or alarms;
- answer in the selected operator language;
- provide concise operational explanations;
- reference actual machine components and sensors;
- remain consistent with current Digital Twin and alarm state.

---

# Multilingual Voice

The Human-Machine interface supports multilingual interaction.

Current configured locale support includes:

- 🇵🇹 **Português — Portugal (`pt-PT`)**
- 🇬🇧 English — UK (`en-GB`)
- 🇺🇸 English — US (`en-US`)
- 🇪🇸 Español (`es-ES`)
- 🇫🇷 Français (`fr-FR`)
- 🇩🇪 Deutsch (`de-DE`)
- 🇮🇹 Italiano (`it-IT`)
- 🇸🇦 العربية (`ar-SA`)
- 🇯🇵 日本語 (`ja-JP`)
- 🇨🇳 中文 / Mandarin (`zh-CN`)

The selected language controls the complete interaction pipeline:

```text
Operator language
       ↓
Speech recognition
       ↓
Groq response
       ↓
Text-to-Speech
       ↓
Spoken response
```

For Portuguese, the intended locale is explicitly **European Portuguese (`pt-PT`)**.

## Neural TTS Architecture

```text
Groq response
     ↓
ElevenLabs Neural TTS
     ↓
Natural spoken response
     │
     └── if unavailable
              ↓
        Web Speech fallback
```

### ElevenLabs

ElevenLabs is the primary neural Text-to-Speech provider.

The API key remains exclusively in the backend and is never exposed to browser JavaScript.

### Web Speech Fallback

If neural TTS is unavailable, the frontend can use the browser Web Speech API as fallback.

For region-specific languages, the application should prefer an exact locale match whenever available.

---

# Online Learning

The demonstrator contains an adaptive model lifecycle:

```text
Drift monitoring
      ↓
Drift detection
      ↓
Candidate update
      ↓
Validation
      ↓
Accept / Reject
      ↓
Edge deployment
```

The interface displays:

- current model version;
- candidate version;
- drift score;
- adaptation phase;
- validation state;
- deployment state;
- progress;
- previous-model metrics;
- candidate-model metrics;
- final decision.

Example evaluation metrics include:

- AUC;
- F1-score;
- false-alarm rate;
- detection delay;
- reconstruction error;
- anomaly threshold.

A candidate model is deployed only when the validation criteria are satisfied. Otherwise, the previous version is retained.

---

# Transfer Learning

The prototype includes transfer learning across assets.

```text
Source asset
     ↓
Knowledge transfer
     ↓
Target adaptation
     ↓
Target validation
     ↓
Accept / Reject
```

The interface can display:

- source asset;
- target asset;
- transfer progress;
- baseline performance;
- transferred-model performance;
- reconstruction error before and after transfer;
- threshold before and after transfer;
- AUC change;
- F1 change;
- false-alarm-rate change;
- negative-transfer detection;
- final acceptance or rejection.

A transfer that reduces target performance is classified as **negative transfer** and rejected.

---

# Model Versioning

Online adaptation and accepted transfer-learning events create model-version records.

The prototype stores information such as:

- asset;
- model version;
- update source;
- validation metrics;
- online-learning events;
- transfer-learning events.

This provides the basis for a future full model registry.

---

# Central Event Logging

The current prototype includes a centralized event logger for auditability, debugging, and research traceability.

Runtime logs are organized automatically by local calendar date:

```text
logs/
└── YYYY-MM-DD/
    ├── events.log
    ├── events.jsonl
    └── events.html
```

For example:

```text
logs/
└── 2026-09-09/
    ├── events.log
    ├── events.jsonl
    └── events.html
```

## Log Levels and Colours

| Level | Meaning | Colour |
|---|---|---|
| `HEALTH` | Healthy / restored state | Green |
| `INFO` | Normal system activity | Cyan |
| `WARNING` | Warning condition | Yellow |
| `DEGRADED` | Degraded machine condition | Orange |
| `CRITICAL` | Critical condition | Red |
| `ERROR` | Runtime / integration failure | Magenta |

The logger records significant transitions instead of writing a new disk event every simulation second. A periodic health snapshot is also generated.

Automatically logged events include:

- application startup and shutdown;
- machine health snapshots;
- Healthy / Warning / Degraded / Critical transitions;
- new and cleared alarms;
- alarm acknowledgement;
- sensors offline and restored;
- low signal quality;
- multiple simultaneous sensor failures;
- Running / Idle / Stopped transitions;
- reconstruction error crossing or returning below the threshold;
- critical stop requests and deadline changes;
- online-learning phase changes;
- model-version changes;
- transfer-learning phases and decisions;
- scenario injection;
- operator feedback;
- Human-Machine chat requests;
- Groq errors;
- ElevenLabs TTS requests and errors;
- WebSocket connection/disconnection;
- HTTP requests and failures.

### Browser Event Dashboard

```text
http://localhost:8000/logs
```

### Structured Log APIs

```text
GET /api/logs
GET /api/logs?level=CRITICAL
GET /api/logs?level=WARNING&asset_id=M-04
GET /api/logs/dates
```

Docker persistence is provided through:

```text
./logs -> /app/logs
```

---

# Real-Time Communication

Machine-state updates are transmitted to the browser through WebSockets.

```text
Simulation Engine
      ↓
FastAPI
      ↓
WebSocket
      ↓
Browser
      ↓
Real-time Digital Twin
```

REST endpoints are used for actions such as:

- state queries;
- scenario injection;
- natural-language interaction;
- TTS requests;
- transfer-learning execution.

---

# Current Runtime Architecture

The current presentation prototype runs as an integrated application:

```text
Browser
   │
   ├── Digital Twin
   ├── Sensor Monitor
   ├── Operational State & Asset Events
   ├── Alarm Panel
   ├── Reconstruction Monitor
   ├── Online Learning
   ├── Transfer Learning
   └── Human-Machine Interface
   │
FastAPI
   │
   ├── Simulation Engine
   ├── Edge AI logic
   ├── Digital Twin state
   ├── Online-learning lifecycle
   ├── Transfer-learning lifecycle
   ├── SQLite persistence
   ├── Central event logger
   ├── Groq integration
   └── ElevenLabs integration
```

This is an **integrated CPS demonstrator with distributed-ready architecture**, not yet a physically distributed Edge-Cloud deployment.

---

# Technology Stack

## Backend

- Python 3.12
- FastAPI
- Uvicorn
- Pydantic
- WebSockets
- SQLite
- HTTPX

## AI and Language

- Groq
- ElevenLabs
- Web Speech API

## Frontend

- HTML5
- CSS3
- JavaScript
- SVG
- Web Audio API
- Speech Recognition API
- Speech Synthesis API

## Deployment & Observability

- Docker
- Docker Compose
- persistent host volumes
- structured text logs
- JSON Lines logs
- HTML event dashboard
- colour-coded terminal logging

---

# Project Structure

```text
pdm-cps-live-demo/
│
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── schemas.py
│   ├── simulator.py
│   ├── event_logger.py
│   │
│   ├── static/
│   │   ├── app.js
│   │   ├── styles.css
│   │   └── twins/
│   │       ├── pump.png
│   │       ├── motor.png
│   │       ├── gearbox.png
│   │       └── compressor.png
│   │
│   └── templates/
│       └── index.html
│
├── data/
│   └── demo.db
│
├── logs/
│   └── YYYY-MM-DD/
│       ├── events.log
│       ├── events.jsonl
│       └── events.html
│
├── .env
├── .env.example
├── .gitignore
├── .dockerignore
├── Dockerfile
├── docker-compose.yml
├── docker-compose.override.yml
├── requirements.txt
└── README.md
```

---

# Environment Configuration

Create a local `.env` file.

> **Never commit `.env` to GitHub.**

Example:

```env
# ============================================================
# GROQ
# ============================================================

GROQ_API_KEY=YOUR_REAL_GROQ_API_KEY
GROQ_MODEL=qwen/qwen3.6-27b


# ============================================================
# ELEVENLABS
# ============================================================

ELEVENLABS_API_KEY=YOUR_REAL_ELEVENLABS_API_KEY
ELEVENLABS_MODEL=eleven_multilingual_v2

# Default multilingual voice
ELEVENLABS_VOICE_ID=YOUR_REAL_DEFAULT_VOICE_ID


# ============================================================
# LANGUAGE PERSONALIZATION
# ============================================================

# European Portuguese
ELEVENLABS_VOICE_PT=

ELEVENLABS_VOICE_EN=
ELEVENLABS_VOICE_ES=
ELEVENLABS_VOICE_FR=
ELEVENLABS_VOICE_DE=
ELEVENLABS_VOICE_IT=
ELEVENLABS_VOICE_ZH=
ELEVENLABS_VOICE_JA=
ELEVENLABS_VOICE_AR=
```

Language-specific Voice IDs are optional.

If a language-specific Voice ID is empty, the application uses:

```text
ELEVENLABS_VOICE_ID
```

as the default multilingual voice.

For European Portuguese, configure a voice appropriate for **Portuguese from Portugal**:

```env
ELEVENLABS_VOICE_PT=YOUR_REAL_PT_PT_VOICE_ID
```

---

# Local Installation

## 1. Clone the repository

Using HTTPS:

```bash
git clone https://github.com/Silima1/pdm-cps-live-demo.git
```

Or, if the local SSH alias `github-silima1` is configured:

```bash
git clone git@github-silima1:Silima1/pdm-cps-live-demo.git
```

Enter the project:

```bash
cd pdm-cps-live-demo
```

## 2. Create the virtual environment

```bash
python3 -m venv .venv
```

Activate it:

```bash
source .venv/bin/activate
```

## 3. Install dependencies

```bash
pip install -r requirements.txt
```

## 4. Configure environment variables

```bash
cp .env.example .env
```

Edit:

```bash
nano .env
```

Add the required API keys and real ElevenLabs Voice IDs.

## 5. Run locally

```bash
uvicorn app.main:app   --host 127.0.0.1   --port 8000   --reload
```

Open:

```text
http://127.0.0.1:8000
```

Event dashboard:

```text
http://127.0.0.1:8000/logs
```

---

# Docker Deployment

The current prototype can run as a Dockerized application.

## Build

```bash
docker compose build
```

## Start

```bash
docker compose up -d
```

## Check status

```bash
docker compose ps
```

## Follow logs

```bash
docker compose logs -f
```

## Restart

```bash
docker compose restart
```

## Stop

```bash
docker compose down
```

The application remains available at:

```text
http://127.0.0.1:8000
```

The Compose configuration can use:

```yaml
restart: unless-stopped
```

to allow the demonstrator to restart automatically with Docker.

---

# Docker Data Persistence

Runtime data can be persisted through a host volume such as:

```text
./data
```

mounted into:

```text
/app/data
```

This prevents SQLite runtime data from being lost when the application container is recreated.

Runtime event logs are persisted through:

```text
./logs -> /app/logs
```

This preserves the event history across container rebuilds.

---

# API Endpoints

Main application endpoints include:

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/assets` | List monitored industrial assets |
| `GET` | `/api/state/{asset_id}` | Get current asset state |
| `POST` | `/api/inject` | Inject a simulation scenario |
| `POST` | `/api/chat` | Human-Machine natural-language interaction |
| `POST` | `/api/tts` | Generate neural speech |
| `POST` | `/api/transfer` | Start transfer-learning workflow |
| `GET` | `/api/logs` | Retrieve recent structured events |
| `GET` | `/api/logs/dates` | List available event-log dates |
| `GET` | `/logs` | Open the colour-coded HTML event dashboard |
| `WS` | `/ws` | Real-time machine-state stream |

---

# Testing Neural TTS

Example for European Portuguese:

```bash
curl -sS   -o /tmp/tts_pt.mp3   -w "\nHTTP STATUS: %{http_code}\n"   -X POST http://127.0.0.1:8000/api/tts   -H "Content-Type: application/json"   -d '{
    "text":"A máquina está a funcionar normalmente.",
    "language":"pt-PT",
    "style":"normal"
  }'
```

Expected response:

```text
HTTP STATUS: 200
```

Play the generated file on Linux:

```bash
xdg-open /tmp/tts_pt.mp3
```

---

# Demonstration Workflow

A suggested presentation sequence is:

```text
1. Select an industrial asset.
2. Inspect the realistic Digital Twin.
3. Inspect the identified physical subsystems.
4. Observe machine-specific sensors and connectivity.
5. Show Running / Idle / Stopped state.
6. Show load, runtime, last start/stop and recent events.
7. Observe reconstruction error and anomaly threshold.
8. Inject an abnormal operating condition.
9. Observe anomaly detection and XAI evidence.
10. Inspect the affected Digital Twin component.
11. Show degradation and RUL.
12. Inject Sensor fault and observe a random 1–3 sensor failure episode.
13. Trigger a critical condition.
14. Demonstrate the automatic critical voice alarm.
15. Show the controlled-shutdown countdown.
16. Ask the machine questions using natural language.
17. Demonstrate multilingual interaction.
18. Observe online adaptation.
19. Run transfer learning across assets.
20. Open /logs and show the recorded event history.
```

---

# Current Prototype Status

## Implemented

- ✅ four heterogeneous industrial assets;
- ✅ machine-specific physical subsystems;
- ✅ machine-specific sensor sets;
- ✅ realistic sensor visualizations;
- ✅ operational Running / Idle / Stopped states;
- ✅ load monitoring;
- ✅ runtime and start/stop tracking;
- ✅ recent operational events;
- ✅ sensor connectivity monitoring;
- ✅ randomized 1–3 sensor-fault injection;
- ✅ synchronization monitoring;
- ✅ local preprocessing;
- ✅ Edge AI logic;
- ✅ Autoencoder-style reconstruction monitoring;
- ✅ reconstruction error and threshold;
- ✅ anomaly detection;
- ✅ degradation monitoring;
- ✅ realistic component-level Digital Twin;
- ✅ XAI evidence;
- ✅ component health;
- ✅ Remaining Useful Life;
- ✅ Warning / Degraded / Critical states;
- ✅ persistent critical episodes;
- ✅ controlled-shutdown policy;
- ✅ automatic critical voice alarm;
- ✅ WebSocket real-time communication;
- ✅ Groq natural-language interface;
- ✅ ElevenLabs neural TTS;
- ✅ Web Speech fallback;
- ✅ multilingual interaction;
- ✅ European Portuguese (`pt-PT`);
- ✅ online-learning lifecycle;
- ✅ candidate-model validation;
- ✅ model versioning;
- ✅ transfer learning;
- ✅ negative-transfer detection;
- ✅ SQLite persistence;
- ✅ structured event logging;
- ✅ date/time-organized event history;
- ✅ colour-coded HEALTH / WARNING / DEGRADED / CRITICAL / ERROR logs;
- ✅ browser event-log dashboard;
- ✅ Docker deployment and persistent data/log volumes.

---

# Roadmap

The current prototype is intentionally kept integrated for the live demonstration.

Future research implementation will progressively separate the architecture into distributed services, potentially including:

```text
Industrial Sensors
       ↓
Local Gateway
       ↓
Edge AI Node
       ↓
Message Broker
       ↓
Cloud Model Services
       ↓
Digital Twin Service
       ↓
Human Operator
```

Potential technologies include:

- MQTT, NATS, or Kafka;
- independent Docker services;
- Kubernetes or k3s;
- PostgreSQL / TimescaleDB;
- model registry;
- Prometheus;
- Grafana;
- OpenTelemetry;
- distributed Edge-Cloud synchronization;
- offline Edge operation;
- fault-tolerance experiments.

---

# Security

Sensitive credentials must remain outside version control.

Recommended `.gitignore` entries:

```gitignore
.env
.venv/
__pycache__/
*.pyc
.pytest_cache/
data/*.db
*.sqlite
*.sqlite3

logs/
```

Only `.env.example` should be committed.

Never commit:

- Groq API keys;
- ElevenLabs API keys;
- authentication tokens;
- private credentials.

---

# Disclaimer

This repository contains a **research demonstrator**.

The current sensor measurements, degradation trajectories, reconstruction errors, anomaly thresholds, RUL estimates, maintenance recommendations, and shutdown rules are simulation/prototype outputs.

They must not be interpreted as certified industrial safety or maintenance rules.

Deployment in a real industrial environment requires:

- equipment-specific validation;
- OEM specifications;
- validated predictive models;
- operational risk assessment;
- maintenance procedures;
- cybersecurity controls;
- industrial safety requirements;
- appropriate engineering certification.

---

# Copyright

```text
© @Leonel Olimpio Silima — PhD Research Proposal — 2026
```

---

# Author and Professional Links

## Leonel Olímpio Silima

**PhD Researcher · MLOps / LLMOps Engineer · AI Systems Engineer**

Research interests include predictive maintenance, Digital Twins, Explainable AI, Cyber-Physical Systems, MLOps/LLMOps, and reliable AI systems for Industry 4.0 and Industry 5.0.

### Professional Profiles

- **Portfolio:** https://leo-silima.netlify.app/
- **LinkedIn:** https://www.linkedin.com/in/leonel-silima-4153b1104/
- **GitHub:** https://github.com/Silima1
- **ORCID:** https://orcid.org/0000-0003-0160-5979
- **INESC TEC:** https://www.inesctec.pt/pt/pessoas/leonel-olimpio-silima
- **Sessionize:** https://sessionize.com/leonel-silima
- **Email:** leonel.o.silima@inesctec.pt

---

## Repository

**PDM CPS Live Demo**

https://github.com/Silima1/pdm-cps-live-demo

---

## Acknowledgement

This prototype is developed as part of ongoing research on intelligent and explainable predictive-maintenance systems, with emphasis on human-centred decision support and distributed Industry 4.0 / Industry 5.0 environments.
