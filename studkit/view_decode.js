async function decodeStudKit(buffer, boxes = []) {
    function check(condition, message) {
        if (!condition) throw new Error(message);
    }

    function isVector3(value) {
        return Array.isArray(value) && value.length === 3 &&
            [0, 1, 2].every(axis => Number.isFinite(value[axis]));
    }

    check(Array.isArray(boxes), "Expected an array of collision boxes.");
    for (const box of boxes) {
        check(typeof box?.name === "string" && isVector3(box.center) &&
            isVector3(box.size) && box.size.every(value => value > 0),
        "Each collision box needs a name, a finite center, and a positive size.");
    }

    check(buffer instanceof ArrayBuffer && buffer.byteLength >= 20, "Expected a GLB 2.0 file.");
    const data = new DataView(buffer);
    const uint = offset => data.getUint32(offset, true);
    check(uint(0) === 0x46546c67 && uint(4) === 2, "Expected a GLB 2.0 file.");
    check(uint(8) === data.byteLength, "Invalid GLB length.");

    const jsonLength = uint(12);
    const jsonEnd = 20 + jsonLength;
    check(uint(16) === 0x4e4f534a && jsonLength % 4 === 0 &&
        jsonEnd <= data.byteLength, "Invalid GLB JSON chunk.");
    let asset;
    try {
        asset = JSON.parse(new TextDecoder("utf-8", { fatal: true })
            .decode(new Uint8Array(buffer, 20, jsonLength)));
    } catch (error) {
        throw new Error("Invalid GLB JSON.", { cause: error });
    }

    function item(items, index, label) {
        check(Array.isArray(items) && Number.isInteger(index) && index >= 0 &&
            items[index] && typeof items[index] === "object", `Missing GLB ${label}.`);
        return items[index];
    }

    check(asset?.asset?.version === "2.0", "Expected a glTF 2.0 asset.");
    const scene = item(asset.scenes, asset.scene, "scene");
    const nodes = scene.nodes ?? [];
    check(typeof scene.name === "string" && Array.isArray(nodes),
        "Expected a named StudKit scene.");

    const layers = [];
    const bounds = [[Infinity, Infinity, Infinity], [-Infinity, -Infinity, -Infinity]];
    for (const box of boxes) {
        for (let axis = 0; axis < 3; axis++) {
            const halfSize = box.size[axis] / 2;
            const low = box.center[axis] - halfSize;
            const high = box.center[axis] + halfSize;
            check(Number.isFinite(low) && Number.isFinite(high), "Collision box bounds overflow.");
            bounds[0][axis] = Math.min(bounds[0][axis], low);
            bounds[1][axis] = Math.max(bounds[1][axis], high);
        }
    }
    if (!nodes.length) {
        check(jsonEnd === data.byteLength, "An empty StudKit scene cannot contain a binary chunk.");
        return {
            name: scene.name, layers, boxes,
            bounds: boxes.length ? bounds : [[0, 0, 0], [0, 0, 0]],
        };
    }

    const binaryStart = jsonEnd + 8;
    check(binaryStart <= data.byteLength &&
        uint(jsonEnd + 4) === 0x004e4942 && uint(jsonEnd) % 4 === 0 &&
        binaryStart + uint(jsonEnd) === data.byteLength, "Invalid GLB binary chunk.");
    const binary = item(asset.buffers, 0, "buffer");
    check(asset.buffers.length === 1 && binary.uri === undefined &&
        Number.isSafeInteger(binary.byteLength) && binary.byteLength > 0 &&
        uint(jsonEnd) - binary.byteLength >= 0 && uint(jsonEnd) - binary.byteLength <= 3,
    "Expected one embedded GLB buffer with a valid length.");

    function readView(index) {
        const view = item(asset.bufferViews, index, "buffer view");
        const offset = view.byteOffset ?? 0;
        const size = view.byteLength;
        check(view.buffer === 0 && Number.isSafeInteger(offset) && offset >= 0 &&
            Number.isSafeInteger(size) && size > 0 && size <= binary.byteLength - offset,
        "GLB buffer view lies outside the embedded buffer.");
        return { start: binaryStart + offset, size, stride: view.byteStride };
    }

    function readAttribute(primitive, key, components) {
        const accessor = item(asset.accessors, primitive.attributes?.[key], `${key} accessor`);
        const view = readView(accessor.bufferView);
        const { count } = accessor;
        const offset = accessor.byteOffset ?? 0;
        const size = components * 4;
        const stride = view.stride ?? size;
        check(accessor.type === `VEC${components}` && accessor.componentType === 5126 &&
            accessor.sparse === undefined && !accessor.normalized &&
            Number.isSafeInteger(count) && count > 0 && count % 3 === 0 &&
            Number.isSafeInteger(offset) && offset >= 0 && offset % 4 === 0 &&
            Number.isSafeInteger(stride) && stride >= size && stride % 4 === 0 &&
            offset + size <= view.size && count - 1 <= (view.size - offset - size) / stride,
        `Invalid GLB ${key} accessor.`);
        return { count, stride, start: view.start + offset };
    }

    let palette;
    let paletteIndex;
    async function readPalette(index) {
        const texture = item(asset.textures, index, "base color texture");
        const image = item(asset.images, texture.source, "palette image");
        check(image.mimeType === "image/png" && image.uri === undefined,
            "Expected an embedded PNG palette.");
        const { start, size } = readView(image.bufferView);
        check(size >= 24 && data.getUint32(start) === 0x89504e47 &&
            data.getUint32(start + 4) === 0x0d0a1a0a &&
            data.getUint32(start + 12) === 0x49484452 &&
            data.getUint32(start + 16) === 128 && data.getUint32(start + 20) === 128,
        "Expected a StudKit PNG palette with 128 × 128 pixels.");
        try {
            const png = new Blob([new Uint8Array(buffer, start, size)], { type: "image/png" });
            const bitmap = await createImageBitmap(png);
            try {
                const canvas = document.createElement("canvas");
                canvas.width = bitmap.width;
                canvas.height = bitmap.height;
                const context = canvas.getContext("2d");
                context.drawImage(bitmap, 0, 0);
                const { data: pixels } = context.getImageData(0, 0, canvas.width, canvas.height);
                const colors = new Float32Array(16 * 3);
                // StudKit writes a 4 × 4 tile grid with top-left UV coordinates.
                for (let tile = 0; tile < 16; tile++) {
                    const x = (tile % 4 + 0.5) * canvas.width / 4;
                    const y = (Math.floor(tile / 4) + 0.5) * canvas.height / 4;
                    const pixel = (Math.floor(y) * canvas.width + Math.floor(x)) * 4;
                    for (let channel = 0; channel < 3; channel++) {
                        colors[tile * 3 + channel] = pixels[pixel + channel] / 255;
                    }
                }
                return colors;
            } finally {
                bitmap.close();
            }
        } catch (error) {
            throw new Error("Unable to read the embedded PNG palette.", { cause: error });
        }
    }

    async function readMesh(index) {
        const mesh = item(asset.meshes, index, "mesh");
        const primitive = item(mesh.primitives, 0, "triangle primitive");
        check(mesh.primitives.length === 1 && primitive.mode === 4 &&
            primitive.indices === undefined, "Expected a single non-indexed triangle primitive.");
        const material = item(asset.materials, primitive.material, "layer material");
        const glow = material.emissiveTexture !== undefined;
        const texture = material.pbrMetallicRoughness?.baseColorTexture?.index;
        check(!glow || material.emissiveTexture?.index === texture,
            "Expected the same palette for the base and emissive colors.");
        const position = readAttribute(primitive, "POSITION", 3);
        const normal = readAttribute(primitive, "NORMAL", 3);
        const uv = readAttribute(primitive, "TEXCOORD_0", 2);
        check(normal.count === position.count && uv.count === position.count,
            "GLB layer attributes have different vertex counts.");
        if (!palette) {
            palette = await readPalette(texture);
            paletteIndex = texture;
        }
        check(texture === paletteIndex, "Expected the same palette for all StudKit layers.");

        const positions = new Float32Array(position.count * 3);
        const normals = new Float32Array(position.count * 3);
        const colors = new Float32Array(position.count * 3);
        for (let corner = 0; corner < position.count; corner++) {
            const out = corner * 3;
            for (let axis = 0; axis < 3; axis++) {
                const p = data.getFloat32(position.start + corner * position.stride + axis * 4, true);
                const n = data.getFloat32(normal.start + corner * normal.stride + axis * 4, true);
                check(Number.isFinite(p) && Number.isFinite(n), "GLB layer has non-finite vertices.");
                positions[out + axis] = p;
                normals[out + axis] = n;
            }
            const uvOffset = uv.start + corner * uv.stride;
            const u = data.getFloat32(uvOffset, true);
            const v = data.getFloat32(uvOffset + 4, true);
            check(u >= 0 && u < 1 && v >= 0 && v < 1, "GLB vertex UV lies outside the palette.");
            const tile = (Math.floor(v * 4) * 4 + Math.floor(u * 4)) * 3;
            for (let channel = 0; channel < 3; channel++) {
                colors[out + channel] = palette[tile + channel];
            }
        }
        return { positions, normals, colors, glow };
    }

    function rotated({ turn }, x, y, z) {
        return [0, 3, 6].map(row => turn[row] * x + turn[row + 1] * y + turn[row + 2] * z);
    }

    // Placements hold a row-major rotation, a uniform scale and an offset in studs.
    function placed(node, parent) {
        const at = node.translation ?? [0, 0, 0];
        const rotation = node.rotation ?? [0, 0, 0, 1];
        const scale = node.scale ?? [1, 1, 1];
        check(["matrix", "camera", "skin", "weights"].every(key => node[key] === undefined) &&
            isVector3(at) && isVector3(scale) && scale[0] > 0 &&
            scale.every(value => value === scale[0]) &&
            Array.isArray(rotation) && rotation.length === 4 && rotation.every(Number.isFinite) &&
            Math.abs(Math.hypot(...rotation) - 1) < 1e-5,
        "Expected StudKit nodes with an offset, a unit rotation and a uniform positive scale.");
        const [x, y, z, w] = rotation;
        const columns = [
            [1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w)],
            [2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w)],
            [2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)],
        ].map(column => rotated(parent, ...column));
        return {
            turn: [0, 1, 2].flatMap(row => columns.map(column => column[row])),
            scale: parent.scale * scale[0],
            at: rotated(parent, ...at).map((value, axis) => parent.at[axis] + parent.scale * value),
        };
    }

    const placements = [];
    const visited = new Set();
    const origin = { turn: [1, 0, 0, 0, 1, 0, 0, 0, 1], scale: 1, at: [0, 0, 0] };
    const pending = nodes.map(index => [index, origin]).reverse();
    while (pending.length) {
        const [index, parent] = pending.pop();
        const node = item(asset.nodes, index, "node");
        check(!visited.has(index), "A GLB node appears twice in the scene.");
        visited.add(index);
        const placement = placed(node, parent);
        const children = node.children ?? [];
        check(Array.isArray(children) && (node.mesh !== undefined) !== (children.length > 0),
            "Expected each StudKit node to hold either a mesh or other nodes.");
        if (node.mesh !== undefined) placements.push([node.mesh, placement]);
        for (const child of [...children].reverse()) pending.push([child, placement]);
    }

    const meshes = new Map();
    for (const [index] of placements) {
        if (!meshes.has(index)) meshes.set(index, await readMesh(index));
    }
    // Draw every solid instance before the glow, as in files with one mesh per layer.
    for (const glow of [false, true]) {
        const instances = placements.map(([index, placement]) => ({ ...meshes.get(index), ...placement }))
            .filter(instance => instance.glow === glow);
        if (!instances.length) continue;
        const length = instances.reduce((total, { positions }) => total + positions.length, 0);
        const layer = { glow };
        for (const key of ["positions", "normals", "colors"]) layer[key] = new Float32Array(length);
        let start = 0;
        for (const { positions, normals, colors, turn, scale, at } of instances) {
            layer.colors.set(colors, start);
            for (let i = 0; i < positions.length; i += 3) {
                const out = start + i;
                for (let axis = 0; axis < 3; axis++) {
                    const row = axis * 3;
                    const p = Math.fround(at[axis] + scale * (turn[row] * positions[i] +
                        turn[row + 1] * positions[i + 1] + turn[row + 2] * positions[i + 2]));
                    check(Number.isFinite(p), "A placed GLB mesh has non-finite vertices.");
                    layer.positions[out + axis] = p;
                    layer.normals[out + axis] = turn[row] * normals[i] +
                        turn[row + 1] * normals[i + 1] + turn[row + 2] * normals[i + 2];
                    bounds[0][axis] = Math.min(bounds[0][axis], p);
                    bounds[1][axis] = Math.max(bounds[1][axis], p);
                }
            }
            start += positions.length;
        }
        layers.push(layer);
    }
    return { name: scene.name, layers, boxes, bounds };
}

if (typeof module !== "undefined" && module.exports) {
    module.exports = { decodeStudKit };
}
