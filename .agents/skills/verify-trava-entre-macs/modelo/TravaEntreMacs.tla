---------------------------- MODULE TravaEntreMacs ----------------------------
EXTENDS Naturals, FiniteSets

CONSTANTS Macs, MaxRelogio, ComForcar, AchadosExcluidos

VARIABLES pasta, dono, relogio, versoes, pc, minha, base, perdeu, inicio, fpc, vista

vars == <<pasta, dono, relogio, versoes, pc, minha, base, perdeu, inicio, fpc, vista>>

Nenhuma == [mac |-> "", desde |-> 0]
DeOutroMac == [mac |-> "outro Mac", desde |-> 0]

LerTrava == IF dono # Nenhuma THEN dono ELSE IF pasta THEN DeOutroMac ELSE Nenhuma

PerdeuATrava(mi, atual, m) ==
    IF atual = Nenhuma THEN TRUE
    ELSE IF mi = Nenhuma \/ mi.desde = 0 THEN atual.mac # m
    ELSE atual # mi

Normais == {v \in versoes : ~v.separada}

Maior(S) == CHOOSE x \in S : \A y \in S : y <= x

UltimaNormal == Maior({v.id : v \in Normais} \cup {0})

Passo(m, de, para) == pc[m] = de /\ pc' = [pc EXCEPT ![m] = para]

PegarTrava(m) ==
    /\ pc[m] = "livre" /\ fpc[m] = "livre" /\ relogio < MaxRelogio
    /\ \/ /\ ~pasta
          /\ pasta' = TRUE
          /\ pc' = [pc EXCEPT ![m] = "gravar_dono"]
          /\ UNCHANGED <<dono, relogio, minha>>
       \/ /\ pasta /\ LerTrava.mac = m
          /\ minha' = [minha EXCEPT ![m] = LerTrava]
          /\ pc' = [pc EXCEPT ![m] = "baixar"]
          /\ UNCHANGED <<pasta, dono, relogio>>
    /\ UNCHANGED <<versoes, base, perdeu, inicio, fpc, vista>>

GravarDono(m) ==
    /\ Passo(m, "gravar_dono", "baixar")
    /\ relogio' = relogio + 1
    /\ pasta' = TRUE
    /\ dono' = [mac |-> m, desde |-> relogio + 1]
    /\ minha' = [minha EXCEPT ![m] = [mac |-> m, desde |-> relogio + 1]]
    /\ UNCHANGED <<versoes, base, perdeu, inicio, fpc, vista>>

Baixar(m) ==
    /\ Passo(m, "baixar", "usando")
    /\ base' = [base EXCEPT ![m] = UltimaNormal]
    /\ UNCHANGED <<pasta, dono, relogio, versoes, minha, perdeu, inicio, fpc, vista>>

ConferirAoFechar(m) ==
    /\ Passo(m, "usando", "enviar")
    /\ relogio < MaxRelogio
    /\ perdeu' = [perdeu EXCEPT ![m] = PerdeuATrava(minha[m], LerTrava, m)]
    /\ relogio' = relogio + 1
    /\ inicio' = [inicio EXCEPT ![m] = relogio + 1]
    /\ UNCHANGED <<pasta, dono, versoes, minha, base, fpc, vista>>

Enviar(m) ==
    /\ pc[m] = "enviar"
    /\ versoes' = versoes \cup {[id |-> inicio[m], mac |-> m, base |-> base[m], separada |-> perdeu[m]]}
    /\ IF perdeu[m]
       THEN /\ pc' = [pc EXCEPT ![m] = "livre"]
            /\ minha' = [minha EXCEPT ![m] = Nenhuma]
       ELSE /\ pc' = [pc EXCEPT ![m] = "soltar_ler"]
            /\ UNCHANGED minha
    /\ UNCHANGED <<pasta, dono, relogio, base, perdeu, inicio, fpc, vista>>

SoltarLer(m) ==
    /\ pc[m] = "soltar_ler"
    /\ IF LerTrava = Nenhuma \/ LerTrava.mac # m
       THEN /\ pc' = [pc EXCEPT ![m] = "livre"]
            /\ minha' = [minha EXCEPT ![m] = Nenhuma]
       ELSE /\ pc' = [pc EXCEPT ![m] = "soltar_dono"]
            /\ UNCHANGED minha
    /\ UNCHANGED <<pasta, dono, relogio, versoes, base, perdeu, inicio, fpc, vista>>

