/**
 * Copyright (c) 2026 Leonel Olimpio Silima
 * PhD Research Proposal — Predictive Maintenance CPS Demonstrator
 * All rights reserved.
 */

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];

let selectedAsset = "M-01";
let latestState = null;
let websocket = null;
let focusedComponent = null;
let soundEnabled = false;
let voiceRepliesEnabled = false;
let operatorLanguage = navigator.language || "en-US";
let audioContext = null;
let currentSpeechAudio = null;
let currentSpeechUrl = null;

// Voice is tied to a persistent CRITICAL episode, not only to a transient
// alarm event returned in state.alarms.
let activeCriticalEpisodeId = null;

const knownAlarmIds = new Set();
const announcedCriticalAlarmIds = new Set();

const COLORS = {
    normal: "#45d38b",
    warning: "#ffc342",
    degraded: "#ff8a24",
    critical: "#ff4d5f",
};

const machineSvg = $("#machineSvg");
const twinMachineImage = $("#twinMachineImage");
const componentCards = $("#componentCards");
const sensorRows = $("#sensorRows");
const sensorNetwork = $("#sensorNetwork");
const sensorSummary = $("#sensorSummary");
const sensorMachineTitle = $("#sensorMachineTitle");
const operationalStatePanel = $("#operationalStatePanel");
const alarmList = $("#alarmList");
const alarmCount = $("#alarmCount");
const chatLog = $("#chatLog");
const chatForm = $("#chatForm");
const chatInput = $("#chatInput");
const chatMode = $("#chatMode");


// ============================================================
// ASSETS
// ============================================================

async function loadAssets() {
    const response = await fetch("/api/assets");
    const data = await response.json();

    $("#machineButtons").innerHTML = data.assets.map((asset) => `
        <button
            class="machine-button ${asset.id === selectedAsset ? "active" : ""}"
            data-asset="${asset.id}"
        >
            <b>${asset.id}</b>
            <small>${asset.short_name}</small>
        </button>
    `).join("");

    $("#transferSource").innerHTML = data.assets.map((asset) => `
        <option value="${asset.id}">
            ${asset.id} · ${asset.short_name}
        </option>
    `).join("");

    $("#transferTarget").innerHTML = data.assets.map((asset) => `
        <option value="${asset.id}">
            ${asset.id} · ${asset.short_name}
        </option>
    `).join("");

    $("#transferSource").value = "M-01";
    $("#transferTarget").value = "M-02";

    $("#machineButtons").addEventListener("click", async (event) => {
        const button = event.target.closest("[data-asset]");
        if (!button) {
            return;
        }

        selectedAsset = button.dataset.asset;
        focusedComponent = null;

        $$(".machine-button").forEach((item) => {
            item.classList.toggle(
                "active",
                item.dataset.asset === selectedAsset
            );
        });

        const stateResponse = await fetch(
            `/api/state/${selectedAsset}`
        );
        const state = await stateResponse.json();

        latestState = state;
        render(state);
    });
}


// ============================================================
// WEBSOCKET
// ============================================================

function connectWebSocket() {
    const protocol = location.protocol === "https:" ? "wss" : "ws";

    websocket = new WebSocket(
        `${protocol}://${location.host}/ws`
    );

    websocket.addEventListener("open", () => {
        websocket.send("frontend-ready");
    });

    websocket.addEventListener("message", (event) => {
        const message = JSON.parse(event.data);

        if (message.type !== "state") {
            return;
        }

        const state = message.assets[selectedAsset];

        if (!state) {
            return;
        }

        latestState = state;
        render(state);
    });

    websocket.addEventListener("close", () => {
        setTimeout(connectWebSocket, 1000);
    });
}


// ============================================================
// MASTER RENDER
// ============================================================

function render(state) {
    $("#machineTitle").textContent =
        `${state.equipment.name} · ${state.asset_id}`;

    $("#machineLocation").textContent =
        state.equipment.location;

    $("#sensorMachineTitle").textContent =
        `${state.asset_id} · ${state.equipment.name} sensors`;

    $("#machineState").textContent =
        state.digital_twin.state;

    $("#machineState").style.color =
        twinColour(state.digital_twin.state);

    $("#machineState").classList.toggle(
        "critical-machine-state",
        String(state.digital_twin.state || "").toLowerCase()
            === "critical"
    );

    $("#syncLabel").textContent =
        `SYNC ${state.digital_twin.sync_age_ms} ms`;

    $("#machineTimestamp").textContent =
        formatTimestamp(state.timestamp);

    renderPipeline(state);
    renderDigitalTwin(state);
    renderCinematicTwin(state);
    renderComponentCards(state);
    renderSensors(state);
    renderAlarms(state);
    renderReconstruction(state);
    renderLearning(state);
    renderTransfer(state);
}


function formatTimestamp(unixTimestamp) {
    const date = new Date(unixTimestamp * 1000);
    return date.toLocaleString();
}


// ============================================================
// PIPELINE
// ============================================================

function renderPipeline(state) {
    const learningActive =
        state.online_learning.phase !== "monitoring";

    const twinState = String(
        state.digital_twin.state || ""
    ).toLowerCase();

    const statuses = {
        sensors: "active",

        ingestion:
            state.local.ingestion === "DEGRADED"
                ? "warning"
                : "active",

        sync:
            state.local.synchronization === "DRIFT"
                ? "warning"
                : "active",

        preprocess: "active",

        edge: state.edge.status,

        learning:
            learningActive
                ? "warning"
                : "active",

        cloud:
            learningActive
                ? "warning"
                : "active",

        dt:
            twinState === "critical"
                ? "critical"
                : (
                    twinState === "degraded"
                    || twinState === "warning"
                    || twinState === "watch"
                        ? "warning"
                        : "active"
                ),

        human:
            state.critical_action
            && state.critical_action.required
                ? "warning"
                : "active",
    };

    $$(".process-node").forEach((node) => {
        const status = statuses[node.dataset.stage];

        node.classList.toggle(
            "active",
            Boolean(status)
        );

        node.classList.toggle(
            "warning",
            status === "warning"
        );

        node.classList.toggle(
            "critical",
            status === "critical"
        );
    });
}


// ============================================================
// DIGITAL TWIN
// ============================================================

function componentClass(state, componentId) {
    const component = state.components[componentId];

    if (!component) {
        return "normal";
    }

    return component.status;
}


function pumpTwin(state) {
    return `
    <g
        data-component="motor"
        class="component-shape ${componentClass(state, "motor")}"
    >
        <rect
            x="75"
            y="165"
            width="260"
            height="160"
            rx="28"
            class="machine-metal"
        />

        ${Array.from(
            {length: 9},
            (_, i) => `
                <line
                    x1="${100 + i * 24}"
                    y1="175"
                    x2="${100 + i * 24}"
                    y2="310"
                    class="cooling-fin"
                />
            `
        ).join("")}

        <circle
            cx="105"
            cy="245"
            r="55"
            class="end-cap"
        />

        <text
            x="205"
            y="345"
            text-anchor="middle"
            class="machine-part-label"
        >
            ELECTRIC MOTOR
        </text>
    </g>

    <rect
        x="330"
        y="232"
        width="210"
        height="25"
        rx="8"
        class="steel-shaft"
    />

    <g
        data-component="bearing"
        class="component-shape ${componentClass(state, "bearing")}"
    >
        <circle
            cx="390"
            cy="245"
            r="48"
            class="status-surface"
        />

        <circle
            cx="390"
            cy="245"
            r="24"
            class="bearing-inner"
        />

        <text
            x="390"
            y="315"
            text-anchor="middle"
            class="machine-part-label"
        >
            BEARING
        </text>
    </g>

    <g
        data-component="seal"
        class="component-shape ${componentClass(state, "seal")}"
    >
        <circle
            cx="475"
            cy="245"
            r="35"
            class="status-surface"
        />

        <circle
            cx="475"
            cy="245"
            r="18"
            class="bearing-inner"
        />

        <text
            x="475"
            y="300"
            text-anchor="middle"
            class="machine-part-label"
        >
            SEAL
        </text>
    </g>

    <g
        data-component="impeller"
        class="component-shape ${componentClass(state, "impeller")}"
    >
        <path
            d="
                M545 135
                C700 100 810 185 790 290
                C775 375 650 390 570 325
                C520 285 520 185 545 135 Z
            "
            class="pump-volute"
        />

        <g
            class="rotating-component"
            style="transform-origin: 655px 245px;"
        >
            <circle
                cx="655"
                cy="245"
                r="85"
                class="impeller-ring"
            />

            ${Array.from(
                {length: 6},
                (_, index) => {
                    const angle = index * 60;

                    return `
                    <path
                        d="
                            M655 245
                            C680 205 700 180 720 178
                            C708 212 690 235 655 245 Z
                        "
                        class="impeller-blade"
                        transform="
                            rotate(
                                ${angle}
                                655
                                245
                            )
                        "
                    />
                    `;
                }
            ).join("")}
        </g>

        <text
            x="665"
            y="410"
            text-anchor="middle"
            class="machine-part-label"
        >
            IMPELLER / PUMP BODY
        </text>
    </g>

    <g
        data-component="cooling"
        class="component-shape ${componentClass(state, "cooling")}"
    >
        <rect
            x="110"
            y="375"
            width="185"
            height="55"
            rx="12"
            class="status-surface"
        />

        <text
            x="202"
            y="408"
            text-anchor="middle"
            class="machine-part-label"
        >
            COOLING SYSTEM
        </text>
    </g>
    `;
}


function motorTwin(state) {
    return `
    <rect
        x="85"
        y="150"
        width="590"
        height="210"
        rx="55"
        class="outer-housing"
    />

    <g
        data-component="stator"
        class="component-shape ${componentClass(state, "stator")}"
    >
        <rect
            x="130"
            y="185"
            width="410"
            height="140"
            rx="38"
            class="status-surface"
        />

        ${Array.from(
            {length: 12},
            (_, index) => `
                <rect
                    x="${150 + index * 30}"
                    y="198"
                    width="14"
                    height="114"
                    rx="5"
                    class="stator-coil"
                />
            `
        ).join("")}

        <text
            x="330"
            y="385"
            text-anchor="middle"
            class="machine-part-label"
        >
            STATOR
        </text>
    </g>

    <g
        data-component="rotor"
        class="component-shape ${componentClass(state, "rotor")}"
    >
        <rect
            x="180"
            y="225"
            width="430"
            height="58"
            rx="28"
            class="rotor-shaft dynamic-rotor"
        />

        <text
            x="395"
            y="258"
            text-anchor="middle"
            class="machine-part-label"
        >
            ROTOR
        </text>
    </g>

    <g
        data-component="bearing"
        class="component-shape ${componentClass(state, "bearing")}"
    >
        <circle
            cx="620"
            cy="255"
            r="55"
            class="status-surface"
        />

        <circle
            cx="620"
            cy="255"
            r="25"
            class="bearing-inner"
        />

        <text
            x="620"
            y="335"
            text-anchor="middle"
            class="machine-part-label"
        >
            BEARING
        </text>
    </g>

    <g
        data-component="inverter"
        class="component-shape ${componentClass(state, "inverter")}"
    >
        <rect
            x="700"
            y="150"
            width="145"
            height="145"
            rx="14"
            class="status-surface"
        />

        <path
            d="
                M725 240
                Q750 180 775 240
                T825 240
            "
            class="electric-wave"
        />

        <text
            x="772"
            y="325"
            text-anchor="middle"
            class="machine-part-label"
        >
            INVERTER
        </text>
    </g>

    <g
        data-component="cooling"
        class="component-shape ${componentClass(state, "cooling")}"
    >
        <circle
            cx="105"
            cy="255"
            r="68"
            class="status-surface"
        />

        <g
            class="rotating-component"
            style="transform-origin: 105px 255px;"
        >
            ${Array.from(
                {length: 5},
                (_, i) => `
                    <ellipse
                        cx="105"
                        cy="215"
                        rx="13"
                        ry="36"
                        class="fan-blade"
                        transform="
                            rotate(
                                ${i * 72}
                                105
                                255
                            )
                        "
                    />
                `
            ).join("")}
        </g>

        <text
            x="105"
            y="350"
            text-anchor="middle"
            class="machine-part-label"
        >
            COOLING
        </text>
    </g>
    `;
}


