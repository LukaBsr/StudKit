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
    check(typeof scene.name === "string" && Array.isArray(nodes) && nodes.length <= 2,
        "Expected a named StudKit scene with up to two layers.");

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

    for (const nodeIndex of nodes) {
        const node = item(asset.nodes, nodeIndex, "layer node");
        check(["matrix", "translation", "rotation", "scale", "children"].every(key =>
            node[key] === undefined), "Expected StudKit layers in local stud coordinates.");
        const mesh = item(asset.meshes, node.mesh, "layer mesh");
        const primitive = item(mesh.primitives, 0, "triangle primitive");
        check(mesh.primitives.length === 1 && primitive.mode === 4 &&
            primitive.indices === undefined, "Expected a single non-indexed triangle primitive.");
        const material = item(asset.materials, primitive.material, "layer material");
        const glow = material.emissiveTexture !== undefined;
        const index = material.pbrMetallicRoughness?.baseColorTexture?.index;
        check(!glow || material.emissiveTexture?.index === index,
            "Expected the same palette for the base and emissive colors.");
        const position = readAttribute(primitive, "POSITION", 3);
        const normal = readAttribute(primitive, "NORMAL", 3);
        const uv = readAttribute(primitive, "TEXCOORD_0", 2);
        check(normal.count === position.count && uv.count === position.count,
            "GLB layer attributes have different vertex counts.");
        if (!palette) {
            palette = await readPalette(index);
            paletteIndex = index;
        }
        check(index === paletteIndex, "Expected the same palette for all StudKit layers.");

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
                bounds[0][axis] = Math.min(bounds[0][axis], p);
                bounds[1][axis] = Math.max(bounds[1][axis], p);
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
        layers.push({ positions, normals, colors, glow });
    }
    return { name: scene.name, layers, boxes, bounds };
}

if (typeof module !== "undefined" && module.exports) {
    module.exports = { decodeStudKit };
}
