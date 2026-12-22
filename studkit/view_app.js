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
        function render() {
            const w = Math.max(1, Math.round(canvas.clientWidth * devicePixelRatio));
            const h = Math.max(1, Math.round(canvas.clientHeight * devicePixelRatio));
            if (canvas.width !== w || canvas.height !== h) {
                canvas.width = w;
                canvas.height = h;
            }
            const [low, high] = model.bounds;
            const center = low.map((x, i) => (x + high[i]) / 2);
            const radius = Math.max(.001, ...high.map((x,i) => x-low[i])) * .56;
            const y = Math.max(1, h/w) * radius, x = y*w/h;
            draw(new Float32Array([1/x,0,0,0, 0,1/y,0,0, 0,0,-1/radius,0,
                -center[0]/x,-center[1]/y,center[2]/radius,1]), options);
        }
        render();
        new ResizeObserver(render).observe(canvas);
        byId("status").textContent = "Front view";
        document.body.dataset.ready = "true";
    } catch (error) {
        byId("error").textContent = error.message;
        byId("status").textContent = "Preview unavailable";
        document.body.dataset.ready = "error";
    }
})();