function gearboxTwin(state) {
    return `
    <path
        d="
            M160 125
            H685
            Q735 125 735 175
            V330
            Q735 380 685 380
            H160
            Q110 380 110 330
            V175
            Q110 125 160 125
        "
        class="outer-housing"
    />

    <g
        data-component="input_shaft"
        class="component-shape ${componentClass(state, "input_shaft")}"
    >
        <rect
            x="45"
            y="235"
            width="195"
            height="30"
            rx="8"
            class="status-surface"
        />

        <text
            x="145"
            y="300"
            text-anchor="middle"
            class="machine-part-label"
        >
            INPUT SHAFT
        </text>
    </g>

    <g
        data-component="gears"
        class="component-shape ${componentClass(state, "gears")}"
    >
        <circle
            cx="350"
            cy="245"
            r="105"
            class="gear gear-spin-a"
        />

        <circle
            cx="515"
            cy="245"
            r="78"
            class="gear gear-spin-b"
        />

        <circle
            cx="350"
            cy="245"
            r="35"
            class="bearing-inner"
        />

        <circle
            cx="515"
            cy="245"
            r="28"
            class="bearing-inner"
        />

        <text
            x="430"
            y="410"
            text-anchor="middle"
            class="machine-part-label"
        >
            GEAR SET
        </text>
    </g>

    <g
        data-component="bearing"
        class="component-shape ${componentClass(state, "bearing")}"
    >
        <circle
            cx="625"
            cy="245"
            r="48"
            class="status-surface"
        />

        <circle
            cx="625"
            cy="245"
            r="20"
            class="bearing-inner"
        />
    </g>

    <g
        data-component="output_shaft"
        class="component-shape ${componentClass(state, "output_shaft")}"
    >
        <rect
            x="610"
            y="235"
            width="230"
            height="30"
            rx="8"
            class="status-surface"
        />

        <text
            x="735"
            y="300"
            text-anchor="middle"
            class="machine-part-label"
        >
            OUTPUT SHAFT
        </text>
    </g>

    <g
        data-component="lubrication"
        class="component-shape ${componentClass(state, "lubrication")}"
    >
        <rect
            x="275"
            y="420"
            width="300"
            height="55"
            rx="12"
            class="status-surface"
        />

        <text
            x="425"
            y="454"
            text-anchor="middle"
            class="machine-part-label"
        >
            LUBRICATION SYSTEM
        </text>
    </g>
    `;
}


function compressorTwin(state) {
    return `
    <g
        data-component="motor"
        class="component-shape ${componentClass(state, "motor")}"
    >
        <rect
            x="65"
            y="180"
            width="230"
            height="145"
            rx="32"
            class="status-surface"
        />

        ${Array.from(
            {length: 8},
            (_, index) => `
                <line
                    x1="${90 + index * 25}"
                    y1="190"
                    x2="${90 + index * 25}"
                    y2="315"
                    class="cooling-fin"
                />
            `
        ).join("")}

        <text
            x="180"
            y="355"
            text-anchor="middle"
            class="machine-part-label"
        >
            DRIVE MOTOR
        </text>
    </g>

    <rect
        x="295"
        y="238"
        width="100"
        height="26"
        class="steel-shaft"
    />

    <g
        data-component="bearing"
        class="component-shape ${componentClass(state, "bearing")}"
    >
        <circle
            cx="355"
            cy="251"
            r="48"
            class="status-surface"
        />

        <circle
            cx="355"
            cy="251"
            r="21"
            class="bearing-inner"
        />
    </g>

    <g
        data-component="compression_stage"
        class="component-shape ${componentClass(state, "compression_stage")}"
    >
        <rect
            x="410"
            y="125"
            width="260"
            height="250"
            rx="55"
            class="status-surface"
        />

        <circle
            cx="490"
            cy="250"
            r="65"
            class="compressor-stage compressor-stage-a"
        />

        <circle
            cx="590"
            cy="250"
            r="65"
            class="compressor-stage compressor-stage-b"
        />

        <text
            x="540"
            y="405"
            text-anchor="middle"
            class="machine-part-label"
        >
            COMPRESSION STAGE
        </text>
    </g>

    <g
        data-component="air_circuit"
        class="component-shape ${componentClass(state, "air_circuit")}"
    >
        <path
            d="
                M665 195
                H795
                V315
                H690
            "
            class="air-pipe"
        />

        <text
            x="755"
            y="350"
            text-anchor="middle"
            class="machine-part-label"
        >
            AIR CIRCUIT
        </text>
    </g>

    <g
        data-component="cooling"
        class="component-shape ${componentClass(state, "cooling")}"
    >
        <rect
            x="120"
            y="405"
            width="190"
            height="55"
            rx="12"
            class="status-surface"
        />

        <text
            x="215"
            y="439"
            text-anchor="middle"
            class="machine-part-label"
        >
            COOLING
        </text>
    </g>
    `;
}


const REALISTIC_TWIN_ASSETS = {
    "M-01": "/static/twins/pump.png",
    "M-02": "/static/twins/motor.png",
    "M-03": "/static/twins/gearbox.png",
    "M-04": "/static/twins/compressor.png",
};


const REALISTIC_TWIN_HOTSPOTS = {
    "M-01": {
        motor: [265, 370],
        bearing: [470, 382],
        seal: [592, 382],
        impeller: [790, 392],
        cooling: [260, 575],
    },

    "M-02": {
        stator: [430, 380],
        rotor: [570, 405],
        bearing: [675, 410],
        inverter: [505, 120],
        cooling: [835, 395],
    },

    "M-03": {
        input_shaft: [145, 445],
        gears: [555, 365],
        bearing: [350, 430],
        lubrication: [520, 620],
        output_shaft: [870, 430],
    },

    "M-04": {
        motor: [250, 315],
        bearing: [430, 335],
        compression_stage: [655, 315],
        cooling: [160, 575],
        air_circuit: [665, 585],
    },
};


function statusColour(
    state,
    componentId
) {
    const status =
        componentClass(
            state,
            componentId
        );

    if (status === "critical") {
        return "#ff4d5f";
    }

    if (status === "degraded") {
        return "#ff8a24";
    }

    if (status === "warning") {
        return "#ffc342";
    }

    return "#45d38b";
}


function realisticHotspot(
    state,
    componentId,
    x,
    y,
    radius = 13
) {
    const status =
        componentClass(
            state,
            componentId
        );

    const colour =
        statusColour(
            state,
            componentId
        );

    const focused =
        componentId
        === focusedComponent;

    return `
    <g
        data-component="${componentId}"
        class="
            real-component-hotspot
            ${status}
            ${focused ? "focused-component" : ""}
        "
        transform="translate(${x} ${y})"
        style="--hotspot-colour:${colour};"
    >
        <circle
            r="${radius + 15}"
            class="real-hotspot-wave"
        />

        <circle
            r="${radius + 6}"
            class="real-hotspot-ring"
        />

        <circle
            r="${radius}"
            class="real-hotspot-core"
        />

        <circle
            r="3.5"
            class="real-hotspot-center"
        />
    </g>
    `;
}


function pumpOperatingOverlay(
    state
) {
    return `
        <g class="real-shaft-energy">
            <path d="M310 390 C430 370 565 390 735 392"/>
        </g>

        <g
            class="real-spin impeller-real-spin"
            transform="translate(790 392)"
        >
            <circle r="73" class="motion-ring"/>
            <path d="M0 -64 C26 -52 45 -24 50 0"/>
            <path d="M64 0 C52 26 24 45 0 50"/>
            <path d="M0 64 C-26 52 -45 24 -50 0"/>
            <path d="M-64 0 C-52 -26 -24 -45 0 -50"/>
        </g>

        <g class="real-fluid-path">
            <path
                id="pumpOutletFlow"
                d="M780 392 C845 390 900 390 988 390"
            />
            <path
                id="pumpInletFlow"
                d="M785 330 C790 265 790 190 790 95"
            />

            <circle r="6">
                <animateMotion
                    dur="1.45s"
                    repeatCount="indefinite"
                    path="M780 392 C845 390 900 390 988 390"/>
            </circle>

            <circle r="4">
                <animateMotion
                    dur="1.45s"
                    begin=".48s"
                    repeatCount="indefinite"
                    path="M780 392 C845 390 900 390 988 390"/>
            </circle>

            <circle r="5">
                <animateMotion
                    dur="1.65s"
                    repeatCount="indefinite"
                    path="M785 330 C790 265 790 190 790 95"/>
            </circle>
        </g>

        <g class="bearing-vibration" transform="translate(470 382)">
            <circle r="33"/>
            <circle r="47"/>
        </g>
    `;
}


function motorOperatingOverlay(
    state
) {
    return `
        <g class="real-shaft-energy">
            <path d="M100 405 C310 405 535 405 760 405"/>
        </g>

        <g
            class="real-spin motor-rotor-spin"
            transform="translate(570 405)"
        >
            <circle r="106" class="motion-ring"/>
            <circle r="78" class="motion-ring secondary"/>
            <path d="M0 -92 L15 -65 M92 0 L65 15 M0 92 L-15 65 M-92 0 L-65 -15"/>
        </g>

        <g
            class="real-spin fan-real-spin"
            transform="translate(835 395)"
        >
            <circle r="72" class="motion-ring"/>
            <path d="M0 -60 C22 -55 40 -34 43 -10"/>
            <path d="M60 0 C55 22 34 40 10 43"/>
            <path d="M0 60 C-22 55 -40 34 -43 10"/>
            <path d="M-60 0 C-55 -22 -34 -40 -10 -43"/>
        </g>

        <g class="electrical-pulse-path">
            <path d="M490 125 C500 215 535 280 570 330"/>
            <circle r="5">
                <animateMotion
                    dur="1.25s"
                    repeatCount="indefinite"
                    path="M490 125 C500 215 535 280 570 330"/>
            </circle>
        </g>
    `;
}


function gearboxOperatingOverlay(
    state
) {
    return `
        <g class="real-shaft-energy">
            <path d="M60 445 C260 440 720 430 950 430"/>
        </g>

        <g
            class="real-spin gear-real-spin-a"
            transform="translate(545 350)"
        >
            <circle r="100" class="gear-motion-ring"/>
            ${Array.from(
                {length: 12},
                (_, index) => `
                    <line
                        x1="0"
                        y1="-91"
                        x2="0"
                        y2="-108"
                        transform="rotate(${index * 30})"/>
                `
            ).join("")}
        </g>

        <g
            class="real-spin reverse-spin gear-real-spin-b"
            transform="translate(650 470)"
        >
            <circle r="67" class="gear-motion-ring"/>
            ${Array.from(
                {length: 10},
                (_, index) => `
                    <line
                        x1="0"
                        y1="-60"
                        x2="0"
                        y2="-75"
                        transform="rotate(${index * 36})"/>
                `
            ).join("")}
        </g>

        <g class="lubrication-flow">
            <path d="M455 620 C485 555 525 510 560 470"/>
            <circle r="5">
                <animateMotion
                    dur="1.8s"
                    repeatCount="indefinite"
                    path="M455 620 C485 555 525 510 560 470"/>
            </circle>
        </g>
    `;
}


function compressorOperatingOverlay(
    state
) {
    return `
        <g
            class="real-spin compressor-pulley-spin"
            transform="translate(445 340)"
        >
            <circle r="70" class="motion-ring"/>
            <circle r="44" class="motion-ring secondary"/>
        </g>

        <g class="compressor-belt-motion">
            <path d="M390 310 C465 240 555 230 615 292"/>
            <path d="M390 365 C465 430 555 430 615 355"/>
        </g>

        <g class="piston-operation">
            <line x1="615" y1="345" x2="650" y2="250"/>
            <line x1="675" y1="350" x2="735" y2="260"/>
            <circle cx="650" cy="250" r="22"/>
            <circle cx="735" cy="260" r="22"/>
        </g>

        <g class="compressed-air-flow">
            <path d="M350 585 C470 550 590 590 835 575"/>
            <circle r="6">
                <animateMotion
                    dur="1.25s"
                    repeatCount="indefinite"
                    path="M350 585 C470 550 590 590 835 575"/>
            </circle>
            <circle r="4">
                <animateMotion
                    dur="1.25s"
                    begin=".42s"
                    repeatCount="indefinite"
                    path="M350 585 C470 550 590 590 835 575"/>
            </circle>
        </g>
    `;
}


function realisticOperatingOverlay(
    state
) {
    if (state.asset_id === "M-01") {
        return pumpOperatingOverlay(
            state
        );
    }

    if (state.asset_id === "M-02") {
        return motorOperatingOverlay(
            state
        );
    }

    if (state.asset_id === "M-03") {
        return gearboxOperatingOverlay(
            state
        );
    }

    return compressorOperatingOverlay(
        state
    );
}


