(async function () {
    const byId = id => document.getElementById(id);
    const bytes = text => Uint8Array.from(atob(text), ch => ch.charCodeAt(0));
    try {
        const canvas = byId("view");
        const model = await decodeStudKit(bytes("@@MODEL@@").buffer,
            JSON.parse(new TextDecoder().decode(bytes("@@BOXES@@"))));
        byId("title").textContent = model.name;
        document.title = model.name + " · StudKit";
        const draw = makeRenderer(canvas, model);
        const options = { lighting: "studio", glow: true, collisions: false, grid: false, wire: false };
        const triangles = model.layers.reduce((n, layer) => n + layer.positions.length / 9, 0);
        const size = model.bounds[1].map((x,i) => +(x-model.bounds[0][i]).toFixed(2));
        byId("stats").textContent = [
            triangles.toLocaleString("en-US") + " triangles",
            model.layers.length + " material layers",
            model.boxes.length + " collision boxes",
            size.join(" × ") + " studs",
        ].join("\n");
        byId("collisions").disabled = !model.boxes.length;
        byId("glow").disabled = !model.layers.some(layer => layer.glow);
        for (const key of Object.keys(options)) {
            const input = byId(key);
            input.onchange = () => {
                options[key] = key === "lighting" ? input.value : input.checked;
                render();
            };
        }
        let pending = false;
        const camera = makeCamera(canvas, model.bounds, () => {
            if (pending) return;
            pending = true;
            requestAnimationFrame(() => { pending = false; render(); });
        });
        document.querySelectorAll("[data-view]").forEach(button => {
            button.onclick = () => camera.preset(button.dataset.view);
        });
        function render() {
            const w = Math.max(1, Math.round(canvas.clientWidth * devicePixelRatio));
            const h = Math.max(1, Math.round(canvas.clientHeight * devicePixelRatio));
            if (canvas.width !== w || canvas.height !== h) {
                canvas.width = w;
                canvas.height = h;
            }
            draw(camera.matrix(w/h), options);
        }
        render();
        byId("png").onclick = () => {
            try {
                canvas.width = 1600;
                canvas.height = 1200;
                draw(camera.matrix(4/3), options);
                const link = document.createElement("a");
                link.download = model.name + ".png";
                link.href = canvas.toDataURL("image/png");
                link.click();
            } finally {
                render();
            }
        };
        performance.mark("studkit-drawn");
        new ResizeObserver(render).observe(canvas);
        byId("status").textContent = "Drag to orbit · Shift + drag to pan · Scroll to zoom";
        document.body.dataset.ready = "true";
    } catch (error) {
        byId("error").textContent = error.message;
        byId("status").textContent = "Preview unavailable";
        document.body.dataset.ready = "error";
    }
})();
