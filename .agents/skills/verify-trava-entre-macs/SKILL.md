---
name: verify-trava-entre-macs
description: "Model-check the profile lock shared between Macs (the trava: pegar, soltar, forçar liberação, enviar ao fechar) with TLA+/TLC. Use when a change touches backend/emprestimo.py, the trava functions of backend/pasta_servidor.py, the server operations in backend/servidor_transporte.py, backend/liberacao_routes.py or how versions are listed in backend/servidor_restic.py, or when asked whether two Macs can lose each other's work."
---

# Verify the trava between Macs

When Compartilhamento is on, a profile lives on the server as restic versions, and a Mac may only open it while it holds the profile's **trava** (`perfis/<id>/trava/` with `dono.json`). On close, the Mac sends a new version and lets the trava go. Another Mac can **forçar a liberação** of a trava it sees; the Mac that lost it must then send its work as a **versão separada**, which the panel offers for a choice ("Há uma versão separada…").

**The property (`LinhaNormal`).** Every normal (not separated) version on the server was made on top of the normal version just before it.

**The harm when it breaks.** A Mac's work is replaced by another Mac's version made without it, and nothing in the panel says so: it is not a versão separada, so nobody is asked to choose.

The check is a TLA+ model of the trava protocol (`modelo/TravaEntreMacs.tla`) run by TLC over every order of the steps of 2–3 Macs, within the bounds below. It is a model of the code, not the code: the table under "Covered code" says which code each step stands for.

## Run it

```bash
python3 .agents/skills/verify-trava-entre-macs/scripts/conferir.py            # ~35 s
python3 .agents/skills/verify-trava-entre-macs/scripts/conferir.py --quebras  # + 3 breaks it must catch, ~45 s
```

Needs Java 11+ (`java -version`) and Python 3.9+; nothing from the backend venv. The first run downloads `tla2tools.jar` 1.7.4 from the TLA+ GitHub release into `~/.cache/verify-trava-entre-macs/` and checks its sha256; offline, point `TLA2TOOLS_JAR` (or `--jar`) at a copy, and the sha256 is still checked. Full TLC logs stay in `<tmp>/verify-trava-entre-macs/<check>.log`. The job **Trava entre Macs (TLA+)** in `.github/workflows/verificacao.yml` runs `--quebras` on every PR that touches `backend/`.

What it prints, and what each line means:

| Line | Meaning | Exit |
|---|---|---|
| `OK sem-forcar` | Without anyone forcing, the trava alone keeps the normal line straight (3 Macs, relógio 10). | |
| `OK com-forcar-sem-f1-f2` | With forcing, the line stays straight in every order except the two open findings (2 Macs, relógio 10). | |
| `ACHADO F1 …` / `ACHADO F2 …` + steps | The known findings below are still in the code. Expected until they are fixed. | 0 |
| `AVISO … não aparece mais` | A finding stopped showing: someone fixed it, or the model drifted. Go to "When a finding goes away". | 0 |
| `FALHOU …` + steps | A check that must pass broke, or a break was not caught. Go to "Reading a failure". | 1 |
| `ERRO …` | Java missing, jar wrong, or TLC could not parse the model. | 2 |

The steps under `ACHADO`/`FALHOU` are the counterexample, one line per step: `Mac B: ForcarRemoverDono (pasta_servidor.forcar_liberacao: apaga dono.json)`.

## Does my change touch it?

Yes if it changes any function in the table, adds a caller that writes the trava folder or `dono.json`, changes what a server operation does in one go (for example `gravar` no longer replacing by rename, or `criar_pasta` no longer failing when the folder exists), changes when `_perdeu_a_trava` is asked, or changes how `versoes_normais` picks "the newest". `git diff 8555f4c -- backend/emprestimo.py backend/pasta_servidor.py backend/servidor_transporte.py backend/servidor_restic.py backend/liberacao_routes.py` shows what moved since the model was last confirmed (see "Sync").

## Covered code