function renderDigitalTwin(
    state
) {
    const imageSource =
        REALISTIC_TWIN_ASSETS[
            state.asset_id
        ];

    if (
        twinMachineImage
        && imageSource
    ) {
        if (
            !twinMachineImage.src.endsWith(
                imageSource
            )
        ) {
            twinMachineImage.src =
                imageSource;
        }

        twinMachineImage.alt =
            (
                `${state.equipment.name} `
                + `realistic Digital Twin`
            );

        twinMachineImage.dataset.state =
            String(
                state.digital_twin.state
                || "normal"
            )
            .toLowerCase();
    }

    const hotspots =
        REALISTIC_TWIN_HOTSPOTS[
            state.asset_id
        ] || {};

    const hotspotMarkup =
        Object.entries(
            hotspots
        )
        .map(
            (
                [
                    componentId,
                    [x, y],
                ]
            ) =>
                realisticHotspot(
                    state,
                    componentId,
                    x,
                    y
                )
        )
        .join("");

    machineSvg.innerHTML = `
        <defs>
            <filter
                id="realCyanGlow"
                x="-100%"
                y="-100%"
                width="300%"
                height="300%"
            >
                <feGaussianBlur
                    stdDeviation="5"
                    result="blur"/>
                <feMerge>
                    <feMergeNode in="blur"/>
                    <feMergeNode in="SourceGraphic"/>
                </feMerge>
            </filter>

            <filter
                id="realStatusGlow"
                x="-120%"
                y="-120%"
                width="340%"
                height="340%"
            >
                <feGaussianBlur
                    stdDeviation="7"
                    result="blur"/>
                <feMerge>
                    <feMergeNode in="blur"/>
                    <feMergeNode in="SourceGraphic"/>
                </feMerge>
            </filter>

            <linearGradient
                id="shaftEnergy"
                x1="0"
                y1="0"
                x2="1"
                y2="0"
            >
                <stop
                    offset="0%"
                    stop-color="#36cffa"
                    stop-opacity="0"/>
                <stop
                    offset="50%"
                    stop-color="#c7f7ff"
                    stop-opacity=".95"/>
                <stop
                    offset="100%"
                    stop-color="#36cffa"
                    stop-opacity="0"/>
            </linearGradient>
        </defs>

        <g class="real-machine-motion-layer">
            ${realisticOperatingOverlay(state)}
        </g>

        <g class="real-machine-hotspots">
            ${hotspotMarkup}
        </g>
    `;

    const speedSensor =
        getFirstOnlineSensorBySignal(
            state,
            "speed"
        );

    const rpm =
        speedSensor
            ? Math.max(
                200,
                Number(
                    speedSensor.value
                )
            )
            : 1200;

    const spinDuration =
        Math.max(
            0.65,
            Math.min(
                2.8,
                1600 / rpm
            )
        );

    machineSvg.style.setProperty(
        "--real-spin-duration",
        `${spinDuration.toFixed(2)}s`
    );

    machineSvg
        .querySelectorAll(
            "[data-component]"
        )
        .forEach(
            (element) => {
                const componentId =
                    element.dataset.component;

                element.addEventListener(
                    "click",
                    () => {
                        focusComponent(
                            componentId
                        );
                    }
                );
            }
        );
}


// ============================================================
// CINEMATIC / PHOTOREAL-STYLE DIGITAL TWIN EXPERIENCE
// ============================================================

const TWIN_CALLOUT_POSITIONS = {
    "M-01": {
        motor: {left: 3, top: 19},
        bearing: {left: 34, top: 8},
        seal: {left: 60, top: 12},
        impeller: {left: 66, top: 66},
        cooling: {left: 4, top: 69},
    },

    "M-02": {
        stator: {left: 4, top: 15},
        rotor: {left: 34, top: 67},
        bearing: {left: 62, top: 62},
        inverter: {left: 60, top: 8},
        cooling: {left: 76, top: 34},
    },

    "M-03": {
        input_shaft: {left: 2, top: 20},
        gears: {left: 30, top: 7},
        bearing: {left: 5, top: 63},
        lubrication: {left: 36, top: 71},
        output_shaft: {left: 72, top: 58},
    },

    "M-04": {
        motor: {left: 3, top: 16},
        bearing: {left: 31, top: 9},
        compression_stage: {left: 58, top: 9},
        cooling: {left: 4, top: 69},
        air_circuit: {left: 70, top: 65},
    },
};


function getFirstOnlineSensorBySignal(
    state,
    signal
) {
    return Object.values(
        state.sensors || {}
    ).find(
        (sensor) =>
            sensor.signal === signal
            && sensor.online
            && sensor.value !== null
    ) || null;
}


function limitingRulComponent(
    state
) {
    const components =
        Object.values(
            state.components || {}
        );

    if (!components.length) {
        return null;
    }

    return components.reduce(
        (lowest, current) => {
            if (!lowest) {
                return current;
            }

            return (
                Number(current.rul_hours)
                < Number(lowest.rul_hours)
            )
                ? current
                : lowest;
        },
        null
    );
}


function renderCinematicTwin(
    state
) {
    renderTwinCallouts(
        state
    );

    renderTwinKpis(
        state
    );

    renderTwinRuntimeStrip(
        state
    );

    renderTwinSparkline(
        state
    );
}


function renderTwinCallouts(
    state
) {
    const container =
        $("#twinCallouts");

    if (!container) {
        return;
    }

    const positions =
        TWIN_CALLOUT_POSITIONS[
            state.asset_id
        ] || {};

    container.innerHTML =
        Object.values(
            state.components
        )
        .map(
            (component) => {
                const position =
                    positions[
                        component.id
                    ] || {
                        left: 5,
                        top: 10,
                    };

                return `
                <button
                    type="button"
                    class="
                        twin-callout
                        ${component.status}
                    "
                    data-twin-callout="${component.id}"
                    style="
                        left:${position.left}%;
                        top:${position.top}%;
                    "
                >
                    <span class="callout-live-dot"></span>

                    <div class="callout-title">
                        ${component.name}
                    </div>

                    <div class="callout-data">
                        <span>
                            Health
                            <b>
                                ${component.health.toFixed(1)}%
                            </b>
                        </span>

                        <span>
                            RUL
                            <b>
                                ${component.rul_label}
                            </b>
                        </span>

                        <span>
                            Status
                            <b>
                                ${component.status.toUpperCase()}
                            </b>
                        </span>
                    </div>
                </button>
                `;
            }
        )
        .join("");

    $$("[data-twin-callout]").forEach(
        (element) => {
            element.addEventListener(
                "click",
                () => {
                    focusComponent(
                        element.dataset.twinCallout
                    );
                }
            );
        }
    );
}


function renderTwinKpis(
    state
) {
    const health =
        Number(
            state.digital_twin.health
            || 0
        );

    const stateName =
        String(
            state.digital_twin.state
            || "Unknown"
        );

    const healthGauge =
        $("#twinHealthGauge");

    if (healthGauge) {
        healthGauge.style.setProperty(
            "--health",
            `${Math.max(0, Math.min(100, health)) * 3.6}deg`
        );

        healthGauge.dataset.state =
            stateName.toLowerCase();
    }

    if ($("#twinHealthValue")) {
        $("#twinHealthValue").textContent =
            `${health.toFixed(0)}%`;
    }

    if ($("#twinHealthState")) {
        $("#twinHealthState").textContent =
            stateName;
    }

    const limiting =
        limitingRulComponent(
            state
        );

    if ($("#twinRul")) {
        $("#twinRul").textContent =
            limiting
                ? limiting.rul_label
                : "—";
    }

    if ($("#twinRulComponent")) {
        $("#twinRulComponent").textContent =
            limiting
                ? `Limiting: ${limiting.name}`
                : "Component —";
    }

    const reconstruction =
        state.edge.reconstruction
        || {};

    if ($("#twinAnomaly")) {
        $("#twinAnomaly").textContent =
            Number(
                state.edge.anomaly_score
                || 0
            )
            .toFixed(3);
    }

    if ($("#twinRecon")) {
        $("#twinRecon").textContent =
            Number(
                reconstruction.error
                || 0
            )
            .toFixed(4);
    }

    if ($("#twinThreshold")) {
        $("#twinThreshold").textContent =
            Number(
                reconstruction.threshold
                || 0
            )
            .toFixed(4);
    }

    if ($("#twinModel")) {
        $("#twinModel").textContent =
            state.edge.model_version
            || "—";
    }

    renderTwinOperatingParameters(
        state
    );
}


function renderTwinOperatingParameters(
    state
) {
    const container =
        $("#twinOperatingParams");

    if (!container) {
        return;
    }

    const requested =
        [
            "speed",
            "pressure",
            "temperature",
            "vibration",
            "current",
            "voltage",
        ];

    const rows =
        requested
        .map(
            (signal) =>
                getFirstOnlineSensorBySignal(
                    state,
                    signal
                )
        )
        .filter(Boolean)
        .slice(0, 6);

    container.innerHTML =
        rows.length
            ? rows.map(
                (sensor) => `
                <div class="operating-param-row">
                    <span class="param-icon">
                        ${sensor.signal === "vibration" ? "〰" :
                          sensor.signal === "temperature" ? "♨" :
                          sensor.signal === "pressure" ? "◉" :
                          sensor.signal === "speed" ? "⟳" :
                          sensor.signal === "current" ? "ϟ" :
                          "⌁"}
                    </span>

                    <span class="param-name">
                        ${sensor.name}
                    </span>

                    <strong>
                        ${sensor.value}
                        ${sensor.unit}
                    </strong>

                    <i class="param-live"></i>
                </div>
                `
            ).join("")
            : `
                <div class="waiting-result">
                    No live operating values.
                </div>
            `;
}


function renderTwinRuntimeStrip(
    state
) {
    const speed =
        getFirstOnlineSensorBySignal(
            state,
            "speed"
        );

    const pressure =
        getFirstOnlineSensorBySignal(
            state,
            "pressure"
        );

    if ($("#twinRuntimeMode")) {
        $("#twinRuntimeMode").textContent =
            state.digital_twin.operating_mode
            || "Industrial operation";
    }

    if ($("#twinRuntimeSpeed")) {
        $("#twinRuntimeSpeed").textContent =
            speed
                ? `${speed.value} ${speed.unit}`
                : "Speed —";
    }

    if ($("#twinRuntimePressure")) {
        $("#twinRuntimePressure").textContent =
            pressure
                ? `${pressure.value} ${pressure.unit}`
                : "Pressure —";
    }
}


function renderTwinSparkline(
    state
) {
    const svg =
        $("#twinSparkline");

    if (!svg) {
        return;
    }

    const history =
        (
            state.edge.reconstruction
            && state.edge.reconstruction.history
        )
            ? state.edge.reconstruction.history.slice(-45)
            : [];

    if (history.length < 2) {
        svg.innerHTML = "";
        return;
    }

    const width = 300;
    const height = 90;
    const left = 6;
    const right = 6;
    const top = 8;
    const bottom = 8;

    const maximum =
        Math.max(
            ...history.map(
                (item) =>
                    Math.max(
                        Number(item.error || 0),
                        Number(item.threshold || 0)
                    )
            ),
            0.05
        ) * 1.18;

    const x =
        (index) =>
            left
            + index
            / (history.length - 1)
            * (width - left - right);

    const y =
        (value) =>
            top
            + (
                1
                - Number(value) / maximum
            )
            * (height - top - bottom);

    const errorPoints =
        history.map(
            (item, index) =>
                `${x(index)},${y(item.error)}`
        ).join(" ");

    const thresholdPoints =
        history.map(
            (item, index) =>
                `${x(index)},${y(item.threshold)}`
        ).join(" ");

    const latest =
        history[
            history.length - 1
        ];

    svg.innerHTML = `
        <defs>
            <linearGradient id="sparkAreaGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="#36cffa" stop-opacity=".35"/>
                <stop offset="100%" stop-color="#36cffa" stop-opacity="0"/>
            </linearGradient>
        </defs>

        <polyline
            points="${thresholdPoints}"
            fill="none"
            stroke="#ffc342"
            stroke-width="2"
            stroke-dasharray="6 5"
        />

        <polyline
            points="${errorPoints}"
            fill="none"
            stroke="#36cffa"
            stroke-width="3"
            filter="drop-shadow(0 0 5px #36cffaaa)"
        />

        <circle
            cx="${x(history.length - 1)}"
            cy="${y(latest.error)}"
            r="4.5"
            fill="${
                latest.is_anomaly
                    ? "#ff4d5f"
                    : "#45d38b"
            }"
        />
    `;
}


// ============================================================
// COMPONENT CARDS
// ============================================================

function renderComponentCards(state) {
    componentCards.innerHTML =
        Object.values(state.components).map(
            (component) => `
            <div
                class="component-card ${component.status}"
                data-component-card="${component.id}"
            >
                <div class="component-card-header">
                    <b>${component.name}</b>
                    <strong>
                        ${component.status.toUpperCase()}
                    </strong>
                </div>

                <div class="component-health">
                    <span>Health</span>
                    <b>${component.health.toFixed(1)}%</b>
                </div>

                <div class="health-bar">
                    <i
                        style="
                            width:${component.health}%;
                            background:${COLORS[component.status]};
                        "
                    ></i>
                </div>

                <div class="component-health">
                    <span>Degradation</span>
                    <b>${component.degradation.toFixed(1)}%</b>
                </div>

                <div class="rul-value">
                    Estimated RUL
                    <strong>
                        ${component.rul_label}
                    </strong>
                </div>
            </div>
        `
        ).join("");

    $$("[data-component-card]").forEach(
        (element) => {
            element.addEventListener(
                "click",
                () => {
                    focusComponent(
                        element.dataset.componentCard
                    );
                }
            );
        }
    );
}


