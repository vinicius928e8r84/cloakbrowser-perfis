# Sharing profiles between two Macs

With Compartilhamento on in both Macs, a profile lives on the sharing server and is lent to one Mac at a time: opening it downloads it and takes the lock (`trava`), closing it sends it back and frees the lock. On the other Mac the profile shows **Em uso** and a read-only notice naming the Mac that holds it. Configurações › Software › Compartilhamento lists the Macs that joined and the sends in progress.

## Sub-features

- `compartilhar-join` **(two Macs)** joining a Mac to sharing (`EntradaNoCompartilhamento`, FileVault check, Testar conexão).
- `compartilhar-lock` **(two Macs)** Em uso and the read-only notice on the other Mac while one Mac has the profile open.
- `compartilhar-send-on-close` **(two Macs)** closing sends the profile; the other Mac downloads it on open.
- `compartilhar-other-mac` **(two Macs)** the notices about the other Mac (`AvisoDoOutroMac`) and the sends in progress (`EnviosDoEmprestimo`).

## How to get to it (user POV)

- Configurações › Software › Compartilhamento › `Usar o compartilhamento neste Mac`, then the profiles in the sidebar.

## Driving it with verificar.py and Playwright

Not drivable with this skill: it needs the sharing server, the private network and two Macs, each with its own Manager. On one machine, only the closed section is covered (`configuracoes` journey, `config-compartilhamento`).

- The rules behind it are covered by `python -m pytest backend/tests -q` (`test_emprestimo.py`, `test_compartilhamento.py`, `test_servidor_api.py`, `test_cronograma_dois_macs.py`, with a local stand-in for the server and the other Mac).
- The person's path is the acceptance test by hand: `docs/teste-de-aceitacao-dois-macs.md` (about 45 minutes, owner's Mac and partner's Mac), with the setup in `docs/teste-dois-macs-*.md`.
- The issue-specific proofs in `scripts/prova/` (for example `reenvio_api.py`) drive the sending through the API with a local folder as the server.

## Gotchas

- Never tick `Usar o compartilhamento neste Mac` in a run of this skill: the run would try to talk to a server.
- A proof that says "sharing works" without the two-Mac test is a proof of the rules, not of the path; say which one you ran.
