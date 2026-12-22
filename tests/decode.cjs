const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const path = require("node:path");
const { test } = require("node:test");
const { inflateSync } = require("node:zlib");
const { decodeStudKit } = require("../studkit/view_decode.js");

function fixture(kind) {
    const result = spawnSync(process.env.PYTHON || "python", ["-c", `
import sys
from studkit.glb import glb_bytes
from studkit.native import palette_png

points = [(1, 2, 3), (4, 2, 3), (1, 6, 3), (-50, -50, -50)]
stone = (points, [(0, 1, 2, 0, (0, 0, 1))])
glow = (points, [(2, 1, 0, 15, (0, 0, -1))])
layers = {"both": [stone, glow], "glow": [([], []), glow], "empty": []}
colors = [[30, 90, 180]] + [[0, 0, 0]] * 14 + [[240, 110, 50]]
sys.stdout.buffer.write(glb_bytes("Portail éteint", layers[sys.argv[1]], palette_png(colors)))
`, kind], { cwd: path.join(__dirname, "..") });
    assert.ifError(result.error);
    assert.equal(result.status, 0, result.stderr.toString());
    const { buffer, byteOffset, byteLength } = result.stdout;
    return buffer.slice(byteOffset, byteOffset + byteLength);
}

global.createImageBitmap = async blob => {
    assert.equal(blob.type, "image/png");
    const png = Buffer.from(await blob.arrayBuffer());
    const width = png.readUInt32BE(16);
    const height = png.readUInt32BE(20);
    const pngData = [];
    for (let offset = 8; offset < png.length;) {
        const length = png.readUInt32BE(offset);
        if (png.toString("ascii", offset + 4, offset + 8) === "IDAT") {
            pngData.push(png.subarray(offset + 8, offset + 8 + length));
        }
        offset += length + 12;
    }
    // The native encoder emits unfiltered RGB rows.
    const rgb = inflateSync(Buffer.concat(pngData));
    const rgba = new Uint8ClampedArray(width * height * 4);
    for (let y = 0; y < height; y++) {
        assert.equal(rgb[y * (width * 3 + 1)], 0);
        for (let x = 0; x < width; x++) {
            const from = y * (width * 3 + 1) + 1 + x * 3;
            const to = (y * width + x) * 4;
            rgba.set(rgb.subarray(from, from + 3), to);
            rgba[to + 3] = 255;
        }
    }
    return { width, height, rgba, close() {} };
};

global.document = {
    createElement(tag) {
        assert.equal(tag, "canvas");
        return {
            getContext(type) {
                assert.equal(type, "2d");
                let bitmap;
                return {
                    drawImage(image) { bitmap = image; },
                    getImageData() { return { data: bitmap.rgba }; },
                };
            },
        };
    },
};

test("decodes the interleaved geometry and palette of both native layers", async () => {
    const boxes = [{ name: "wall", center: [5, 6, 7], size: [4, 2, 8] }];
    const { name, layers, boxes: actual, bounds } = await decodeStudKit(fixture("both"), boxes);
    assert.equal(name, "Portail éteint");
    assert.deepEqual(actual, boxes);
    assert.deepEqual(bounds, [[1, 2, 3], [7, 7, 11]]);
    assert.deepEqual(layers.map(layer => layer.glow), [false, true]);
    assert.deepEqual(layers[0].positions, new Float32Array([1, 2, 3, 4, 2, 3, 1, 6, 3]));
    assert.deepEqual(layers[0].normals, new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 1]));
    const stone = [30, 90, 180].map(channel => channel / 255);
    const glow = [240, 110, 50].map(channel => channel / 255);
    assert.deepEqual(layers[0].colors, new Float32Array([...stone, ...stone, ...stone]));
    assert.deepEqual(layers[1].colors, new Float32Array([...glow, ...glow, ...glow]));
});

test("a glow-only layer keeps its material and an empty native scene has zero bounds", async () => {
    const glow = await decodeStudKit(fixture("glow"));
    assert.deepEqual(glow.layers.map(layer => layer.glow), [true]);
    const empty = await decodeStudKit(fixture("empty"));
    assert.deepEqual(empty.layers, []);
    assert.deepEqual(empty.bounds, [[0, 0, 0], [0, 0, 0]]);
});

test("rejects malformed length, UVs and collision boxes clearly", async () => {
    const glb = fixture("both");
    await assert.rejects(decodeStudKit(glb.slice(0, -1)), /GLB length/);
    await assert.rejects(decodeStudKit(glb, [{ name: "bad", center: [1, 2, 3], size: [0, 1, 1] }]),
        /positive size/);
    const data = new DataView(glb);
    const binaryStart = data.getUint32(12, true) + 28;
    data.setFloat32(binaryStart + 24, NaN, true);
    await assert.rejects(decodeStudKit(glb), /UV lies outside/);
});