function focusComponent(componentId) {
    focusedComponent = componentId;

    if (!latestState) {
        return;
    }

    renderDigitalTwin(latestState);

    const component =
        latestState.components[
            componentId
        ];

    if (component) {
        highlightSensors(
            component.sensors
        );
    }
}


// ============================================================
// SENSORS — V6.9 REALISTIC INDUSTRIAL SENSOR INSTALLATION VIEW
// ============================================================

const SENSOR_SIGNAL_LABELS = {
    vibration: "Industrial vibration sensor",
    temperature: "Temperature probe",
    pressure: "Pressure transducer",
    current: "Current transducer",
    voltage: "Voltage transducer",
    speed: "RPM / proximity sensor",
    flow: "Flow meter",
    leakage: "Leakage / seal-condition sensor",
    power: "Power transducer",
    status: "Digital status sensor",
    indicator: "Condition indicator",
    torque: "Torque transducer",
    condition: "Oil / lubrication condition sensor",
    particle: "Wear-particle sensor",
};


const SENSOR_SIGNAL_SHORT = {
    vibration: "VIB",
    temperature: "TEMP",
    pressure: "PRESS",
    current: "CURR",
    voltage: "VOLT",
    speed: "RPM",
    flow: "FLOW",
    leakage: "LEAK",
    power: "PWR",
    status: "STATUS",
    indicator: "COND",
    torque: "TORQUE",
    condition: "OIL",
    particle: "WEAR",
};



const SENSOR_COMPONENT_OFFSETS = [
    [0, 0],
    [38, -27],
    [-38, -27],
    [38, 27],
    [-38, 27],
    [70, 0],
    [-70, 0],
];


function sensorStatusClass(
    sensor
) {
    if (!sensor.online) {
        return "offline";
    }

    if (
        Number(
            sensor.signal_quality
            || 0
        ) < 65
    ) {
        return "warning";
    }

    return "online";
}


function sensorValueText(
    sensor
) {
    if (!sensor.online) {
        return "No data";
    }

    if (
        sensor.display_value
        && sensor.display_value !== "No data"
    ) {
        return sensor.display_value;
    }

    return sensor.value === null
        ? "No data"
        : (
            `${sensor.value}`
            + (
                sensor.unit
                    ? ` ${sensor.unit}`
                    : ""
            )
        );
}


function sensorHardwareCore(
    signal
) {
    if (
        signal === "temperature"
    ) {
        return `
            <rect
                x="-8"
                y="-25"
                width="16"
                height="27"
                rx="5"
                class="sensor-metal-body"
            />
            <polygon
                points="-12,2 12,2 8,12 -8,12"
                class="sensor-metal-dark"
            />
            <rect
                x="-3"
                y="12"
                width="6"
                height="31"
                rx="3"
                class="sensor-probe"
            />
            <path
                d="M0 -25 C0 -40 10 -43 17 -48"
                class="sensor-cable-tail"
            />
        `;
    }

    if (
        signal === "pressure"
    ) {
        return `
            <rect
                x="-15"
                y="-27"
                width="30"
                height="31"
                rx="7"
                class="sensor-metal-body"
            />
            <rect
                x="-12"
                y="-35"
                width="24"
                height="10"
                rx="4"
                class="sensor-connector"
            />
            <polygon
                points="-13,4 13,4 9,15 -9,15"
                class="sensor-metal-dark"
            />
            <rect
                x="-5"
                y="15"
                width="10"
                height="21"
                rx="2"
                class="sensor-thread"
            />
            <path
                d="M-4 19 H4 M-4 24 H4 M-4 29 H4"
                class="sensor-thread-lines"
            />
        `;
    }

    if (
        signal === "vibration"
    ) {
        return `
            <rect
                x="-22"
                y="-19"
                width="44"
                height="38"
                rx="7"
                class="sensor-metal-body"
            />
            <circle
                cx="0"
                cy="0"
                r="11"
                class="sensor-vibration-core"
            />
            <circle
                cx="0"
                cy="0"
                r="3"
                class="sensor-device-led"
            />
            <rect
                x="-7"
                y="19"
                width="14"
                height="10"
                rx="2"
                class="sensor-thread"
            />
            <path
                d="M22 -7 C35 -7 37 -17 48 -17"
                class="sensor-cable-tail"
            />
        `;
    }

    if (
        signal === "current"
    ) {
        return `
            <path
                d="
                    M-22 7
                    A22 22 0 1 1 22 7
                    L13 7
                    A13 13 0 1 0 -13 7
                    Z
                "
                class="sensor-current-clamp"
            />
            <rect
                x="-17"
                y="7"
                width="34"
                height="22"
                rx="5"
                class="sensor-metal-body"
            />
            <circle
                cx="10"
                cy="17"
                r="3"
                class="sensor-device-led"
            />
            <path
                d="M17 20 C33 24 38 20 48 28"
                class="sensor-cable-tail"
            />
        `;
    }

    if (
        signal === "voltage"
        || signal === "power"
    ) {
        return `
            <rect
                x="-21"
                y="-26"
                width="42"
                height="52"
                rx="5"
                class="sensor-voltage-module"
            />
            <rect
                x="-14"
                y="-18"
                width="28"
                height="15"
                rx="2"
                class="sensor-voltage-display"
            />
            <circle
                cx="-8"
                cy="12"
                r="3"
                class="sensor-terminal"
            />
            <circle
                cx="8"
                cy="12"
                r="3"
                class="sensor-terminal"
            />
            <circle
                cx="14"
                cy="-18"
                r="2.5"
                class="sensor-device-led"
            />
        `;
    }

    if (
        signal === "speed"
    ) {
        return `
            <rect
                x="-10"
                y="-31"
                width="20"
                height="47"
                rx="9"
                class="sensor-metal-body"
            />
            <rect
                x="-7"
                y="16"
                width="14"
                height="19"
                rx="3"
                class="sensor-thread"
            />
            <circle
                cx="0"
                cy="-20"
                r="4"
                class="sensor-device-led"
            />
            <path
                d="M0 -31 C4 -43 13 -47 22 -51"
                class="sensor-cable-tail"
            />
        `;
    }

    if (
        signal === "flow"
    ) {
        return `
            <circle
                cx="0"
                cy="0"
                r="22"
                class="sensor-metal-body"
            />
            <circle
                cx="0"
                cy="0"
                r="12"
                class="sensor-vibration-core"
            />
            <path
                d="M-8 0 H8 M3 -5 L8 0 L3 5"
                class="sensor-flow-arrow"
            />
            <rect
                x="-30"
                y="-7"
                width="9"
                height="14"
                rx="2"
                class="sensor-thread"
            />
            <rect
                x="21"
                y="-7"
                width="9"
                height="14"
                rx="2"
                class="sensor-thread"
            />
        `;
    }

    if (
        signal === "leakage"
    ) {
        return `
            <rect
                x="-19"
                y="-22"
                width="38"
                height="39"
                rx="8"
                class="sensor-metal-body"
            />
            <path
                d="
                    M0 -12
                    C-8 0 -10 5 -10 10
                    A10 10 0 0 0 10 10
                    C10 5 8 0 0 -12
                    Z
                "
                class="sensor-leak-drop"
            />
            <circle
                cx="13"
                cy="-14"
                r="3"
                class="sensor-device-led"
            />
        `;
    }

    if (
        signal === "torque"
    ) {
        return `
            <circle
                cx="0"
                cy="0"
                r="23"
                class="sensor-metal-body"
            />
            <circle
                cx="0"
                cy="0"
                r="9"
                class="sensor-vibration-core"
            />
            <path
                d="
                    M-15 -8
                    A18 18 0 0 1 14 -10
                    M14 -10 L8 -13
                    M14 -10 L11 -4
                "
                class="sensor-flow-arrow"
            />
            <rect
                x="-5"
                y="23"
                width="10"
                height="15"
                rx="2"
                class="sensor-thread"
            />
        `;
    }

    if (
        signal === "condition"
        || signal === "indicator"
        || signal === "particle"
        || signal === "status"
    ) {
        return `
            <rect
                x="-22"
                y="-24"
                width="44"
                height="48"
                rx="7"
                class="sensor-condition-module"
            />
            <rect
                x="-15"
                y="-15"
                width="30"
                height="18"
                rx="3"
                class="sensor-voltage-display"
            />
            <path
                d="M-10 -5 L-3 -5 L2 -11 L8 2 L14 2"
                class="sensor-condition-wave"
            />
            <circle
                cx="13"
                cy="14"
                r="3"
                class="sensor-device-led"
            />
        `;
    }

    return `
        <rect
            x="-17"
            y="-23"
            width="34"
            height="46"
            rx="7"
            class="sensor-metal-body"
        />
        <circle
            cx="0"
            cy="0"
            r="6"
            class="sensor-device-led"
        />
    `;
}



function sensorThumbnailSvg(
    sensor
) {
    const status =
        sensorStatusClass(
            sensor
        );

    return `
    <svg
        class="sensor-device-thumbnail ${status}"
        viewBox="-58 -58 116 116"
        aria-hidden="true"
    >
        <defs>
            <linearGradient
                id="thumbMetal-${sensor.id || "x"}"
                x1="0"
                y1="0"
                x2="1"
                y2="1"
            >
                <stop
                    offset="0%"
                    stop-color="#e7f3f8"
                />
                <stop
                    offset="22%"
                    stop-color="#7595a3"
                />
                <stop
                    offset="48%"
                    stop-color="#263b46"
                />
                <stop
                    offset="72%"
                    stop-color="#a9c0ca"
                />
                <stop
                    offset="100%"
                    stop-color="#3e5865"
                />
            </linearGradient>
        </defs>

        <g class="sensor-mini-hardware">
            ${sensorHardwareCore(
            sensor.sensor_type
            || sensor.signal
        )}
        </g>
    </svg>
    `;
}


function sensorComponentAnchor(
    state,
    componentId
) {
    const machineAnchors =
        (
            typeof REALISTIC_TWIN_HOTSPOTS
            !== "undefined"
        )
            ? (
                REALISTIC_TWIN_HOTSPOTS[
                    state.asset_id
                ] || {}
            )
            : {};

    return (
        machineAnchors[
            componentId
        ]
        || [500, 360]
    );
}


function sensorDisplayPosition(
    state,
    sensor,
    sameComponentIndex
) {
    const [
        baseX,
        baseY,
    ] =
        sensorComponentAnchor(
            state,
            sensor.component
        );

    const [
        offsetX,
        offsetY,
    ] =
        SENSOR_COMPONENT_OFFSETS[
            sameComponentIndex
            % SENSOR_COMPONENT_OFFSETS.length
        ];

    return [
        Math.max(
            65,
            Math.min(
                935,
                baseX + offsetX
            )
        ),
        Math.max(
            80,
            Math.min(
                625,
                baseY + offsetY
            )
        ),
    ];
}


function operationalValue(
    label,
    value,
    tone = "normal"
) {
    return `
        <div
            class="
                operational-value-card
                ${tone}
            "
        >
            <span>
                ${label}
            </span>

            <strong>
                ${value ?? "—"}
            </strong>
        </div>
    `;
}


function operationalTone(
    value
) {
    const text =
        String(
            value
            || ""
        )
        .toLowerCase();

    if (
        text.includes("high")
        || text.includes("overload")
        || text.includes("abnormal")
        || text.includes("critical")
        || text.includes("low")
        && text.includes("lubrication")
    ) {
        return "critical";
    }

    if (
        text.includes("medium")
        || text.includes("elevated")
        || text.includes("warning")
        || text.includes("idle")
    ) {
        return "warning";
    }

    return "normal";
}


