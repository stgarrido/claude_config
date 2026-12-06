#!/usr/bin/env bash
# Status line de Claude Code: modelo y porcentaje de contexto usado
python3 -c '
import json, sys
d = json.load(sys.stdin)
cw = d.get("context_window") or {}
pct = cw.get("used_percentage")
if pct is None:  # respaldo por si la versión no trae el porcentaje calculado
    u = cw.get("current_usage") or {}
    used = sum(u.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    size = cw.get("context_window_size") or 0
    pct = used * 100 / size if size else 0
model = (d.get("model") or {}).get("display_name", "")
print(f"{model} | Contexto: {pct:.0f}%")
'