Each server operation is one indivisible step in the model, because it is one in the code: `criar_pasta` is one `mkdir` that fails if the folder exists, `gravar` writes `.novo` and renames over the old file, `remover_arquivo` and `remover_pasta_vazia` are one `rm`/`rmdir` each (an `rmdir` of a folder that is not empty does nothing). A restic version appears on the server at once, when restic finishes, and `servidor_restic.versoes` sorts by the version's time, which restic takes when the upload **starts**; the model numbers a version at `ConferirAoFechar` for that reason.

| Model step | Code (backend/) | What it is |
|---|---|---|
| `PegarTrava` | `pasta_servidor.py` `pegar_trava` → `criar_pasta`; `emprestimo.py` `_pegar_e_baixar` (`TravaOcupada` with `trava.mac == mac` is taken as this Mac's) | create `perfis/<id>/trava/` |
| `GravarDono` | `pasta_servidor.py` `pegar_trava` → `gravar(dono.json)`; `_minhas[id] = trava` | write the owner; `gravar` recreates the folder if it is gone |
| `Baixar` | `emprestimo.py` `_baixar_o_que_mudou` → `pasta.versoes_normais(...)[-1]` | the newest normal version is what this session builds on |
| `ConferirAoFechar` | `emprestimo.py` `_enviar_e_soltar`: `pasta.ler_trava` + `_perdeu_a_trava`, then `_enviar` starts restic | decide normal or separada |
| `Enviar` | `emprestimo.py` `_enviar` → `pasta.enviar_dados` (tag `separada` if lost) | the version appears |
| `SoltarLer` | `pasta_servidor.py` `soltar_trava`: `ler_trava`, gives up if missing or `TravaDeOutroMac` | |
| `SoltarDono` | `pasta_servidor.py` `soltar_trava`: `remover_arquivo(dono.json)` | |
| `SoltarPasta` | `pasta_servidor.py` `soltar_trava`: `remover_pasta_vazia` | |
| `VerAoLado` | `liberacao_routes.py` `ler_uso` → `ler_trava` (a folder without `dono.json` reads as `outro Mac`, `desde` empty) | the person sees the trava |
| `ForcarConferir` | `liberacao_routes.py` `forcar_liberacao` → `pasta_servidor.py` `forcar_liberacao`: `ler_trava` == the trava seen | |
| `ForcarRemoverDono` | `pasta_servidor.py` `forcar_liberacao`: `remover_arquivo(dono.json)` | |
| `ForcarRemoverPasta` | `pasta_servidor.py` `forcar_liberacao`: `remover_pasta_vazia` | |

Both transports (`TransporteLocal`, `TransporteSftp` in `servidor_transporte.py`) behave as above. The other callers of these functions (Aquecimento in `aquecimento_cronograma.py`, `catalogo_fluxo.py`, `reenviar`/`varrer`) open and close through the same `pegar_e_baixar` and `enviar_e_soltar`, so the model covers them as sessions.

## Bounds and assumptions

- `sem-forcar`: Macs A, B, C; `com-forcar-sem-f1-f2`: Macs A, B; `achado-f1`/`achado-f2`/`com-forcar`: Macs A, B. `MaxRelogio` (each trava and each upload start take one tick) is 10 for the checks that must pass (up to 5 sessions) and 6 for the findings (shortest counterexample). 3 Macs with forcing at relógio 8 did not finish in 10 min, so it is not in the run.
- The server always answers: no `ErroDeTransporte`, so the paths where a trava stays after a failed send (`pendente`, `so_soltar`, reopening without downloading) are not modeled. No cancel during download, no `usar_versao`/`_publicar_e_soltar`/`desistir`, no catalogue (`catalogo.publicar`).
- A Mac forces only while it has no session of that profile open (the route refuses with `COM_O_PERFIL` when it holds the trava). Mac names are distinct.
- What a version contains is not modeled, only who made it and on top of which normal version.
- The conditions inside `forcar_liberacao` (the trava seen must still be the one stored, and it must belong to another Mac) are not guarded by `LinhaNormal`: mutants that drop either one keep the same states and pass. What protects the work is the check when closing; those two conditions only narrow the window between reading and deleting.

## Findings (open at the sync commit)

The model excludes them by name (`AchadosExcluidos` in the `.cfg`) only in `com-forcar-sem-f1-f2`, so that check still guards everything else. The property is not weakened: `achado-f1.cfg` and `achado-f2.cfg` run without that exclusion and break.

**F1. Forcing the trava while the other Mac is sending loses that Mac's work.** `_enviar_e_soltar` asks `_perdeu_a_trava` once, before the restic upload, and the upload then takes as long as the profile needs (minutes for a large one). Steps: Mac B closes the profile; `_perdeu_a_trava` says the trava is still B's and restic starts a normal version. On Mac A, the person still sees "Com Mac B desde …", presses Forçar liberação, opens the profile: A takes the trava and downloads the newest normal version, which is not B's yet. B's version lands as normal; `soltar_trava` then hits `TravaDeOutroMac`, logged and ignored. A closes and sends a normal version on top of the older one. The newest normal version is A's, B's work is not in it, and there is no versão separada to choose. Reproduced on the real code with the test helpers (`ReposFalsos.antes_de_enviar` forcing and opening on B mid-upload): versions `v1 [mac:Mac A]`, `v2 [mac:Mac B]`, no separadas, a third Mac opens and gets only B's files.

**F2. A trava folder without `dono.json` lets a force hand the trava to two Macs.** Taking a trava is two operations (`mkdir`, then write `dono.json`), and so is letting it go (`rm dono.json`, then `rmdir`). In between, `ler_trava` returns `outro Mac` with an empty `desde`, the panel offers to force it, and `forcar_liberacao` removes the folder; a force that lands while the holder is releasing can also make that release remove a folder another Mac just made. Without forcing, this never happens (`sem-forcar` passes). Steps: B creates the folder; A sees `outro Mac`, forces, takes the trava and opens; B writes its `dono.json` over A's. Both Macs now believe they hold it (reproduced on the real code: `_minhas` on A has `Mac A`, on B `Mac B`, the server says `Mac B`). If A had already passed `ConferirAoFechar` and B downloaded before A's upload landed, both send normal versions and A's work is lost as in F1. Much narrower window than F1 (one or two server round trips), so less likely.

No product code was changed for either. When fixing, keep the property and change the model to describe the fix.

## Reading a failure

Replay the counterexample against the code, step by step, using the table. If a step cannot happen in the code (the code holds a lock the model does not have, a check the model skips, an operation the code does in one go), the model is wrong: fix the model and say what was wrong. If every step can happen, it is a bug: name the commit (`git log -L` on the function), tell the steps in the code's words, and state the harm in one sentence. Do not loosen `LinhaNormal` or add an exclusion to make it pass.

## When the covered code changes on purpose

1. Change the model from the code, before rerunning: one server operation stays one step, a new path that writes the trava becomes new steps, a new check becomes a guard. Add the row to "Covered code".
2. Change `LinhaNormal` only if the promise changed on purpose, and write the old wording, the new one and the evidence (commit, test, doc) in the PR.
3. Run with `--quebras`. Each break in `QUEBRAS` (`scripts/conferir.py`) mirrors a real code break (Q1 `_enviar_e_soltar` stops asking `_perdeu_a_trava`; Q2 `pegar_trava` stops relying on the `mkdir` that fails; Q3 `_pegar_e_baixar` takes any Mac's `TravaOcupada` as its own) and must still be caught. If a model edit removed the text a break replaces, update that break, keeping what it breaks.
4. Move the sync commit below only after confirming the model describes the code at the new commit.

## When a finding goes away

`AVISO achado-f1 … não aparece mais` means the model no longer finds F1. If the code was fixed, make sure the model was updated to describe the fix (step 1 above), remove `"F1"` from `AchadosExcluidos` in `com-forcar-sem-f1-f2.cfg` (rename the file and the entry in `PRECISAM_PASSAR` if both go), drop its `ACHADOS` entry and its section above. When both are gone the runner also checks `com-forcar` (nothing excluded) and fails if it still breaks. If the code did not change, the model drifted: find out why.

## Sync

The model was last confirmed to describe the covered code at commit **`8555f4c`** (the main of 2026-12-10). Move it forward only after doing "When the covered code changes on purpose" (or confirming nothing in it applies) at the new commit. For upkeep after changes that skipped this skill, use `maintain-formal-verification-skill`.