function renderOperationalState(
    state
) {
    if (
        !operationalStatePanel
    ) {
        return;
    }

    const op =
        state.operational
        || {};

    const lastStart =
        op.last_start
            ? formatTimestamp(
                op.last_start
            )
            : "—";

    const lastStop =
        op.last_stop
            ? formatTimestamp(
                op.last_stop
            )
            : "—";

    let machineSpecific =
        "";

    if (
        state.asset_id === "M-01"
    ) {
        machineSpecific = [
            operationalValue(
                "Pump efficiency",
                `${op.pump_efficiency_percent ?? "—"}%`
            ),
            operationalValue(
                "Cavitation risk",
                op.cavitation_risk,
                operationalTone(
                    op.cavitation_risk
                )
            ),
            operationalValue(
                "Process flow",
                `${op.process_flow_m3h ?? "—"} m³/h`
            ),
        ].join("");

    } else if (
        state.asset_id === "M-02"
    ) {
        machineSpecific = [
            operationalValue(
                "Overload state",
                op.overload_state,
                operationalTone(
                    op.overload_state
                )
            ),
            operationalValue(
                "Thermal condition",
                op.thermal_condition,
                operationalTone(
                    op.thermal_condition
                )
            ),
            operationalValue(
                "Active power",
                `${op.active_power_kw ?? "—"} kW`
            ),
            operationalValue(
                "Cooling fan",
                op.cooling_fan
            ),
        ].join("");

    } else if (
        state.asset_id === "M-03"
    ) {
        machineSpecific = [
            operationalValue(
                "Load transmission",
                op.load_transmission_state
            ),
            operationalValue(
                "Lubrication",
                op.lubrication_state,
                op.lubrication_state === "Low"
                    ? "critical"
                    : "normal"
            ),
            operationalValue(
                "Mechanical wear",
                op.mechanical_wear_level,
                operationalTone(
                    op.mechanical_wear_level
                )
            ),
            operationalValue(
                "Efficiency loss",
                `${op.efficiency_loss_percent ?? "—"}%`
            ),
            operationalValue(
                "Torque",
                `${op.torque_nm ?? "—"} N·m`
            ),
            operationalValue(
                "Shock behaviour",
                op.shock_state,
                operationalTone(
                    op.shock_state
                )
            ),
        ].join("");

    } else {
        machineSpecific = [
            operationalValue(
                "Air demand",
                op.air_demand_level
            ),
            operationalValue(
                "Pressure stability",
                op.pressure_stability,
                operationalTone(
                    op.pressure_stability
                )
            ),
            operationalValue(
                "Overheating risk",
                op.overheating_risk,
                operationalTone(
                    op.overheating_risk
                )
            ),
            operationalValue(
                "Air flow",
                `${op.air_flow_m3h ?? "—"} m³/h`
            ),
            operationalValue(
                "Stop classification",
                op.stop_classification
            ),
        ].join("");
    }

    const events =
        (
            op.events
            || []
        )
        .slice(
            0,
            4
        );

    operationalStatePanel.innerHTML = `
        <div class="operational-state-header">
            <div>
                <div class="section-title">
                    OPERATIONAL STATE & ASSET EVENTS
                </div>

                <h3>
                    ${state.asset_id}
                    ·
                    ${state.equipment.name}
                </h3>
            </div>

            <span
                class="
                    operational-live-state
                    ${
                        op.run_state === "Stopped"
                            ? "stopped"
                            : "running"
                    }
                "
            >
                <i></i>
                ${op.run_state || "—"}
            </span>
        </div>

        <div class="operational-state-grid">
            ${operationalValue(
                "Activity",
                op.activity_state
            )}

            ${operationalValue(
                "Movement",
                op.motion_state
            )}

            ${operationalValue(
                "Load",
                `${op.load_percent ?? "—"}%`
            )}

            ${operationalValue(
                "Runtime",
                `${op.runtime_hours ?? "—"} h`
            )}

            ${operationalValue(
                "Start / stop count",
                op.start_stop_count
            )}

            ${operationalValue(
                "Last start",
                lastStart
            )}

            ${operationalValue(
                "Last stop",
                lastStop
            )}

            ${operationalValue(
                "Current stop reason",
                op.stop_reason
            )}

            ${machineSpecific}
        </div>

        <div class="operational-events">
            <div class="operational-events-title">
                RECENT OPERATIONAL EVENTS
            </div>

            ${
                events.length
                    ? events.map(
                        (event) => `
                        <div class="operational-event">
                            <span class="
                                event-type
                                ${String(
                                    event.type
                                    || ""
                                ).toLowerCase()}
                            ">
                                ${event.type}
                            </span>

                            <b>
                                ${event.reason}
                            </b>

                            <small>
                                ${formatTimestamp(
                                    event.timestamp
                                )}
                            </small>
                        </div>
                        `
                    ).join("")
                    : `
                        <div class="operational-event empty">
                            No recent start/stop transition.
                        </div>
                    `
            }
        </div>
    `;
}


function renderSensors(
    state
) {
    renderOperationalState(
        state
    );

    const sensors =
        Object.entries(
            state.sensors
        );

    const online =
        sensors.filter(
            ([, sensor]) =>
                sensor.online
        ).length;

    sensorSummary.textContent =
        `${online}/${sensors.length} online`;

    sensorSummary.style.color =
        online === sensors.length
            ? COLORS.normal
            : COLORS.critical;

    sensorRows.innerHTML =
        sensors.map(
            (
                [
                    sensorId,
                    sensor,
                ]
            ) => {
                const value =
                    sensorValueText(
                        sensor
                    );

                const status =
                    sensorStatusClass(
                        sensor
                    );

                const sensorType =
                    sensor.sensor_type
                    || sensor.signal;

                const typeLabel =
                    SENSOR_SIGNAL_LABELS[
                        sensorType
                    ]
                    || "Industrial sensor";

                return `
                <button
                    type="button"
                    class="
                        sensor-row
                        realistic-sensor-row
                        ${status}
                    "
                    data-sensor-row="${sensorId}"
                >
                    <div class="sensor-device-cell">
                        ${sensorThumbnailSvg({
                            ...sensor,
                            id:
                                sensorId
                        })}

                        <div class="sensor-identity">
                            <b>
                                ${sensor.name}
                            </b>

                            <small>
                                ${sensorId}
                            </small>

                            <em>
                                ${typeLabel}
                            </em>
                        </div>
                    </div>

                    <span class="sensor-component-cell">
                        ${pretty(
                            sensor.component
                        )}
                    </span>

                    <span class="sensor-connectivity-cell">
                        <i
                            class="
                                sensor-dot
                                ${
                                    sensor.online
                                        ? "online"
                                        : "offline"
                                }
                            "
                        ></i>

                        ${
                            sensor.online
                                ? "Online"
                                : "Offline"
                        }
                    </span>

                    <span class="sensor-value-cell">
                        ${value}
                    </span>

                    <span class="sensor-latency-cell">
                        <small>Latency</small>
                        <b>
                            ${sensor.latency_ms} ms
                        </b>
                    </span>

                    <span class="sensor-quality-cell">
                        <small>Quality</small>

                        <div class="sensor-quality-track">
                            <i
                                style="
                                    width:
                                    ${Math.max(
                                        0,
                                        Math.min(
                                            100,
                                            Number(
                                                sensor.signal_quality
                                                || 0
                                            )
                                        )
                                    )}%;
                                "
                            ></i>
                        </div>

                        <b>
                            ${sensor.signal_quality}%
                        </b>
                    </span>
                </button>
                `;
            }
        )
        .join("");

    renderSensorNetwork(
        state,
        sensors
    );

    $$(
        "[data-sensor-row]"
    )
    .forEach(
        (row) => {
            row.addEventListener(
                "click",
                () => {
                    focusSingleSensor(
                        row.dataset.sensorRow
                    );
                }
            );
        }
    );
}


function renderSensorNetwork(
    state,
    sensors
) {
    const imageSource =
        (
            typeof REALISTIC_TWIN_ASSETS
            !== "undefined"
        )
            ? REALISTIC_TWIN_ASSETS[
                state.asset_id
            ]
            : "";

    const componentCounters =
        {};

    const gatewayX =
        500;

    const gatewayY =
        675;

    let cableMarkup =
        "";

    let sensorMarkup =
        "";

    sensors.forEach(
        (
            [
                sensorId,
                sensor,
            ],
            index
        ) => {
            const componentId =
                sensor.component
                || "unknown";

            const componentIndex =
                componentCounters[
                    componentId
                ] || 0;

            componentCounters[
                componentId
            ] =
                componentIndex + 1;

            const [
                x,
                y,
            ] =
                sensorDisplayPosition(
                    state,
                    sensor,
                    componentIndex
                );

            const status =
                sensorStatusClass(
                    sensor
                );

            const colour =
                !sensor.online
                    ? COLORS.critical
                    : (
                        status === "warning"
                            ? COLORS.warning
                            : COLORS.normal
                    );

            const value =
                sensorValueText(
                    sensor
                );

            const cableControlY =
                Math.max(
                    y + 55,
                    500
                );

            const path =
                (
                    `M ${x} ${y + 25} `
                    + `C ${x} ${cableControlY}, `
                    + `${gatewayX} ${cableControlY}, `
                    + `${gatewayX} ${gatewayY}`
                );

            cableMarkup += `
                <path
                    d="${path}"
                    class="
                        physical-sensor-cable
                        ${status}
                    "
                />

                ${
                    sensor.online
                        ? `
                        <circle
                            r="5"
                            class="sensor-data-packet"
                            style="
                                --packet-colour:
                                ${colour};
                            "
                        >
                            <animateMotion
                                dur="${(
                                    1.45
                                    + index * .07
                                ).toFixed(2)}s"
                                repeatCount="indefinite"
                                path="${path}"
                            />
                        </circle>
                        `
                        : ""
                }
            `;

            sensorMarkup += `
                <g
                    data-sensor-node="${sensorId}"
                    class="
                        physical-sensor-device
                        ${status}
                    "
                    transform="
                        translate(
                            ${x}
                            ${y}
                        )
                    "
                    style="
                        --sensor-colour:
                        ${colour};
                    "
                >
                    <title>
                        ${sensor.name}
                        · ${value}
                        · ${
                            sensor.online
                                ? "Online"
                                : "Offline"
                        }
                    </title>

                    <circle
                        r="43"
                        class="sensor-installation-halo"
                    />

                    <g class="sensor-hardware-body">
                        ${sensorHardwareCore(
                            sensor.sensor_type
                            || sensor.signal
                        )}
                    </g>

                    <circle
                        cx="30"
                        cy="-30"
                        r="6"
                        class="sensor-installation-led"
                    />

                    <g
                        class="sensor-installation-label"
                        transform="
                            translate(
                                0
                                54
                            )
                        "
                    >
                        <rect
                            x="-62"
                            y="-16"
                            width="124"
                            height="34"
                            rx="7"
                        />

                        <text
                            x="0"
                            y="-3"
                            text-anchor="middle"
                            class="sensor-installation-name"
                        >
                            ${
                                SENSOR_SIGNAL_SHORT[
                                    sensor.sensor_type
                                    || sensor.signal
                                ]
                                || String(
                                    sensor.sensor_type
                                    || sensor.signal
                                ).toUpperCase()
                            }
                        </text>

                        <text
                            x="0"
                            y="11"
                            text-anchor="middle"
                            class="sensor-installation-value"
                        >
                            ${value}
                        </text>
                    </g>
                </g>
            `;
        }
    );

    sensorNetwork.innerHTML = `
        <div class="real-sensor-installation-view">
            <div class="sensor-installation-heading">
                <span>
                    PHYSICAL SENSOR INSTALLATION
                </span>

                <b>
                    ${state.asset_id}
                </b>
            </div>

            ${
                imageSource
                    ? `
                    <img
                        class="sensor-machine-reference"
                        src="${imageSource}"
                        alt="
                            ${state.equipment.name}
                            sensor installation view
                        "
                        draggable="false"
                    >
                    `
                    : ""
            }

            <div class="sensor-installation-grid"></div>

            <svg
                class="sensor-installation-overlay"
                viewBox="0 0 1000 750"
                preserveAspectRatio="xMidYMid meet"
            >
                <defs>
                    <linearGradient
                        id="sensorMetal"
                        x1="0"
                        y1="0"
                        x2="1"
                        y2="1"
                    >
                        <stop
                            offset="0%"
                            stop-color="#eef8fb"
                        />

                        <stop
                            offset="18%"
                            stop-color="#a8bec8"
                        />

                        <stop
                            offset="45%"
                            stop-color="#263c49"
                        />

                        <stop
                            offset="70%"
                            stop-color="#819ca8"
                        />

                        <stop
                            offset="100%"
                            stop-color="#1d303b"
                        />
                    </linearGradient>

                    <linearGradient
                        id="sensorDarkMetal"
                        x1="0"
                        y1="0"
                        x2="0"
                        y2="1"
                    >
                        <stop
                            offset="0%"
                            stop-color="#59717e"
                        />
                        <stop
                            offset="100%"
                            stop-color="#192a34"
                        />
                    </linearGradient>

                    <filter
                        id="sensorDeviceShadow"
                        x="-120%"
                        y="-120%"
                        width="340%"
                        height="340%"
                    >
                        <feDropShadow
                            dx="0"
                            dy="7"
                            stdDeviation="6"
                            flood-color="#000000"
                            flood-opacity=".55"
                        />
                    </filter>

                    <filter
                        id="sensorSignalGlow"
                        x="-130%"
                        y="-130%"
                        width="360%"
                        height="360%"
                    >
                        <feGaussianBlur
                            stdDeviation="5"
                            result="blur"
                        />

                        <feMerge>
                            <feMergeNode
                                in="blur"
                            />

                            <feMergeNode
                                in="SourceGraphic"
                            />
                        </feMerge>
                    </filter>
                </defs>

                <g class="physical-sensor-cables">
                    ${cableMarkup}
                </g>

                <g
                    class="edge-gateway-real"
                    transform="
                        translate(
                            ${gatewayX}
                            ${gatewayY}
                        )
                    "
                >
                    <rect
                        x="-82"
                        y="-38"
                        width="164"
                        height="76"
                        rx="12"
                        class="edge-gateway-case"
                    />

                    <rect
                        x="-63"
                        y="-22"
                        width="126"
                        height="38"
                        rx="5"
                        class="edge-gateway-screen"
                    />

                    <text
                        x="0"
                        y="-3"
                        text-anchor="middle"
                        class="edge-gateway-real-title"
                    >
                        EDGE GATEWAY
                    </text>

                    <text
                        x="0"
                        y="11"
                        text-anchor="middle"
                        class="edge-gateway-real-asset"
                    >
                        ${state.asset_id}
                    </text>

                    <circle
                        cx="56"
                        cy="-27"
                        r="5"
                        class="edge-gateway-real-led"
                    />

                    <path
                        d="
                            M-45 -38
                            C-55 -57 -55 -70 -55 -84
                        "
                        class="edge-antenna"
                    />

                    <path
                        d="
                            M45 -38
                            C55 -57 55 -70 55 -84
                        "
                        class="edge-antenna"
                    />

                    <path
                        d="
                            M-16 -48
                            Q0 -64 16 -48
                            M-26 -56
                            Q0 -82 26 -56
                        "
                        class="edge-wireless-wave"
                    />
                </g>

                <g class="physical-sensor-devices">
                    ${sensorMarkup}
                </g>
            </svg>

            <div class="sensor-installation-footer">
                <span>
                    <i class="sensor-live-dot"></i>
                    ${onlineSensorCount(sensors)}
                    live channels
                </span>

                <span>
                    Sensor → Edge telemetry
                </span>

                <span>
                    Real-time simulated data
                </span>
            </div>
        </div>
    `;

    $$(
        "[data-sensor-node]"
    )
    .forEach(
        (node) => {
            node.addEventListener(
                "click",
                () => {
                    focusSingleSensor(
                        node.dataset.sensorNode
                    );
                }
            );
        }
    );
}


