"""Rate limiter en memoria (fixed-window) para endpoints sensibles.

Sin dependencias externas: suficiente para mitigar fuerza bruta en un MVP
y determinista en tests. Evita fugas de memoria por claves arbitrarias:
- Usa un pool fijo de 64 locks rayados (no crea un Lock por identidad).
- Purga periódicamente entradas cuya ventana ya expiró.
- Tiene un tope duro de identidades trackeadas (si se llena, purga las más
  antiguas antes de insertar nuevas).
"""

import threading
import time

WINDOW_SECONDS_DEFAULT = 60.0
_STRIPE_COUNT = 64
_MAX_TRACKED_IDENTITIES = 10_000
_CLEANUP_EVERY_CALLS = 200

_store: dict[str, tuple[float, float]] = {}  # identity -> (window_start, last_seen)
_counters: dict[str, int] = {}  # identity -> hits en la ventana actual
_locks: list[threading.Lock] = [threading.Lock() for _ in range(_STRIPE_COUNT)]
_global_lock = threading.Lock()
_calls = 0


def _stripe_for(identity: str) -> threading.Lock:
    return _locks[hash(identity) % _STRIPE_COUNT]


def _prune_locked(now: float) -> None:
    """Elimina entradas inactivas hace más de 1 hora (se llama bajo _global_lock)."""
    cutoff = now - 3600.0
    stale = [key for key, (_, last_seen) in _store.items() if last_seen < cutoff]
    for key in stale:
        _store.pop(key, None)
        _counters.pop(key, None)
    if len(_store) > _MAX_TRACKED_IDENTITIES:
        # Si un atacante rota IPs/identidades masivamente, descarta las más viejas.
        ordered = sorted(_store.items(), key=lambda kv: kv[1][1])
        for key, _ in ordered[: len(_store) - _MAX_TRACKED_IDENTITIES // 2]:
            _store.pop(key, None)
            _counters.pop(key, None)


def rate_allow(identity: str, limit: int, window_seconds: float = WINDOW_SECONDS_DEFAULT) -> bool:
    """Devuelve True si la identidad aún no superó `limit` en la ventana."""
    global _calls
    now = time.monotonic()
    stripe = _stripe_for(identity)
    with stripe:
        with _global_lock:
            _calls += 1
            if _calls % _CLEANUP_EVERY_CALLS == 0 or len(_store) >= _MAX_TRACKED_IDENTITIES:
                _prune_locked(now)
            entry = _store.get(identity)
            if entry is None or now - entry[0] >= window_seconds:
                _store[identity] = (now, now)
                _counters[identity] = 1
                return limit >= 1
            window_start, _ = entry
            count = _counters.get(identity, 0) + 1
            _store[identity] = (window_start, now)
            _counters[identity] = count
            return count <= limit


def clear_rate_limits() -> None:
    """Limpia el estado (usado por fixtures de tests)."""
    with _global_lock:
        _store.clear()
        _counters.clear()
