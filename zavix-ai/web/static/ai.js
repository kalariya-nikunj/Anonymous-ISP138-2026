/* On-device AI for the Assistant (optional). Runs a small open model (SmolLM2-360M-Instruct, Apache-2.0) INSIDE THE VISITOR'S BROWSER
   with transformers.js + WebGPU. Nothing is sent to any AI service: the model file is downloaded once from huggingface.co and cached
   by the browser; the question and facts stay on this computer. This page can only rewrite the facts it is given; the parent page
   checks every number in the result against those facts and falls back to the written answer. */
import { pipeline, env } from "/transformers.min.js";

const MODEL = "HuggingFaceTB/SmolLM2-360M-Instruct";
const parentWindow = window.parent;
env.allowLocalModels = false;
env.useWasmCache = false;  // load the runtime straight from this site, never from a third party
env.backends.onnx.wasm.wasmPaths = { mjs: "/ort-wasm-simd-threaded.asyncify.mjs", wasm: "/ort-wasm-simd-threaded.asyncify.wasm" };

let generator = null;
let loading = null;
const send = (msg) => parentWindow.postMessage(msg, location.origin);

async function load() {
  if (generator) return;
  if (!navigator.gpu || !(await navigator.gpu.requestAdapter())) throw new Error("This browser has no WebGPU, so the on-device AI cannot run. The written answers still work.");
  const options = {
    dtype: "q4f16", device: "webgpu",
    progress_callback: (p) => { if (p.status === "progress" || p.status === "initiate" || p.status === "done") send({ type: "progress", file: p.file || "", loaded: p.loaded || 0, total: p.total || 0, status: p.status }); },
  };
  for (let attempt = 1; ; attempt++) {  // a 0.5 GB download can be cut by the network: try again a few times before giving up
    try { generator = await pipeline("text-generation", MODEL, options); return; }
    catch (err) {
      if (attempt >= 3 || /WebGPU|GPU|shader|adapter/i.test(String(err && err.message))) throw err;
      send({ type: "progress", file: `retrying (${attempt}/2) after: ${(err && err.message) || err}`, loaded: 0, total: 0, status: "retry" });
      await new Promise((r) => setTimeout(r, 2000));
    }
  }
}

const LANG_NAME = { en: "English", hinglish: "Hinglish (Hindi written in English letters)" };

function messages(question, facts, language) {
  const system = "You rewrite facts for a practice site that uses SYNTHETIC (generated) data. " +
    "Write one or two plain sentences that restate the FIRST fact, then the next facts only if they help. " +
    "Copy every number, range and name exactly as written - give both ends of any range. Do not add anything that is not in the facts. " +
    "Never give advice, recommendations or predictions. If the facts do not answer the question, say you cannot find it. " +
    `Reply in ${LANG_NAME[language] || "English"}.`;
  return [{ role: "system", content: system }, { role: "user", content: `FACTS:\n${facts.map((f) => "- " + f).join("\n")}\n\nQUESTION: ${question}` }];
}

window.addEventListener("message", async (e) => {
  if (e.origin !== location.origin || e.source !== parentWindow) return;  // only our own page may talk to us
  const m = e.data || {};
  try {
    if (m.type === "load") {
      loading = loading || load();
      await loading;
      send({ type: "ready", model: MODEL });
    } else if (m.type === "generate") {
      if (!generator) throw new Error("model not loaded");
      const q = String(m.question || "").slice(0, 300);
      const facts = (Array.isArray(m.facts) ? m.facts : []).slice(0, 12).map((x) => String(x).slice(0, 600));
      const t0 = performance.now();
      const out = await generator(messages(q, facts, m.language), { max_new_tokens: 120, do_sample: false, repetition_penalty: 1.05 });
      const text = out[0].generated_text.at(-1).content.trim();
      send({ type: "result", id: m.id, text, ms: Math.round(performance.now() - t0) });
    }
  } catch (err) {
    loading = null;
    send({ type: "error", id: m.id, message: String((err && err.message) || err) });
  }
});
send({ type: "hello" });