function onlineSensorCount(
    sensors
) {
    return sensors.filter(
        ([, sensor]) =>
            sensor.online
    ).length;
}


function focusSingleSensor(
    sensorId
) {
    $$(
        "[data-sensor-row]"
    )
    .forEach(
        (row) => {
            row.classList.toggle(
                "sensor-focused",
                row.dataset.sensorRow
                === sensorId
            );
        }
    );

    $$(
        "[data-sensor-node]"
    )
    .forEach(
        (node) => {
            node.classList.toggle(
                "sensor-focused-node",
                node.dataset.sensorNode
                === sensorId
            );
        }
    );

    const row =
        document.querySelector(
            `[data-sensor-row="${sensorId}"]`
        );

    if (row) {
        row.scrollIntoView({
            behavior: "smooth",
            block: "nearest",
        });
    }
}


function highlightSensors(
    sensorIds
) {
    $$(
        "[data-sensor-row]"
    )
    .forEach(
        (row) => {
            row.classList.toggle(
                "sensor-focused",
                sensorIds.includes(
                    row.dataset.sensorRow
                )
            );
        }
    );

    $$(
        "[data-sensor-node]"
    )
    .forEach(
        (node) => {
            node.classList.toggle(
                "sensor-focused-node",
                sensorIds.includes(
                    node.dataset.sensorNode
                )
            );
        }
    );
}


// ============================================================
// ALARMS + CRITICAL STOP COUNTDOWN
// ============================================================

function renderAlarms(state) {
    const active =
        state.active_alarms || [];

    alarmCount.textContent =
        active.length;

    let html =
        active.length
            ? active.map(
                (alarm) => `
                <div
                    class="alarm-item ${alarm.severity}"
                >
                    <div class="alarm-header">
                        <b>${alarm.title}</b>
                        <strong>
                            ${alarm.severity.toUpperCase()}
                        </strong>
                    </div>

                    <p>
                        ${alarm.recommendation}
                    </p>
                </div>
                `
            ).join("")
            : `
                <p class="muted">
                    No active alarm.
                </p>
            `;

    if (
        state.critical_action
        && state.critical_action.required
    ) {
        const critical =
            state.critical_action;

        const remainingSeconds =
            Math.max(
                0,
                critical.stop_by
                - Date.now() / 1000
            );

        const hours =
            Math.floor(
                remainingSeconds / 3600
            );

        const minutes =
            Math.floor(
                (
                    remainingSeconds
                    % 3600
                )
                / 60
            );

        const seconds =
            Math.floor(
                remainingSeconds
                % 60
            );

        const countdown =
            `${String(hours).padStart(2, "0")}:`
            + `${String(minutes).padStart(2, "0")}:`
            + `${String(seconds).padStart(2, "0")}`;

        const stopTime =
            new Date(
                critical.stop_by
                * 1000
            )
            .toLocaleTimeString(
                [],
                {
                    hour: "2-digit",
                    minute: "2-digit",
                }
            );

        html = `
            <div class="critical-stop-panel">
                <strong>
                    ⚠ CONTROLLED SHUTDOWN REQUIRED
                </strong>

                <span>
                    Limiting component:
                    <b>
                        ${critical.component_name}
                    </b>
                </span>

                <span>
                    Estimated limiting RUL:
                    <b>
                        ${critical.machine_limiting_rul_label}
                    </b>
                </span>

                <span>
                    Prototype stop-request window:
                    <b>
                        ${Number(
                            critical.stop_within_hours
                        ).toFixed(2)} h
                    </b>
                </span>

                <span>
                    Stop no later than:
                    <b>
                        ${stopTime}
                    </b>
                </span>

                <div class="critical-countdown-label">
                    REQUESTED STOP COUNTDOWN
                </div>

                <div class="critical-countdown">
                    ${countdown}
                </div>
            </div>
        ` + html;
    }

    alarmList.innerHTML =
        html;

    // Warning beeps still use newly-created alarm events.
    for (const alarm of state.alarms) {
        if (
            !alarm.id
            || knownAlarmIds.has(alarm.id)
        ) {
            continue;
        }

        knownAlarmIds.add(
            alarm.id
        );

        if (
            alarm.severity === "warning"
        ) {
            playWarningAlarm();
        }
    }

    // Critical voice is based on the persistent CRITICAL episode.
    // This fixes the case where active_alarms is critical but state.alarms
    // is empty because the event was already emitted on a previous frame.
    handleCriticalEpisodeVoice(
        state
    );
}


// ============================================================
// CRITICAL EPISODE VOICE TRIGGER
// ============================================================

function handleCriticalEpisodeVoice(
    state
) {
    const critical =
        state.critical_action;

    const machineIsCritical =
        String(
            state.digital_twin.state
            || ""
        )
        .toLowerCase()
        === "critical";

    if (
        !machineIsCritical
        || !critical
        || !critical.required
    ) {
        activeCriticalEpisodeId =
            null;

        return;
    }

    const episodeId =
        String(
            critical.episode_id
            || (
                `${state.asset_id}:`
                + `${critical.component_id}:`
                + `${critical.started_at || critical.stop_by}`
            )
        );

    if (
        activeCriticalEpisodeId
        === episodeId
    ) {
        return;
    }

    // Mark this episode before speaking so WebSocket frames cannot
    // trigger overlapping announcements.
    activeCriticalEpisodeId =
        episodeId;

    playCriticalAlarm();

    // Critical voice bypasses the normal Voice replies toggle.
    announceCriticalAlarm(
        state,
        null
    );
}


// ============================================================
// SOUND
// ============================================================

$("#soundButton").addEventListener(
    "click",
    () => {
        soundEnabled =
            !soundEnabled;

        if (
            soundEnabled
            && !audioContext
        ) {
            audioContext =
                new (
                    window.AudioContext
                    || window.webkitAudioContext
                )();
        }

        $("#soundButton").textContent =
            soundEnabled
                ? "🔊 Alerts ON"
                : "🔇 Enable alerts";
    }
);


function tone(
    frequency,
    duration,
    delay = 0
) {
    if (
        !soundEnabled
        || !audioContext
    ) {
        return;
    }

    const oscillator =
        audioContext.createOscillator();

    const gain =
        audioContext.createGain();

    oscillator.frequency.value =
        frequency;

    gain.gain.setValueAtTime(
        0.001,
        audioContext.currentTime + delay
    );

    gain.gain.exponentialRampToValueAtTime(
        0.18,
        audioContext.currentTime
        + delay
        + 0.02
    );

    gain.gain.exponentialRampToValueAtTime(
        0.001,
        audioContext.currentTime
        + delay
        + duration
    );

    oscillator
        .connect(gain)
        .connect(
            audioContext.destination
        );

    oscillator.start(
        audioContext.currentTime
        + delay
    );

    oscillator.stop(
        audioContext.currentTime
        + delay
        + duration
        + 0.05
    );
}


function playWarningAlarm() {
    tone(
        520,
        0.20
    );
}


function playCriticalAlarm() {
    tone(
        880,
        0.25,
        0
    );

    tone(
        660,
        0.25,
        0.30
    );

    tone(
        880,
        0.35,
        0.60
    );
}


// ============================================================
// AUTOMATIC CRITICAL VOICE ALARM
// ============================================================

function announceCriticalAlarm(
    state,
    alarm
) {
    const critical =
        state.critical_action;

    if (
        !critical
        || !critical.required
    ) {
        return;
    }

    const rul =
        critical
        .machine_limiting_rul_label
        || "unknown";

    const stopHours =
        Number(
            critical
            .stop_within_hours
            || 3
        );

    const stopTime =
        new Date(
            critical.stop_by
            * 1000
        )
        .toLocaleTimeString(
            [],
            {
                hour: "2-digit",
                minute: "2-digit",
            }
        );

    const component =
        critical
        .component_name
        || "machine component";

    const selectedLocale =
        selectedOperatorLocale();

    const effectiveLocale =
        selectedLocale === "auto"
            ? (
                operatorLanguage
                || navigator.language
                || "en-US"
            )
            : selectedLocale;

    const language =
        String(
            effectiveLocale
        )
        .toLowerCase();

    let message;

    if (
        language.startsWith("pt")
    ) {
        message =
            (
                `Alerta crítico na máquina `
                + `${state.asset_id}. `
                + `O componente ${component} `
                + `encontra-se em condição crítica. `
                + `A vida útil restante estimada `
                + `do componente limitante é ${rul}. `
                + `Deve ser solicitada uma paragem `
                + `controlada para inspeção e manutenção `
                + `dentro de ${stopHours.toFixed(1)} horas, `
                + `não depois das ${stopTime}.`
            );

    } else if (
        language.startsWith("es")
    ) {
        message =
            (
                `Alerta crítica en la máquina `
                + `${state.asset_id}. `
                + `El componente ${component} `
                + `está en condición crítica. `
                + `La vida útil restante estimada `
                + `es ${rul}. `
                + `Debe solicitarse una parada controlada `
                + `para inspección y mantenimiento `
                + `en un máximo de `
                + `${stopHours.toFixed(1)} horas, `
                + `antes de las ${stopTime}.`
            );

    } else if (
        language.startsWith("fr")
    ) {
        message =
            (
                `Alerte critique sur la machine `
                + `${state.asset_id}. `
                + `Le composant ${component} `
                + `est dans un état critique. `
                + `La durée de vie utile restante `
                + `estimée est de ${rul}. `
                + `Un arrêt contrôlé doit être demandé `
                + `dans un délai maximum de `
                + `${stopHours.toFixed(1)} heures, `
                + `avant ${stopTime}.`
            );

    } else if (
        language.startsWith("de")
    ) {
        message =
            (
                `Kritischer Alarm an Maschine `
                + `${state.asset_id}. `
                + `Die Komponente ${component} `
                + `befindet sich in einem kritischen Zustand. `
                + `Die geschätzte verbleibende Nutzungsdauer `
                + `beträgt ${rul}. `
                + `Ein kontrollierter Stillstand für Inspektion `
                + `und Wartung muss innerhalb von `
                + `${stopHours.toFixed(1)} Stunden erfolgen, `
                + `spätestens um ${stopTime}.`
            );

    } else if (
        language.startsWith("it")
    ) {
        message =
            (
                `Allarme critico sulla macchina `
                + `${state.asset_id}. `
                + `Il componente ${component} `
                + `è in condizioni critiche. `
                + `La vita utile residua stimata `
                + `è ${rul}. `
                + `È necessario richiedere un arresto controllato `
                + `per ispezione e manutenzione entro `
                + `${stopHours.toFixed(1)} ore, `
                + `non oltre le ${stopTime}.`
            );

    } else if (
        language.startsWith("ar")
    ) {
        message =
            (
                `تنبيه حرج للآلة ${state.asset_id}. `
                + `المكوّن ${component} في حالة حرجة. `
                + `العمر التشغيلي المتبقي المقدر هو ${rul}. `
                + `يجب طلب إيقاف منظم للفحص والصيانة خلال `
                + `${stopHours.toFixed(1)} ساعة، `
                + `وفي موعد أقصاه ${stopTime}.`
            );

    } else if (
        language.startsWith("ja")
    ) {
        message =
            (
                `機械 ${state.asset_id} に重大警報があります。`
                + `${component} は重大な状態です。`
                + `推定残存耐用時間は ${rul} です。`
                + `点検と保守のため、`
                + `${stopHours.toFixed(1)} 時間以内、`
                + `遅くとも ${stopTime} までに`
                + `計画停止を要求してください。`
            );

    } else if (
        language.startsWith("zh")
    ) {
        message =
            (
                `机器 ${state.asset_id} 出现严重警报。`
                + `部件 ${component} 当前处于严重状态。`
                + `预计剩余使用寿命为 ${rul}。`
                + `必须在 ${stopHours.toFixed(1)} 小时内`
                + `申请受控停机进行检查和维护，`
                + `最迟不得晚于 ${stopTime}。`
            );

    } else {
        message =
            (
                `Critical alert on machine `
                + `${state.asset_id}. `
                + `${component} is in critical condition. `
                + `The estimated limiting remaining `
                + `useful life is ${rul}. `
                + `A controlled shutdown for inspection `
                + `and maintenance must be requested `
                + `within ${stopHours.toFixed(1)} hours, `
                + `no later than ${stopTime}.`
            );
    }

    // Critical voice alerts bypass the normal Voice replies toggle.
    // ElevenLabs is attempted first; Web Speech is the automatic fallback.
    playNaturalSpeech(
        message,
        effectiveLocale,
        "critical"
    );
}


