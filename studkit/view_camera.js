function makeCamera(canvas, bounds, invalidate) {
    const radians = Math.PI / 180;
    const toDegrees = angle => angle / radians;
    const iso = [
        toDegrees(Math.atan2(0.55, 1)),
        toDegrees(Math.atan2(0.45, Math.hypot(0.55, 1))),
    ];
    const presets = new Map([
        ["iso", iso],
        ["front", [0, 0]],
        ["top", [0, 90]],
        ["side", [90, 0]],
        ["back", [180, 0]],
    ]);
    const half = bounds[0].map((minimum, axis) => (bounds[1][axis] - minimum) / 2);
    const center = bounds[0].map((minimum, axis) => minimum + half[axis]);
    const radius = Math.hypot(...half) || 1;
    const pointers = new Map();
    let [yaw, pitch] = iso;
    let zoom = 1;
    let offset = [0, 0, 0];

    function dot(a, b) {
        return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    }

    function frame(aspect) {
        const horizontal = yaw * radians;
        const vertical = pitch * radians;
        const sinYaw = Math.sin(horizontal);
        const cosYaw = Math.cos(horizontal);
        const sinPitch = Math.sin(vertical);
        const cosPitch = Math.cos(vertical);
        const right = [cosYaw, 0, -sinYaw];
        const up = [-sinYaw * sinPitch, cosPitch, -cosYaw * sinPitch];
        const back = [sinYaw * cosPitch, sinPitch, cosYaw * cosPitch];
        const projectedWidth = dot(right.map(Math.abs), half);
        const projectedHeight = dot(up.map(Math.abs), half);
        const height = 1.12 * Math.max(projectedHeight, projectedWidth / aspect, radius * 0.05) / zoom;
        return { right, up, back, width: height * aspect, height };
    }

    function matrix(aspect) {
        const safeAspect = Number.isFinite(aspect) && aspect > 0 ? aspect : 1;
        const { right, up, back, width, height } = frame(safeAspect);
        const target = center.map((value, axis) => value + offset[axis]);
        const depth = 1.12 * radius;
        return new Float32Array([
            right[0] / width, up[0] / height, -back[0] / depth, 0,
            right[1] / width, up[1] / height, -back[1] / depth, 0,
            right[2] / width, up[2] / height, -back[2] / depth, 0,
            -dot(right, target) / width, -dot(up, target) / height, dot(back, center) / depth, 1,
        ]);
    }

    function preset(name) {
        const angles = presets.get(name);
        if (!angles) return;
        [yaw, pitch] = angles;
        zoom = 1;
        offset = [0, 0, 0];
        invalidate();
    }

    function orbit(dx, dy) {
        yaw = ((yaw - dx + 180) % 360 + 360) % 360 - 180;
        pitch = Math.max(-90, Math.min(90, pitch + dy));
    }

    function pan(dx, dy) {
        const rect = canvas.getBoundingClientRect();
        const width = Math.max(1, rect.width);
        const height = Math.max(1, rect.height);
        const current = frame(width / height);
        const x = -2 * dx * current.width / width;
        const y = 2 * dy * current.height / height;
        offset = offset.map((value, axis) => value + x * current.right[axis] + y * current.up[axis]);
    }

    function scale(factor) {
        zoom = Math.max(0.15, Math.min(20, zoom * factor));
    }

    function touchPair() {
        const touches = Array.from(pointers.values()).filter(point => point.type === "touch");
        if (touches.length < 2) return null;
        const [first, second] = touches;
        return {
            distance: Math.hypot(first.x - second.x, first.y - second.y),
            x: (first.x + second.x) / 2,
            y: (first.y + second.y) / 2,
        };
    }

    if (canvas.tabIndex < 0 && !canvas.hasAttribute("tabindex")) canvas.tabIndex = 0;
    canvas.style.touchAction = "none";
    canvas.addEventListener("pointerdown", event => {
        if (event.button !== 0 && event.button !== 2) return;
        canvas.focus({ preventScroll: true });
        canvas.setPointerCapture(event.pointerId);
        pointers.set(event.pointerId, {
            x: event.clientX,
            y: event.clientY,
            type: event.pointerType,
            pan: event.button === 2,
        });
    });

    canvas.addEventListener("pointermove", event => {
        const point = pointers.get(event.pointerId);
        if (!point) return;
        const dx = event.clientX - point.x;
        const dy = event.clientY - point.y;
        if (!dx && !dy) return;
        const before = point.type === "touch" ? touchPair() : null;
        point.x = event.clientX;
        point.y = event.clientY;
        if (before) {
            const after = touchPair();
            if (before.distance > 0 && after.distance > 0) scale(after.distance / before.distance);
            pan(after.x - before.x, after.y - before.y);
        } else if (point.pan || event.shiftKey) {
            pan(dx, dy);
        } else {
            orbit(dx * 0.35, dy * 0.35);
        }
        invalidate();
    });

    for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) {
        canvas.addEventListener(type, event => pointers.delete(event.pointerId));
    }
    canvas.addEventListener("contextmenu", event => event.preventDefault());
    canvas.addEventListener("wheel", event => {
        event.preventDefault();
        const units = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? canvas.clientHeight : 1;
        scale(Math.exp(-event.deltaY * units * 0.0015));
        invalidate();
    }, { passive: false });

    canvas.addEventListener("keydown", event => {
        if (event.altKey || event.ctrlKey || event.metaKey) return;
        switch (event.key) {
            case "ArrowLeft": orbit(5, 0); break;
            case "ArrowRight": orbit(-5, 0); break;
            case "ArrowUp": orbit(0, 5); break;
            case "ArrowDown": orbit(0, -5); break;
            case "+": case "=": scale(1.15); break;
            case "-": scale(1 / 1.15); break;
            case "Home": case "0": case "r": case "R":
                event.preventDefault();
                preset("iso");
                return;
            default: return;
        }
        event.preventDefault();
        invalidate();
    });

    return { preset, matrix, state: () => ({ yaw, pitch, zoom }) };
}
