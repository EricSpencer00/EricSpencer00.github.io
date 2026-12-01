<div class="mw" id="mw">
<style>
.mw{border:1px solid #d9d4cc;border-radius:8px;padding:16px 18px;margin:20px 0;font-size:14px}
.mw .row{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px}
.mw button{font:inherit;font-size:13px;padding:6px 10px;border:1px solid #bdb6ab;background:#fff;border-radius:5px;cursor:pointer;color:inherit}
.mw button:hover:not(:disabled){border-color:#6b1d2a}
.mw button:disabled{opacity:.4;cursor:default}
.mw .vars{font-family:"IBM Plex Mono",ui-monospace,monospace;font-size:13px;line-height:1.7;margin:0 0 12px}
.mw .inv{font-family:"IBM Plex Mono",ui-monospace,monospace;font-size:13px;margin:0 0 10px}
.mw .ok{color:#2e6b3a}.mw .bad{color:#8a1c1c;font-weight:600}
.mw .trace{font-family:"IBM Plex Mono",ui-monospace,monospace;font-size:12px;color:#6b6763;max-height:140px;overflow:auto;margin:0;padding:0;list-style:none}
.mw .trace li{padding:1px 0}
.mw label{font-size:13px;display:inline-flex;gap:6px;align-items:center;cursor:pointer}
</style>
<p class="vars" id="mw-vars"></p>
<div class="row">
<button id="mw-open">Open door</button>
<button id="mw-close">Close door</button>
<button id="mw-add">+3 s</button>
<button id="mw-start">Start</button>
<button id="mw-tick">Tick</button>
<button id="mw-reset">Reset</button>
</div>
<p class="inv" id="mw-inv"></p>
<label><input type="checkbox" id="mw-danger"> Dangerous mode (opening the door does not turn radiation off)</label>
<ol class="trace" id="mw-trace" reversed></ol>
<script>
(function () {
  var s, trace, dangerous = false;
  var $ = function (id) { return document.getElementById(id); };
  var fresh = function () { return { door: "closed", time: 0, radiation: "off" }; };
  var safe = function () { return !(s.radiation === "on" && s.door === "open"); };
  function log(name) { trace.unshift(name + " → door=" + s.door + ", time=" + s.time + ", radiation=" + s.radiation); }
  function act(name, enabled, change) {
    if (!enabled()) return;
    change();
    log(name);
    render();
  }
  var actions = {
    open: { on: function () { return s.door === "closed"; }, go: function () { s.door = "open"; if (!dangerous) s.radiation = "off"; } },
    close: { on: function () { return s.door === "open"; }, go: function () { s.door = "closed"; } },
    add: { on: function () { return s.door === "closed" && s.radiation === "off"; }, go: function () { s.time += 3; } },
    start: { on: function () { return s.door === "closed" && s.time > 0 && s.radiation === "off"; }, go: function () { s.radiation = "on"; } },
    tick: { on: function () { return s.time > 0; }, go: function () { s.time -= 1; if (s.time === 0) s.radiation = "off"; } }
  };
  function render() {
    $("mw-vars").textContent = "door = " + s.door + "  ·  time = " + s.time + " s  ·  radiation = " + s.radiation;
    var ok = safe();
    $("mw-inv").innerHTML = ok
      ? '<span class="ok">Safe holds</span>: not (radiation = on and door = open)'
      : '<span class="bad">Safe violated</span>: radiation = on and door = open';
    $("mw-open").disabled = !actions.open.on();
    $("mw-close").disabled = !actions.close.on();
    $("mw-add").disabled = !actions.add.on();
    $("mw-start").disabled = !actions.start.on();
    $("mw-tick").disabled = !actions.tick.on();
    $("mw-trace").innerHTML = trace.map(function (t) { return "<li>" + t + "</li>"; }).join("");
  }
  function reset() { s = fresh(); trace = ["Init → door=closed, time=0, radiation=off"]; render(); }
  $("mw-open").onclick = function () { act("OpenDoor", actions.open.on, actions.open.go); };
  $("mw-close").onclick = function () { act("CloseDoor", actions.close.on, actions.close.go); };
  $("mw-add").onclick = function () { act("AddTime", actions.add.on, actions.add.go); };
  $("mw-start").onclick = function () { act("Start", actions.start.on, actions.start.go); };
  $("mw-tick").onclick = function () { act("Tick", actions.tick.on, actions.tick.go); };
  $("mw-reset").onclick = reset;
  $("mw-danger").onchange = function (e) { dangerous = e.target.checked; };
  reset();
})();
</script>
</div>