// ============================================================
// VOICE INPUT
// ============================================================

const SpeechRecognition =
    window.SpeechRecognition
    || window.webkitSpeechRecognition;

let recognition = null;

if (SpeechRecognition) {
    recognition =
        new SpeechRecognition();

    recognition.continuous =
        false;

    recognition.interimResults =
        false;

    recognition.onstart =
        () => {
            $("#microphoneButton")
                .classList.add(
                    "listening"
                );

            $("#microphoneButton")
                .textContent =
                    "🎙 Listening...";
        };

    recognition.onend =
        () => {
            $("#microphoneButton")
                .classList.remove(
                    "listening"
                );

            $("#microphoneButton")
                .textContent =
                    "🎤 Speak";
        };

    recognition.onspeechend =
        () => {
            recognition.stop();
        };

    recognition.onresult =
        async (event) => {
            const transcript =
                event
                .results[
                    event.results.length
                    - 1
                ][0]
                .transcript
                .trim();

            if (!transcript) {
                return;
            }

            chatInput.value =
                transcript;

            await sendMachineQuestion(
                transcript
            );

            chatInput.value =
                "";
        };

    recognition.onerror =
        (event) => {
            console.error(
                "Speech recognition error:",
                event.error
            );

            appendChat(
                "machine",
                (
                    "Voice input could not be captured. "
                    + "Please check microphone permission "
                    + `(${event.error}).`
                )
            );
        };

} else {
    $("#microphoneButton").disabled =
        true;

    $("#microphoneButton").textContent =
        "🎤 Not supported";
}


$("#microphoneButton").addEventListener(
    "click",
    () => {
        if (!recognition) {
            return;
        }

        const selectedLanguage =
            selectedOperatorLocale();

        recognition.lang =
            selectedLanguage === "auto"
                ? (
                    operatorLanguage
                    || navigator.language
                    || "en-US"
                )
                : selectedLanguage;

        recognition.start();
    }
);


// ============================================================
// OPERATOR LANGUAGE
// ============================================================

function selectedOperatorLocale() {
    const selector =
        $("#voiceLanguage");

    if (!selector) {
        return "auto";
    }

    return (
        selector.value
        || "auto"
    );
}


function syncOperatorLanguageFromSelector() {
    const selected =
        selectedOperatorLocale();

    operatorLanguage =
        selected === "auto"
            ? (
                navigator.language
                || "en-US"
            )
            : selected;
}


if (
    $("#voiceLanguage")
) {
    $("#voiceLanguage").addEventListener(
        "change",
        () => {
            syncOperatorLanguageFromSelector();
        }
    );
}


// ============================================================
// VOICE OUTPUT — ELEVENLABS FIRST, WEB SPEECH FALLBACK
// ============================================================

$("#voiceReplyButton").addEventListener(
    "click",
    () => {
        voiceRepliesEnabled =
            !voiceRepliesEnabled;

        $("#voiceReplyButton").textContent =
            voiceRepliesEnabled
                ? "🔊 Voice replies ON"
                : "🔊 Voice replies";
    }
);


function selectBrowserVoice(
    locale
) {
    if (
        !(
            "speechSynthesis"
            in window
        )
    ) {
        return null;
    }

    const voices =
        window
        .speechSynthesis
        .getVoices();

    if (!voices.length) {
        return null;
    }

    const normalized =
        String(
            locale
            || "en-US"
        )
        .toLowerCase();

    const primary =
        normalized
        .split("-")[0];

    return (
        voices.find(
            (voice) =>
                String(
                    voice.lang
                )
                .toLowerCase()
                === normalized
        )
        || voices.find(
            (voice) =>
                String(
                    voice.lang
                )
                .toLowerCase()
                .startsWith(
                    primary
                )
        )
        || null
    );
}


function webSpeechFallback(
    text,
    locale,
    style = "normal"
) {
    if (
        !(
            "speechSynthesis"
            in window
        )
    ) {
        return;
    }

    window
        .speechSynthesis
        .cancel();

    const utterance =
        new SpeechSynthesisUtterance(
            text
        );

    utterance.lang =
        locale
        || "en-US";

    const voice =
        selectBrowserVoice(
            utterance.lang
        );

    if (voice) {
        utterance.voice =
            voice;
    }

    utterance.rate =
        style === "critical"
            ? 0.90
            : 0.98;

    utterance.pitch =
        style === "critical"
            ? 0.96
            : 1.0;

    utterance.volume =
        1.0;

    window
        .speechSynthesis
        .speak(
            utterance
        );
}


function stopCurrentNeuralSpeech() {
    if (
        currentSpeechAudio
    ) {
        try {
            currentSpeechAudio.pause();
            currentSpeechAudio.currentTime = 0;
        } catch (error) {
            console.debug(
                "Audio stop ignored:",
                error
            );
        }
    }

    currentSpeechAudio =
        null;

    if (
        currentSpeechUrl
    ) {
        URL.revokeObjectURL(
            currentSpeechUrl
        );

        currentSpeechUrl =
            null;
    }
}


async function playNaturalSpeech(
    text,
    locale,
    style = "normal"
) {
    const effectiveLocale =
        (
            locale
            && locale !== "auto"
        )
            ? locale
            : (
                operatorLanguage
                || navigator.language
                || "en-US"
            );

    stopCurrentNeuralSpeech();

    try {
        const response =
            await fetch(
                "/api/tts",
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json",
                    },

                    body:
                        JSON.stringify(
                            {
                                text:
                                    text,

                                language:
                                    effectiveLocale,

                                style:
                                    style,
                            }
                        ),
                }
            );

        if (!response.ok) {
            throw new Error(
                (
                    "Neural TTS unavailable: "
                    + response.status
                )
            );
        }

        const audioBlob =
            await response.blob();

        currentSpeechUrl =
            URL.createObjectURL(
                audioBlob
            );

        currentSpeechAudio =
            new Audio(
                currentSpeechUrl
            );

        currentSpeechAudio.addEventListener(
            "ended",
            () => {
                stopCurrentNeuralSpeech();
            },
            {
                once: true,
            }
        );

        await currentSpeechAudio.play();

        return;

    } catch (error) {
        console.warn(
            "ElevenLabs unavailable; using Web Speech fallback.",
            error
        );

        stopCurrentNeuralSpeech();

        webSpeechFallback(
            text,
            effectiveLocale,
            style
        );
    }
}


function speakAnswer(
    text,
    language
) {
    if (
        !voiceRepliesEnabled
    ) {
        return;
    }

    const selected =
        selectedOperatorLocale();

    const effectiveLocale =
        selected === "auto"
            ? (
                language
                || operatorLanguage
                || navigator.language
                || "en-US"
            )
            : selected;

    playNaturalSpeech(
        text,
        effectiveLocale,
        "normal"
    );
}


// ============================================================
// CHAT
// ============================================================

async function sendMachineQuestion(
    question
) {
    question =
        String(
            question
            || ""
        )
        .trim();

    if (!question) {
        return;
    }

    appendChat(
        "human",
        question
    );

    const pending =
        appendChat(
            "machine",
            "Checking my current condition..."
        );

    try {
        const response =
            await fetch(
                "/api/chat",
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json",
                    },

                    body:
                        JSON.stringify(
                            {
                                asset_id:
                                    selectedAsset,

                                question:
                                    question,

                                language:
                                    selectedOperatorLocale(),
                            }
                        ),
                }
            );

        const data =
            await response.json();

        pending
            .querySelector("p")
            .textContent =
                data.answer;

        chatMode.textContent =
            data.mode;

        if (
            data.language
            && selectedOperatorLocale()
            === "auto"
        ) {
            operatorLanguage =
                data.language;
        }

        if (
            data.focus_component
        ) {
            focusComponent(
                data.focus_component
            );
        }

        if (
            data.focus_sensors
        ) {
            highlightSensors(
                data.focus_sensors
            );
        }

        focusPanel(
            data.panel
        );

        speakAnswer(
            data.answer,
            data.language
        );

    } catch (error) {
        console.error(error);

        pending
            .querySelector("p")
            .textContent =
                (
                    "I could not communicate "
                    + "with the machine backend."
                );
    }
}


chatForm.addEventListener(
    "submit",
    async (event) => {
        event.preventDefault();

        const question =
            chatInput.value.trim();

        chatInput.value =
            "";

        await sendMachineQuestion(
            question
        );
    }
);


$$("[data-question]").forEach(
    (button) => {
        button.addEventListener(
            "click",
            async () => {
                await sendMachineQuestion(
                    button.dataset.question
                );
            }
        );
    }
);


function appendChat(
    role,
    text
) {
    const div =
        document.createElement(
            "div"
        );

    div.className =
        (
            "message "
            + (
                role === "human"
                    ? "human-message"
                    : "machine-message"
            )
        );

    div.innerHTML =
        `
        <b>
            ${role.toUpperCase()}
        </b>

        <p></p>
        `;

    div
        .querySelector("p")
        .textContent =
            text;

    chatLog.appendChild(
        div
    );

    chatLog.scrollTop =
        chatLog.scrollHeight;

    return div;
}


// ============================================================
// RECONSTRUCTION MONITOR
// ============================================================

function renderReconstruction(state) {
    const reconstruction =
        state
        .edge
        .reconstruction;

    if (!reconstruction) {
        return;
    }

    $("#reconstructionError")
        .textContent =
            reconstruction.error.toFixed(4);

    $("#reconstructionThreshold")
        .textContent =
            reconstruction.threshold.toFixed(4);

    $("#reconstructionMargin")
        .textContent =
            reconstruction.margin.toFixed(4);

    $("#reconstructionRatio")
        .textContent =
            reconstruction.ratio.toFixed(2)
            + "×";

    const decision =
        $("#reconstructionDecision");

    decision.textContent =
        reconstruction.decision;

    decision.classList.toggle(
        "anomaly",
        reconstruction.is_anomaly
    );

    renderReconstructionChart(
        reconstruction.history
        || []
    );

    renderResiduals(
        reconstruction.residuals
        || {}
    );
}


