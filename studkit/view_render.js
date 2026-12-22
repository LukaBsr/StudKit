"use strict";

function makeRenderer(canvas, model) {
    const gl = canvas.getContext("webgl2", {
        alpha: false,
        antialias: true,
        preserveDrawingBuffer: true,
    });
    if (!gl) {
        throw new Error("WebGL 2 is unavailable. Try opening the viewer in a browser with hardware acceleration enabled.");
    }

    function compile(type, source) {
        const shader = gl.createShader(type);
        gl.shaderSource(shader, source);
        gl.compileShader(shader);
        if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
            const log = gl.getShaderInfoLog(shader);
            gl.deleteShader(shader);
            throw new Error("Could not compile the viewer shader. " + log);
        }
        return shader;
    }

    function program(vertexSource, fragmentSource, uniformNames = []) {
        const vertex = compile(gl.VERTEX_SHADER, vertexSource);
        const fragment = compile(gl.FRAGMENT_SHADER, fragmentSource);
        const handle = gl.createProgram();
        gl.attachShader(handle, vertex);
        gl.attachShader(handle, fragment);
        gl.linkProgram(handle);
        gl.deleteShader(vertex);
        gl.deleteShader(fragment);
        if (!gl.getProgramParameter(handle, gl.LINK_STATUS)) {
            const log = gl.getProgramInfoLog(handle);
            gl.deleteProgram(handle);
            throw new Error("Could not link the viewer shader. " + log);
        }
        const uniforms = Object.fromEntries(uniformNames.map((name) => [
            name, gl.getUniformLocation(handle, name),
        ]));
        return {handle, uniforms};
    }

    function geometry(...attributes) {
        const vertexArray = gl.createVertexArray();
        gl.bindVertexArray(vertexArray);
        attributes.forEach((attribute, index) => {
            const buffer = gl.createBuffer();
            gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
            gl.bufferData(gl.ARRAY_BUFFER, attribute, gl.STATIC_DRAW);
            gl.enableVertexAttribArray(index);
            gl.vertexAttribPointer(index, 3, gl.FLOAT, false, 0, 0);
        });
        gl.bindVertexArray(null);
        return {vertexArray, count: attributes[0].length / 3};
    }

    function drawGeometry(mesh, mode) {
        gl.bindVertexArray(mesh.vertexArray);
        gl.drawArrays(mode, 0, mesh.count);
    }

    const background = program(`#version 300 es
        out vec2 vUV;
        void main() {
            vec2 corner = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
            vUV = corner;
            gl_Position = vec4(corner * 2.0 - 1.0, 0.0, 1.0);
        }
    `, `#version 300 es
        precision highp float;
        in vec2 vUV;
        out vec4 pixel;
        void main() {
            float blend = smoothstep(0.0, 1.0, 1.0 - vUV.y);
            blend *= 1.0 - 0.26 * pow(abs(vUV.x * 2.0 - 1.0), 2.0);
            vec3 top = vec3(16.0, 22.0, 34.0) / 255.0;
            vec3 bottom = vec3(32.0, 42.0, 58.0) / 255.0;
            pixel = vec4(mix(top, bottom, blend), 1.0);
        }
    `);

    const surface = program(`#version 300 es
        layout(location = 0) in vec3 position;
        layout(location = 1) in vec3 normal;
        layout(location = 2) in vec3 color;
        uniform mat4 viewProjection;
        out vec3 vNormal;
        out vec3 vColor;
        out vec3 vBarycentric;
        void main() {
            gl_Position = viewProjection * vec4(position, 1.0);
            vNormal = normal;
            vColor = color;
            int corner = gl_VertexID % 3;
            vBarycentric = vec3(corner == 0, corner == 1, corner == 2);
        }
    `, `#version 300 es
        precision highp float;
        in vec3 vNormal;
        in vec3 vColor;
        in vec3 vBarycentric;
        uniform int lighting;
        uniform bool emissive;
        uniform bool wire;
        out vec4 pixel;

        vec3 toLinear(vec3 rgb) {
            return mix(rgb / 12.92, pow((rgb + 0.055) / 1.055, vec3(2.4)),
                step(0.04045, rgb));
        }

        vec3 toSRGB(vec3 linear) {
            return mix(linear * 12.92, 1.055 * pow(linear, vec3(1.0 / 2.4)) - 0.055,
                step(0.0031308, linear));
        }

        vec3 lights(vec3 normal) {
            float sky = normal.y * 0.5 + 0.5;
            if (lighting == 1) {
                float sun = max(dot(normal, normalize(vec3(-0.65, 0.87, 0.40))), 0.0);
                return mix(vec3(0.27, 0.26, 0.25), vec3(0.54, 0.65, 0.84), sky)
                    + sun * vec3(0.66, 0.62, 0.54);
            }
            float key = max(dot(normal, normalize(vec3(-0.66, 0.86, 0.71))), 0.0);
            float fill = max(dot(normal, normalize(vec3(0.85, 0.22, 0.65))), 0.0);
            float rim = max(dot(normal, normalize(vec3(0.44, 0.63, -0.83))), 0.0);
            return mix(vec3(0.20, 0.21, 0.25), vec3(0.36, 0.40, 0.49), sky)
                + key * vec3(0.77, 0.68, 0.56)
                + fill * vec3(0.18, 0.25, 0.40)
                + rim * vec3(0.28, 0.34, 0.44);
        }

        void main() {
            vec3 color = vColor;
            if (emissive) {
                vec3 linear = toLinear(color);
                float peak = max(linear.r, max(linear.g, linear.b));
                color = toSRGB(clamp(linear * 1.38 + peak * 0.12, 0.0, 1.0));
            } else if (lighting != 2) {
                vec3 normal = vNormal * inversesqrt(max(dot(vNormal, vNormal), 1e-8));
                color = toSRGB(clamp(toLinear(color) * lights(normal), 0.0, 1.0));
            }
            if (wire) {
                vec3 width = max(fwidth(vBarycentric), vec3(1e-5));
                vec3 interior = smoothstep(width * 0.35, width * 1.25, vBarycentric);
                float edge = 1.0 - min(interior.x, min(interior.y, interior.z));
                color = mix(color, vec3(0.61, 0.78, 0.94), edge * 0.66);
            }
            pixel = vec4(color, 1.0);
        }
    `, ["viewProjection", "lighting", "emissive", "wire"]);

    const worldVertex = `#version 300 es
        layout(location = 0) in vec3 position;
        uniform mat4 viewProjection;
        out vec2 vWorld;
        void main() {
            gl_Position = viewProjection * vec4(position, 1.0);
            vWorld = position.xz;
        }
    `;

    const gridShader = program(worldVertex, `#version 300 es
        precision highp float;
        in vec2 vWorld;
        uniform vec2 center;
        uniform float radius;
        out vec4 pixel;

        float gridLine(float spacing) {
            vec2 uv = vWorld / spacing;
            vec2 span = max(fwidth(uv), vec2(1e-4));
            vec2 distanceInPixels = abs(fract(uv + 0.5) - 0.5) / span;
            vec2 line = (1.0 - smoothstep(0.18, 0.82, distanceInPixels))
                * (1.0 - smoothstep(0.18, 0.72, span));
            return max(line.x, line.y);
        }

        void main() {
            float fade = 1.0 - smoothstep(0.28, 1.0, length(vWorld - center) / radius);
            float minor = gridLine(1.0);
            float major = gridLine(10.0);
            pixel = vec4(vec3(0.42, 0.55, 0.70), fade * max(minor * 0.18, major * 0.33));
        }
    `, ["viewProjection", "center", "radius"]);

    const collision = program(worldVertex, `#version 300 es
        precision highp float;
        uniform float opacity;
        out vec4 pixel;
        void main() {
            pixel = vec4(0.25, 0.94, 0.80, opacity);
        }
    `, ["viewProjection", "opacity"]);

    const meshes = model.layers
        .filter((layer) => layer.positions.length > 0)
        .map((layer) => ({
            ...geometry(layer.positions, layer.normals, layer.colors),
            glow: layer.glow,
        }));

    const edges = new Float32Array(model.boxes.length * 72);
    const boxEdges = [
        [0, 1], [1, 3], [3, 2], [2, 0],
        [4, 5], [5, 7], [7, 6], [6, 4],
        [0, 4], [1, 5], [2, 6], [3, 7],
    ];
    let offset = 0;
    for (const {center, size} of model.boxes) {
        for (const edge of boxEdges) {
            for (const corner of edge) {
                for (let axis = 0; axis < 3; axis++) {
                    const side = (corner & (1 << axis)) ? 0.5 : -0.5;
                    edges[offset++] = center[axis] + size[axis] * side;
                }
            }
        }
    }
    const boxes = edges.length ? geometry(edges) : null;

    const [min, max] = model.bounds;
    const extent = Math.max(...max.map((value, axis) => value - min[axis]));
    const centerX = min[0] + (max[0] - min[0]) * 0.5;
    const centerZ = min[2] + (max[2] - min[2]) * 0.5;
    const radius = Math.max(12, extent * 1.8);
    const x0 = centerX - radius;
    const x1 = centerX + radius;
    const y = min[1] - Math.max(0.002, extent * 0.00005);
    const z0 = centerZ - radius;
    const z1 = centerZ + radius;
    const grid = geometry(new Float32Array([
        x0, y, z0, x1, y, z0, x0, y, z1, x1, y, z1,
    ]));

    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);

    return function draw(matrix, options) {
        gl.viewport(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight);
        gl.depthMask(true);
        gl.clear(gl.DEPTH_BUFFER_BIT);
        gl.disable(gl.DEPTH_TEST);
        gl.disable(gl.BLEND);
        gl.useProgram(background.handle);
        gl.bindVertexArray(null);
        gl.drawArrays(gl.TRIANGLES, 0, 3);

        gl.enable(gl.DEPTH_TEST);
        gl.depthFunc(gl.LEQUAL);
        gl.useProgram(surface.handle);
        gl.uniformMatrix4fv(surface.uniforms.viewProjection, false, matrix);
        gl.uniform1i(surface.uniforms.lighting, {daylight: 1, unlit: 2}[options.lighting] ?? 0);
        gl.uniform1i(surface.uniforms.wire, options.wire ? 1 : 0);
        for (const mesh of meshes) {
            gl.uniform1i(surface.uniforms.emissive, mesh.glow && options.glow ? 1 : 0);
            drawGeometry(mesh, gl.TRIANGLES);
        }

        gl.enable(gl.BLEND);
        gl.depthMask(false);
        if (options.grid) {
            gl.useProgram(gridShader.handle);
            gl.uniformMatrix4fv(gridShader.uniforms.viewProjection, false, matrix);
            gl.uniform2f(gridShader.uniforms.center, centerX, centerZ);
            gl.uniform1f(gridShader.uniforms.radius, radius);
            drawGeometry(grid, gl.TRIANGLE_STRIP);
        }

        if (options.collisions && boxes) {
            gl.useProgram(collision.handle);
            gl.uniformMatrix4fv(collision.uniforms.viewProjection, false, matrix);
            gl.depthFunc(gl.GREATER);
            gl.uniform1f(collision.uniforms.opacity, 0.18);
            drawGeometry(boxes, gl.LINES);
            gl.depthFunc(gl.LEQUAL);
            gl.uniform1f(collision.uniforms.opacity, 0.88);
            drawGeometry(boxes, gl.LINES);
        }
        gl.bindVertexArray(null);
        gl.depthMask(true);
        gl.disable(gl.BLEND);
    };
}

if (typeof module !== "undefined" && module.exports) {
    module.exports = {makeRenderer};
}
