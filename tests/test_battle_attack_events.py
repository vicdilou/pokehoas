"""Tests fuer die Angriffs-Ereignisse der Kampfanimation (Battle.attack_events).

Aufruf:  py -X utf8 tests/test_battle_attack_events.py
"""

from __future__ import annotations

import json
import os
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pokemon_encounter"))

TMP = tempfile.mkdtemp(prefix="pokemon-attack-events-test-")
os.environ["POKEMON_DATA_DIR"] = TMP
os.environ["SUPERVISOR_TOKEN"] = "dummy"

from app import battle, battle_session, db, moves, seed, spawn  # noqa: E402

failures: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    status = "ok  " if condition else "FAIL"
    print(f"[{status}] {label}{(' - ' + detail) if detail else ''}")
    if not condition:
        failures.append(label)


random.seed(int(os.environ.get("TEST_SEED", "1234")))
db.init_db()
seed.seed_from_fallback()
IVS = {k: 15 for k in spawn.STAT_KEYS}


def species(name: str) -> dict:
    return db.query_one("SELECT * FROM species WHERE name = ?", (name,))


PIKA, KARP = species("pikachu"), species("magikarp")


def c(sp: dict, level: int, wild: bool = False) -> battle.Combatant:
    return battle.Combatant(species=sp, level=level, ivs=dict(IVS), is_wild=wild)


# ---------------------------------------------------------------- Zaehler
b = battle.Battle(wild=c(KARP, 100, wild=True), team=[c(PIKA, 50)])
for _ in range(3):
    battle.use_move(b, b.active_mon, b.wild, "tackle")
check("Zaehler steigt pro Angriff um 1",
      b.attack_seq == 3 and [e["seq"] for e in b.attack_events] == [1, 2, 3],
      str([e["seq"] for e in b.attack_events]))

# ---------------------------------------------------------------- Seite
b = battle.Battle(wild=c(KARP, 100, wild=True), team=[c(PIKA, 50)])
battle.use_move(b, b.active_mon, b.wild, "tackle")
check("Angriff des Spielers hat side 'own'", b.attack_events[-1]["side"] == "own")
battle.use_move(b, b.wild, b.active_mon, "tackle")
check("Angriff des Gegners hat side 'foe'", b.attack_events[-1]["side"] == "foe")

# ---------------------------------------------------------------- Typ
b = battle.Battle(wild=c(KARP, 100, wild=True), team=[c(PIKA, 50)])
battle.use_move(b, b.active_mon, b.wild, "ember")
check("Typ des Angriffs wird uebernommen",
      b.attack_events[-1]["type"] == moves.get("ember")["type"],
      str(b.attack_events[-1]))
battle.use_move(b, b.active_mon, b.wild, "tackle")
check("Typ wechselt mit dem naechsten Angriff",
      b.attack_events[-1]["type"] == moves.get("tackle")["type"])

# ---------------------------------------------------------------- Limit
b = battle.Battle(wild=c(KARP, 100, wild=True), team=[c(PIKA, 50)])
for _ in range(12):
    battle.use_move(b, b.active_mon, b.wild, "tackle")
seqs = [e["seq"] for e in b.attack_events]
check("Liste behaelt nur die letzten 10 Ereignisse", len(seqs) == 10, str(len(seqs)))
check("Nummern bleiben nach dem Kuerzen aufsteigend",
      seqs == list(range(3, 13)), str(seqs))

# ---------------------------------------------------------------- Sicherung
b = battle.Battle(wild=c(KARP, 100, wild=True), team=[c(PIKA, 50)])
battle.use_move(b, b.active_mon, b.wild, "tackle")
battle.use_move(b, b.wild, b.active_mon, "tackle")
state = battle_session._to_state(b)
check("Sicherung enthaelt attack_seq", state.get("attack_seq") == 2, str(state.get("attack_seq")))
check("Sicherung enthaelt attack_events",
      state.get("attack_events") == b.attack_events, str(state.get("attack_events")))
check("Sicherung ist JSON-kompatibel",
      json.loads(json.dumps(state))["attack_events"] == b.attack_events)

# ---------------------------------------------------------------- Seite
html = (ROOT / "pokemon_encounter" / "www" / "index.html").read_text(encoding="utf-8")
check("Keyframe battleSpriteLunge vorhanden", "@keyframes battleSpriteLunge" in html)
check("Klasse anim-lunge vorhanden", ".battle-sprite.anim-lunge {" in html)
check("Dauer --anim-lunge in allen drei Geschwindigkeiten", html.count("--anim-lunge:") == 3)
check("Farbvariable --move-color gesetzt", "--move-color:${color}" in html)
check("Funktion battleAttackLunge vorhanden", "function battleAttackLunge(v)" in html)
check("reduced-motion schaltet anim-lunge aus",
      ".battle-sprite.anim-lunge { animation: none; }" in html)

print()
if failures:
    print(f"{len(failures)} FAIL")
    sys.exit(1)
print("all ok")