function renderReconstructionChart(
    history
) {
    const svg =
        $("#reconstructionChart");

    if (
        !history
        || !history.length
    ) {
        svg.innerHTML = "";
        return;
    }

    const values =
        history.slice(-70);

    const width = 900;
    const height = 280;
    const left = 55;
    const right = 20;
    const top = 20;
    const bottom = 35;

    const plotWidth =
        width
        - left
        - right;

    const plotHeight =
        height
        - top
        - bottom;

    const maximum =
        Math.max(
            ...values.map(
                (item) =>
                    Math.max(
                        item.error,
                        item.threshold
                    )
            ),
            0.1
        )
        * 1.20;

    function x(index) {
        if (
            values.length === 1
        ) {
            return left;
        }

        return (
            left
            + (
                index
                / (
                    values.length
                    - 1
                )
            )
            * plotWidth
        );
    }

    function y(value) {
        return (
            top
            + plotHeight
            - (
                value
                / maximum
            )
            * plotHeight
        );
    }

    const errorPoints =
        values.map(
            (item, index) =>
                `${x(index)},${y(item.error)}`
        )
        .join(" ");

    const thresholdPoints =
        values.map(
            (item, index) =>
                `${x(index)},${y(item.threshold)}`
        )
        .join(" ");

    const latest =
        values[
            values.length - 1
        ];

    const latestColour =
        latest.is_anomaly
            ? COLORS.critical
            : COLORS.normal;

    let grid = "";

    for (
        let level = 0;
        level <= 4;
        level++
    ) {
        const value =
            maximum
            * level
            / 4;

        const py =
            y(value);

        grid += `
            <line
                x1="${left}"
                y1="${py}"
                x2="${width - right}"
                y2="${py}"
                class="chart-grid"
            />

            <text
                x="${left - 8}"
                y="${py + 4}"
                text-anchor="end"
                class="chart-axis-label"
            >
                ${value.toFixed(2)}
            </text>
        `;
    }

    svg.innerHTML = `
        ${grid}

        <line
            x1="${left}"
            y1="${top}"
            x2="${left}"
            y2="${height - bottom}"
            class="chart-axis"
        />

        <line
            x1="${left}"
            y1="${height - bottom}"
            x2="${width - right}"
            y2="${height - bottom}"
            class="chart-axis"
        />

        <polyline
            points="${thresholdPoints}"
            fill="none"
            stroke="#ffc342"
            stroke-width="3"
            stroke-dasharray="9 6"
        />

        <polyline
            points="${errorPoints}"
            fill="none"
            stroke="#36cffa"
            stroke-width="4"
        />

        <circle
            cx="${x(values.length - 1)}"
            cy="${y(latest.error)}"
            r="7"
            fill="${latestColour}"
            class="${
                latest.is_anomaly
                    ? "critical-chart-point"
                    : ""
            }"
        />

        <text
            x="${width - 190}"
            y="32"
            class="chart-current-value"
        >
            Error:
            ${latest.error.toFixed(4)}
        </text>

        <text
            x="${width - 190}"
            y="53"
            class="chart-current-value"
        >
            Threshold:
            ${latest.threshold.toFixed(4)}
        </text>
    `;
}


function renderResiduals(residuals) {
    const entries =
        Object.entries(residuals);

    if (!entries.length) {
        $("#reconstructionResiduals")
            .innerHTML =
                "No reconstruction data.";
        return;
    }

    const maximum =
        Math.max(
            ...entries.map(
                ([, value]) => value
            ),
            0.001
        );

    $("#reconstructionResiduals")
        .innerHTML =
            entries
            .sort(
                (a, b) => b[1] - a[1]
            )
            .map(
                ([signal, value]) => {
                    const percentage =
                        Math.min(
                            100,
                            value
                            / maximum
                            * 100
                        );

                    return `
                    <div class="residual-row">
                        <span>
                            ${pretty(signal)}
                        </span>

                        <div class="residual-track">
                            <i
                                style="
                                    width:
                                    ${percentage}%;
                                "
                            ></i>
                        </div>

                        <b>
                            ${value.toFixed(4)}
                        </b>
                    </div>
                    `;
                }
            )
            .join("");
}


// ============================================================
// ONLINE LEARNING
// ============================================================

function renderLearning(state) {
    const online =
        state.online_learning;

    $("#modelVersion")
        .textContent =
            `Model ${online.model_version}`;

    $("#onlinePhase")
        .textContent =
            online.phase.replaceAll(
                "_",
                " "
            );

    $("#onlineProgress")
        .style.width =
            `${online.progress}%`;

    $("#driftValue")
        .textContent =
            `drift ${online.drift_score}`;

    $("#validationMetrics")
        .textContent =
            online
            .validation_metrics
            .auc
                ? (
                    `AUC `
                    + `${online.validation_metrics.auc}`
                    + ` · F1 `
                    + `${online.validation_metrics.f1}`
                )
                : "Waiting";

    $("#deploymentState")
        .textContent =
            online.phase === "deployment"
                ? "Deploying"
                : "Monitoring";

    const mapping = {
        monitoring: "data",
        drift_detected: "data",
        candidate_update: "candidate",
        validation: "validation",
        deployment: "deployment",
    };

    $$("[data-learn]").forEach(
        (node) => {
            node.classList.toggle(
                "active",
                node.dataset.learn
                    === mapping[
                        online.phase
                    ]
            );
        }
    );

    renderOnlineResult(
        online
    );
}


function metricComparison(
    label,
    before,
    after,
    decimals = 3,
    suffix = ""
) {
    return `
    <div class="comparison-row">
        <span>
            ${label}
        </span>

        <b>
            ${Number(before).toFixed(decimals)}
            ${suffix}
        </b>

        <span class="metric-arrow">
            →
        </span>

        <strong>
            ${Number(after).toFixed(decimals)}
            ${suffix}
        </strong>
    </div>
    `;
}


function renderOnlineResult(online) {
    const result =
        online.last_result;

    if (
        !result
        || !result.before
        || !result.after
    ) {
        $("#onlineResult")
            .innerHTML =
                `
                <div class="waiting-result">
                    Waiting for a completed
                    online adaptation cycle.
                </div>
                `;
        return;
    }

    const before =
        result.before;

    const after =
        result.after;

    $("#onlineResult")
        .innerHTML = `
        <div class="model-comparison">
            <div>
                <span>
                    Previous model
                </span>

                <strong>
                    ${before.model_version}
                </strong>
            </div>

            <div class="comparison-arrow">
                →
            </div>

            <div>
                <span>
                    Candidate
                </span>

                <strong>
                    ${after.model_version}
                </strong>
            </div>
        </div>

        ${metricComparison(
            "AUC",
            before.auc,
            after.auc,
            3
        )}

        ${metricComparison(
            "F1",
            before.f1,
            after.f1,
            3
        )}

        ${metricComparison(
            "False alarm rate",
            before.false_alarm_rate,
            after.false_alarm_rate,
            3
        )}

        ${metricComparison(
            "Reconstruction error",
            before.reconstruction_error,
            after.reconstruction_error,
            4
        )}

        ${metricComparison(
            "Threshold",
            before.threshold,
            after.threshold,
            4
        )}

        ${metricComparison(
            "Detection delay",
            before.detection_delay_s,
            after.detection_delay_s,
            1,
            " s"
        )}

        <div
            class="
                model-decision
                ${
                    result.accepted
                        ? "accepted"
                        : "rejected"
                }
            "
        >
            ${
                result.accepted
                    ? "✓ VALIDATED · DEPLOYED TO EDGE"
                    : "✕ REJECTED · PREVIOUS MODEL RETAINED"
            }
        </div>
    `;
}


// ============================================================
// TRANSFER LEARNING
// ============================================================

function renderTransfer(state) {
    const transfer =
        state.transfer_learning;

    const ids = [
        "M-01",
        "M-02",
        "M-03",
        "M-04",
    ];

    $("#transferAssets")
        .innerHTML =
            ids.map(
                (assetId) => `
                <div
                    class="
                        transfer-asset
                        ${
                            transfer.source === assetId
                                ? "source"
                                : ""
                        }
                        ${
                            transfer.target === assetId
                                ? "target"
                                : ""
                        }
                    "
                >
                    <b>
                        ${assetId}
                    </b>

                    <small>
                        ${
                            transfer.source === assetId
                                ? "SOURCE"
                                : (
                                    transfer.target === assetId
                                        ? "TARGET"
                                        : "available"
                                )
                        }
                    </small>
                </div>
                `
            )
            .join("");

    $("#transferProgress")
        .style.width =
            `${transfer.progress || 0}%`;

    $("#transferStatus")
        .textContent =
            transfer.phase === "idle"
                ? "Idle"
                : (
                    transfer.phase.replaceAll(
                        "_",
                        " "
                    )
                    + " · "
                    + transfer.progress
                    + "%"
                );

    renderTransferResult(
        transfer
    );
}


function renderTransferResult(transfer) {
    const metrics =
        transfer.metrics || {};

    if (!metrics.auc_after) {
        $("#transferResult")
            .innerHTML =
                `
                <div class="waiting-result">
                    Run a transfer-learning
                    experiment to see the
                    validation results.
                </div>
                `;
        return;
    }

    $("#transferResult")
        .innerHTML = `
        <div class="transfer-result-head">
            <strong>
                ${transfer.source}
            </strong>

            <span>
                →
            </span>

            <strong>
                ${transfer.target}
            </strong>
        </div>

        ${metricComparison(
            "AUC",
            metrics.auc_before,
            metrics.auc_after,
            3
        )}

        ${metricComparison(
            "F1",
            metrics.f1_before,
            metrics.f1_after,
            3
        )}

        ${metricComparison(
            "False alarm rate",
            metrics.false_alarm_rate_before,
            metrics.false_alarm_rate_after,
            3
        )}

        ${metricComparison(
            "Reconstruction error",
            metrics.reconstruction_error_before,
            metrics.reconstruction_error_after,
            4
        )}

        ${metricComparison(
            "Threshold",
            metrics.threshold_before,
            metrics.threshold_after,
            4
        )}

        <div class="transfer-gain">
            Performance gain

            <strong>
                ${
                    metrics.auc_gain_pp > 0
                        ? "+"
                        : ""
                }
                ${metrics.auc_gain_pp}
                pp AUC
            </strong>
        </div>

        <div class="negative-transfer">
            Negative transfer

            <strong>
                ${
                    metrics.negative_transfer
                        ? "YES ⚠"
                        : "NO ✓"
                }
            </strong>
        </div>

        <div
            class="
                model-decision
                ${
                    metrics.decision === "ACCEPTED"
                        ? "accepted"
                        : "rejected"
                }
            "
        >
            ${metrics.decision}
        </div>
    `;
}


$("#transferButton").addEventListener(
    "click",
    async () => {
        const source =
            $("#transferSource").value;

        const target =
            $("#transferTarget").value;

        const response =
            await fetch(
                "/api/transfer",
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json",
                    },

                    body:
                        JSON.stringify(
                            {
                                source_asset:
                                    source,

                                target_asset:
                                    target,
                            }
                        ),
                }
            );

        const data =
            await response.json();

        if (!response.ok) {
            console.log(
                data.detail
                || "Transfer failed."
            );
        }
    }
);


// ============================================================
// SCENARIOS
// ============================================================

$$("[data-scenario]").forEach(
    (button) => {
        button.addEventListener(
            "click",
            async () => {
                await fetch(
                    "/api/inject",
                    {
                        method: "POST",

                        headers: {
                            "Content-Type":
                                "application/json",
                        },

                        body:
                            JSON.stringify(
                                {
                                    asset_id:
                                        selectedAsset,

                                    scenario:
                                        button.dataset.scenario,
                                }
                            ),
                    }
                );
            }
        );
    }
);


// ============================================================
// PANEL FOCUS
// ============================================================

function focusPanel(panel) {
    const mapping = {
        digital_twin:
            "#digitalTwinPanel",

        sensors:
            "#sensorPanel",

        alarms:
            "#alarmPanel",

        learning:
            "#learningPanel",

        general:
            "#chatPanel",
    };

    const element =
        $(
            mapping[panel]
            || "#chatPanel"
        );

    if (!element) {
        return;
    }

    element.scrollIntoView({
        behavior: "smooth",
        block: "center",
    });

    element.classList.add(
        "panel-focused"
    );

    setTimeout(
        () => {
            element.classList.remove(
                "panel-focused"
            );
        },
        1500
    );
}


// ============================================================
// HELPERS
// ============================================================

function twinColour(state) {
    state =
        String(
            state || ""
        )
        .toLowerCase();

    if (
        state === "critical"
    ) {
        return COLORS.critical;
    }

    if (
        state === "degraded"
    ) {
        return COLORS.degraded;
    }

    if (
        state === "warning"
        || state === "watch"
    ) {
        return COLORS.warning;
    }

    return COLORS.normal;
}


function pretty(value) {
    if (!value) {
        return "—";
    }

    return value
        .replaceAll(
            "_",
            " "
        )
        .replace(
            /\b\w/g,
            (letter) =>
                letter.toUpperCase()
        );
}


// ============================================================
// START
// ============================================================

syncOperatorLanguageFromSelector();

loadAssets()
    .then(
        connectWebSocket
    );
