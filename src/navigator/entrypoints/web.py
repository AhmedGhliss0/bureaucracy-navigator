"""The demo page: one HTML file, no build step, served by the API itself."""

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bureaucracy Navigator</title>
<style>
  :root { color-scheme: light dark; --fg: #1a1a1a; --bg: #fafaf7; --muted: #666; --card: #fff; --line: #ddd; --accent: #0b5; }
  @media (prefers-color-scheme: dark) { :root { --fg: #eee; --bg: #121212; --muted: #aaa; --card: #1c1c1c; --line: #333; } }
  body { margin: 0; font: 16px/1.5 system-ui, sans-serif; color: var(--fg); background: var(--bg); }
  main { max-width: 760px; margin: 0 auto; padding: 24px 16px 48px; }
  h1 { font-size: 1.4rem; margin: 0 0 4px; }
  p.lead { color: var(--muted); margin: 0 0 20px; }
  form { display: flex; gap: 8px; }
  input { flex: 1; font: inherit; padding: 10px 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--card); color: var(--fg); }
  button { font: inherit; padding: 10px 16px; border: 0; border-radius: 8px; background: var(--accent); color: #fff; cursor: pointer; }
  .card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 16px; margin-top: 16px; }
  .refusal { border-color: #c80; }
  sup a { color: var(--accent); text-decoration: none; }
  ol.sources { font-size: 0.9rem; color: var(--muted); padding-left: 20px; }
  .meta { font-size: 0.85rem; color: var(--muted); margin-top: 8px; }
</style>
</head>
<body>
<main>
  <h1>Bureaucracy Navigator</h1>
  <p class="lead">Ask about Anmeldung, the EU Blue Card or health insurance, in English or German. Answers come only from official sources, every sentence cited. No answer is also an answer.</p>
  <form id="f"><input id="q" name="q" placeholder="How many days do I have to register my address after moving to Berlin?" autofocus required><button>Ask</button></form>
  <div id="out"></div>
</main>
<script>
const f = document.getElementById('f'), q = document.getElementById('q'), out = document.getElementById('out');
f.addEventListener('submit', async (e) => {
  e.preventDefault();
  out.innerHTML = '<div class="card">Searching official sources…</div>';
  const r = await fetch('/ask', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ question: q.value }) });
  const d = await r.json();
  if (d.kind === 'refusal') {
    out.innerHTML = `<div class="card refusal"><p>${d.message}</p><p class="meta">Where to ask: ${d.where_to_ask.join(' · ')}</p><p class="meta">top score ${d.top_score.toFixed(2)} &lt; threshold ${d.threshold.toFixed(2)}</p></div>`;
    return;
  }
  const sentences = d.sentences.map(s => `${s.text} <sup>${s.citations.map(c => `<a href="#s${c}">[${c}]</a>`).join('')}</sup>`).join(' ');
  const sources = d.sources.map((s, i) => `<li id="s${i+1}"><a href="${s.url}" target="_blank" rel="noopener">${s.heading || s.url}</a><br>${s.excerpt}</li>`).join('');
  out.innerHTML = `<div class="card"><p>${sentences}</p><ol class="sources">${sources}</ol><p class="meta">language ${d.language} · ${d.sources.length} sources · citation precision ${d.citation_precision.toFixed(2)}</p></div>`;
});
</script>
</body>
</html>
"""
