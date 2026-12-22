const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const test = require("node:test");
const { runInNewContext } = require("node:vm");

const source = readFileSync(join(__dirname, "../studkit/view_camera.js"), "utf8");
const makeCamera = runInNewContext(`${source}\nmakeCamera`, { Float32Array });
const bounds = [[-6, -2, 1], [10, 4, 8]];
const center = [2, 1, 4.5];

function setup(sceneBounds = bounds) {
    let redraws = 0;
    const listeners = new Map();
    const canvas = {
        tabIndex: -1,
        clientHeight: 300,
        style: {},
        hasAttribute: () => false,
        getBoundingClientRect: () => ({ width: 600, height: 300 }),
        focus: () => {},
        setPointerCapture: () => {},
        addEventListener: (type, listener) => listeners.set(type, listener),
    };
    const camera = makeCamera(canvas, sceneBounds, () => redraws++);
    function emit(type, properties = {}) {
        let prevented = false;
        listeners.get(type)({
            pointerId: 1,
            pointerType: "mouse",
            button: 0,
            clientX: 0,
            clientY: 0,
            ...properties,
            preventDefault: () => { prevented = true; },
        });
        return prevented;
    }
    return { camera, emit, redraws: () => redraws };
}

function project(matrix, [x, y, z]) {
    return [0, 1, 2].map(row =>
        matrix[row] * x + matrix[row + 4] * y + matrix[row + 8] * z + matrix[row + 12],
    );
}

test("the orthographic presets fit every corner in tall and wide viewports", () => {
    const { camera, redraws } = setup();
    assert.equal(redraws(), 0);
    for (const name of ["iso", "front", "top", "side", "back"]) {
        camera.preset(name);
        for (const aspect of [0.2, 1, 5]) {
            const matrix = camera.matrix(aspect);
            assert(matrix instanceof Float32Array);
            assert.equal(matrix.length, 16);
            assert(project(matrix, center).every(value => Math.abs(value) < 1e-6));
            for (const x of [-6, 10]) {
                for (const y of [-2, 4]) {
                    for (const z of [1, 8]) {
                        assert(project(matrix, [x, y, z]).every(value => Math.abs(value) < 1));
                    }
                }
            }
        }
    }
    assert.equal(redraws(), 5);
    camera.preset("does not exist");
    assert.equal(redraws(), 5);
});

test("presets hold consistent orientation and depth in a Y-up scene", () => {
    const { camera } = setup();
    const iso = camera.matrix(1);
    assert(iso[2] < 0 && iso[6] < 0 && iso[10] < 0);
    assert(Math.abs(iso[2] / iso[10] - 0.55) < 1e-6);
    assert(Math.abs(iso[6] / iso[10] - 0.45) < 1e-6);
    camera.preset("front");
    const front = camera.matrix(1);
    assert(front[0] > 0 && front[5] > 0 && front[10] < 0);
    camera.preset("top");
    const top = camera.matrix(1);
    assert(top[0] > 0 && top[9] < 0 && top[6] < 0);
    camera.preset("side");
    const side = camera.matrix(1);
    assert(side[8] < 0 && side[5] > 0 && side[2] < 0);
    camera.preset("back");
    const back = camera.matrix(1);
    assert(back[0] < 0 && back[5] > 0 && back[10] > 0);
    assert(setup([[0, 0, 0], [0, 0, 0]]).camera.matrix(1).every(Number.isFinite));
});

test("pointer orbit, shift and right-button pan, and keyboard reset", () => {
    const { camera, emit, redraws } = setup();
    const initial = camera.state();
    const matrix = camera.matrix(2);
    emit("pointerdown");
    emit("pointermove", { clientX: 20, clientY: 10 });
    assert(camera.state().yaw < initial.yaw);
    assert(camera.state().pitch > initial.pitch);
    assert.equal(redraws(), 1);
    const rotated = camera.state();
    const matrixAfterOrbit = camera.matrix(2);
    emit("pointermove", { clientX: 40, clientY: 20, shiftKey: true });
    assert.deepEqual(camera.state(), rotated);
    assert.notDeepEqual(camera.matrix(2), matrixAfterOrbit);
    emit("pointerup");
    const matrixAfterShiftPan = camera.matrix(2);
    emit("pointerdown", { button: 2 });
    emit("pointermove", { clientX: 20, clientY: 10 });
    assert.deepEqual(camera.state(), rotated);
    assert.notDeepEqual(camera.matrix(2), matrixAfterShiftPan);
    emit("pointercancel");
    emit("pointermove", { clientX: 50, clientY: 20 });
    assert.equal(redraws(), 3);
    assert(emit("keydown", { key: "ArrowUp" }));
    assert(camera.state().pitch > rotated.pitch);
    assert(emit("keydown", { key: "+" }));
    assert(camera.state().zoom > 1);
    assert(emit("keydown", { key: "-" }));
    assert.equal(camera.state().zoom, 1);
    assert(emit("keydown", { key: "Home" }));
    assert.deepEqual(camera.state(), initial);
    assert.deepEqual(camera.matrix(2), matrix);
});

test("wheel and pinch zoom and keep supported scale finite", () => {
    const { camera, emit } = setup();
    assert(emit("wheel", { deltaY: -120, deltaMode: 0 }));
    assert(camera.state().zoom > 1);
    emit("wheel", { deltaY: 1e6, deltaMode: 1 });
    assert.equal(camera.state().zoom, 0.15);
    camera.preset("front");
    emit("pointerdown", { pointerType: "touch", clientX: 100 });
    emit("pointerdown", { pointerType: "touch", clientX: 200, pointerId: 2 });
    emit("pointermove", { pointerType: "touch", clientX: 250, pointerId: 2 });
    assert.equal(camera.state().zoom, 1.5);
    assert.equal(camera.state().yaw, 0);
    emit("lostpointercapture", { pointerId: 2 });
    emit("pointermove", { pointerType: "touch", clientX: 260, pointerId: 2 });
    assert.equal(camera.state().zoom, 1.5);
});
