const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const path = require("node:path");
const { test } = require("node:test");
const { inflateSync } = require("node:zlib");
const { decodeStudKit } = require("../studkit/view_decode.js");

function fixture(kind) {
    const result = spawnSync(process.env.PYTHON || "python", ["-c", `
import sys
from studkit.glb import glb_bytes, scene_bytes
from studkit.native import palette_png

points = [(1, 2, 3), (4, 2, 3), (1, 6, 3), (-50, -50, -50)]
stone = (points, [(0, 1, 2, 0, (0, 0, 1))])
glow = (points, [(2, 1, 0, 15, (0, 0, -1))])
layers = {"both": [stone, glow], "glow": [([], []), glow], "empty": []}
colors = [[30, 90, 180]] + [[0, 0, 0]] * 14 + [[240, 110, 50]]
if sys.argv[1] == "scene":
    turn = [0, 0.5 ** 0.5, 0, 0.5 ** 0.5]
    glb = scene_bytes("Place", [("LampMesh1", [stone, glow]), ("WallMesh1", [stone, ([], [])])], [
        dict(name="Lamp_1", mesh=0, at=[0, 0, 0], rotation=[0, 0, 0, 1], scale=1),
        dict(name="Wall_1", mesh=1, at=[10, 0, 0], rotation=turn, scale=2),
        dict(name="Lamp_2", mesh=0, at=[0, 5, 0], rotation=turn, scale=1),
    ], palette_png(colors))
else:
    glb = glb_bytes("Portail éteint", layers[sys.argv[1]], palette_png(colors))
sys.stdout.buffer.write(glb)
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

function edited(glb, change) {
    const length = new DataView(glb).getUint32(12, true);
    const asset = JSON.parse(Buffer.from(glb, 20, length).toString("utf8"));
    change(asset);
    let json = Buffer.from(JSON.stringify(asset));
    json = Buffer.concat([json, Buffer.alloc((4 - json.length % 4) % 4, " ")]);
    const header = Buffer.from(glb.slice(0, 20));
    header.writeUInt32LE(20 + json.length + glb.byteLength - 20 - length, 8);
    header.writeUInt32LE(json.length, 12);
    return new Uint8Array(Buffer.concat([header, json, Buffer.from(glb, 20 + length)])).buffer;
}

function near(actual, expected) {
    assert.equal(actual.length, expected.length);
    actual.forEach((value, i) => assert.ok(Math.abs(value - expected[i]) < 1e-5, `${actual}`));
}

test("places shared meshes and draws every solid before the glow", async () => {
    const { layers, bounds } = await decodeStudKit(fixture("scene"));
    assert.deepEqual(layers.map(layer => layer.glow), [false, true]);
    const base = [1, 2, 3, 4, 2, 3, 1, 6, 3];
    // A positive quarter turn takes +Z to +X and +X to -Z.
    const turned = [3, 7, -1, 3, 7, -4, 3, 11, -1];
    near(layers[0].positions, [...base, 16, 4, -2, 16, 4, -8, 16, 12, -2, ...turned]);
    near(layers[0].normals, [0, 0, 1, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0]);
    near(layers[1].positions, [1, 6, 3, 4, 2, 3, 1, 2, 3, 3, 11, -1, 3, 7, -4, 3, 7, -1]);
    near(layers[1].normals.slice(9), [-1, 0, 0, -1, 0, 0, -1, 0, 0]);
    near(bounds.flat(), [1, 2, -8, 16, 12, 3]);
});

test("follows nested nodes", async () => {
    const glb = edited(fixture("both"), asset => {
        const half = Math.SQRT1_2;
        asset.nodes[0].translation = [1, 0, 0];
        asset.nodes.push({ children: [0, 1], scale: [2, 2, 2], translation: [0, 1, 0] });
        asset.nodes.push({ children: [2], rotation: [0, half, 0, half], translation: [0, 0, 5] });
        asset.scenes[0].nodes = [3];
    });
    const { layers } = await decodeStudKit(glb);
    near(layers[0].positions, [6, 5, 1, 6, 5, -5, 6, 13, 1]);
    near(layers[0].normals, [1, 0, 0, 1, 0, 0, 1, 0, 0]);
    near(layers[1].positions, [6, 13, 3, 6, 5, -3, 6, 5, 3]);
});

test("rejects node layouts that StudKit does not write", async () => {
    const glb = fixture("scene");
    for (const [change, message] of [
        [nodes => { nodes[2].children.push(0); }, /appears twice/],
        [nodes => { nodes[2].children = [2]; }, /appears twice/],
        [nodes => { nodes[2].children = []; }, /either a mesh or other nodes/],
        [nodes => { nodes[0].children = [1]; }, /either a mesh or other nodes/],
        [nodes => { nodes[2].children = [99]; }, /Missing GLB node/],
        [nodes => { nodes[0].mesh = 99; }, /Missing GLB mesh/],
        [nodes => { nodes[2].scale = [1, 2, 1]; }, /uniform positive scale/],
        [nodes => { nodes[2].scale = [-1, -1, -1]; }, /uniform positive scale/],
        [nodes => { nodes[2].rotation = [0, 1, 0, 1]; }, /unit rotation/],
        [nodes => { nodes[2].translation = [0, 0]; }, /an offset/],
        [nodes => { nodes[2].matrix = Array(16).fill(0); }, /an offset/],
    ]) {
        await assert.rejects(decodeStudKit(edited(glb, asset => change(asset.nodes))), message);
    }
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