SoltarDono(m) ==
    /\ Passo(m, "soltar_dono", "soltar_pasta")
    /\ dono' = Nenhuma
    /\ UNCHANGED <<pasta, relogio, versoes, minha, base, perdeu, inicio, fpc, vista>>

SoltarPasta(m) ==
    /\ Passo(m, "soltar_pasta", "livre")
    /\ pasta' = (pasta /\ dono # Nenhuma)
    /\ minha' = [minha EXCEPT ![m] = Nenhuma]
    /\ UNCHANGED <<dono, relogio, versoes, base, perdeu, inicio, fpc, vista>>

AlguemEnviando == \E x \in Macs : pc[x] = "enviar"
TravaMudandoDeMao == \E x \in Macs : pc[x] \in {"gravar_dono", "soltar_ler", "soltar_dono", "soltar_pasta"}

ForcarPodeSeguir ==
    /\ "F1" \in AchadosExcluidos => ~AlguemEnviando
    /\ "F2" \in AchadosExcluidos => ~TravaMudandoDeMao

VerAoLado(m) ==
    /\ ComForcar
    /\ pc[m] = "livre" /\ fpc[m] = "livre"
    /\ LerTrava # Nenhuma /\ LerTrava.mac # m
    /\ ForcarPodeSeguir
    /\ vista' = [vista EXCEPT ![m] = LerTrava]
    /\ fpc' = [fpc EXCEPT ![m] = "viu"]
    /\ UNCHANGED <<pasta, dono, relogio, versoes, pc, minha, base, perdeu, inicio>>

ForcarConferir(m) ==
    /\ fpc[m] = "viu"
    /\ ForcarPodeSeguir
    /\ fpc' = [fpc EXCEPT ![m] = IF LerTrava = vista[m] THEN "remover_dono" ELSE "livre"]
    /\ UNCHANGED <<pasta, dono, relogio, versoes, pc, minha, base, perdeu, inicio, vista>>

ForcarRemoverDono(m) ==
    /\ fpc[m] = "remover_dono"
    /\ ForcarPodeSeguir
    /\ dono' = Nenhuma
    /\ fpc' = [fpc EXCEPT ![m] = "remover_pasta"]
    /\ UNCHANGED <<pasta, relogio, versoes, pc, minha, base, perdeu, inicio, vista>>

ForcarRemoverPasta(m) ==
    /\ fpc[m] = "remover_pasta"
    /\ ForcarPodeSeguir
    /\ pasta' = (pasta /\ dono # Nenhuma)
    /\ fpc' = [fpc EXCEPT ![m] = "livre"]
    /\ UNCHANGED <<dono, relogio, versoes, pc, minha, base, perdeu, inicio, vista>>

Init ==
    /\ pasta = FALSE
    /\ dono = Nenhuma
    /\ relogio = 0
    /\ versoes = {}
    /\ pc = [m \in Macs |-> "livre"]
    /\ minha = [m \in Macs |-> Nenhuma]
    /\ base = [m \in Macs |-> 0]
    /\ perdeu = [m \in Macs |-> FALSE]
    /\ inicio = [m \in Macs |-> 0]
    /\ fpc = [m \in Macs |-> "livre"]
    /\ vista = [m \in Macs |-> Nenhuma]

Next ==
    \E m \in Macs :
        \/ PegarTrava(m) \/ GravarDono(m) \/ Baixar(m) \/ ConferirAoFechar(m) \/ Enviar(m)
        \/ SoltarLer(m) \/ SoltarDono(m) \/ SoltarPasta(m)
        \/ VerAoLado(m) \/ ForcarConferir(m) \/ ForcarRemoverDono(m) \/ ForcarRemoverPasta(m)

Spec == Init /\ [][Next]_vars

LinhaNormal ==
    \A v \in Normais : v.base = Maior({w.id : w \in {x \in Normais : x.id < v.id}} \cup {0})

=============================================================================
